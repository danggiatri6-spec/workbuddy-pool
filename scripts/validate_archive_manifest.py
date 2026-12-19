#!/usr/bin/env python3
"""Validate BuddyPool archive manifest v1 schema and cross-entry invariants."""
import argparse
import json
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from uuid import UUID

from jsonschema import Draft202012Validator, FormatChecker


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def load_json_strict(path):
    return json.loads(
        Path(path).read_text(encoding="utf-8"),
        object_pairs_hook=reject_duplicate_keys,
    )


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
        unsafe = False
        if unicodedata.normalize("NFC", path) != path:
            problems.append(f"archive path must use Unicode NFC normalization: {path!r}")
            unsafe = True
        if path.startswith("/") or "\\" in path or "//" in path:
            problems.append(f"unsafe archive path: {path!r}")
            unsafe = True
        if any(part in ("", ".", "..") for part in path.split("/")):
            problems.append(f"unsafe archive path: {path!r}")
            unsafe = True
        if re.match(r"^[A-Za-z]:", path):
            problems.append(f"absolute drive path is not allowed: {path!r}")
            unsafe = True
        if any(ord(char) < 32 or ord(char) == 127 for char in path):
            problems.append(f"archive path contains a control character: {path!r}")
            unsafe = True
        if any(":" in part or part.endswith((" ", ".")) for part in path.split("/")):
            problems.append(f"archive path is not portable across supported filesystems: {path!r}")
            unsafe = True
        if unsafe:
            continue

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
    try:
        schema = load_json_strict(args.schema)
        manifest = load_json_strict(args.manifest)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        print(f"invalid JSON input: {error}", file=sys.stderr)
        raise SystemExit(2) from error
    problems = validate_manifest(manifest, schema)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        raise SystemExit(1)
    print("archive-manifest-v1 fixture: valid")


if __name__ == "__main__":
    main()
