import json
import tempfile
import unittest
from pathlib import Path

from buddypool.jsonl_shape import profile_jsonl


class JsonlShapeTests(unittest.TestCase):
    def test_reports_schema_without_private_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.jsonl"
            path.write_text(json.dumps({
                "session_id": "private-id",
                "messages": [{"role": "user", "content": "secret prompt text"}],
                "metadata": {"created_at": 123, "api_token": "do-not-leak"},
            }) + "\n", encoding="utf-8")
            report = profile_jsonl(path)
            rendered = json.dumps(report)
            self.assertIn("session_id", rendered)
            self.assertIn("metadata.created_at", rendered)
            self.assertNotIn("private-id", rendered)
            self.assertNotIn("secret prompt text", rendered)
            self.assertNotIn("do-not-leak", rendered)
            self.assertNotIn("messages", rendered)

    def test_limits_are_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "many.jsonl"
            path.write_text('{"a":1}\n{"a":2}\n{"a":3}\n', encoding="utf-8")
            report = profile_jsonl(path, max_records=2)
            self.assertEqual(report["records_sampled"], 2)
            self.assertEqual(report["records_parsed"], 2)

    def test_rejects_invalid_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                profile_jsonl(Path(tmp) / "x", max_records=0)


if __name__ == "__main__":
    unittest.main()
