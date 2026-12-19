# WorkBuddy Cloud Computer compatibility spike

Status: required before promising cloud-side automatic retrieval.

## Goal

After a local BuddyPool backup is verified in Baidu or Quark, a WorkBuddy Cloud Computer task should be able to retrieve the archive while the user's personal PC is off.

## Facts and constraints

- WorkBuddy Cloud Computer is a cloud task execution location, not a general-purpose always-on server contract.
- WorkBuddy documents cloud-compatible connectors and Skills; only cloud-supported integrations are available inside Cloud Computer.
- Quark's official Skill is supported in WorkBuddy, but its actual availability in Cloud Computer must be tested; do not assume all Skills work in cloud.
- A local-only Quark CLI install on Windows/WSL does not automatically exist inside the provider's Cloud Computer.
- WorkBuddy Open APIs expose cloud task lifecycle and task artifacts, but this is not equivalent to an arbitrary file-system write API or native historical conversation import.

## Spike checklist

1. Create a minimal harmless archive containing a text file and manifest.
2. Upload to Baidu through the official MCP OAuth flow and verify read-back.
3. Upload to Quark through the official Skill and verify that the operation works from a WorkBuddy Cloud Computer task, not only local WorkBuddy.
4. In a cloud task, list and download the archive; record whether it persists across task restarts.
5. Test a second device and verify that no local PC relay is contacted.
6. Record supported file sizes, timeouts, quota, authorization refresh, and whether connectors can be enabled in cloud.
7. If cloud task cannot access a destination, use a narrowly scoped BuddyPool cloud relay only if user approves; otherwise retain the archive in the destination and provide a user-triggered retrieval workflow.

## Acceptance

- PC can be shut down after verified upload.
- A new WorkBuddy Cloud Computer task on another device can list, download and hash-check the archive.
- No private WorkBuddy endpoints, cookies or undocumented shared mounts.
- Archive retrieval is explicitly distinguished from importing history into WorkBuddy's native conversation list.
