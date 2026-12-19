# Baidu Netdisk adapter — implementation lane

Status: official MCP integration is identified; general-purpose file download is not yet verified.

## Verified integration facts

- Official Open Platform: https://yun.baidu.com/open/platform
- Official MCP implementation: https://github.com/baidu-netdisk/mcp
- The published MCP tool list includes file listing, metadata, folder creation, file management, upload, URL/text upload, search and quota.
- Local-file upload is exposed through MCP stdio because the server must read a local file.
- The README states that formal use currently requires enterprise developer registration/authentication; included personal developer credentials are test-only and may change.
- An authorized user's access token operates on that user's own Netdisk.

## Capability gate (do not overstate)

| Capability | Current state | Evidence / next gate |
|---|---|---|
| OAuth / user authorization | approval_required | Confirm app registration and user's OAuth flow |
| List / search / metadata | documented, runtime unverified | Discover tools from the pinned official MCP version |
| Create folder / management | documented, runtime unverified | Discover exact schemas and test in user's account |
| Upload local archive | documented via stdio, runtime unverified | Test upload + metadata/read-back |
| General file download | not_verified | Published MCP tool list does not expose a general download tool; find a documented official download API before implementation |
| WorkBuddy Cloud Computer download | not_verified | Requires a cloud-compatible official download operation |
| Durable cross-task persistence | not_verified | Separate WorkBuddy artifact/storage read-after-write test |

`download_file` is a desired provider interface, not a claim that the official MCP server currently implements it. The provider must report `metadata_only` if it can list files but cannot return file bytes.

## Fastest safe implementation path

1. Build a Rust-side MCP stdio client/adapter around the official baidu-netdisk/mcp server; do not reverse-engineer private HTTP endpoints.
2. Launch the official server as a child process with a controlled working directory and minimal environment.
3. Negotiate MCP initialization and discover tools at runtime; do not hard-code unverified tool schemas.
4. Use the user's own OAuth authorization. Never ship demo AK/SK or copy developer credentials.
5. Implement only capabilities actually discovered and tested: folder ensure, upload, list, metadata and quota.
6. Keep download disabled until a documented official operation returning file bytes is identified and tested.
7. Persist only opaque account identity and provider file IDs in BuddyPool metadata. Store OAuth tokens in the OS credential store.
8. Mark the adapter official_api_available only after app approval and a real user authorization test.

## Adapter capability contract

- create_folder
- upload_local_file_stdio
- list_files
- get_file_metadata
- get_quota
- download_stream: optional until an official documented implementation is verified
- delete_file: disabled for backup objects in v1

Do not route large local files through an invented SSE upload call.

## Failure handling

- OAuth expired/revoked: pause provider queue; ask user to reauthorize.
- App not approved: expose export/manual upload and mark provider approval_required.
- MCP process exit: preserve job cursor and restart with bounded backoff.
- Unknown tool schema/version: fail closed and show adapter compatibility error.
- Upload succeeded but metadata/read-back unavailable: state uploaded_unverified, not verified.
- Listing works but file bytes cannot be retrieved: state metadata_only, not download_ready.

## Security

- Never log MCP initialization env, OAuth tokens, authorization codes or file contents.
- Restrict MCP child process environment and filesystem access.
- Do not ingest browser cookies or scrape the Baidu web client.
- Do not enable deletion/overwrite for immutable backup paths.
- Pin and audit the official MCP release/license before packaging it.
