#!/usr/bin/env python3
"""Validate BuddyPool archive manifest v1 schema and cross-entry invariants."""
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from uuid import UUID

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "archive-manifest-v1.schema.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "archive-manifest-v1.valid.json"

schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
manifest = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
validator = Draft202012Validator(schema, format_checker=FormatChecker())
errors = sorted(validator.iter_errors(manifest), key=lambda error: list(error.path))
if errors:
    for error in errors:
        location = ".".join(str(part) for part in error.path) or "<root>"
        print(f"{location}: {error.message}", file=sys.stderr)
    raise SystemExit(1)

snapshot_id = UUID(manifest["snapshot_id"])
if snapshot_id.version != 7:
    raise SystemExit("snapshot_id must be UUIDv7")

paths = [entry["path"] for entry in manifest["entries"]]
if paths != sorted(paths, key=lambda value: value.encode("utf-8")):
    raise SystemExit("entries must be sorted by normalized UTF-8 path")
if len(paths) != len(set(paths)):
    raise SystemExit("entry paths must be unique")
for path in paths:
    if path.startswith("/") or "\\" in path or "//" in path:
        raise SystemExit(f"unsafe archive path: {path!r}")
    if any(part in ("", ".", "..") for part in path.split("/")):
        raise SystemExit(f"unsafe archive path: {path!r}")
    if re.match(r"^[A-Za-z]:", path):
        raise SystemExit(f"absolute drive path is not allowed: {path!r}")

created_at = datetime.fromisoformat(manifest["created_at"].replace("Z", "+00:00"))
if created_at.utcoffset() is None or created_at.utcoffset().total_seconds() != 0:
    raise SystemExit("created_at must be UTC")

print("archive-manifest-v1 fixture: valid")
