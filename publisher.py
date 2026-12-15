"""CLI đăng ký môn, xem lịch sử và phát lại theo UUID."""
import argparse
from contextlib import closing
import json
from uuid import uuid4

import pika

from common import connect, database, prepare, validate

COURSES = [("INT2208", 3), ("INT2204", 3), ("INT2210", 4), ("MAT1093", 3), ("ENG1001", 2)]


def new_event(student, course, credits):
    return validate(dict(event_id=str(uuid4()), student_id=student.strip(),
                         course_id=course.strip(), credits=credits))


def history_db(shared=False):
    db = database("publisher_shared" if shared else "publisher")
    db.execute("CREATE TABLE IF NOT EXISTS history (event_id TEXT PRIMARY KEY, body TEXT NOT NULL)")
    return db


def remember(db, event):
    with db:
        db.execute("INSERT INTO history VALUES (?, ?)",
                   (event["event_id"], json.dumps(event, ensure_ascii=False)))


def recall(db, event_id):
    row = db.execute("SELECT body FROM history WHERE event_id = ?", (event_id,)).fetchone()
    if not row:
        raise ValueError("Không tìm thấy event_id trong lịch sử")
    return validate(json.loads(row[0]))


def publish(channel, exchange, event):
    channel.basic_publish(
        exchange=exchange, routing_key="", mandatory=True,
        body=json.dumps(validate(event), ensure_ascii=False).encode(),
        properties=pika.BasicProperties(content_type="application/json", delivery_mode=2,
                                        message_id=event["event_id"]),
    )
    print(f"CONFIRM {event['event_id']} | SV {event['student_id']} | "
          f"{event['course_id']} | {event['credits']} tín chỉ", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared", action="store_true")
    commands = parser.add_subparsers(dest="command", required=True)
    send = commands.add_parser("send")
    send.add_argument("student")
    send.add_argument("course")
    send.add_argument("credits", type=int)
    commands.add_parser("five").add_argument("student")
    commands.add_parser("history")
    commands.add_parser("replay").add_argument("event_id")
    args = parser.parse_args()

    with closing(history_db(args.shared)) as db:
        if args.command == "history":
            for row in db.execute("SELECT body FROM history ORDER BY rowid"):
                print(row[0])
            return
        if args.command == "replay":
            events = [recall(db, args.event_id)]
        elif args.command == "five":
            events = [new_event(args.student, course, count) for course, count in COURSES]
        else:
            events = [new_event(args.student, args.course, args.credits)]
        with connect() as connection:
            channel = connection.channel()
            exchange = prepare(channel, args.shared)
            channel.confirm_delivery()
            for event in events:
                if args.command != "replay":
                    # Lưu trước khi gửi để có thể thử lại khi mất kết nối giữa chừng.
                    remember(db, event)
                publish(channel, exchange, event)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, pika.exceptions.AMQPError) as error:
        raise SystemExit(f"Không thể hoàn tất: {error!r}. Kiểm tra RabbitMQ và history.") from error
