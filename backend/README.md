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
