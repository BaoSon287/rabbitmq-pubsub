import sqlite3
import unittest
from uuid import UUID
from unittest.mock import Mock, patch

from common import receive, validate
from publisher import history_db, new_event, recall, remember
import schedule_service
import statistics_service
import tuition_service


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.event = new_event("23021685", "INT2208", 3)

    def test_uuid_and_replay(self):
        self.assertEqual(UUID(self.event["event_id"]).version, 4)
        self.assertNotEqual(self.event, new_event("23021685", "INT2208", 3))
        with patch("publisher.database", return_value=self.db):
            db = history_db()
            remember(db, self.event)
            self.assertEqual(recall(db, self.event["event_id"]), self.event)
            with self.assertRaises(ValueError):
                recall(db, "unknown")

    def test_invalid_input(self):
        for key, value in [("credits", True), ("credits", 0), ("student_id", " "),
                           ("course_id", None), ("event_id", "not-a-uuid")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({**self.event, key: value})

    def test_tuition_per_student(self):
        charge = tuition_service.setup(self.db)
        self.assertIn("Tổng 1.500.000 VNĐ", charge(self.event))
        self.assertIn("Bỏ qua", charge(self.event))
        self.assertIn("Tổng 2.500.000 VNĐ", charge(new_event("23021685", "MAT1093", 2)))
        self.assertIn("Tổng 500.000 VNĐ", charge(new_event("SV2", "INT2208", 1)))

    def test_unprotected(self):
        charge = tuition_service.setup(self.db, dedup=False)
        charge(self.event)
        self.assertIn("Tổng 3.000.000 VNĐ", charge(self.event))

    def test_rollback_includes_event_id(self):
        charge = tuition_service.setup(self.db)
        self.db.execute("""CREATE TRIGGER fail BEFORE INSERT ON totals
                          BEGIN SELECT RAISE(ABORT, 'failed write'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            charge(self.event)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM processed").fetchone()[0], 0)
        self.db.execute("DROP TRIGGER fail")
        self.assertIn("Tổng 1.500.000 VNĐ", charge(self.event))

    def test_schedule_and_statistics(self):
        register = schedule_service.setup(self.db)
        count = statistics_service.setup(self.db)
        register(self.event)
        self.assertEqual(register(self.event).count("INT2208"), 1)
        self.assertIn("INT2208, MAT1093", register(new_event("23021685", "MAT1093", 2)))
        count(self.event)
        self.assertIn("1 sinh viên", count(self.event))
        self.assertIn("2 sinh viên", count(new_event("SV2", "INT2208", 3)))

    def test_invalid_message_is_not_requeued(self):
        channel, process = Mock(), Mock()
        with patch("builtins.print"):
            receive(channel, Mock(delivery_tag=9), None, b"{", process, "test")
        process.assert_not_called()
        channel.basic_ack.assert_not_called()
        channel.basic_nack.assert_called_once_with(delivery_tag=9, requeue=False)
