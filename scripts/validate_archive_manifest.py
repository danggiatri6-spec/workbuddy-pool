#!/usr/bin/env python3
"""Validate BuddyPool archive manifest fixtures against the v1 JSON Schema."""
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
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
print("archive-manifest-v1 fixture: valid")
