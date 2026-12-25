# Cloud transfer acceptance test — Quark first, Baidu separately

Status: executable manual acceptance protocol. No provider is considered cloud-transfer-ready until a completed evidence record is attached.

## Test objective

Prove that an archive stored in the user's own cloud drive can be retrieved by a WorkBuddy Cloud Computer task while the user's local PC is shut down, verified, persisted, and read by a different cloud task/device.

## Preconditions

- A harmless test archive (text fixture + Archive v1 manifest); no real chat content is needed.
- User has authorized their own Quark account through the official Quark Skill.
- WorkBuddy Cloud Computer is available and the Quark Skill/connector is visible in that cloud task's integration list.
- A second cloud task or second device is available for the read-back test.
- Local PC can be shut down after the source archive upload is complete.

If the Quark integration is not visible inside Cloud Computer, record `not_available_in_cloud_task`. Do not silently substitute local WorkBuddy or a local CLI.

## Test A — Quark cloud download

1. Create a small archive with one text payload and a manifest containing its exact byte length and SHA-256.
2. Upload it to the user's Quark Drive using the official Quark integration.
3. Read back the remote file metadata and record the remote object identifier, size and modified/version marker if exposed.
4. Shut down or disconnect the local PC. Confirm no local BuddyPool process or local relay is running.
5. Start a new WorkBuddy Cloud Computer task.
6. Confirm the official Quark Skill is available in this cloud task and authorize it if required.
7. Ask the cloud task to list the exact test folder and download only the test archive.
8. Record the actual destination exposed by the cloud task. Do not assume a local PC path or undocumented shared mount.
9. Compute SHA-256 and byte length in the cloud task environment if supported. Compare them with the manifest.
10. Record whether the file can be opened/read by the cloud task, not merely whether the provider returned a successful download status.

### Test A pass criteria

- Download ran in the cloud task while the local PC was off.
- The bytes were available to the task.
- Size and SHA-256 match the manifest.
- No credentials appeared in prompts, logs or task output.

A provider-side success response without readable file bytes is not a pass.

## Test B — persistence across task/device

1. Record where the cloud task stored the downloaded bytes.
2. Publish/copy the verified archive using only a documented WorkBuddy cloud artifact or durable storage operation.
3. End the first task.
4. Start a second cloud task, preferably from another device/account session under the same user.
5. Retrieve the persisted artifact/reference.
6. Recompute SHA-256 and verify the manifest again.
7. Confirm the second task can read the payload.

### Test B pass criteria

- The second task can retrieve the exact verified bytes without contacting the local PC.
- A read-after-write check succeeds.
- The storage reference and retention behavior are documented.

If only the first task can access the temporary directory, Test A may pass but Test B fails. Do not describe the data as permanently transferred to the cloud computer.

## Test C — archive import safety

- Reject an archive whose manifest hash does not match the payload.
- Reject path traversal and absolute paths.
- Reject duplicate normalized paths.
- Do not execute scripts, macros or embedded programs.
- Keep the remote source archive unchanged.
- Do not import auth databases, refresh tokens, cookies or browser profiles.

## Baidu test gate

Do not start Baidu cloud transfer implementation based only on file listing/search support. First identify a documented official download operation that returns file bytes to a cloud-compatible runtime. Record:
- official API/MCP operation and documentation URL;
- whether it supports cloud/SSE execution;
- how the returned bytes are streamed or downloaded;
- authorization scope and expiration behavior;
- whether the operation is available to the user's developer account.

If the official integration exposes only list/search/metadata in the relevant runtime, mark Baidu as `metadata_only` and do not use private endpoints, cookie scraping or reverse-engineered APIs.

## Evidence record template

Copy and complete this table for every run.

| Field | Result |
|---|---|
| Date/time (UTC) | |
| WorkBuddy Cloud Computer task identifier | |
| Device used to start task | |
| Local PC confirmed off? | |
| Provider | Quark / Baidu |
| Official integration visible in cloud task? | |
| Authorization method | |
| Remote object identifier | |
| Remote size | |
| Download operation/result | |
| Cloud task destination type | temporary task directory / artifact / durable storage / other documented type |
| Downloaded byte count | |
| Expected SHA-256 | |
| Actual SHA-256 | |
| Manifest verification | pass / fail |
| Second task/device read-back | pass / fail / not tested |
| Retry/resume behavior | |
| Max tested file size | |
| Timeout / rate limit | |
| Credential exposure observed? | no / yes (details) |
| Final capability state | available / local_only / metadata_only / authorization_required / unsupported / not_verified |

## Capability states

- `available`: both cloud download and required persistence/read-back are proven.
- `download_only`: cloud task can read bytes, but persistence across tasks is not proven.
- `local_only`: works only in local WorkBuddy.
- `metadata_only`: list/search/metadata works, but bytes cannot be retrieved.
- `authorization_required`: integration exists but user authorization is incomplete.
- `unsupported`: documented platform/runtime incompatibility.
- `not_verified`: no valid evidence yet.

## Product rule

BuddyPool UI must show the provider capability state and test evidence. Never display "Cloud Computer sync complete" when the archive is merely present in a temporary task directory.

## Separation from native WorkBuddy history

Passing these tests proves archive retrieval and read-back only. It does not prove the archive can be inserted into WorkBuddy's native conversation list. Native history import remains a separate feature gate.
