# WorkBuddy conversation incremental backup and sync design

Status: **design decision recorded; no production backup engine is implemented by this document.** This specification adapts the independently maintained WorkBuddy SessionSync project as a reference, while keeping BuddyPool's runtime aligned with the imported Shift Rust/Tauri architecture.

## Reference project reviewed

- Repository: https://github.com/xmgzxmgz/workbuddy-sessionsync
- License reported by GitHub: MIT.
- Relevant implementation files reviewed: `agent/workbuddy-bridge.mjs`, `agent/sync-agent.mjs`, and `lib/store.mjs`.
- Reference README: https://github.com/xmgzxmgz/workbuddy-sessionsync/blob/main/README.md

Do not copy its server wholesale. It is a separate Node.js self-hosted application with its own REST API, oplog, search/indexing and browser UI. BuddyPool already has Shift as its desktop/account/session foundation and has a separate cloud-computer sync requirement. Importing a second complete session server would create two competing sources of truth.

## What the reference actually provides

1. Read-only access to WorkBuddy's SQLite session metadata and JSONL transcript files.
2. A per-file cache based on modification time and size to skip unchanged transcript files.
3. Stable message identity plus content/time-derived operation IDs, so re-scanning a changed transcript can upsert changed messages without duplicating unchanged messages.
4. Idempotent push batches, retry on network failures and local upload state.
5. Content-addressed attachment storage using SHA-256, avoiding duplicate blob storage.
6. An append-only operation log with monotonically increasing sequence numbers, pull cursors and replayable state.
7. Tombstones for deletion and snapshot/replay concepts on the server.

### Important limitation: "incremental" has two levels

The bridge's fast path skips an unchanged JSONL file using mtime + size. When a transcript file changes, the reviewed bridge parses the transcript again and regenerates message operations; the server deduplicates unchanged operations by stable IDs/content-derived op IDs. This is **incremental network/storage application**, but not a guaranteed byte-range or appended-lines-only parser for every changed JSONL file.

BuddyPool should improve on this by using a safe append cursor when the file is demonstrably append-only, and fall back to a full re-parse/reconciliation when truncation, replacement, rotation, inode change, or historical edits are detected. Never trust mtime/size alone as a correctness boundary.

## BuddyPool architecture decision

- **Shift Rust workspace:** remains the desktop/account/session engine and source of account identity.
- **BuddyPool local backup engine:** read-only WorkBuddy data collector plus snapshot/change detector; must not become a second account/session manager.
- **Backup format:** immutable encrypted snapshot manifests and content-addressed chunks, indexed in one shared pool. Source `owner_account_id` is provenance metadata, not a cross-account read restriction.
- **Quark adapter:** only netdisk target in this phase; provider transport is isolated from transcript parsing. Official Quark Skill is the first supported handoff; direct background upload stays disabled until a documented supported API/SDK is verified.
- **Cloud-computer connector:** separate consumer of already-uploaded BuddyPool data. It must not depend on the personal PC being online after upload verification.

## Source collection and consistency

### SQLite metadata

- Open WorkBuddy DB read-only.
- Use SQLite's supported consistent backup/snapshot mechanism for any database file that must be copied; account for WAL mode. Never copy a live main DB file alone and assume it is consistent.
- Query only required session metadata and exclude background/automation records unless the user explicitly selects them.
- Treat schema as versioned and detect unsupported schema changes before upload.

### JSONL transcripts

Maintain a per-account, per-session cursor:
- canonical path / file identity
- last observed size
- last committed byte offset
- last complete line boundary
- file generation fingerprint
- last reconciliation timestamp
- message IDs and content hashes (or a compact indexed digest)

Fast path: if file identity is unchanged, size has only grown, and the saved offset ends at a complete newline, parse only newly appended bytes.

Fallback full reconciliation: file shrank, path/inode changed, earlier bytes changed, offset is invalid, JSONL has malformed/truncated tail, or periodic audit is due. Compare stable message IDs and content hashes; record edits as new versions and preserve prior versions for restore.

Do not advance the durable cursor until the corresponding encrypted objects and manifest are committed to the remote destination and verified. If upload fails, replay the same deterministic operations safely.

### Attachments and project files

- Hash content with SHA-256; store by content hash, not original path.
- A file path/name is metadata, not identity.
- Reuse an existing chunk/blob only after its hash and size are confirmed.
- For large files, use fixed-size chunks with per-chunk hashes and a whole-file hash; resume only missing chunks.
- Track references from sessions to attachments so restore can rebuild the intended directory structure.

## Change log and idempotency

Use a local durable outbox plus an append-only logical change log:
- deterministic `op_id` from account ID + entity ID + operation type + version/content hash;
- entity types: account label, session, message, memory, attachment reference, project file, tombstone;
- monotonic local sequence per device/account;
- server-side uniqueness on `op_id`;
- immutable versions; no silent overwrite;
- tombstones for explicit deletion, with retention and restore controls;
- device checkpoint/cursor advances only after remote commit/verification.

Messages with stable upstream IDs should use those IDs. If source IDs are absent, use a deterministic fallback derived from session ID, role, timestamp and content hash, and mark identity confidence. Do not use array position alone as a durable message identity.

