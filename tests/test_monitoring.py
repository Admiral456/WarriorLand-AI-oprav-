import sqlite3
import tempfile
import unittest
from pathlib import Path

from warriorland_ai_doctor.monitoring import EventStore


class MonitoringTests(unittest.TestCase):
    def test_database_connections_are_closed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = EventStore(Path(temp_dir) / "events.sqlite3")
            with store._connection() as connection:
                connection.execute("SELECT 1")
            with self.assertRaises(sqlite3.ProgrammingError):
                connection.execute("SELECT 1")

    def test_first_run_starts_at_end_by_default(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = EventStore(Path(temp_dir) / "events.sqlite3")
            existing = b"[12:00:00 ERROR]: old failure\n"
            result = store.process_chunk(
                "local:test", len(existing), "sig", lambda offset, amount: existing[offset:offset + amount]
            )
            self.assertEqual(result, [])
            self.assertEqual(store.list_events(), [])

    def test_from_start_records_existing_errors(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = EventStore(Path(temp_dir) / "events.sqlite3")
            existing = b"[12:00:00 ERROR]: database unavailable\n"
            result = store.process_chunk(
                "local:test", len(existing), "sig", lambda offset, amount: existing[offset:offset + amount],
                start_at_end=False,
            )
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0].level, "ERROR")
            self.assertEqual(store.list_events()[0]["occurrences"], 1)

    def test_partial_line_is_buffered_until_newline(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = EventStore(Path(temp_dir) / "events.sqlite3")
            first = b"[12:00:00 ERROR]: incomplete"
            store.process_chunk("local:test", len(first), "sig", lambda o, n: first[o:o+n], start_at_end=False)
            self.assertEqual(store.list_events(), [])
            second = b" failure\n"
            result = store.process_chunk(
                "local:test", len(first) + len(second), "sig",
                lambda o, n: (first + second)[o:o+n],
            )
            self.assertEqual(len(result), 1)
            self.assertIn("incomplete failure", result[0].example)

    def test_repeated_fingerprint_accumulates_occurrences(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = EventStore(Path(temp_dir) / "events.sqlite3")
            first = b"[12:00:00 ERROR]: same issue\n"
            store.process_chunk("local:test", len(first), "sig", lambda o, n: first[o:o+n], start_at_end=False)
            second = first + b"[12:00:01 ERROR]: same issue\n"
            store.process_chunk("local:test", len(second), "sig", lambda o, n: second[o:o+n])
            rows = store.list_events()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["occurrences"], 2)

    def test_truncated_log_resets_offset(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = EventStore(Path(temp_dir) / "events.sqlite3")
            old = b"[12:00:00 INFO]: " + b"x" * 200 + b"\n"
            store.process_chunk("local:test", len(old), "sig-old", lambda o, n: old[o:o+n], start_at_end=False)
            new = b"[12:01:00 ERROR]: after restart\n"
            result = store.process_chunk("local:test", len(new), "sig-new", lambda o, n: new[o:o+n])
            self.assertEqual(len(result), 1)
            self.assertIn("after restart", result[0].example)


if __name__ == "__main__":
    unittest.main()
