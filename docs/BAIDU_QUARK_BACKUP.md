# Quark Drive Backup

Status: **Quark Drive is the only supported/planned user-owned netdisk destination for BuddyPool.** No provider credentials are stored in BuddyPool yet.

## Product decision

- Include Quark Drive (夸克网盘) only.
- Do not implement Baidu Netdisk or a generic multi-netdisk UI in this product phase.
- Keep WorkBuddy Cloud Computer as a separate execution/retrieval target, not as a second netdisk provider.
- Local computer is an upload source only. Once a remote backup is verified, the personal computer may be shut down.

## Verified integration boundary

- Official Quark Drive help: https://www.quark.cn/documents/help/quark-drive
- Official Quark Drive Skill announcement: https://www.quark.cn/documents/quark-updates/brand-news/quark-drive-skill
- Quark documents a Skill that can connect to WorkBuddy and supported assistants after installation and authorization, and supports file search, save, backup and organization workflows.
- The reviewed official documentation does **not** establish a stable public third-party upload API/SDK for a standalone BuddyPool desktop application.
- Community reverse-engineered Cookie endpoints are excluded. BuddyPool must not collect browser cookies, scrape private endpoints, or pretend these are supported APIs.

## Delivery path

1. **First integration:** use the official Quark Drive Skill from the WorkBuddy environment for authorized save/read operations, after verifying its callable interface and limits in the actual WorkBuddy installation.
2. **Desktop background upload:** enable only if Quark publishes/documented authorizes a stable API or supported SDK suitable for third-party applications.
3. Until direct background upload is verified, provide an explicit Quark handoff/export workflow and label it accurately. Do not display "automatic backup complete" merely because a local archive was created.
4. Re-check official Quark developer documentation before enabling an adapter.

## Backup package format

Create immutable, versioned packages:
- `manifest.json`: format version, BuddyPool version, source WorkBuddy schema/version, pseudonymous account label, dataset/session identifiers, snapshot time, file inventory, sizes, SHA-256 hashes and parent snapshot ID.
- `data/`: selected conversation/session exports, preserving source bytes where possible.
- `attachments/`: only attachments referenced by selected conversations.
- Exclude passwords, refresh tokens, OAuth client secrets, browser profiles, private keys, credential-owner snapshots and unrelated machine files.

Encrypt the package before it leaves the device. Authenticate the manifest and verify every file hash after restore. Mark a backup verified only after the remote object is confirmed by read-back/hash verification or an equally strong provider integrity receipt.

## Backup state model

- Not connected
- Authorization required
- Ready
- Packaging
- Uploading
- Verifying
- Backup verified
- Paused
- Failed
- Unsupported API
- Quota exceeded

Show the exact last verified snapshot time and package ID. A successful local export or upload request alone is not a verified remote backup.

## Safety

- Store any future provider authorization in the OS credential store, never in archives, logs, SQLite plaintext or Git.
- User must explicitly opt in to backup and choose which accounts/projects are included.
- Never delete remote versions automatically during retry or conflict handling.
- Retention and deletion are explicit user settings.
- Do not back up WorkBuddy authentication tokens or Shift credential-owner state as ordinary conversation data.

## Acceptance criteria

- Quark is the only netdisk destination exposed in BuddyPool's product UI for this phase.
- Interrupted package creation/upload resumes without corrupting or duplicating snapshot versions, within the capabilities of the supported Quark interface.
- Restore verifies every file hash before applying any data.
- A verified remote copy remains retrievable after the local PC is shut down.
- If Quark's official Skill/API cannot perform a requested background operation, BuddyPool reports the limitation and offers an explicit export/handoff rather than claiming success.
