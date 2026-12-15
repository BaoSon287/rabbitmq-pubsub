"""Chạy lại từng kịch bản qua CLI với tiến trình thật, SQLite thật và broker thật."""
import unittest

from scripts import demo_q1, demo_q2, demo_q3, demo_q4, demo_q5
from scripts.lab import run


class RabbitMQTests(unittest.TestCase):
    def test_fanout(self):
        run("Q1", demo_q1.experiment, testing=True)

    def test_competing_consumers(self):
        run("Q2", demo_q2.experiment, testing=True)

    def test_offline_and_late_binding(self):
        run("Q3", demo_q3.experiment, testing=True)

    def test_new_subscriber(self):
        run("Q4", demo_q4.experiment, testing=True)

    def test_duplicate_after_restart(self):
        run("Q5", demo_q5.experiment, testing=True)

    def test_publish_before_subscribers_and_reject_bad_json(self):
        from common import EXCHANGE, QUEUES, connect
        from scripts.lab import SERVICES, STUDENT

        def exercise(lab):
            ids = lab.send("send", STUDENT, "INT2208", "3")
            with connect() as connection:
                channel = connection.channel()
                for queue in QUEUES:
                    result = channel.queue_declare(queue=queue, passive=True)
                    self.assertEqual(result.method.message_count, 1)
                channel.confirm_delivery()
                channel.basic_publish(exchange=EXCHANGE, routing_key="", body=b"{", mandatory=True)
            for name in SERVICES:
                lab.start(name)
            ids += lab.send("send", STUDENT, "MAT1093", "2")
            lab.verify(ids)
            lab.total(2_500_000)
            for name in SERVICES:
                output = (lab.folder / f"{name}.log").read_text()
                self.assertEqual(output.count("NACK bỏ tin lỗi"), 1)

        run("InvalidJSON", exercise, testing=True)
