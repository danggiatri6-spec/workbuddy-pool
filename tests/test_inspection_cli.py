import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from buddypool.inspection_cli import inspect_root


class InspectionCliTests(unittest.TestCase):
    def test_report_includes_schema_and_jsonl_metadata_not_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "index.db"
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE chats (id TEXT, title TEXT, updated_at TEXT)")
            conn.commit()
            conn.close()
            log = root / "session.jsonl"
            log.write_text('{"private_prompt":"DO_NOT_REPORT"}\n{}\n', encoding="utf-8")

            report = inspect_root(root)
            self.assertIn("chats", report["databases"][0]["tables"])
            self.assertEqual(report["jsonl_files"][0]["line_count"], 2)
            self.assertNotIn("DO_NOT_REPORT", json.dumps(report))
            self.assertNotIn("private_prompt", json.dumps(report))

    def test_missing_root_returns_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = inspect_root(Path(tmp) / "missing")
            self.assertEqual(report["databases"], [])
            self.assertTrue(report["warnings"])


if __name__ == "__main__":
    unittest.main()
