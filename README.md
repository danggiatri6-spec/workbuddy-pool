# WorkBuddy Pool

BuddyPool is a WorkBuddy multi-account and session-continuity product built on the **WorkBuddy Shift** codebase, with additional migration/recovery capabilities where verified gaps remain.

## Implementation baseline

- **Primary source:** [WorkBuddy Shift](https://github.com/magicapple123/workbuddy-shift), pinned for the initial integration audit at commit `8965f97f41f191f0d7a8f70388452fe789682ac9` (v0.10.8).
- **Secondary reference:** [workbuddy-account-migrate](https://github.com/xiaoliuzhuan666/workbuddy-account-migrate), consulted only for migration, export/import, backup, integrity verification and rollback gaps not already handled by Shift.
- **Historical reference:** [WorkBuddy Switch](https://github.com/changexbc/workbuddy-switch), used only to clarify inherited behavior where Shift's implementation is unclear.

BuddyPool should adapt Shift's working Rust/Tauri architecture rather than create a parallel account/session engine. The existing Python utilities in this repository are diagnostic prototypes, not production parsers or the authoritative sync engine.

See [the Shift integration gate](docs/SHIFT_INTEGRATION_GATE.md) for the pinned revision, architecture audit, licensing requirements, release blockers and validation status.

## Product direction

1. Multi-account profile and account/session isolation.
2. Safe account switching with session continuity.
3. Copy, migrate and link conversations with explicit copy-vs-move semantics.
4. Cross-device project/session export and import.
5. Incremental synchronization with checkpoints, deduplication, retries and conflict status.
6. Unified conversation search, source-account attribution and open-original-session routing.
7. Usage/credit statistics and quota/expiry reminders where reliable provider data is available.
8. Backup, restore, dry-run, conflict handling and rollback for local data operations.

## Safety and integration boundaries

- Treat local WorkBuddy data formats as versioned and potentially changing.
- Inspect, validate and back up data before modifying it; require explicit confirmation for destructive operations.
- Never store account passwords or access tokens in plaintext or logs.
- Verify supported authorization and API routes before cloud sync. Do not bypass login, security controls or provider restrictions.
- Clearly distinguish local data synchronization from provider-side conversation sync.
- Usage/credit aggregation is reporting only unless an official supported API explicitly provides transfer or pooling.
- Preserve upstream MIT notices and all NOTICE / Companion third-party attributions.
- Replace upstream product identity, updater endpoints and signing configuration before any BuddyPool release.

## Architecture direction

- **Desktop/core:** inherit Shift's Rust workspace and Tauri + React architecture.
- **Migration/recovery:** extend verified Shift flows; consult account-migrate for gaps.
- **Cloud sync / mobile:** defer until the local-first Shift-derived baseline builds and passes tests. Do not add a parallel backend prematurely.

## Current status

The `integration/shift-baseline` branch contains the pinned-source audit and integration gate. No Shift source files have been imported yet, and no local build/test has been claimed. The next gate is a controlled full-source baseline import with license history preserved, followed by BuddyPool-specific identity changes and reproducible CI.
