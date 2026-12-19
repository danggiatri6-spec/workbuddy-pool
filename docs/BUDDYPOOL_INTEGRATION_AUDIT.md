# BuddyPool integration audit — first pass

Date: 2026-12-19

## Verified facts

- The pinned WorkBuddy Shift v0.10.8 source is present under `vendor/workbuddy-shift/`.
- The import commit is `24c1881205852e0b6b3412a027af5150668638f7`; its Git subtree metadata records upstream split `8965f97f41f191f0d7a8f70388452fe789682ac9`.
- GitHub Actions import run `50435873668` completed with conclusion `success`; all import job steps succeeded.
- The nested Cargo workspace declares six members and resolver 2. Its package metadata declares Rust 2021 and MSRV 1.95.
- The nested package uses pnpm 12.21.0 and Node >=20.19.
- Root BuddyPool currently has its own `backend/`, `docs/`, `tests/` and `vendor/` trees. The Python backend README explicitly describes its parsers as structural/diagnostic, not a production WorkBuddy conversation parser.
- No root Cargo workspace exists; Cargo commands must be run from `vendor/workbuddy-shift/`, not repository root.

## High-priority risks

### P0 — release identity and update channel

The Tauri config still names the app WorkBuddy Shift, retains identifier `app.workbuddyshift.desktop`, and points the updater to the upstream Shift GitHub releases. The Rust desktop app registers the updater plugin and runs periodic update checks. The package build scripts also reference the upstream user-data/key directory and a development signing password.

**Decision:** do not build or distribute a BuddyPool installer until identity, updater behavior and signing are isolated. Do not reuse upstream signing keys or updater endpoints.

### P0 — upstream release workflow isolation

The imported `.github/workflows/build.yml` is nested under `vendor/workbuddy-shift/.github/`; GitHub Actions only discovers workflows under the repository-root `.github/workflows/`. It is inert in this location. Keep it inert. Do not copy its npm publish / release steps into root workflows without rewriting every destination, secret and permission.

### P1 — CI baseline

The upstream test workflow is available at `vendor/workbuddy-shift/.github/workflows/test.yml`, but it is not active as a BuddyPool workflow. Add a root workflow that checks out BuddyPool, sets up pnpm/Node/Rust, then runs the upstream-defined checks with working-directory `vendor/workbuddy-shift`. The root workflow must use read-only permissions and must not publish artifacts.

Suggested initial checks:
- `pnpm install --frozen-lockfile`
- `pnpm run typecheck`
- `pnpm run build`
- `pnpm test`
- `cargo fmt --all -- --check`
- `cargo test -p wb-shift-core -- --test-threads=1`
- `cargo test -p companion-core -p companion-runtime`
- then expand to the full upstream matrix including server, desktop and platform-specific Clippy after dependencies are provisioned.

The upstream workflow contains additional contract scripts and platform-specific setup; mirror those only after checking all referenced paths and toolchain assumptions.

### P1 — source boundaries

Keep BuddyPool product code outside the vendored subtree where practical. Avoid editing upstream files until a change is required for BuddyPool behavior. When an upstream file must change, record the reason and retain a clean diff against the pinned source.

### P1 — cloud-computer synchronization

The user's requirement is that chat/session data remain available when the personal PC is offline, and can be retrieved on the official WorkBuddy cloud computer. This requires a durable cloud data plane and a cloud-computer-side pull/apply path; merely syncing to a local folder or a browser session is insufficient. The current imported Shift source does not itself prove that this end-to-end path exists.

## Recommended development sequence

1. Establish read-only BuddyPool CI for the vendored source.
2. Get a reproducible green baseline before feature changes.
3. Create BuddyPool-specific desktop identity and disable all upstream update/release destinations until BuddyPool's own updater is ready.
4. Run a compatibility spike for WorkBuddy cloud-computer file access and supported session import paths.
5. Implement cloud manifests, encrypted object storage, resumable transfers, checkpoints and conflict reporting.
6. Add Baidu and Quark providers behind a common storage interface, only through verified supported APIs/workflows.

## Validation ledger

| Item | Status |
|---|---|
| Pinned Shift source import | Passed |
| Git subtree metadata | Passed |
| Six Cargo members and license files | Passed |
| Import Actions run | Passed |
| Rust build/tests in BuddyPool | Not run |
| Frontend typecheck/build/tests | Not run |
| Tauri desktop build | Not run |
| BuddyPool app identity/updater | Blocked |
| Cloud-computer end-to-end sync | Not implemented |
