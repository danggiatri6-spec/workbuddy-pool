# Baidu Netdisk adapter — implementation lane

Status: implementation plan updated from the current official Baidu Open Platform and official Baidu Netdisk MCP repository.

## Verified integration facts

- Official Open Platform: https://yun.baidu.com/open/platform
- Official MCP implementation: https://github.com/baidu-netdisk/mcp
- Official MCP README lists file listing, metadata, folder creation, file management, upload, URL/text upload, search and quota.
- Local-file upload is currently exposed through the MCP stdio transport because the server must read a local file.
- The README states that formal use currently requires enterprise developer registration/authentication; the included personal developer credentials are test-only and may change.
- Baidu's help center confirms that an authorized user's access token uploads to that user's own Netdisk.

## Fastest safe implementation path

1. Build a Rust-side MCP stdio client/adapter around the official `baidu-netdisk/mcp` server, rather than reverse-engineering private HTTP endpoints.
2. The adapter launches the official server as a child process with a controlled working directory and minimal environment.
3. Negotiate MCP initialization and discover tools at runtime; do not hard-code unverified tool schemas.
4. Use the user's own OAuth authorization. Never ship demo AK/SK or copy the developer's credentials.
5. Start with folder ensure, upload, list, metadata, quota and download/read-back.
6. Persist only opaque account identity and provider file IDs in BuddyPool metadata. Store OAuth tokens in the OS credential store.
7. Gate the adapter as `official_api_available` only after app approval and a real user authorization test.

## Adapter capability contract

- `create_folder`
- `upload_local_file_stdio`
- `list_files`
- `get_file_metadata`
- `get_quota`
- `download_file`
- `delete_file` must remain disabled for backup objects in v1.

The official MCP README currently documents upload over stdio, not a general remote HTTP upload endpoint. Therefore do not route large local files through an invented SSE upload call.

## Failure handling

- OAuth expired/revoked: pause provider queue; ask user to reauthorize.
- App not approved: expose export/manual upload and mark provider `approval_required`.
- MCP process exit: preserve job cursor and restart with bounded backoff.
- Unknown tool schema/version: fail closed and show adapter compatibility error.
- Upload succeeded but metadata/read-back unavailable: state `uploaded_unverified`, not `verified`.

## Security

- Never log MCP initialization env, OAuth tokens, authorization codes or file contents.
- Restrict MCP child process environment and filesystem access.
- Do not ingest browser cookies or scrape the Baidu web client.
- Do not enable deletion/overwrite for immutable backup paths.
- Pin and audit the official MCP release/license before packaging it.
