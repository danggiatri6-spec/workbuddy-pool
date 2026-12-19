# WorkBuddy Pool

BuddyPool is a WorkBuddy multi-account and session-continuity product built on the **WorkBuddy Shift** codebase, with additional migration/recovery capabilities where verified gaps remain.

## Implementation baseline

- **Primary source:** [WorkBuddy Shift](https://github.com/magicapple123/workbuddy-shift), imported into `vendor/workbuddy-shift/` from pinned commit `8965f97f41f191f0d7a8f70388452fe789682ac9` (v0.10.8).
- **Secondary reference:** [workbuddy-account-migrate](https://github.com/xiaoliuzhuan666/workbuddy-account-migrate), consulted only for migration, export/import, backup, integrity verification and rollback gaps not already handled by Shift.
- **Historical reference:** [WorkBuddy Switch](https://github.com/changexbc/workbuddy-switch), used only to clarify inherited behavior where Shift's implementation is unclear.

BuddyPool adapts Shift's Rust/Tauri architecture rather than creating a parallel account/session engine. Existing Python utilities are diagnostic prototypes, not production parsers or the authoritative sync engine.

See [the Shift integration gate](docs/SHIFT_INTEGRATION_GATE.md) and [the current integration audit](docs/BUDDYPOOL_INTEGRATION_AUDIT.md) for architecture, licensing, blockers and validation status.

## Product direction

1. Independent WorkBuddy account identities over a shared conversation/data pool; account ownership metadata is retained for attribution, not used as a cross-account read barrier.
2. Safe account switching with session continuity.
3. Copy, migrate and link conversations with explicit copy-vs-move semantics.
4. Cross-device project/session export and import.
5. Cloud durability: sync selected chat/session data to BuddyPool cloud storage, then retrieve it on a WorkBuddy cloud computer without requiring the user's personal PC to stay online.
6. Incremental synchronization with checkpoints, deduplication, retries and conflict status.
7. Unified conversation search, source-account attribution and open-original-session routing.
8. Usage/credit statistics and quota/expiry reminders where reliable provider data is available.
9. Backup, restore, dry-run, conflict handling and rollback for local data operations.

See [Cloud Computer Sync](docs/CLOUD_COMPUTER_SYNC.md), [Official WorkBuddy Cloud Integration](docs/WORKBUDDY_OFFICIAL_CLOUD_INTEGRATION.md), [Quark Drive Backup](docs/BAIDU_QUARK_BACKUP.md), and [Incremental Conversation Backup](docs/SESSION_INCREMENTAL_BACKUP.md). Quark Drive is the only netdisk destination in the current phase; official Skill handoff is preferred, and direct background upload remains gated on a documented supported API/SDK.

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
- **Cloud data plane:** encrypted object storage plus transactional metadata, manifests, durable device cursors and resumable/idempotent transfers. All registered WorkBuddy accounts can discover shared session metadata and encrypted-payload references; each record retains its source `owner_account_id` for attribution and restore routing. Production encrypted blob retrieval and full-text conversation search are still pending. The pool must retain uploaded data independently of the local PC.
- **WorkBuddy cloud-computer connector:** use a documented provider API/shared mount where available; otherwise run a BuddyPool pull/apply agent inside the cloud computer. An explicit export/import fallback is required if neither is possible.
- **Migration/recovery:** extend verified Shift flows; consult account-migrate for gaps.
- Cloud/mobile implementation follows a compatibility spike and a reproducible Shift-derived local baseline; do not add a speculative parallel account/session engine.

## Current status

- **Source import:** complete on `integration/shift-baseline`, via Git subtree at `vendor/workbuddy-shift/`; pinned upstream split is `8965f97f41f191f0d7a8f70388452fe789682ac9`.
- **Import workflow:** GitHub Actions run completed successfully; workspace manifest, six members, LICENSE, NOTICE and subtree metadata were verified.
- **Build/test:** not yet run in BuddyPool. A successful import is not a successful build.
- **Release safety:** upstream Tauri app identity and updater configuration still require isolation before any distributable build.
- **Next:** run BuddyPool-owned CI on the imported baseline, then implement BuddyPool identity/update isolation and cloud sync integration.


## Shared-data account model

WorkBuddy Pool uses **multiple identities over one shared data pool**, not isolated per-account data silos. Switching the active WorkBuddy identity must not hide conversations or backup records owned by another registered account. Account IDs remain independent and are retained as ownership/attribution metadata; they are not read-access boundaries. The registry exposes `list_accessible_bindings` and `get_accessible_binding` for this shared-read policy.

Cross-account read is intentional product behavior. Cross-account mutation, deletion, overwrite and restore-target permissions remain separate controls and must not be inferred from read access. Restore operations must identify both the source owner and destination account explicitly.


## Shared-pool implementation status

The local registry now supports cross-account account-binding discovery and a shared session index with source ownership plus opaque content references. Unit tests cover cross-account discovery, reading, owner filtering and idempotent re-indexing. This is not yet an end-to-end shared conversation store: production encrypted blob storage/retrieval, message-level search, and the desktop UI integration remain to be built and verified.


The backend now also exposes `SharedSessionService`: it coordinates publishing a session through an injected encrypted-payload-store adapter, shared-pool metadata indexing, cross-account payload retrieval, and paginated title search. The included fake adapter is test-only. No production cipher, durable encrypted blob implementation, Quark upload/download adapter, or WorkBuddy desktop UI wiring is claimed by this interface.

Session index updates now archive the previous title and opaque payload reference before advancing the current pointer. Registered accounts can list and retrieve those historical revisions as well, so a later session update does not silently erase the previous restore point.
