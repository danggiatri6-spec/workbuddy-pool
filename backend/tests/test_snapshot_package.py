import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from buddypool.snapshot_package import (
    SnapshotValidationError,
    stage_snapshot,
    verify_snapshot,
)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_snapshot(root: Path, files: dict[str, bytes], *,
                   snapshot_id: str = "snap-1",
                   namespace: str = "ns-owner-a") -> Path:
    """Create a content-addressed snapshot package under `root`."""
    manifest = {
        "format_version": 1,
        "snapshot_id": snapshot_id,
        "account_namespace": namespace,
        "files": [],
    }
    for relative, content in files.items():
        digest = _sha(content)
        chunk = root / "chunks" / digest[:2] / digest
        chunk.parent.mkdir(parents=True, exist_ok=True)
        chunk.write_bytes(content)
        manifest["files"].append({
            "path": relative, "sha256": digest, "size": len(content),
        })
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


class SnapshotPackageTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_verify_accepts_valid_package_and_returns_inventory(self) -> None:
        root = build_snapshot(self.base / "snap", {
            "sessions/a.jsonl": b'{"sessionId":"a"}\n',
            "sessions/b.jsonl": b'{"sessionId":"b"}\n',
        })
        verified = verify_snapshot(root, expected_account_namespace="ns-owner-a")
        self.assertEqual(verified.snapshot_id, "snap-1")
        self.assertEqual(verified.account_namespace, "ns-owner-a")
        self.assertEqual([f.path for f in verified.files],
                         ["sessions/a.jsonl", "sessions/b.jsonl"])
        self.assertEqual(verified.total_bytes,
                         len(b'{"sessionId":"a"}\n') + len(b'{"sessionId":"b"}\n'))

    def test_verify_rejects_hash_or_size_mismatch(self) -> None:
        root = build_snapshot(self.base / "snap", {"sessions/a.jsonl": b"data"})
        chunk = root / "chunks" / _sha(b"data")[:2] / _sha(b"data")
        chunk.write_bytes(b"tampered")
        with self.assertRaisesRegex(SnapshotValidationError, "integrity"):
            verify_snapshot(root)

    def test_verify_rejects_unsafe_paths_and_duplicates(self) -> None:
        for index, bad_path in enumerate([
            "../escape.jsonl", "/abs/path.jsonl", "a//b.jsonl",
            "manifest.json", "chunks/aa/bb", "sessions/con.jsonl", "sessions/a:b",
        ]):
            with self.subTest(path=bad_path):
                root = build_snapshot(self.base / f"bad-{index}", {
                    "sessions/ok.jsonl": b"ok",
                })
                manifest = json.loads((root / "manifest.json").read_text("utf-8"))
                manifest["files"][0]["path"] = bad_path
                (root / "manifest.json").write_text(json.dumps(manifest), "utf-8")
                with self.assertRaises(SnapshotValidationError):
                    verify_snapshot(root)

        root = build_snapshot(self.base / "dup", {"sessions/a.jsonl": b"a"})
        manifest = json.loads((root / "manifest.json").read_text("utf-8"))
        manifest["files"].append(dict(manifest["files"][0]))
        (root / "manifest.json").write_text(json.dumps(manifest), "utf-8")
        with self.assertRaisesRegex(SnapshotValidationError, "Duplicate"):
            verify_snapshot(root)

    def test_verify_rejects_cross_account_snapshot(self) -> None:
        root = build_snapshot(self.base / "snap", {"sessions/a.jsonl": b"a"},
                              namespace="ns-owner-a")
        with self.assertRaisesRegex(SnapshotValidationError, "different WorkBuddy account"):
            verify_snapshot(root, expected_account_namespace="ns-owner-b")

    def test_verify_rejects_symlinked_chunk(self) -> None:
        root = build_snapshot(self.base / "snap", {"sessions/a.jsonl": b"a"})
        digest = _sha(b"a")
        chunk = root / "chunks" / digest[:2] / digest
        target = self.base / "outside.bin"
        target.write_bytes(b"a")
        chunk.unlink()
        os.symlink(target, chunk)
        with self.assertRaises(SnapshotValidationError):
            verify_snapshot(root)

    def test_stage_copies_verified_files_and_never_overwrites(self) -> None:
        root = build_snapshot(self.base / "snap", {"sessions/a.jsonl": b"hello"})
        staging = self.base / "staged"
        verified = stage_snapshot(root, staging, expected_account_namespace="ns-owner-a")
        self.assertEqual(verified.account_namespace, "ns-owner-a")
        self.assertEqual((staging / "sessions" / "a.jsonl").read_bytes(), b"hello")
        self.assertTrue((staging / "manifest.json").is_file())

        # An existing destination must never be overwritten.
        before = (staging / "sessions" / "a.jsonl").read_bytes()
        with self.assertRaisesRegex(SnapshotValidationError, "already exists"):
            stage_snapshot(root, staging)
        self.assertEqual((staging / "sessions" / "a.jsonl").read_bytes(), before)

    def test_failed_stage_leaves_no_partial_destination(self) -> None:
        root = build_snapshot(self.base / "snap", {"sessions/a.jsonl": b"hello"})
        staging = self.base / "staged"
        with self.assertRaises(SnapshotValidationError):
            stage_snapshot(root, staging, expected_account_namespace="ns-other")
        self.assertFalse(staging.exists())


if __name__ == "__main__":
    unittest.main()