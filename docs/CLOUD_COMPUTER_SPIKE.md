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

## Detailed test protocol

Use [CLOUD_TRANSFER_ACCEPTANCE_TEST.md](CLOUD_TRANSFER_ACCEPTANCE_TEST.md). It defines Quark-first cloud download, local-PC-off verification, hash checking, cross-task persistence/read-back, Baidu's separate download API gate, evidence recording and explicit capability states.

## Spike checklist

1. Create a minimal harmless archive containing a text file and manifest.
2. Upload to Quark through the official Skill and verify the operation.
3. Shut down the local PC and start a new WorkBuddy Cloud Computer task.
4. In the cloud task, list and download the archive; record whether the file bytes are readable and where they are stored.
5. Persist the verified archive using a documented cloud artifact/durable-storage operation.
6. Test a second cloud task/device and verify read-back without contacting the local PC.
7. Record supported file sizes, timeouts, quota, authorization refresh, retry behavior, and whether connectors can be enabled in cloud.
8. Run a separate Baidu test only after identifying a documented official file-download operation available in a cloud-compatible runtime.
9. If cloud task cannot access a destination, use a narrowly scoped BuddyPool cloud relay only if user approves; otherwise retain the archive in the destination and provide a user-triggered retrieval workflow.

## Acceptance

- PC can be shut down after verified upload.
- A new WorkBuddy Cloud Computer task on another device can list, download and hash-check the archive.
- A second task/device can retrieve the persisted copy; a temporary task directory alone does not pass persistence.
- No private WorkBuddy endpoints, cookies or undocumented shared mounts.
- Archive retrieval is explicitly distinguished from importing history into WorkBuddy's native conversation list.
