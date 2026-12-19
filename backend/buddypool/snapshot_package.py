"""Validate and stage content-addressed BuddyPool backup snapshots.

This module does not contact Quark or apply data to WorkBuddy. It verifies a
downloaded package before making a separate staging directory available to a
cloud-computer restore adapter.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Optional


_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {
    f"{prefix}{number}" for prefix in ("COM", "LPT") for number in range(1, 10)
}


class SnapshotValidationError(ValueError):
    """Raised when a snapshot manifest or one of its chunks is unsafe or invalid."""


@dataclass(frozen=True)
class SnapshotFile:
    path: str
    sha256: str
    size: int


@dataclass(frozen=True)
class VerifiedSnapshot:
    snapshot_id: str
    account_namespace: str
    files: tuple[SnapshotFile, ...]
    total_bytes: int


def _safe_relative_path(value: object) -> str:
    if not isinstance(value, str) or not value or "\x00" in value or "\\" in value:
        raise SnapshotValidationError("File path must be a non-empty POSIX relative path")
    raw_parts = value.split("/")
    path = PurePosixPath(value)
    if (path.is_absolute() or any(part in ("", ".", "..") for part in raw_parts)
            or any(part in ("", ".", "..") for part in path.parts)):
        raise SnapshotValidationError("Absolute and traversal paths are not allowed")
    if ":" in value or value == "manifest.json" or value.startswith("chunks/"):
        raise SnapshotValidationError("Reserved snapshot path")
    for part in path.parts:
        stem = part.split(".", 1)[0].upper()
        if part.endswith((".", " ")) or stem in _WINDOWS_RESERVED:
            raise SnapshotValidationError("Path contains a reserved filesystem name")
    return path.as_posix()


def _hash_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while True:
            block = stream.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
            size += len(block)
    return digest.hexdigest(), size


def _chunk_path(root: Path, digest: str) -> Path:
    chunk = root / "chunks" / digest[:2] / digest
    for part in (root, root / "chunks", root / "chunks" / digest[:2], chunk):
        if part.is_symlink():
            raise SnapshotValidationError("Symlinked snapshot paths are not allowed")
    try:
        chunk.resolve(strict=True).relative_to(root.resolve(strict=True))
    except (OSError, ValueError) as exc:
        raise SnapshotValidationError("Chunk path escapes the snapshot directory") from exc
    if not chunk.is_file():
        raise SnapshotValidationError(f"Missing chunk: {digest}")
    return chunk


def verify_snapshot(snapshot_dir: str | Path, *,
                    expected_account_namespace: Optional[str] = None,
                    max_total_bytes: int = 20 * 1024 * 1024 * 1024,
                    max_files: int = 100_000) -> VerifiedSnapshot:
    """Validate manifest paths, account namespace, chunk sizes and SHA-256 hashes."""
    root = Path(snapshot_dir)
    if root.is_symlink() or not root.is_dir():
        raise SnapshotValidationError("Snapshot root must be a real directory")
    manifest_path = root / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise SnapshotValidationError("Snapshot manifest is missing or unsafe")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SnapshotValidationError("Manifest is unreadable or invalid JSON") from exc
    if not isinstance(manifest, dict) or manifest.get("format_version") != 1:
        raise SnapshotValidationError("Unsupported snapshot manifest format")
    snapshot_id = manifest.get("snapshot_id")
    namespace = manifest.get("account_namespace")
    if not isinstance(snapshot_id, str) or not _ID_RE.fullmatch(snapshot_id):
        raise SnapshotValidationError("Invalid snapshot_id")
    if not isinstance(namespace, str) or not _ID_RE.fullmatch(namespace):
        raise SnapshotValidationError("Invalid account_namespace")
    if expected_account_namespace is not None and namespace != expected_account_namespace:
        raise SnapshotValidationError("Snapshot belongs to a different WorkBuddy account")
    entries = manifest.get("files")
    if not isinstance(entries, list) or len(entries) > max_files:
        raise SnapshotValidationError("Invalid or oversized files list")

    verified: list[SnapshotFile] = []
    seen_paths: set[str] = set()
    total_bytes = 0
    for entry in entries:
        if not isinstance(entry, dict):
            raise SnapshotValidationError("Each file entry must be an object")
        relative = _safe_relative_path(entry.get("path"))
        digest = entry.get("sha256")
        size = entry.get("size")
        if not isinstance(digest, str) or not _SHA256_RE.fullmatch(digest):
            raise SnapshotValidationError(f"Invalid SHA-256 for {relative}")
        if type(size) is not int or size < 0:
            raise SnapshotValidationError(f"Invalid size for {relative}")
        if relative in seen_paths:
            raise SnapshotValidationError(f"Duplicate file path: {relative}")
        seen_paths.add(relative)
        total_bytes += size
        if total_bytes > max_total_bytes:
            raise SnapshotValidationError("Snapshot exceeds configured size limit")
        chunk = _chunk_path(root, digest)
        actual_hash, actual_size = _hash_file(chunk)
        if actual_size != size or actual_hash != digest:
            raise SnapshotValidationError(f"Chunk integrity check failed: {relative}")
        verified.append(SnapshotFile(relative, digest, size))

    return VerifiedSnapshot(snapshot_id, namespace, tuple(verified), total_bytes)


def stage_snapshot(snapshot_dir: str | Path, staging_dir: str | Path, *,
                   expected_account_namespace: Optional[str] = None,
                   max_total_bytes: int = 20 * 1024 * 1024 * 1024) -> VerifiedSnapshot:
    """Copy a verified snapshot to a new staging directory; never overwrite a target."""
    source = Path(snapshot_dir)
    target = Path(staging_dir)
    if target.exists() or target.is_symlink():
        raise SnapshotValidationError("Staging destination already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    verified = verify_snapshot(
        source, expected_account_namespace=expected_account_namespace,
        max_total_bytes=max_total_bytes,
    )
    temporary = Path(tempfile.mkdtemp(prefix=".buddypool-stage-", dir=target.parent))
    try:
        for item in verified.files:
            chunk = _chunk_path(source, item.sha256)
            destination = temporary.joinpath(*PurePosixPath(item.path).parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256()
            size = 0
            with chunk.open("rb") as reader, destination.open("xb") as writer:
                while True:
                    block = reader.read(1024 * 1024)
                    if not block:
                        break
                    writer.write(block)
                    digest.update(block)
                    size += len(block)
            if size != item.size or digest.hexdigest() != item.sha256:
                raise SnapshotValidationError(f"Chunk changed during staging: {item.path}")
        shutil.copyfile(source / "manifest.json", temporary / "manifest.json")
        if target.exists() or target.is_symlink():
            raise SnapshotValidationError("Staging destination appeared during restore")
        os.replace(temporary, target)
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return verified
