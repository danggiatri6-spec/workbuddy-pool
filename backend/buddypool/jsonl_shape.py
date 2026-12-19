"""Privacy-preserving JSONL shape profiler for unknown WorkBuddy exports.

It samples record structure (key names and value types) only. Values, strings,
message text, IDs and secrets are never returned. This is for schema discovery,
not a provider-specific conversation parser.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

SENSITIVE_KEY_PARTS = (
    "token", "secret", "password", "credential", "cookie", "auth",
    "prompt", "content", "message", "text", "body", "email", "phone",
)


def _type_name(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return "unknown"


def _safe_key(key: str) -> str:
    lowered = key.lower()
    if any(part in lowered for part in SENSITIVE_KEY_PARTS):
        return "[redacted-field]"
    return key[:80]


def _collect_shape(value: Any, path: str, counts: Counter, max_depth: int) -> None:
    counts[(path or "$", _type_name(value))] += 1
    if max_depth <= 0:
        return
    if isinstance(value, dict):
        for key, child in value.items():
            safe = _safe_key(str(key))
            _collect_shape(child, f"{path}.{safe}" if path else safe, counts, max_depth - 1)
    elif isinstance(value, list) and value:
        _collect_shape(value[0], f"{path}[]", counts, max_depth - 1)


def profile_jsonl(path: Path, max_records: int = 100, max_bytes: int = 2_000_000,
                  max_depth: int = 5) -> dict:
    """Profile limited JSONL records; returns schema only, never source values."""
    if max_records < 1 or max_bytes < 1 or max_depth < 0:
        raise ValueError("limits must be positive (depth may be zero)")
    counts: Counter = Counter()
    records = parsed = malformed = bytes_read = 0
    try:
        with path.open("rb") as stream:
            while records < max_records and bytes_read < max_bytes:
                remaining = max_bytes - bytes_read
                raw = stream.readline(remaining + 1)
                if not raw:
                    break
                bytes_read += len(raw)
                records += 1
                if len(raw) > remaining:
                    malformed += 1
                    break
                try:
                    obj = json.loads(raw)
                except (UnicodeError, json.JSONDecodeError):
                    malformed += 1
                    continue
                parsed += 1
                _collect_shape(obj, "", counts, max_depth)
    except OSError as exc:
        return {"file": path.name, "error": type(exc).__name__}

    fields = [
        {"path": field, "type": kind, "occurrences": count}
        for (field, kind), count in sorted(counts.items())
    ]
    return {
        "file": path.name,
        "records_sampled": records,
        "records_parsed": parsed,
        "malformed_or_truncated": malformed,
        "bytes_sampled": bytes_read,
        "schema": fields,
        "note": "Schema only; values and private text are not emitted.",
    }
