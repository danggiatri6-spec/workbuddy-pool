# BuddyPool Cloud Computer Sync Requirements

Status: product requirement accepted; implementation and WorkBuddy cloud-computer API compatibility are not yet verified.

## Product requirement

BuddyPool must support synchronizing chat/session data to a WorkBuddy cloud computer so that the data remains available when the user's personal computer is shut down. The personal computer must not be a required always-on relay.

The intended experience is:
- While a local device is online, BuddyPool safely uploads newly created or changed chat/session data to BuddyPool cloud storage.
- The cloud service retains the synchronized data and its version/checkpoint metadata independently of the local device.
- A WorkBuddy cloud-computer-side BuddyPool agent or supported integration downloads/applies the data when that cloud computer is available.
- The user can access already-uploaded data from the cloud computer even while the personal computer is offline.
- When the local device reconnects, it resumes from durable checkpoints and reconciles changes without duplicating sessions or silently overwriting newer data.

## Important availability boundary

A device that has never uploaded its latest local changes cannot have those changes appear in the cloud while it is offline. "Works while my PC is off" means the cloud copy is already synchronized and retained before shutdown; it does not mean BuddyPool can read an offline computer's disk.

Likewise, if the WorkBuddy cloud computer itself is stopped or unreachable, BuddyPool cloud storage can retain the data, but cannot make that stopped machine's local WorkBuddy process available. The cloud computer must be running, or the provider must expose a persistent cloud-side file/session API.

## Proposed architecture

### 1. Local BuddyPool agent
- Detect supported WorkBuddy data roots and account profiles.
- Watch for session/project changes and also run periodic reconciliation (filesystem watchers alone are insufficient).
- Read source data safely; take a consistent snapshot before upload where SQLite/WAL or concurrently written JSONL files are involved.
- Upload encrypted, content-addressed chunks/files and a manifest.
- Persist upload checkpoints locally and resume after network/process interruption.
- Never upload passwords, refresh tokens, private keys, or unrelated account secrets as chat content.

### 2. BuddyPool cloud sync service
- Authenticates each user/device and enforces per-user/per-account authorization.
- Stores encrypted blobs in object storage and metadata/manifests/checkpoints in a transactional database.
- Uses idempotent upload operations, immutable versions, checksums, resumable transfer and tombstones for explicit deletions.
- Maintains device cursors and a durable sync job queue; local devices are not the relay or source of truth for already-uploaded data.
- Supports retention limits, quota visibility, backup/restore and user-initiated export/deletion.
- Does not require the local computer to remain online after successful upload.

### 3. WorkBuddy cloud-computer connector
Preferred order:
1. Use a documented, provider-supported cloud-computer API or shared storage mount, if available and authorized.
2. Otherwise install a BuddyPool agent inside the WorkBuddy cloud computer; it authenticates to BuddyPool cloud and pulls the user's selected account/session datasets.
3. If neither API nor agent installation is possible, provide an explicit export/import workflow; do not claim automatic cloud-computer sync.

The connector must map BuddyPool account identities to the correct WorkBuddy cloud-computer profile and data root. It must validate application version/schema compatibility before applying data.

### 4. Conflict and consistency model
- Treat session records and project files as versioned datasets, not as one mutable directory copy.
- Use stable account/session identifiers where available; content hashes are integrity/deduplication aids, not identity substitutes.
- Detect concurrent edits from multiple devices. Prefer append/merge for append-only conversation records where semantics are verified; otherwise surface a conflict and preserve both versions.
- Apply changes through staged writes, backups and atomic replacement where supported.
- Keep an audit trail of device, dataset, version, timestamp and operation outcome without logging chat contents or credentials.

## User-visible sync states

- Local only: not yet uploaded; unavailable when this device is offline.
- Uploading: local changes are being transferred.
- Cloud safe: encrypted cloud copy and manifest are committed; local computer may shut down.
- Cloud-computer pending: cloud copy exists, but has not yet been applied to the WorkBuddy cloud computer.
- Available on cloud computer: verified import/apply completed.
- Conflict / incompatible version / quota exceeded / authentication required: actionable error; do not report success.

## Security and privacy requirements

- Encrypt transport and stored payloads; use per-user/device authorization and revocable device sessions.
- Keep credentials separate from chat/session datasets. Never copy authentication tokens to object storage as ordinary session files.
- Prefer client-side encryption for chat payloads if key recovery and multi-device access can be designed safely; document the recovery trade-off.
- Do not expose one user's account, manifests, blobs or cloud-computer target to another user.
- Require explicit opt-in for cloud sync, clear storage/quota/retention information, and support deletion/export.
- Redact sensitive content from logs and diagnostics.

## Implementation phases

1. **Compatibility spike:** identify what "WorkBuddy cloud computer" exposes (supported API, shared drive/mount, agent install permissions, WorkBuddy data directory, lifecycle/persistence and version policy). Do not assume undocumented APIs.
2. **Cloud data plane:** define manifest/chunk format, encrypted object storage, metadata schema, device auth, resumable/idempotent upload and durable checkpoints.
3. **Local uploader:** implement safe snapshots for SQLite/WAL and JSONL/project assets; upload only selected data; recover from interruption.
4. **Cloud-computer pull/apply agent:** install/run in the cloud computer, validate profile and version, stage/backup/apply atomically, report verified state.
5. **Multi-device reconciliation:** conflict detection, merge rules, deletion semantics, audit history, retention and recovery.
6. **Operational hardening:** quotas, monitoring, key rotation/recovery, export/delete, failure-injection tests and end-to-end tests with the actual WorkBuddy cloud-computer environment.

## Acceptance criteria

- After a successful "Cloud safe" state, shut down the personal computer; the uploaded chats remain available from BuddyPool cloud storage.
- Start or access the WorkBuddy cloud computer from another device; it can retrieve and apply the already-uploaded dataset without contacting the personal computer.
- Interrupt uploads and downloads at arbitrary points; resume without corruption or duplicate sessions.
- Two devices editing the same dataset do not silently overwrite each other's newer changes.
- Unsupported cloud-computer APIs or unavailable agent permissions are reported honestly, with a documented fallback.
- A test proves that credentials are not included in uploaded chat payloads or logs.

## Relationship to WorkBuddy Shift

Shift remains the primary desktop/account/session codebase. Its existing local session-link and credential-owner logic should be reused where appropriate, but local account switching/session sync is not by itself a cloud durability layer. Cloud sync is a separate service and connector boundary. Do not move Shift's credential-owner snapshots or refresh-token state into generic cloud chat blobs.
