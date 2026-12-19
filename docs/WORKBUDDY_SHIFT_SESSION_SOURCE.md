# WorkBuddy Shift session-source integration

## Verified upstream data layout

BuddyPool vendors WorkBuddy Shift v0.10.8 at a pinned upstream revision. The Shift core source defines the WorkBuddy session store as a coordinated set of artifacts, not a single database:

- Session metadata: `<variant data root>/workbuddy.db`, `sessions` table.
- Message history: `<variant data root>/projects/{workspace}/{conversation_id}.jsonl`.
- Client cloud ownership mapping: the highest-version `edge-sync-mapping*.db` discovered in the same data root. The Shift source explicitly says this mapping is maintained by the WorkBuddy edge-sync extension; BuddyPool must not fabricate mapping rows.

The data root is variant-specific: `~/.workbuddy` for CN and `~/.workbuddy-ai` for AI. Resolve it through Shift's `WbVariant::data_root()` / `SessionPaths::for_variant()`; do not duplicate these paths in BuddyPool.

Relevant pinned source locations:

- `crates/wb-shift-core/src/modules/session/mod.rs`
- `crates/wb-shift-core/src/modules/session/paths.rs`
- `crates/wb-shift-core/src/modules/session/query.rs`
- `src-tauri/src/commands/sessions.rs`

## Verified reusable Shift primitives

The pinned source already exposes most of the low-level building blocks needed for a safe exporter:

- `session::SessionPaths::for_variant(variant)` resolves the correct data root and Shift-owned backup/lock roots.
- `session::list_sessions_for_account(account)` provides the account-scoped, non-deleted session list and preserves the stable source conversation IDs.
- `session::find_project_jsonl(paths, conversation_id)` resolves both supported JSONL layouts: `projects/{id}.jsonl` and `projects/{workspace}/{id}.jsonl`.
- `session::snapshot_workbuddy_db(source, destination)` is already backed by SQLite's online backup API and runs a read-back integrity check. It is crate-private and therefore should be reused from a new module under the core crate, not called directly by the Tauri crate.
- `session_link::try_acquire_variant_ops_lock(paths, variant)` is the existing per-variant operation lock used by session copy/sync. A snapshot operation should share this lock so it cannot interleave with Shift's own copy/sync mutations.
- `process::is_workbuddy_running(variant)` is the existing process probe. Follow the existing session mutation policy: refuse or defer a snapshot if the selected account is the currently active WorkBuddy account and the client is running; do not silently copy a live set of files.

The existing Tauri command module is `src-tauri/src/commands/sessions.rs`, re-exported by `commands/mod.rs`; the command should remain a thin `spawn_blocking` wrapper. The core implementation belongs under `crates/wb-shift-core/src/modules/session/` so it can reuse crate-private snapshot and path helpers without widening their visibility.

## Integration boundary

The first Shift-native snapshot/export implementation now exists in `modules/session/snapshot.rs`, is re-exported from `session::`, and is exposed through the Tauri `create_session_snapshot` command. The command runs the blocking snapshot work through `spawn_blocking`. The current package is a directory (not a ZIP stream): it contains a SQLite online-backup snapshot, recursively copied `projects/**/*.jsonl` files, and a version-1 `manifest.json` with sizes and SHA-256 digests. The implementation shares Shift's variant operation lock and checks the WorkBuddy process before and after acquiring it.

This is an initial export primitive, not a completed end-user workflow. Before publishing the package, it now checks the snapshot database's non-deleted `sessions` rows against the copied JSONL filename set and fails closed if any live row has no body. It still does not include attachments or other auxiliary artifacts, provide a restore/import path, or expose a finished UI flow. The Python backend must not guess a user's home directory or open a live WorkBuddy database independently.

The export operation must:

1. Resolve the account record and its `WbVariant`; preserve the stable account ID and WorkBuddy UID separately.
2. Acquire the same WorkBuddy session-operation lock used by Shift's session operations. If the client is actively writing the selected account's database, fail closed or defer the export.
3. Take a consistent SQLite snapshot of `workbuddy.db` (including WAL-consistent state), using the existing Shift backup/snapshot primitives rather than copying the main DB file while it is live.
4. Enumerate the account's non-deleted session rows and resolve each conversation's JSONL with Shift's existing project lookup. Include the exact relative workspace path, original conversation ID, byte length, and SHA-256 digest.
5. Include the SQLite snapshot and every referenced JSONL file in one manifest-bound package. Reject missing, truncated, duplicate, path-traversal, or digest-mismatched entries.
6. Treat edge-sync mapping databases as client-managed state. Preserve them only as opaque optional backup artifacts if a separately reviewed restore contract requires it; never synthesize or edit their rows.
7. Keep the original Shift session IDs and JSONL bytes unchanged. BuddyPool's shared index may add its own record IDs, but those must not replace source IDs.
8. Encrypt the complete package with a vetted authenticated-encryption implementation before remote persistence. The current Python fake payload store is test-only and is not an encryption implementation.

