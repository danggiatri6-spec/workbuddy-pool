# BuddyPool Core (initial)

The initial Python core is provider-agnostic and local-first. It stores normalized session snapshots in a separate BuddyPool SQLite database, deduplicates by account-scoped stable key and content hash, and advances a source checkpoint in the same transaction as the batch.

## Read-only local discovery

`buddypool.local_adapter` provides:
- Common Windows, macOS and Linux candidate roots (heuristic locations; not guaranteed).
- Read-only SQLite schema inspection and candidate session/account table detection.
- A report that exposes table names and candidate columns without assuming WorkBuddy's current schema.
- UID-like field extraction only from an explicitly supplied non-secret JSON profile.

It does not read authentication/token files, modify WorkBuddy source databases, or claim to identify the logged-in account yet. A verified, version-specific account/session parser must be added after the real installed data layout is confirmed.

## Run tests

From the repository root:

```bash
PYTHONPATH=backend python -m unittest discover -s tests -v
```

This is an initial storage/discovery foundation, not yet a complete WorkBuddy filesystem adapter or user-facing app.

## Metadata-only inspection CLI

After selecting the local data directory explicitly, run:

```bash
PYTHONPATH=backend python -m buddypool.inspection_cli "C:/Users/you/AppData/Roaming/WorkBuddy"
```

The JSON report lists SQLite table/column names and candidate tables, plus JSONL
relative paths, byte sizes, and line counts. It never emits JSONL row contents.
The inventory is capped at 200 files by default; pass `--max-jsonl-files` to
adjust the cap. This is still a structural report, not a verified session parser:
unknown client versions and layouts remain labeled for manual review.

## JSONL schema profiler (privacy-safe)

For an unknown JSONL file, run:

```python
from pathlib import Path
from buddypool.jsonl_shape import profile_jsonl
import json
print(json.dumps(profile_jsonl(Path("sample.jsonl")), indent=2))
```

It samples at most 100 records / 2 MB by default and reports key paths and
value types, not values. Sensitive-looking field names (message/content/text,
auth/token/secret, etc.) are redacted. This is a schema discovery aid only;
it does not yet decode or import actual WorkBuddy conversations.
