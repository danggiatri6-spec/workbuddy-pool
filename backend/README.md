# BuddyPool Core (initial)

The initial Python core is provider-agnostic and local-first. It stores normalized session snapshots in a separate BuddyPool SQLite database, deduplicates by account-scoped stable key and content hash, and advances a source checkpoint in the same transaction as the batch.

It deliberately does not modify WorkBuddy's live databases, credentials, auth files, or cloud sync mappings. A provider adapter must first perform verified account discovery and safe source reads, then call the ingestion engine.

## Run tests

From the repository root:

```bash
PYTHONPATH=backend python -m unittest discover -s tests -v
```

This is an initial storage/sync foundation, not yet a WorkBuddy filesystem adapter or user-facing app.
