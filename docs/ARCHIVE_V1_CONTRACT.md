# BuddyPool Archive v1 — implementation contract

Status: v1 contract for the Shift-derived Rust implementation. This is a format contract, not yet a runtime implementation.

## Goals

- One immutable snapshot can be uploaded to Baidu Netdisk and Quark Drive without provider-specific repacking.
- Restore is possible on another device without access to the original PC.
- Original selected session files remain recoverable; indexes are derived and rebuildable.
- Authentication material is never part of an archive.

## Layout

```
<snapshot-id>.bpool
  manifest.json
  payload/
    sessions/<opaque-account-id>/<session-id>.jsonl
    projects/<opaque-account-id>/<project-id>/...
    attachments/sha256/<first-two-hex>/<sha256>
  indexes/
    session-catalog.json
```

The v1 transport container is a ZIP-compatible container. Entries are sorted by normalized UTF-8 path. ZIP timestamps are fixed to the snapshot creation timestamp to avoid needless byte changes. The archive is encrypted as a whole before upload; provider adapters see only opaque bytes and a non-sensitive package identifier.

## Manifest rules

- `format`: literal `buddypool.archive`
- `format_version`: integer 1
- `snapshot_id`: UUIDv7
- `created_at`: RFC3339 UTC
- `source`: application name/version and detected schema version
- `account`: opaque stable account key plus user-chosen display label; no email or login token
- `parent_snapshot_id`: nullable parent for incremental lineage
- `entries`: sorted list of path, byte length, SHA-256, media type and role
- `selection`: explicit dataset categories included
- `crypto`: algorithm suite and key-wrap metadata; never the key itself

## Security invariants

1. Exclude auth databases, OAuth access/refresh tokens, cookies, browser profiles, private keys, OS keychains, Shift credential-owner snapshots and unrelated files.
2. Reject symlinks, path traversal, absolute paths, duplicate normalized paths and archive bombs.
3. Encrypt before network transfer. Use a vetted AEAD construction (AES-256-GCM or XChaCha20-Poly1305) with a fresh random data-encryption key per snapshot; wrap that key using a user recovery secret or device key-encryption key.
4. Never derive encryption keys from a WorkBuddy password.
5. Verify manifest authentication and every entry hash before restore writes anything.
6. Restore into a staging directory, then let the Shift-derived importer validate schema and apply atomically with a rollback point.

## Incremental semantics

The archive is a full logical snapshot even when transfer is incremental. The uploader may reuse already-present content-addressed encrypted chunks, but the manifest must enumerate the complete snapshot. A provider's file-level deduplication is an optimization, not a correctness requirement.

Each provider has an independent state machine:
`queued -> uploading -> remote_committed -> verifying -> verified`.
Any error is terminal for that attempt and retryable from the last durable part checkpoint. Never mark one provider verified because the other provider succeeded.

## Restore transaction

1. Download the selected immutable snapshot.
2. Verify encrypted container length and authentication tag.
3. Decrypt into a temporary staging area.
4. Validate manifest schema, paths, lengths and hashes.
5. Ask the Shift-derived source adapter to validate app/schema compatibility.
6. Show preview (accounts, session count, date range, attachments, conflicts).
7. Create a rollback snapshot of destination data.
8. Apply staged data atomically; record restore audit metadata without chat bodies.

## Rust API boundary

Implement after importing the pinned Shift workspace:
- `ArchiveBuilder`: consumes a verified source snapshot manifest and file handles.
- `ArchiveVerifier`: validates an archive without applying it.
- `ArchiveRestorer`: stages and delegates application to a Shift-owned importer.
- `BackupJobStore`: persists per-provider cursors and immutable snapshot metadata.
- `CloudStorageProvider`: provider-neutral upload/download/metadata interface.

Do not make this crate a second WorkBuddy parser or session engine. Source discovery and session semantics remain owned by Shift-derived modules.

## Required tests

- deterministic manifest serialization
- path traversal / symlink / duplicate-path rejection
- auth-file exclusion
- archive corruption and wrong-key rejection
- per-entry hash mismatch
- interrupted upload checkpoint recovery
- duplicate retry idempotency
- restore preview with incompatible schema
- rollback after injected apply failure
- one-provider success does not complete the second provider
