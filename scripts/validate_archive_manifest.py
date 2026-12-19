#!/usr/bin/env python3
"""Validate BuddyPool archive manifest v1 schema and cross-entry invariants."""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from uuid import UUID

from jsonschema import Draft202012Validator, FormatChecker


def validate_manifest(manifest, schema):
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(manifest), key=lambda error: list(error.path))
    if errors:
        return [f"{'.'.join(str(part) for part in error.path) or '<root>'}: {error.message}" for error in errors]

    problems = []
    try:
        snapshot_id = UUID(manifest["snapshot_id"])
        if snapshot_id.version != 7:
            problems.append("snapshot_id must be UUIDv7")
    except (ValueError, TypeError, KeyError):
        problems.append("snapshot_id must be a valid UUIDv7")

    paths = [entry["path"] for entry in manifest["entries"]]
    if paths != sorted(paths, key=lambda value: value.encode("utf-8")):
        problems.append("entries must be sorted by normalized UTF-8 path")
    if len(paths) != len(set(paths)):
        problems.append("entry paths must be unique")
    for path in paths:
        if path.startswith("/") or "\\\\" in path or "//" in path:
            problems.append(f"unsafe archive path: {path!r}")
            continue
        if any(part in ("", ".", "..") for part in path.split("/")):
            problems.append(f"unsafe archive path: {path!r}")
        if re.match(r"^[A-Za-z]:", path):
            problems.append(f"absolute drive path is not allowed: {path!r}")

    try:
        created_at = datetime.fromisoformat(manifest["created_at"].replace("Z", "+00:00"))
        if created_at.utcoffset() is None or created_at.utcoffset().total_seconds() != 0:
            problems.append("created_at must be UTC")
    except (ValueError, TypeError, KeyError):
        problems.append("created_at must be an RFC3339 UTC timestamp")
    return problems


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--schema", type=Path, default=root / "schemas" / "archive-manifest-v1.schema.json")
    parser.add_argument("--manifest", type=Path, default=root / "tests" / "fixtures" / "archive-manifest-v1.valid.json")
    args = parser.parse_args()
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    problems = validate_manifest(manifest, schema)
    if problems:
        print("\\n".join(problems), file=sys.stderr)
        raise SystemExit(1)
    print("archive-manifest-v1 fixture: valid")


if __name__ == "__main__":
    main()