## Snapshot and Quark package layout

Each backup generation is immutable and discoverable to every registered WorkBuddy account:
```text
BuddyPool/
  accounts/<opaque-account-id>/
    snapshots/<snapshot-id>/
      manifest.json
      manifest.sig-or-mac
      chunks/<sha256-prefix>/<sha256>
```

Manifest records parent snapshot, source schema/version, account pseudonym, snapshot time, sequence range, file inventory, chunk hashes/sizes, tombstones and encryption format version. No credentials, browser profile, refresh token, signing key or Shift credential-owner snapshot is allowed in this dataset.

The Quark provider stores these packages as opaque encrypted files. It does not interpret chat records. Provider-specific upload limitations must be reflected in job state; do not claim resumable multipart if the supported interface does not expose it.

## Restore model

1. Download manifest and required chunks.
2. Verify manifest authentication, encryption metadata, chunk hashes and whole-file hashes.
3. Stage into a temporary restore directory.
4. Validate WorkBuddy version/schema compatibility and account mapping.
5. Show a dry-run summary: sessions/messages/files to add, replace, skip and conflict.
6. Require confirmation before applying changes.
7. Preserve a pre-restore local snapshot and use atomic replacement where supported.
8. Never restore authentication tokens as part of conversation backup.
9. Record restore result and retain rollback point.

## Conflict rules

- Append-only new messages can be merged when source identity and ordering are verified.
- Edited historical messages create a new version; keep old version recoverable.
- Concurrent title/metadata changes become explicit conflicts or versioned alternatives; no silent last-writer-wins for destructive edits.
- Deletion is a tombstone, not immediate physical erasure. Restore can recover a deleted entity within retention.
- Distinct WorkBuddy identities and authentication profiles must never be merged because display names happen to match. Their conversation/backup records remain readable through the shared pool, with original owner attribution preserved.

## Security and privacy

- Collection/upload consent is managed for the source account and dataset; once stored in the shared pool, registered accounts may read it. Do not confuse collection consent with cross-account read authorization.
- Client-side encryption before any Quark upload; key recovery must be explicit and tested.
- Secrets and credentials are excluded at collection time, not merely hidden in UI.
- Use OS secure storage for encryption keys and provider authorization.
- Logs contain IDs, counts, hashes and error codes, not message bodies or tokens.
- Provide pause, revoke, export and permanent-delete controls.

## Delivery milestones

1. **Compatibility tests:** fixture-based readers for SQLite/WAL and JSONL across supported WorkBuddy versions; test append, rewrite, truncate, rename, malformed tail and concurrent writes.
2. **Local engine:** read-only collector, per-file cursors, deterministic outbox, content hashing and immutable local manifests.
3. **Quark handoff:** package creation/encryption and official Skill workflow; no undocumented Cookie API.
4. **Remote verification:** verify uploaded package metadata/content before marking cloud-safe.
5. **Restore:** dry-run, staged restore, schema checks and rollback.
6. **Cloud computer:** authenticated pull/apply agent and end-to-end test while personal PC is offline.

## Acceptance tests

- Re-running a scan without source changes uploads zero new message/chunk content.
- Appending one message uploads only the new message operation and manifest delta.
- Rewriting an old message produces a recoverable new version without duplicating unrelated messages.
- Truncation/rotation/rename triggers full reconciliation rather than data loss.
- Interrupting upload at any point does not advance the committed cursor prematurely.
- Duplicate retries are idempotent.
- A restore rejects any modified chunk or unauthenticated manifest.
- No credentials appear in a backup fixture or logs.
- After remote verification, shut down the source PC and prove the cloud copy can still be retrieved.

## Explicitly out of scope for the first Quark-only phase

- Baidu Netdisk.
- Reverse-engineered Quark Cookie/private endpoints.
- Full SessionSync server/browser UI import.
- Automatic synchronization of WorkBuddy authentication credentials.
- Claiming true append-only incremental parsing for files that have not passed append-only validation.


## Shared session service implementation boundary

`backend/buddypool/shared_sessions.py` now provides `SharedSessionService` over an injected `EncryptedSessionPayloadStore` protocol. It validates the source account, sends payload bytes to the adapter for encryption/durable storage, indexes only the returned opaque reference, and lets any registered account retrieve the payload through the same adapter after shared-index authorization. Title search supports owner filtering and bounded pagination. Tests use a fake in-memory adapter to verify orchestration and historical revision retrieval only; they do not prove encryption, durable persistence, Quark transfer, or WorkBuddy UI integration. A production adapter must implement authenticated encryption, durable content-addressed storage, key management and integrity verification before this path is production-ready.

## Shared-pool access rule

The active WorkBuddy login is not a filter for conversation discovery. A registered account can search and read records owned by any other registered account. Every indexed session/message/attachment must carry its original `owner_account_id`, stable source IDs and source namespace. The owner field supports attribution, source routing and recovery; it must not be used as an implicit read ACL. Write, delete, overwrite and restore-to-another-account permissions remain separate policy decisions.
