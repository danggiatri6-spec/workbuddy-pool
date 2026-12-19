# BuddyPool Product & Technical Specification (Draft)

## Reference scope

### WorkBuddy Shift
Borrow the product ideas around multi-account switching, conversation copy/association/synchronization, usage and credit statistics, and expiry/quota reminders.

### workbuddy-account-migrate
Study the migration workflow: cross-account data recovery, cross-device project/session export-import, copy vs move semantics, account UID mapping, conflict handling, backup, rollback, and post-import verification.

### WorkBuddy Switch
Study local account isolation, account-profile switching, session archive/automatic restoration, linked-session management, and repeatable synchronization workflows.

These are reference implementations. Before reusing code, review licenses, dependencies, security assumptions, and the current source behavior.

## Product principles

- Keep account boundaries explicit; every session/message/artifact must retain its source account.
- Distinguish **copy** (source remains) from **move** (source is removed or reassigned) in both UI and API.
- Make data operations recoverable: preflight, backup, dry-run, conflict policy, verification, rollback.
- Prefer local-first operation. Cloud synchronization is opt-in and must not upload credentials or private conversation content without clear user consent.
- Cross-device sync must use a documented/verified data source and support checkpoints, idempotency, and retries.
- Do not claim provider-side account or credit pooling. Usage aggregation is a read-only report unless official provider APIs support more.

## Core modules

1. **Account Vault** — local account profiles, provider/version/data-root detection, account labels, status and isolation.
2. **Switch Coordinator** — safe switch flow, client close/reopen where supported, active-account validation, session restoration.
3. **Session Library** — account-scoped session index, message/artifact references, unified search and source routing.
4. **Migration Engine** — account-to-account and domestic/international variant migration; copy/move; conflict policy; UID mapping.
5. **Backup & Recovery** — SQLite-safe backup, associated files/workspace data backup, rollback manifests, restore verification.
6. **Sync Engine** — initial import, incremental changes, per-account cursor/checkpoint, dedupe, retries, sync status and error recovery.
7. **Usage Monitor** — usage/credit/expiry/quota data where available, timestamped and labeled by source; never fabricate missing data.
8. **Cross-device Workspace** — portable project/session packages, path remapping, integrity checks, import/export and optional encrypted sync.
9. **Clients** — desktop-first control and shared mobile/desktop workspace views.

## Initial normalized data model

- Account: id, provider, provider_variant, display_name, local_data_root_ref, status, created_at, last_seen_at
- Session: id, account_id, provider_session_id, title, project_ref, cwd, created_at, updated_at, sync_state, source_locator
- Message: id, session_id, provider_message_id, role, content_ref, timestamp, content_hash
- Artifact: id, session_id, provider_artifact_id, type, path_or_remote_ref, checksum
- SyncCheckpoint: account_id, source, cursor, checkpoint_payload, updated_at
- SyncJob: id, account_id, operation, status, progress, started_at, completed_at, error_summary
- BackupManifest: id, created_at, source_accounts, included_data, checksums, restore_status
- UsageSnapshot: account_id, source, observed_at, credits, tokens, quota, expiry, raw_fields

## Sync flow

1. Discover account/source and verify its identity.
2. Determine supported data sources and capabilities.
3. Initial sync imports available session index and content references.
4. Incremental runs fetch changes since the last committed checkpoint.
5. Normalize and upsert with account-scoped stable IDs and content hashes.
6. Persist data first; advance checkpoint only after successful durable writes.
7. Retry transient errors safely; avoid duplicate records.
8. Report unsupported incremental sources honestly and offer a safe fallback only when feasible.

## Migration flow

1. Close or coordinate with the client if its database/files are live.
2. Identify source and target account IDs from authoritative account state; never guess from the newest session.
3. Run preflight and dry-run, showing item counts, conflicts, and destination mapping.
4. Create a consistent backup of databases and related session/workspace/artifact files.
5. Apply copy or move according to explicit user choice.
6. Handle conflicts with ask/skip/overwrite/newer policies.
7. Validate database rows, content files, references, and target visibility.
8. Record a manifest and provide rollback.

## Security and reliability

- No plaintext passwords or access tokens in logs or backups.
- Encrypt cloud-synced private data in transit and at rest; user-controlled opt-in and deletion.
- Validate archive paths to prevent traversal and unsafe overwrite.
- Treat local database schemas as unstable; use version detection and migration tests.
- Never perform destructive actions without clear confirmation and a recoverable backup.
- Provider APIs, auth permissions, and data portability limitations must be verified before enabling network sync.
