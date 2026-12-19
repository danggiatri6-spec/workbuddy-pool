# Reference Source Audit — BuddyPool

Audit date: 2026-12-19
Scope: public README and source-search evidence from selected references. First implementation-oriented pass, not a full line-by-line security or license audit.

## Executive conclusion

BuddyPool should not merge the three projects or treat local file sync as provider cloud sync. They solve adjacent problems:

- WorkBuddy Shift: account pool/switching, session copy and migration, linked copies with incremental append sync and divergence handling, usage/credit/token reporting.
- workbuddy-account-migrate: account UID remapping, SQLite and related file migration, portable project archives, conflict policy, backup, rollback and verification.
- WorkBuddy Switch: local account/session ownership, persistent session archive keyed by owner, safe capture/restore around switching, backup/recovery.

BuddyPool's differentiator remains one account-scoped session library with durable incremental checkpoints and source-account provenance, shared across desktop/mobile, while original-account continuation remains possible.

## Findings

### WorkBuddy Shift

README describes:
- Account overview and switching across WorkBuddy domestic/international, CodeBuddy IDE/CLI and editor plugins.
- Project/session copy and migration, linked session groups, append-only incremental sync, divergence inspection/handling.
- Usage, credits, expiry, token statistics and CSV/Excel export.
- Preflight classification of identical/reusable, new and divergent copies; per-target failure isolation and malformed-line diagnostics.

Borrow:
- Linked-session concept and source/target relationship model.
- Incremental append and divergence detection instead of blind overwrite.
- Account-level usage snapshots with timestamps and explicit partial-failure status.
- Clear operation preview and per-item result reports.

Do not assume private APIs or all features are stable/appropriate to transplant. Verify source modules, dependencies, license and provider policy before reuse.

Reference: https://github.com/magicapple123/workbuddy-shift

### workbuddy-account-migrate

README describes:
- Account migration by remapping session ownership (user_id) and merging memory/connectors.
- Cross-device project archive export/import with workspace path remapping and related assets.
- Copy/move semantics, conflict handling, preflight, automatic backup, rollback and post-write validation.
- Active account identity comes from authoritative account snapshot; newest-session heuristics are unsafe.
- Related files matter: a session index row alone is insufficient if JSONL body, tool-results, usage/workspace records or sync mapping are missing.
- Cloud sync mapping can remain tied to old UID after local ownership changes; local visibility and cloud ownership are separate.

Borrow:
- Verified identity discovery; never infer active account from latest activity.
- Portable archive manifest, checksums, path validation and safe import.
- Conflict policy (ask/skip/overwrite/copy-new-ID) plus backup and rollback.
- Session integrity checks covering index, body and linked artifacts.
- Distinguish local reassignment from provider-side cloud ownership.

Reference: https://github.com/xiaoliuzhuan666/workbuddy-account-migrate

### WorkBuddy Switch

README describes:
- Account profiles and credential/session snapshots separated from descriptive metadata.
- Capture of current sessions into a local archive before switching, recording stable owner UID.
- Restore sessions for selected account while other accounts remain archived under original owner.
- WorkBuddy data spread across identity snapshot, auth, private storage, SQLite sessions, automations, memory and connectors.
- Credential-level switching risks and sensitive authentication files.

Borrow:
- Owner-preserving local session archive as safety net.
- Explicit account identity verification and isolation.
- Snapshot-before-change, read-back validation, restart coordination and recovery.

Security boundary:
- Credentials/tokens never enter logs, plaintext cloud backups or ordinary session exports.
- Account switching only where local authorization and safety can be verified; don't promise silent login or auth bypass.

Reference: https://github.com/changexbc/workbuddy-switch
Independent CLI reference: https://github.com/Danjack85/workbuddy-switch

## BuddyPool architecture decisions

### Canonical data model
- AccountProfile: local stable account ID, provider variant, display label, verified UID fingerprint, source locator, last verified time.
- SessionRecord: BuddyPool stable ID, provider session ID, immutable owner account ID, title/project/workspace, timestamps, source locator, content hash, sync status.
- SessionRevision: session ID, revision number, parent/base revision, message count, content hash, source account, import time.
- SessionLink: source session/revision and destination session/revision, relation type (copy/mirror/fork), last common revision/hash.
- SyncCheckpoint: account/source scope, cursor or scan watermark, schema/version fingerprint, last completed run, checkpoint state.
- SyncRun: preflight summary, changed/new/unchanged/conflicted/failed counts, timestamps and recoverable error details.
- BackupManifest: source account IDs, files/DBs included, checksums, schema fingerprint, restore-test status.

### Incremental sync contract
1. Verify source account and data root.
2. Detect format/schema version and read via read-only access or consistent snapshot.
3. Discover changed sessions with reliable timestamps/cursors where available; otherwise safe metadata scan and content-hash comparison.
4. Compare each changed session with last BuddyPool revision and linked target revision.
5. Append only if target matches recorded common base; otherwise mark divergence and preserve both branches.
6. Write content/metadata transactionally and idempotently.
7. Verify counts, references and hashes.
8. Commit checkpoint only after durable writes and verification succeed.
9. Retry with stable IDs/content hashes; do not duplicate.
10. Report whether sync was provider/API incremental or local DB/filesystem delta scanning.

### Critical distinction
- Local incremental collection: scan WorkBuddy source and import changed local sessions into BuddyPool.
- Linked-account session sync: copy new messages/revisions between account-owned conversation copies, with conflict detection.
- Provider cloud sync: enable only if official/authorized API capability is verified. Rewriting local UID or sync-map data does not itself transfer cloud ownership or guarantee cross-device visibility.

## First implementation milestone

Build foundation before risky account-switch automation:
1. Tauri + React desktop shell; mobile/shared workspace later consumes same core/API.
2. Read-only source discovery and account inventory with verified UID and data-root detection.
3. Session index importer plus body/artifact locator; no destructive edits to WorkBuddy files.
4. BuddyPool local SQLite store, account-scoped IDs, hash dedupe and per-source checkpoint.
5. Unified search with source account, project/workspace and open-original locator.
6. Dry-run sync report, recovery and synthetic-fixture tests.
7. Backup/export package with manifest, checksums, archive path checks and round-trip tests.
8. Only then add copy/move, account switching and opt-in encrypted cross-device sync.

## Open risks / audit items
- Full source review and license compatibility for reused modules/dependencies.
- Schema changes, WAL/SHM consistency and safe live-client behavior.
- Stable IDs versus client-generated/cloud-owned IDs.
- Provider-authorized APIs for conversation listing/content retrieval and incremental cursors.
- Cross-device sync must be opt-in; private content encrypted and clearly scoped.
- Credits are not pooled/transferred; usage reporting only unless official functionality supports it.
