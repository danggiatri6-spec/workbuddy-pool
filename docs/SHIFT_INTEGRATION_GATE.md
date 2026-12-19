# WorkBuddy Shift Integration Gate

Status: **pinned source import complete; static integration audit in progress; BuddyPool build/test validation pending.**

## Pinned upstream and import record

- Repository: https://github.com/magicapple123/workbuddy-shift
- Commit: `8965f97f41f191f0d7a8f70388452fe789682ac9`
- Version: `0.10.8`
- License: MIT
- Imported branch: `integration/shift-baseline`
- Imported directory: `vendor/workbuddy-shift/`
- Import commit: `24c1881205852e0b6b3412a027af5150668638f7`
- Subtree split recorded in commit metadata: `8965f97f41f191f0d7a8f70388452fe789682ac9`

The pin is deliberate. Do not silently follow upstream `main`; upgrades must be reviewed as explicit upstream revisions.

## Architecture confirmed

The Cargo workspace has six members:

- `crates/wb-shift-core`
- `crates/wb-shift-server`
- `crates/companion-core`
- `crates/companion-runtime`
- `crates/companion-desktop`
- `src-tauri`

The root React/Vite app lives in `src/`; the companion UI is a separate pnpm workspace member in `companion-ui/`. The upstream test workflow defines Rust core/companion tests, frontend tests, contract checks, formatting and Clippy jobs. These are test definitions, not evidence that BuddyPool has run them.

The same core crates are used by desktop and server hosts. Any BuddyPool customization must preserve this shared-core boundary rather than introducing desktop-only assumptions into core logic.

## Modules and behaviors reviewed

- Session linking: group membership, pair baselines, operation records, normalized JSONL digests, ordered-prefix fast-forward and conflict decisions.
- Switch execution: lifecycle orchestration for account switching and session copy/sync.
- Credential handoff: snapshots account/auth subtrees without inventing or replaying refresh tokens; restore is gated by identity and credential state, with OAuth fallback.
- Credential owner store: renewal ownership/generation, inflight records, cross-process locking and fail-closed reads.

BuddyPool's existing Python sync engine and inspection utilities remain diagnostic/prototype code. They are not a second production implementation of Shift's Rust session engine.

## Licensing and attribution gate

Keep the upstream MIT license and copyright notices. Keep `NOTICE`, including attribution to `workbuddy-switch` and `agent-companion`. Preserve the Companion MIT license copies for the derived Companion crates/UI. Do not collapse these into a single generic BuddyPool notice.

The Shift README identifies the product as an independent derivative of workbuddy-switch and states that its data/update channel is incompatible with the original. BuddyPool must not claim compatibility or data portability without separate tests.

## Product identity and release blockers

The imported configuration is not safe to ship unchanged as BuddyPool:

1. `src-tauri/tauri.conf.json` still declares productName `WorkBuddy Shift`, identifier `app.workbuddyshift.desktop`, Shift release updater endpoints and the upstream updater public key.
2. Root `package.json` still identifies the package as `workbuddy-shift-desktop`. Its build scripts reference `$HOME/.workbuddy-shift/workbuddy-shift-updater.key` and embed a development signing password in the command.
3. The Tauri app registers the upstream updater plugin and starts periodic update checks. Changing only the JSON endpoints is insufficient; updater behavior and frontend update UI must be reviewed together.
4. The vendored `.github/workflows/build.yml` contains upstream npm publishing and GitHub Release logic. Because it is under `vendor/workbuddy-shift/.github/`, it is not an active repository workflow today; do not copy it into the root `.github/workflows/` unchanged.
5. Before any release build, create BuddyPool-specific application identity, updater infrastructure and signing-key handling. Never commit private signing keys or passwords.

## Build and validation status

The GitHub import workflow completed successfully and its job steps (checkout, pinned source import, workspace/license verification, push) all report success. The subtree commit has the expected upstream split and parent records.

No full dependency install, local build, Rust test, frontend test, or desktop package build has been performed in this environment. No passing build/test claim is made. Run BuddyPool-owned CI against this branch and record the actual job results before product feature work is merged.

## Next gates

1. Add a root BuddyPool CI workflow that runs the vendored Shift checks from `vendor/workbuddy-shift/` without activating upstream publishing workflows.
2. Run the test workflow and resolve actual compile/test failures, if any.
3. Isolate app identity, updater checks, signing and package names before creating distributable artifacts.
4. Verify the cloud-computer compatibility spike and provider boundaries.
5. Add BuddyPool-specific features in small, independently testable commits.

## Explicitly not done

- No BuddyPool desktop release has been built.
- No BuddyPool-specific updater endpoint or signing key has been created.
- No cloud-computer sync runtime has been implemented.
- No claim is made that the imported code has been built or tested.
