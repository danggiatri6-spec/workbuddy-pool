# Quark Drive adapter — implementation lane

Status: official Skill route verified; platform support limitation is now explicit.

## Verified official route

- Official Skill repository: https://github.com/quark-clouddrive/quarkclouddrive_offical
- Official help: https://www.quark.cn/documents/help/quark-drive-skill
- Install command documented by Quark:
  `npx skills add https://github.com/quark-clouddrive/quarkclouddrive_offical/skills --skill quarkclouddrive`
- First use installs the Quark CLI and guides the user through OAuth authorization.
- Official docs list storage, download, backup, share, folder creation, file search and organization.
- The official Skill README currently lists native Windows as unsupported; Windows use is via WSL (macOS/Linux supported).
- Quark documents OAuth 2.0 authorization and says it does not expose a delete command in the Skill.

## Fastest safe integration

Phase A — supported WorkBuddy Skill:
1. Detect whether the Quark Skill is installed in the WorkBuddy environment.
2. Guide the user through the official install/authorization flow; never collect password, OAuth code or token in BuddyPool UI.
3. Submit a deterministic save request for a single encrypted `.bpool` package to a dedicated folder.
4. Require a follow-up list/metadata/read operation to verify the saved package and expected size/hash where available.
5. Keep Quark status separate from Baidu status.

Phase B — local BuddyPool desktop:
- macOS/Linux: evaluate invoking the official Quark CLI only after auditing its command interface and auth storage.
- Windows: do not claim native CLI integration while official docs mark it unsupported; WSL bridge is an optional, separately tested path.
- Do not use reverse-engineered Cookie APIs or private web endpoints.
- If Skill/CLI cannot provide a deterministic file upload + verification operation, show export/manual upload and mark automation unavailable.

## Adapter capability contract

- `authorize_via_official_skill`
- `save_archive`
- `list_archive`
- `read_archive_metadata`
- `download_archive`
- `verify_archive` (only if official operations expose enough data)
- `delete_archive`: unavailable in v1; Quark Skill README says it has no delete command.

## User-visible states

`not_installed`, `authorization_required`, `ready`, `uploading`, `uploaded_unverified`, `verified`, `unsupported_platform`, `cli_unavailable`, `failed`.

Do not label a Quark upload as background automatic backup unless the tested official path can be invoked by BuddyPool without a human prompt and can confirm durable remote state.
