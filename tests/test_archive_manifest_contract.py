import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_archive_manifest import load_json_strict, validate_manifest


class ArchiveManifestContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads((ROOT / "schemas/archive-manifest-v1.schema.json").read_text(encoding="utf-8"))
        cls.valid = json.loads((ROOT / "tests/fixtures/archive-manifest-v1.valid.json").read_text(encoding="utf-8"))

    def errors_for(self, mutate):
        manifest = copy.deepcopy(self.valid)
        mutate(manifest)
        return validate_manifest(manifest, self.schema)

    def test_valid_fixture(self):
        self.assertEqual([], validate_manifest(self.valid, self.schema))

    def test_rejects_path_traversal(self):
        errors = self.errors_for(lambda value: value["entries"][0].update(path="payload/../../secrets.json"))
        self.assertTrue(any("unsafe archive path" in error for error in errors))

    def test_rejects_absolute_and_windows_paths(self):
        for path in ("/etc/passwd", "C:/Users/name/file", "payload\\private.json"):
            with self.subTest(path=path):
                errors = self.errors_for(lambda value: value["entries"][0].update(path=path))
                self.assertTrue(errors)

    def test_rejects_nonportable_windows_names(self):
        for path in ("payload/file:stream", "payload/trailing-dot.", "payload/trailing-space "):
            with self.subTest(path=path):
                errors = self.errors_for(lambda value: value["entries"][0].update(path=path))
                self.assertTrue(any("not portable" in error for error in errors))

    def test_rejects_control_characters(self):
        errors = self.errors_for(lambda value: value["entries"][0].update(path="payload/bad\\x00name"))
        self.assertTrue(any("control character" in error for error in errors))

    def test_rejects_non_nfc_unicode_paths(self):
        errors = self.errors_for(lambda value: value["entries"][0].update(path="payload/cafe\\u0301.txt"))
        self.assertTrue(any("Unicode NFC" in error for error in errors))

    def test_rejects_duplicate_json_object_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.json"
            path.write_text('{"format":"first","format":"second"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON object key"):
                load_json_strict(path)

    def test_rejects_duplicate_paths(self):
        def mutate(value):
            value["entries"].append(copy.deepcopy(value["entries"][0]))
        errors = self.errors_for(mutate)
        self.assertIn("entry paths must be unique", errors)

    def test_rejects_unsorted_entries(self):
        def mutate(value):
            value["entries"] = [
                dict(value["entries"][0], path="z-last.json"),
                dict(value["entries"][0], path="a-first.json"),
            ]
        errors = self.errors_for(mutate)
        self.assertIn("entries must be sorted by normalized UTF-8 path", errors)

    def test_rejects_non_v7_uuid(self):
        errors = self.errors_for(lambda value: value.update(snapshot_id="7a5c3a9e-1e42-4d2f-9e61-4b7e8d9a3c10"))
        self.assertIn("snapshot_id must be UUIDv7", errors)

    def test_rejects_non_utc_timestamp(self):
        errors = self.errors_for(lambda value: value.update(created_at="2026-12-19T09:00:00-08:00"))
        self.assertIn("created_at must be UTC", errors)


if __name__ == "__main__":
    unittest.main()
