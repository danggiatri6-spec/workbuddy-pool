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


## Shared Quark account and cloud pull queue

`buddypool.quark_registry.SharedQuarkRegistry` records one shared Quark identity
for all WorkBuddy accounts, gives each account an independent opaque backup
namespace, and queues a cloud pull when a new account is registered. It stores
no Quark credentials and does not call Quark or WorkBuddy cloud-computer APIs.
See [the shared Quark workflow](../docs/SHARED_QUARK_CLOUD_PULL.md).

## Snapshot package verification

`buddypool.snapshot_package` validates versioned manifests, account namespace,
safe relative paths, content sizes and SHA-256 chunks. It can stage verified
files into a new directory without overwriting an existing WorkBuddy profile.
It is not a Quark downloader or a profile importer. See
[the snapshot package format](../docs/SNAPSHOT_PACKAGE_FORMAT.md).


## Automatic account-index reconciliation

`buddypool.account_reconciler.reconcile_accounts_file` reads the account index
path supplied by the local agent, extracts stable `id` fields only, and
idempotently registers newly discovered accounts. It does not persist UIDs,
tokens, or other account profile fields. The agent should call it at startup
and periodically (or after a supported account-change notification) so newly
added WorkBuddy accounts are queued without another Quark login.


## Automatic account discovery

Run `PYTHONPATH=backend python -m buddypool.account_watch` as a background process beside the Shift data directory. It auto-detects the Shift store from `WB_SHIFT_HOME` or the user home directory, and stores its registry under `.buddypool/`. It re-reads and reconciles the account index every five seconds by default. A newly discovered account is bound to the one shared Quark identity and gets a queued cloud-pull job. The watcher does not perform the Quark download or cloud-computer restore itself.


## Cloud pull worker

`buddypool.cloud_pull_worker.CloudPullWorker` atomically claims queued jobs,
downloads through an injected provider adapter, validates/stages the package,
and invokes an injected cloud-profile restorer. Both adapters are interfaces
only at this stage; no production Quark API or WorkBuddy cloud-computer adapter
is wired in. Every WorkBuddy account must have an explicit cloud profile ID
mapping; the worker will not guess a destination.
