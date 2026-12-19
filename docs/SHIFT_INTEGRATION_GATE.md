# WorkBuddy Shift Integration Gate

Status: **source audit complete enough to begin a controlled baseline import; build validation remains pending.**

## Pinned upstream

- Repository: https://github.com/magicapple123/workbuddy-shift
- Commit: `8965f97f41f191f0d7a8f70388452fe789682ac9`
- Version: `0.10.8`
- License: MIT
- Workspace: Rust 2021, declared MSRV 1.95, pnpm 12.21.0, Node >=20.19
- Branch for this work: `integration/shift-baseline`

The pin is deliberate. Do not silently follow upstream `main`; upgrades must be reviewed as explicit upstream revisions.

## Architecture confirmed

The Cargo workspace has six members:

- `crates/wb-shift-core`
- `crates/wb-shift-server`
- `crates/companion-core`
- `crates/companion-runtime`
- `crates/companion-desktop`
- `src-tauri`

The root React/Vite app lives in `src/`; the companion UI is a separate pnpm workspace member in `companion-ui/`. The root scripts cover frontend build, desktop build, typecheck, lint and Vitest. The upstream CI workflow is `.github/workflows/test.yml` and runs Rust core/companion tests, frontend tests, contract checks, formatting and clippy across platform-specific jobs.

The same core crates are used by desktop and server hosts. Any BuddyPool customization must preserve this shared-core boundary rather than introducing desktop-only assumptions into core logic.

## Modules already reviewed

- Session linking: group membership, pair baselines, operation records, normalized JSONL digests, ordered-prefix fast-forward and conflict decisions.
- Switch execution: lifecycle orchestration for account switching and session copy/sync.
- Credential handoff: snapshots account/auth subtrees without inventing or replaying refresh tokens; restore is gated by identity and credential state, with OAuth fallback.
- Credential owner store: renewal ownership/generation, inflight records, cross-process locking and fail-closed reads.

BuddyPool's existing Python sync engine and inspection utilities remain diagnostic/prototype code. They are not a second production implementation of Shift's Rust session engine.

## Licensing and attribution gate

Keep the upstream MIT license and copyright notices. Keep `NOTICE`, including attribution to `workbuddy-switch` and `agent-companion`. Preserve the Companion MIT license copies for the derived Companion crates/UI. Do not collapse these into a single generic BuddyPool notice.

The Shift README identifies the product as an independent derivative of workbuddy-switch and states that its data/update channel is incompatible with the original. BuddyPool must not claim compatibility or data portability without separate tests.

## Product identity and release blockers

The upstream configuration is not safe to ship unchanged as BuddyPool:

1. `src-tauri/tauri.conf.json` still declares productName `WorkBuddy Shift`, identifier `app.workbuddyshift.desktop`, Shift release updater endpoints and Shift's updater public key.
2. Root `package.json` names the package `workbuddy-shift-desktop`. Desktop build scripts read a key from `$HOME/.workbuddy-shift/workbuddy-shift-updater.key` and include a development signing password in the command. Do not reuse this release-signing path or password for BuddyPool.
3. Before any release build, create BuddyPool-specific application identity, updater infrastructure and signing-key handling. Never commit private signing keys or passwords.
4. Review all workflows and scripts for upstream release destinations, secrets, artifact names, package IDs, telemetry, and environment assumptions before enabling publishing.

## Build and validation status

This is a static source/configuration audit. No full clone, dependency installation, local build, or test execution has been performed in this environment. Upstream CI workflow definitions were inspected, but that is not evidence that this pinned commit currently passes CI. BuddyPool must run the checks itself after the source baseline is imported.

## Controlled import sequence

1. Import the pinned Shift source into this integration branch while preserving Git history where practical and retaining all license/NOTICE files.
2. Keep BuddyPool-specific audit documents and product notes under `docs/buddypool/` (or another clearly separated namespace); do not mix diagnostic Python scaffolding into Shift's runtime.
3. Change product identity and release configuration before creating distributable artifacts.
4. Re-run upstream tests/build checks in BuddyPool CI and record actual results.
5. Only after the imported baseline is reproducible, add product-specific features in small commits.

## Explicitly not done

- No upstream source files have yet been copied into this repository.
- No release identity, signing keys, updater endpoints or package names have been changed.
- No claim is made that the imported code has been built or tested.
