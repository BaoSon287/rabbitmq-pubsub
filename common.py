"""Hợp đồng sự kiện, kết nối và vòng lặp nhận dùng chung."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import time
from uuid import UUID

import pika

EXCHANGE = "course_registration"
QUEUES = ("email_queue", "tuition_queue", "schedule_queue")
SHARED_EXCHANGE = "course_registration_shared"
SHARED_QUEUE = "registration_shared_queue"


def validate(event):
    if not isinstance(event, dict) or set(event) != {"event_id", "student_id", "course_id", "credits"}:
        raise ValueError("Sai cấu trúc sự kiện")
    for key in ("event_id", "student_id", "course_id"):
        if not isinstance(event[key], str) or not event[key].strip():
            raise ValueError(f"{key} phải là chuỗi có nội dung")
    if str(UUID(event["event_id"])) != event["event_id"]:
        raise ValueError("Cần UUID dạng chuẩn")
    if type(event["credits"]) is not int or event["credits"] <= 0:
        raise ValueError("Số tín chỉ phải là số nguyên dương")
    return event


def database(name):
    directory = Path(os.getenv("LAB_DATA_DIR", Path(__file__).parent / "data"))
    directory.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(directory / f"{name}.sqlite3", timeout=10)


def connect():
    return pika.BlockingConnection(pika.ConnectionParameters(
        host="127.0.0.1", virtual_host=os.getenv("LAB_VHOST", "/"),
        connection_attempts=3, retry_delay=1, blocked_connection_timeout=15,
    ))


def bind(channel, exchange, queues):
    channel.exchange_declare(exchange=exchange, exchange_type="fanout", durable=True)
    for queue in queues:
        channel.queue_declare(queue=queue, durable=True, exclusive=False, auto_delete=False)
        channel.queue_bind(queue=queue, exchange=exchange)


def prepare(channel, shared=False):
    if shared:
        bind(channel, SHARED_EXCHANGE, [SHARED_QUEUE])
        return SHARED_EXCHANGE
    bind(channel, EXCHANGE, QUEUES)
    return EXCHANGE


def receive(channel, method, properties, body, process, name):
    try:
        event = validate(json.loads(body))
        result = process(event)
    except Exception as error:
        # Lỗi cố định không được tạo vòng lặp giao lại vô hạn.
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        print(f"[{name}] NACK bỏ tin lỗi: {error}", flush=True)
        return
    channel.basic_ack(delivery_tag=method.delivery_tag)
    print(f"[{name}] ACK {event['event_id']} | {result}", flush=True)


def consume(name, process, shared=False):
    queue = SHARED_QUEUE if shared else f"{name}_queue"
    exchange = SHARED_EXCHANGE if shared else EXCHANGE
    while True:
        try:
            with connect() as connection:
                channel = connection.channel()
                bind(channel, exchange, [queue])
                channel.basic_qos(prefetch_count=1)
                channel.basic_consume(
                    queue=queue, auto_ack=False,
                    on_message_callback=lambda *args: receive(*args, process, name),
                )
                print(f"[{name}] READY {queue}", flush=True)
                channel.start_consuming()
        except pika.exceptions.AMQPConnectionError as error:
            print(f"[{name}] Mất kết nối RabbitMQ ({error!r}), thử lại sau 3s", flush=True)
            time.sleep(3)


def service_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("--shared", action="store_true", help="Dùng hàng đợi chung ở câu 2")
    return parser


def run_service(name, process, shared):
    try:
        consume(name, process, shared)
    except KeyboardInterrupt:
        print(f"[{name}] Đã dừng")
    except pika.exceptions.AMQPError as error:
        raise SystemExit(f"Lỗi RabbitMQ: {error!r}") from error


def run_with_db(name, setup, shared, **options):
    with closing(database(name + ("_shared" if shared else ""))) as db:
        run_service(name, setup(db, **options), shared)
