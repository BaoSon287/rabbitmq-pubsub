"""Chạy các CLI thật trong một vhost và thư mục SQLite riêng cho mỗi lần thử."""
import argparse
import base64
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]

STUDENT = "23021685"
SERVICES = ("email", "tuition", "schedule")


def api(path, method="GET", body=None):
    auth = base64.b64encode(b"guest:guest").decode()
    request = Request("http://127.0.0.1:15672/api/" + path, method=method,
                      headers={"Authorization": "Basic " + auth, "Content-Type": "application/json"},
                      data=json.dumps(body).encode() if body is not None else None)
    with urlopen(request, timeout=8) as response:
        return json.loads(response.read() or b"null")


def wait_for(check, description, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = check()
        if result:
            return result
        time.sleep(0.1)
    raise AssertionError(f"Hết thời gian chờ {description}")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


class Lab:
    def __init__(self, question, pause, log_dir):
        self.vhost = f"lab-{question.lower()}-{uuid4().hex[:12]}"
        self.folder = ROOT / "data" / self.vhost
        self.folder.mkdir(parents=True)
        self.log = log_dir / f"{self.vhost}.log"
        self.workers = {}
        self.pause = pause
        self.offsets = {}

    def write(self, text):
        print(text, flush=True)
        with self.log.open("a", encoding="utf-8") as file:
            print(text, file=file)

    def start(self, name, *options, fresh=False):
        require(name not in self.workers, f"{name} đang chạy")
        path = self.folder / f"{name}.log"
        env = os.environ.copy()
        if fresh:
            env["LAB_DATA_DIR"] = str(self.folder / "clean")
        with path.open("ab") as output:
            start = output.tell()
            child = subprocess.Popen([sys.executable, "-u", f"{name}_service.py", *options],
                                     cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT)
        self.workers[name] = child

        def ready():
            self.flush()
            require(child.poll() is None, f"{name} đã thoát")
            return b" READY " in path.read_bytes()[start:]

        wait_for(ready, name)

    def stop(self, name):
        child = self.workers.pop(name)
        child.terminate()
        child.wait(timeout=5)
        self.flush()
        self.write(f"STOP {name} (pid={child.pid})")

    def flush(self):
        # Gom các dòng mới theo tên dịch vụ, không suy ra thứ tự giữa các tiến trình.
        for path in sorted(self.folder.glob("*.log")):
            with path.open(encoding="utf-8") as file:
                file.seek(self.offsets.get(path, 0))
                lines = file.read()
                self.offsets[path] = file.tell()
            if lines:
                self.write(lines.rstrip())

    def send(self, *args):
        child = subprocess.run([sys.executable, "publisher.py", *args], cwd=ROOT, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
        self.write(child.stdout.strip())
        ids = re.findall(r"^CONFIRM (\S+)", child.stdout, re.MULTILINE)
        require(child.returncode == 0 and len(ids) == (5 if "five" in args else 1),
                "Thiếu confirm từ RabbitMQ")
        return ids

    def acks(self, name):
        lines = (self.folder / f"{name}.log").read_text()
        return re.findall(r"^\[\w+\] ACK (\S+)", lines, re.MULTILINE)

    def verify(self, expected, names=SERVICES, shared=False):
        def received():
            self.flush()
            counts = [Counter(self.acks(name)) for name in names]
            if shared:
                return sum(counts, Counter()) == Counter(expected)
            return all(count == Counter(expected) for count in counts)

        wait_for(received, f"ACK đúng UUID tại {names}")
        self.write(f"Đối chiếu {len(expected)} lượt gửi | " +
                   " | ".join(f"{name}={len(self.acks(name))}" for name in names))

    def total(self, expected, fresh=False):
        folder = self.folder / "clean" if fresh else self.folder
        db = sqlite3.connect(f"file:{folder}/tuition.sqlite3?mode=ro", uri=True)
        try:
            row = db.execute("SELECT amount FROM totals WHERE student_id=?", (STUDENT,)).fetchone()
            require(row == (expected,), f"Tổng học phí sai: {row}")
            self.write(f"SQLite | SV {STUDENT} | {row[0]} VNĐ")
        finally:
            db.close()

    def pending(self, queue, expected):
        def snapshot():
            data = api(f"queues/{self.vhost}/{queue}")
            if (data.get("messages_ready"), data.get("messages_unacknowledged"),
                    data.get("consumers")) == (expected, 0, 0):
                return data
        data = wait_for(snapshot, "số liệu Management", timeout=35)
        self.write(f"Management API | {queue} | Ready={data['messages_ready']} "
                   f"Unacked={data['messages_unacknowledged']} Consumers={data['consumers']}")
        self.write(f"http://localhost:15672/#/queues/{self.vhost}/{queue}")
        if self.pause:
            input("Chụp hàng đợi rồi nhấn Enter để tiếp tục... ")


@contextmanager
def isolated(lab):
    previous = {key: os.getenv(key) for key in ("LAB_VHOST", "LAB_DATA_DIR")}
    resource = "vhosts/" + lab.vhost
    require(all(v["name"] != lab.vhost for v in api("vhosts")), "Vhost đã tồn tại")
    api(resource, "PUT", {})
    try:
        api(f"permissions/{lab.vhost}/guest", "PUT", {"configure": ".*", "read": ".*", "write": ".*"})
        os.environ.update(LAB_VHOST=lab.vhost, LAB_DATA_DIR=str(lab.folder))
        yield
    finally:
        for name in list(lab.workers):
            lab.stop(name)
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        api(resource, "DELETE")


def run(question, experiment, *, pause=False, testing=False):
    log_dir = ROOT / ("data" if testing else "evidence")
    log_dir.mkdir(exist_ok=True)
    lab = Lab(question, pause, log_dir)
    lab.write(f"{question} | RabbitMQ {api('overview')['rabbitmq_version']} | vhost={lab.vhost}")
    try:
        with isolated(lab):
            experiment(lab)
    except Exception as error:
        lab.write(f"{question} FAIL | {error!r}")
        raise
    lab.write(f"{question} PASS")


def main(question, experiment):
    parser = argparse.ArgumentParser()
    if question == "Q3":
        parser.add_argument("--pause", action="store_true", help="Chờ chụp ảnh Management")
    run(question, experiment, pause=getattr(parser.parse_args(), "pause", False))
