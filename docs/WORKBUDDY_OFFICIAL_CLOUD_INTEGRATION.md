# WorkBuddy Official Cloud Computer + Cloud Drive Integration

Status: official documentation reviewed; integration contract is defined, but the user's developer-app approval and cloud-drive write path still require validation.

## Product decision

BuddyPool targets the **official WorkBuddy Cloud Computer** and the user's **official WorkBuddy cloud drive / Tencent Netdisk**, not a separately rented Windows VM.

The goal is to make local WorkBuddy chat/session material available to cloud tasks and retain a durable copy in the user's WorkBuddy cloud storage. The local PC is an upload source only; it is not a required always-on relay.

## Official capabilities verified from WorkBuddy documentation

1. **Cloud Computer (Beta):** WorkBuddy has two task locations, Cloud Computer and This Computer. Cloud tasks run in the cloud and can be shared across devices. Cloud Computer is currently Beta and may not have full parity with local tasks.
2. **Cloud-compatible connectors:** WorkBuddy's cloud-computer documentation says only connectors that support cloud use are shown in Cloud Computer. WorkBuddy's connector documentation lists Tencent Netdisk and says connectors can perform file management, including access to cloud files and uploading attachments, after user authorization.
3. **Library:** WorkBuddy Library supports upload of local files and folders, personal/team file storage, and adding stored materials into task context.
4. **Open Platform:** OAuth 2.1 third-party authorization and Open APIs exist for user profile, local assistant, cloud tasks, ACP communication, and cloud-session artifacts.
5. **Cloud task API:** third-party apps can create/list/query cloud tasks and communicate with them over ACP.
6. **Cloud task artifacts:** documented endpoints support listing and incremental retrieval of cloud-session plans, task lists, media and summaries.

Official references:
- Cloud Computer: https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Cloud-Computer
- Connector guide: https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Connector
- Library: https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Library
- Open API: https://open.workbuddy.cn/docs/openapi
- Connector platform details: https://cloud.tencent.com/document/product/1831/134525

## Critical distinction: archive sync vs native conversation import

The documented Open API currently exposes cloud task creation/query and session-artifact retrieval. It does **not** document a general API for importing an arbitrary local WorkBuddy conversation database/JSONL transcript as a native WorkBuddy cloud conversation, nor a documented general-purpose Tencent Netdisk upload API for third-party applications.

Therefore BuddyPool must not promise that local chat history can be merged into WorkBuddy's native cloud conversation list unless WorkBuddy confirms a supported import API.

The supported-first design is:
- Preserve complete local chat history as a versioned BuddyPool archive (original JSONL and related safe project assets, with a searchable manifest/index).
- Store that archive in the user's WorkBuddy cloud drive / Library when the supported upload route is available.
- Make the archive retrievable by WorkBuddy Cloud Computer tasks through a cloud-capable BuddyPool connector/skill or a supported file reference.
- Let the user ask a cloud task to search, summarize, quote or continue work using the archived context. The source archive remains intact and attributable to its original account/session.
- Keep native WorkBuddy cloud tasks and imported historical archives clearly distinguished in UI.

## Target architecture

### A. Local BuddyPool desktop (Shift-derived)
- Read only user-selected WorkBuddy account/session datasets.
- Produce consistent snapshots for SQLite/WAL, JSONL and related project files.
- Exclude credentials, refresh tokens, browser profiles, private keys and unrelated machine secrets.
- Build a manifest with source account/session IDs, timestamps, schema/app version, hashes, file sizes and incremental cursor.
- Upload resumable encrypted archive packages to BuddyPool's temporary staging endpoint or directly through a verified official upload API.
- Do not report sync complete until destination confirms the package and manifest are durable.

### B. Official WorkBuddy cloud-drive destination
Preferred order:
1. A documented WorkBuddy/Tencent Netdisk API with OAuth and file write permissions, if available to third-party apps.
2. A supported WorkBuddy connector workflow that can upload the BuddyPool archive into the user's own cloud drive/Library after explicit authorization.
3. If neither path can be automated, use a user-visible manual upload/export fallback; do not use undocumented private endpoints or scrape session cookies.

Store archive packages under a stable folder such as `BuddyPool/<account-label>/<year-month>/`, with manifest and versioned package names. Do not expose access tokens in filenames or metadata.

