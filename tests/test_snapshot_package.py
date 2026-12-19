import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from buddypool.snapshot_package import (
    SnapshotValidationError, stage_snapshot, verify_snapshot,
)


class SnapshotPackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "snapshot"
        self.root.mkdir()
        self.payload = b'{"messages":["hello"]}'
        digest = hashlib.sha256(self.payload).hexdigest()
        chunk = self.root / "chunks" / digest[:2] / digest
        chunk.parent.mkdir(parents=True)
        chunk.write_bytes(self.payload)
        self.manifest = {
            "format_version": 1,
            "snapshot_id": "snap-001",
            "account_namespace": "acct-opaque-001",
            "files": [{"path": "sessions/session-1.json", "sha256": digest,
                       "size": len(self.payload)}],
        }
        (self.root / "manifest.json").write_text(
            json.dumps(self.manifest), encoding="utf-8"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_snapshot_verifies_and_stages(self):
        verified = verify_snapshot(
            self.root, expected_account_namespace="acct-opaque-001"
        )
        self.assertEqual(verified.total_bytes, len(self.payload))
        destination = Path(self.tmp.name) / "restore-stage"
        stage_snapshot(
            self.root, destination,
            expected_account_namespace="acct-opaque-001",
        )
        self.assertEqual(
            (destination / "sessions" / "session-1.json").read_bytes(),
            self.payload,
        )
        self.assertTrue((destination / "manifest.json").is_file())

    def test_wrong_account_namespace_is_rejected(self):
        with self.assertRaises(SnapshotValidationError):
            verify_snapshot(self.root, expected_account_namespace="another-account")

    def test_tampered_chunk_is_rejected(self):
        digest = self.manifest["files"][0]["sha256"]
        (self.root / "chunks" / digest[:2] / digest).write_bytes(b"tampered")
        with self.assertRaises(SnapshotValidationError):
            verify_snapshot(self.root)

    def test_path_traversal_is_rejected(self):
        self.manifest["files"][0]["path"] = "../outside.txt"
        (self.root / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        with self.assertRaises(SnapshotValidationError):
            verify_snapshot(self.root)

    def test_noncanonical_path_is_rejected(self):
        self.manifest["files"][0]["path"] = "sessions//session-1.json"
        (self.root / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        with self.assertRaises(SnapshotValidationError):
            verify_snapshot(self.root)

    def test_duplicate_paths_are_rejected(self):
        self.manifest["files"].append(dict(self.manifest["files"][0]))
        (self.root / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        with self.assertRaises(SnapshotValidationError):
            verify_snapshot(self.root)

    def test_existing_staging_target_is_never_overwritten(self):
        destination = Path(self.tmp.name) / "restore-stage"
        destination.mkdir()
        sentinel = destination / "keep.txt"
        sentinel.write_text("keep", encoding="utf-8")
        with self.assertRaises(SnapshotValidationError):
            stage_snapshot(self.root, destination)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
