# Cloud-drive to WorkBuddy Cloud Computer transfer design

## Objective

Move an already backed-up BuddyPool archive from the user's Baidu Netdisk or Quark Drive account directly into a selected WorkBuddy Cloud Computer task environment, without requiring the user's local PC to remain online.

This is a cloud-to-cloud retrieval workflow. The local PC is only needed for the initial archive creation/upload (unless the archive already exists in the drive).

## What is confirmed, and what is not

### WorkBuddy Cloud Computer

The official WorkBuddy Cloud Computer documentation says cloud tasks run remotely and can be shared across devices. Cloud tasks support cloud-usable skills and connectors; only connectors marked as cloud-supported are shown in the cloud task connector picker. Local skills can be uploaded for cloud use, but skills depending on a local runtime/package are not necessarily supported. Cloud task files do not have local filesystem paths; their available actions differ from local task files.

Therefore:
- The transfer must execute inside the cloud task, using a cloud-compatible connector/skill or an explicitly supported remote transfer service.
- Never assume a local Windows path (for example, `C:\\Users\\...`) is the destination.
- Never assume the cloud task's temporary working directory is durable storage. Persist completed imports as cloud task artifacts or another explicitly supported durable destination.

### Quark Drive

Quark's official Skill documentation explicitly lists WorkBuddy support and file search/download operations after authorization. This is the first provider to test end-to-end in a WorkBuddy cloud task. The official documentation also warns that actual Skill capabilities depend on the Agent platform and membership rights. Cloud-task execution compatibility is not yet proven.

### Baidu Netdisk

The official Baidu Netdisk MCP repository documents SSE access for cloud-side file listing, metadata, search and management. Its published MCP tool list does not expose a general-purpose file-download tool. The documented local-file upload tool is stdio-only. Do not infer download support from file search or metadata support. A separate official download API/connector path must be verified and approved before implementation.

## Target user experience

1. In BuddyPool, choose the provider (Quark or Baidu), authorize the user's own account, and select a verified archive manifest.
2. Choose the target WorkBuddy Cloud Computer task (or start a new cloud task) and a destination folder label.
3. The cloud task retrieves the archive directly from the drive. The local PC can be offline.
4. The receiver validates the manifest, archive ID, file count, byte count, SHA-256 hashes and schema version before exposing any files to the task.
5. The user sees transfer progress, per-file status, retry state, verification result and the final cloud artifact/reference.
6. The user can ask the cloud task to search and summarize the imported archive.

## Transfer architecture

```text
Baidu / Quark user drive
        |
        | provider-authorized cloud download
        v
WorkBuddy cloud task connector / Skill
        |
        | bounded stream to task staging area
        v
BuddyPool Cloud Import Receiver
        |
        | manifest + SHA-256 + path validation
        v
Verified staging directory
        |
        +--> cloud task artifact / durable cloud storage
        |
        +--> archive index for retrieval and summarization
```

The transfer receiver must run in the cloud task environment or be reachable from it through an authenticated, documented endpoint. It must not route the archive through the user's sleeping/offline PC.

## Provider capability contract

Define provider capabilities explicitly; do not treat all providers as equivalent:

- `list_files`
- `get_metadata`
- `download_stream` (required for cloud import)
- `download_to_path` (optional convenience when the provider CLI supports it)
- `resume_download` (optional; otherwise restart safely)
- `get_quota`
- `refresh_authorization`

A provider is eligible for the cloud-transfer flow only when `download_stream` or a verified cloud-side `download_to_path` is available in the actual WorkBuddy cloud task runtime.

Capability states:
- `available`: verified in WorkBuddy Cloud Computer.
- `local_only`: works only in local WorkBuddy.
- `metadata_only`: listing/search/metadata works, file bytes cannot be retrieved.
- `authorization_required`
- `unsupported`
- `not_verified`

## Archive transfer protocol

- Read the manifest first; do not recursively download an entire drive by default.
- Download only the selected archive object(s) and manifest.
- Stream with a bounded buffer; avoid loading large archives into memory.
- Write to a unique staging directory, never directly over an existing verified archive.
- Validate archive ID, schema version, expected file count/size, path traversal and SHA-256.
- Mark an archive `verified` only after every required check passes.
- On interruption, preserve a resumable transfer record when the provider supports byte ranges; otherwise restart the affected object.
- Use idempotency keys based on provider account ID + remote object ID/version + archive ID.
- Apply explicit conflict policy: reject, keep both, or replace only after user confirmation.
- Do not delete the source archive after download. Source deletion is out of scope.

## Destination semantics

The user selects a WorkBuddy Cloud Computer task, not a local disk path.

The receiver should expose a logical destination such as `buddypool/imports/<archive-id>/`. The concrete physical path is discovered at runtime and must be reported by the cloud receiver. If the task environment cannot persist arbitrary files, publish the verified archive as a supported cloud artifact or durable storage object and retain its reference. Never claim persistence until a read-after-write check succeeds.

## Acceptance test: local PC powered off

1. Upload a small fixture archive to the user's Quark Drive.
2. Shut down or disconnect the local PC.
3. Start a new WorkBuddy Cloud Computer task.
4. Authorize/use the Quark Skill in that cloud task.
5. Retrieve the archive into the cloud task staging area.
6. Verify SHA-256, manifest and file count.
7. Persist it as a cloud artifact or supported durable object.
8. Open a second cloud task/device and retrieve the persisted artifact/reference.
9. Confirm the imported archive can be searched and summarized.
10. Record actual limits, timeout, max size, retry behavior and whether authorization survives task recreation.

Repeat separately for Baidu only after a documented download mechanism is available.

## Important distinction: archive access vs native WorkBuddy history

A verified BuddyPool archive can be searched, summarized and used as context in a cloud task. That does not mean it has been imported into WorkBuddy's native conversation list. Native conversation-list import remains a separate capability and must not be promised without a documented WorkBuddy API.

## Security

- OAuth/user authorization only; no password, browser-cookie or private endpoint scraping.
- Keep provider tokens in the provider's supported credential store; never put tokens in manifests, logs, task prompts or archive files.
- Treat archive contents as untrusted input; do not execute scripts or macros during import.
- Validate every path and reject absolute paths, traversal, symlinks escaping the staging root and duplicate normalized paths.
- Encrypt archives at rest when the product's key-management design is available.
- Log object IDs, sizes, hashes and status, not conversation contents or credentials.

## Current implementation order

1. Prove Quark Skill download from a WorkBuddy Cloud Computer task.
2. Determine whether cloud task files can be persisted/read by a second task through supported artifact APIs.
3. Add the BuddyPool cloud import receiver and manifest verification.
4. Investigate a documented Baidu file-download endpoint or cloud-compatible connector.
5. Only then mark each provider's cloud transfer capability as available.