### C. WorkBuddy Cloud Computer retrieval
- Register BuddyPool as a WorkBuddy cloud-compatible connector/skill if the Open Platform supports the needed capability and review.
- Expose narrowly scoped operations: list archive sets, search conversation metadata, fetch a selected session archive, fetch attachments, verify hash/version.
- A cloud task can use these tools to retrieve only the selected history it needs.
- Alternatively, if the official cloud drive/Library can be attached directly to a cloud task, let the task read the archived files from there.
- Keep access scoped to the user's authorized BuddyPool account and selected WorkBuddy account.
- Do not expose raw cloud-drive credentials or refresh tokens to the task prompt.

### D. Cloud task continuity
- Use official OAuth 2.1 and documented cloud-task APIs for creating/querying cloud tasks and ACP communication, subject to app registration and granted scopes.
- Cloud task IDs and ACP tokens are not local-chat import IDs. ACP tokens are short-lived and must be refreshed through the documented task query endpoint.
- A cloud task can reference archived history and continue work, but the archive does not become a native imported conversation unless WorkBuddy adds a supported import capability.

## Sync states

- Local changes pending
- Snapshot created
- Uploading to BuddyPool staging
- Archive verified
- Publishing to WorkBuddy cloud drive
- **WorkBuddy cloud drive safe** (destination confirms durable file)
- Cloud Computer connector available
- Cloud task can read archive
- Failed / permission required / unsupported API / quota exceeded / conflict

"Cloud drive safe" and "cloud task can read archive" are separate states. One must not imply the other.

## Security and data rules

- Explicit opt-in per WorkBuddy account and per dataset.
- Encrypt archives in transit and at rest; document recovery-key trade-offs.
- Separate chat archives from credentials and auth state. Do not upload Shift credential-owner snapshots.
- Apply least-privilege OAuth scopes and connector operations.
- Preserve original files; incremental sync uses immutable versions and hash verification.
- Never overwrite an archive silently. Deletions are tombstones until user confirms retention expiry.
- Provide pause, revoke, export and delete controls.
- Log metadata and sync outcomes only; never log message bodies or tokens.

## Validation spike before coding the official connector

1. Register or inspect a WorkBuddy Open Platform third-party app and verify OAuth approval requirements, scopes, review and production eligibility.
2. Verify whether a third-party app can obtain a documented Tencent Netdisk/WorkBuddy cloud-drive file upload API. The current Open API page does not list such an endpoint.
3. Verify whether custom connectors can be made available in Cloud Computer (Beta), and what transport/authentication model is supported.
4. Verify whether Cloud Computer can read files uploaded into the user's Library / cloud drive, and whether those files persist across cloud tasks.
5. Verify size limits, folder support, overwrite/version semantics, quotas, rate limits and delete behavior.
6. Test with a harmless sample archive first. Do not use private or real conversation data until authorization, scope and deletion behavior are clear.

## Acceptance criteria

- A local PC uploads a selected archive; after upload confirmation the PC can be shut down.
- The archive is visible in the user's official WorkBuddy cloud drive / Library.
- A WorkBuddy Cloud Computer task, from another device, can retrieve the archive and search selected conversations.
- Interrupted transfers resume and checksum verification catches corruption.
- Cloud drive storage and cloud-task retrieval have independent, truthful status indicators.
- No local account credentials or refresh tokens are included in archive packages.
- If the official platform does not expose the required file-write or cloud connector capability, BuddyPool reports the limitation and offers manual upload; it does not rely on undocumented APIs.

## Implementation sequence

1. Finish the official API/connector compatibility spike.
2. Define the portable BuddyPool archive format and local safe snapshot/export.
3. Implement resumable cloud staging and manifest/checkpoint service.
4. Implement the official WorkBuddy cloud-drive publication path once verified.
5. Implement the cloud-compatible BuddyPool connector/skill and cloud-task retrieval.
6. Add UI for archive search, cloud availability, version history, restore and revoke.
7. Add end-to-end tests using an authorized WorkBuddy test account.

## Explicitly out of scope until officially supported

- Writing directly into undocumented WorkBuddy internal conversation databases.
- Reusing WorkBuddy desktop cookies or reverse-engineering private upload endpoints.
- Claiming a JSONL archive is a native WorkBuddy cloud conversation.
- Copying account refresh tokens, OAuth secrets or Shift credential-owner state into cloud archives.