## Suggested package manifest (v1)

The manifest is metadata, not a replacement for the source artifacts:

The implemented export manifest currently contains:
- `format`: `workbuddy-shift-session-snapshot`
- `formatVersion`: integer `1`
- `snapshotId`: generated snapshot UUID
- `sourceProduct`: `WorkBuddy Shift`
- `sourceVariant`: `Cn` or `Ai`
- `sourceUid`: WorkBuddy UID from the selected variant's auth file, when available
- `createdAt`: Unix milliseconds
- `database`: `workbuddy.db` relative path, size, SHA-256
- `sessionBodies`: allow-listed `projects/**/*.jsonl` file entries with relative path, size, and SHA-256

The manifest does not yet include each session's database-derived title / updated timestamp, a pinned Shift build version, or a complete attachment inventory. Those remain follow-up work.

All paths must be normalized relative paths. The importer must reject absolute paths, parent traversal, symlinks, duplicate paths, unlisted archive members, and size/hash mismatches.

## Restore and cross-account read policy

- Any registered WorkBuddy account may read any account's shared sessions, as specified by the BuddyPool product policy.
- Keep `owner_account_id`, source WorkBuddy UID, source session ID, and source variant as provenance metadata.
- Cross-account read permission does not imply permission to overwrite, delete, or restore into another account. Those mutations require a separate explicit target-account operation and conflict preview.
- Restoring into a live WorkBuddy account must use Shift's existing copy/restore safety checks and must not overwrite an active account's database.

## Current implementation status

Implemented in BuddyPool backend: shared session metadata index, history revisions, cross-account read/search, and an injectable encrypted-payload-store interface.

Still not implemented: a package decoder/restore path, attachment/auxiliary artifact capture, production authenticated encryption, durable blob storage, Quark transport, cloud-computer transfer, and the user-facing UI. The current referential check covers every non-deleted row in the snapshot database; it does not yet validate each JSONL payload's internal conversation identity or attachment references. The export command is wired into Tauri's invoke handler, but no UI currently calls it. CI must pass before this Rust implementation is considered validated.


## Custom WorkBuddy data roots

Shift settings now persist independent CN and AI data-root paths in
`<Shift settings home>/.workbuddy-pool/workbuddy_data_roots.json`; this file
is separate from WorkBuddy's own data directory. The settings page exposes a
desktop folder picker for each variant, validates the selected root before
saving, and offers a reset to the variant default. A saved root is automatically
used by the snapshot exporter unless the command explicitly supplies
`sourceDataRoot`.

Discovery is deliberately conservative: it checks only the variant's documented
default home directory and the explicit `WORKBUDDY_DATA_ROOT_CN` /
`WORKBUDDY_DATA_ROOT_AI` environment overrides. It never recursively scans
whole drives. Validation requires a non-symlink directory containing a regular
`workbuddy.db`, a regular `projects/` directory, a readable SQLite database
with `sessions.id` and `sessions.deleted_at`, and a matching JSONL body for
every non-deleted session row. A custom location can still be selected manually
even if it is not in the discovery candidates.

The session snapshot export now accepts an optional absolute `sourceDataRoot`
through the Tauri `create_session_snapshot` command. When supplied, this directory
is used instead of the selected variant's default `WbVariant::data_root()`.
It must be a normal directory containing both `workbuddy.db` and `projects/`;
the existing process gate, variant operation lock, SQLite online backup, streamed
JSONL copy, and SHA-256 verification still apply. After copying, the snapshot
database is checked for a `sessions` table with `id` and `deleted_at` fields;
every non-deleted session ID must have a corresponding `.jsonl` file under
`projects/`, otherwise export fails rather than silently producing a partial backup. The custom path is not persisted
as an account setting yet, and source UID is left unset because the default
variant auth file cannot safely identify a custom data root. Automatic discovery
of non-default roots and UI directory selection remain pending.
