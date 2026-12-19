# Controlled WorkBuddy Shift source import

## Pinned source

- Repository: https://github.com/magicapple123/workbuddy-shift
- Commit: `8965f97f41f191f0d7a8f70388452fe789682ac9`
- Destination: `vendor/workbuddy-shift/`
- Import mechanism: Git subtree, retaining upstream commit ancestry.

## How to run

**GitHub constraint:** a `workflow_dispatch` workflow must exist on the repository's default branch before it appears as manually runnable in the Actions UI. This PR targets `integration/shift-baseline`, which is not the default branch (`main`), so merging this PR into the integration branch alone does not make the workflow dispatchable.

1. First merge or otherwise publish this workflow file to the repository default branch (`main`) through a reviewed change. Do not copy unrelated integration-branch files into `main`.
2. Open **Actions → Import pinned WorkBuddy Shift baseline → Run workflow** on the default branch.
3. Select `integration/shift-baseline` as the target branch.
4. Enter the exact confirmation string `IMPORT_SHIFT_8965F97`.
5. Inspect the generated subtree merge commit and verify the source pin.

The workflow only allows the integration branch or its own work branch. It refuses to overwrite an existing vendor directory, fetches the exact pinned commit, verifies the fetched SHA, checks all six Cargo workspace members, and checks the upstream LICENSE and NOTICE files before pushing.

## Important boundary

This is a source import, not a productized release. The imported Shift build identity, updater endpoints/public key, package metadata and signing scripts must be reviewed and changed in a separate BuddyPool productization commit before any distributable build. Never copy upstream private signing keys or secrets.

After import, run the pinned workspace's Rust formatting/tests, frontend typecheck/tests, clippy and desktop build in BuddyPool CI. A successful import workflow does not mean those checks passed.

The existing Python diagnostic/prototype code remains non-authoritative. New production session and account behavior must be built against the Shift-derived Rust workspace.
