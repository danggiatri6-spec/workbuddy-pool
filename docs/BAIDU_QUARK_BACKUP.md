# Baidu Netdisk + Quark Drive Backup

Status: product requirement accepted. Provider integration is being split into an official-API path and an official-Skill path. No provider credentials are stored in BuddyPool yet.

## Product decision

BuddyPool must support both user-owned destinations:
- Baidu Netdisk (百度网盘)
- Quark Drive (夸克网盘)

Neither destination is a dependency of WorkBuddy Cloud Computer. WorkBuddy Cloud Computer remains a separate execution target that can consume already-backed-up data when a supported retrieval path is available.

The local computer is an upload source only. After a destination reports a verified backup, it may be shut down.

## Current integration evidence

### Baidu Netdisk

- Official Open Platform: https://yun.baidu.com/open/platform
- Official Baidu Netdisk MCP source: https://github.com/baidu-netdisk/mcp
- The official MCP project documents file listing, metadata, search, file management and upload capabilities.
- Its README currently says formal use requires enterprise developer registration/authentication; the personal-developer experience is described as limited testing and its test credentials may change.
- The official help page confirms that an authorized user access token permits uploading to the authorizing user's own Netdisk, not the developer's Netdisk.
- The MCP README says upload is available through its local Python/stdio integration, not its SSE transport. This is a useful implementation reference, but BuddyPool must not embed demo/test secrets.

Implementation direction:
1. Use the official OAuth authorization flow and user's own authorization.
2. Use documented upload/create-folder/list/metadata operations.
3. Keep access and refresh tokens in the OS credential store; never in archive files, logs, SQLite plaintext or Git.
4. Treat enterprise registration/approval as a release prerequisite. Provide a local export/manual upload fallback until production credentials are approved.

### Quark Drive

- Official product documentation: https://www.quark.cn/documents/help/quark-drive
- Official Quark Drive Skill announcement: https://www.quark.cn/documents/quark-updates/brand-news/quark-drive-skill
- Quark's official documentation says its Skill can connect to WorkBuddy and other supported assistants after installation and authorization, and supports file search, save, backup and organization workflows.
- The reviewed official pages describe end-user upload/backup and Skill use, but do not establish a stable public third-party upload API for an independent desktop application.
- Community reverse-engineered Cookie APIs are explicitly excluded from BuddyPool's supported production path. Cookie/session scraping is fragile and risks exposing the user's entire account.

Implementation direction:
1. Prefer the official Quark Drive Skill in WorkBuddy for cloud-side save/read operations where the installed Skill exposes the required operations.
2. For desktop-to-Quark automatic backup, use a documented official API/SDK only if Quark publishes and authorizes one for third-party applications.
3. Until then, provide a user-visible Quark desktop/manual upload fallback and clearly mark automation as unavailable; do not claim background sync.
4. Re-check official developer documentation before enabling an adapter.

## Unified provider contract

All providers implement the same logical operations, with provider capability flags rather than pretending every provider supports every operation:

- `authorize()`: user-authorized account connection; no password or browser-cookie collection.
- `capabilities()`: upload, multipart/resume, list, download, checksum/metadata, folder creation, delete, versioning.
- `ensure_folder(path)`
- `begin_upload(local_file, remote_path, size, sha256)`
- `upload_part(upload_id, part_number, bytes)`
- `complete_upload(upload_id)`
- `get_remote_metadata(remote_path)`
- `download(remote_path, destination)`
- `revoke()`

The adapter must report unsupported capabilities explicitly. The sync engine owns scheduling/checkpoints; provider adapters own transport and provider-specific authorization. Never implement provider-specific behavior in the session parser.

## Backup package

Use an immutable versioned package per snapshot:
- `manifest.json`: format version, BuddyPool version, source app/schema version, pseudonymous account label, dataset/session identifiers, timestamps, file inventory, byte sizes, SHA-256 hashes and parent snapshot.
- `data/`: original selected JSONL/session/project files, preserving original bytes where possible.
- `attachments/`: only attachments referenced by selected sessions.
- No passwords, refresh tokens, OAuth client secrets, browser profiles, private keys, credential-owner snapshots or unrelated machine files.

The package is encrypted before it leaves the device. The manifest is authenticated; each payload file is hash-verified after download. A backup is not marked complete until remote metadata and a read-back/hash verification (or an equally strong provider integrity receipt) succeed.

## Multi-destination behavior

- User can enable Baidu, Quark, or both independently.
- Each destination has its own upload cursor, retry state, last verified snapshot and quota/error state.
- A successful Baidu upload does not mark Quark complete, and vice versa.
- Use the same immutable package bytes for both providers to avoid divergent archives.
- Never delete a remote version automatically as part of retry or conflict resolution.
- Retention and deletion are explicit user settings.

## UI requirements

Per provider show: Not connected / Authorization required / Ready / Uploading / Verifying / Backup verified / Paused / Failed / Unsupported API / Quota exceeded.

Show the exact last verified snapshot time and package ID. A green "Backup verified" state must mean the remote copy is confirmed, not merely that bytes were sent.

## Delivery sequence

1. Implement provider-neutral package manifest, encryption boundary, SHA-256 verification and resumable job state.
2. Implement Baidu adapter using official OAuth/API; gate production use on developer approval.
3. Add Quark official Skill handoff for cloud-side workflows and manual desktop fallback.
4. Add Quark direct adapter only after a documented public API is verified.
5. Add end-to-end tests with two independent test accounts and interrupted-transfer fault injection.

## Acceptance criteria

- Both destinations can be independently enabled.
- A verified backup remains retrievable after the local PC is shut down.
- Interrupted transfers resume without corrupting or duplicating snapshot versions.
- Restores verify every file hash before applying any data.
- Tokens are stored in OS secure storage and can be revoked.
- Unsupported Quark API automation is reported honestly; no private Cookie endpoint is used.
- No backup contains WorkBuddy authentication secrets.
