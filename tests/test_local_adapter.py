import sqlite3
import tempfile
import unittest
from pathlib import Path

from buddypool.local_adapter import discover_sources, inspect_database, read_json_uid_candidates


class LocalAdapterTests(unittest.TestCase):
    def test_inspects_sqlite_read_only_and_identifies_candidate_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "workbuddy.db"
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE sessions (session_id TEXT, user_id TEXT, title TEXT, updated_at TEXT)")
            conn.commit()
            conn.close()

            result = inspect_database(db, root, "test")
            self.assertIn("sessions", result.tables)
            self.assertIn("sessions", result.session_table_candidates)
            self.assertIn("sessions", result.account_uid_candidates)

            # Inspection is read-only; table still exists and source can be opened.
            check = sqlite3.connect(db)
            self.assertIsNotNone(check.execute(
                "SELECT name FROM sqlite_master WHERE name='sessions'"
            ).fetchone())
            check.close()

    def test_discovery_skips_missing_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = discover_sources([("test", Path(tmp) / "missing")])
            self.assertEqual(report.candidates, ())
            self.assertEqual(len(report.roots_checked), 1)

    def test_uid_extraction_from_explicit_profile_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "profile.json"
            profile.write_text('{"user_id":"user-123","display_name":"Alice"}', encoding="utf-8")
            self.assertEqual(read_json_uid_candidates(profile), ("user-123",))


if __name__ == "__main__":
    unittest.main()
