# Snapshot package verification and staging

Status: local manifest/chunk verification and staging are implemented with tests.
This does not download from Quark or apply staged files into a WorkBuddy profile.

## Package layout

```
snapshot/
  manifest.json
  chunks/
    <first-two-sha256-hex>/
      <full-sha256>
```

Manifest version 1 contains a snapshot ID, an opaque account namespace, and a
list of relative destination paths with SHA-256 and byte size. The namespace
identifies the **source/owner account backup namespace**. It must match the
selected source backup binding, not the currently active WorkBuddy login. Any
registered account may read and inspect this package; destination restore access
is a separate decision.

## Safety behavior

- Reject unsupported manifest versions, malformed hashes, duplicate paths,
  absolute paths, traversal paths, reserved filesystem paths and symlinked chunks.
- Enforce configurable file-count and total-byte limits.
- Verify every content-addressed chunk's exact byte count and SHA-256.
- Stage into a new temporary directory and atomically publish it to a destination
  that must not already exist; never overwrite a live WorkBuddy profile.
- Recheck hashes while copying to detect a chunk changing after initial validation.

The next integration step is for an authorized Quark adapter to download the
manifest and chunks into a temporary package directory, then invoke this verifier.
A separate cloud-computer agent must back up and apply the verified staging
directory only after confirming the target profile and WorkBuddy version.


## Shared-pool semantics

The account namespace is provenance and storage organization, not a confidentiality boundary between registered WorkBuddy accounts. Shared-pool discovery may expose packages from all registered owners. Every manifest must retain its source owner so the UI can show where a conversation originated. Do not silently rewrite the owner when a package is copied or restored. Cross-account copy/merge and destructive operations require a separately authorized destination and explicit dry-run/rollback.
