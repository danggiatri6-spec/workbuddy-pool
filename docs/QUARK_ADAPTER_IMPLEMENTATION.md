# Quark Drive adapter — implementation lane

Status: official Skill documents WorkBuddy support and download operations; WorkBuddy Cloud Computer compatibility remains unverified.

## Verified official route

- Official Skill repository: https://github.com/quark-clouddrive/quarkclouddrive_offical
- Official help: https://www.quark.cn/documents/help/quark-drive-skill
- Install command documented by Quark:
  npx skills add https://github.com/quark-clouddrive/quarkclouddrive_offical/skills --skill quarkclouddrive
- First use installs the Quark CLI and guides the user through OAuth authorization.
- Official docs list storage, download, backup, share, folder creation, file search and organization.
- The official Skill README currently lists native Windows as unsupported; Windows use is via WSL (macOS/Linux supported).
- Quark documents OAuth 2.0 authorization and says it does not expose a delete command in the Skill.

## Capability gate (do not overstate)

| Capability | Current state | Evidence / next gate |
|---|---|---|
| Official Skill install | documented | Install in the target WorkBuddy runtime |
| OAuth authorization | documented, user action required | User authorizes their own Quark account |
| List / search / metadata | documented, runtime unverified | Test in local WorkBuddy and cloud task separately |
| File download | documented, runtime unverified | Download a harmless fixture and verify bytes/hash |
| Native Windows CLI | unsupported per current Skill README | Use WSL only as a separately tested local option |
| WorkBuddy Cloud Computer download | not_verified | Must prove Skill is available and downloads bytes inside cloud task |
| Durable cross-task persistence | not_verified | Must retrieve verified artifact from a second cloud task |

Official WorkBuddy support does not itself prove that the Skill is exposed in WorkBuddy Cloud Computer. Never promote the provider to cloud-ready without the cloud acceptance test.

## Fastest safe integration

Phase A — official WorkBuddy Skill:
1. Detect whether the Quark Skill is installed in the WorkBuddy environment.
2. Guide the user through official installation and authorization; never collect passwords, OAuth codes or tokens in BuddyPool UI.
3. Upload/download a deterministic harmless .bpool fixture to a dedicated folder.
4. Verify remote metadata, downloaded byte count and SHA-256 where the official operation permits.
5. Keep Quark status separate from Baidu status.

Phase B — local BuddyPool desktop:
- macOS/Linux: evaluate invoking the official Quark CLI only after auditing its command interface and auth storage.
- Windows: do not claim native CLI integration while official docs mark it unsupported; WSL bridge is an optional, separately tested path.
- Do not use reverse-engineered Cookie APIs or private web endpoints.
- If Skill/CLI cannot provide deterministic file operations and verification, show export/manual upload and mark automation unavailable.

## Adapter capability contract

- authorize_via_official_skill
- save_archive
- list_archive
- read_archive_metadata
- download_archive
- verify_archive (only if official operations expose enough data)
- delete_archive: unavailable in v1; Quark Skill README says it has no delete command.

## User-visible states

not_installed, authorization_required, ready, uploading, uploaded_unverified, verified, download_only, cloud_not_verified, unsupported_platform, cli_unavailable, failed.

Do not label a Quark upload as background automatic backup unless the tested official path can be invoked by BuddyPool without a human prompt and can confirm durable remote state. Do not label cloud transfer complete until a second cloud task can read back the verified archive.
