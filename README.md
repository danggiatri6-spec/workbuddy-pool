# WorkBuddy Pool

A unified multi-account WorkBuddy workspace focused on account switching, session continuity, migration/recovery, incremental synchronization, and cross-device access.

## Reference projects

We use these projects as feature and implementation references—not as code to blindly combine:

- [WorkBuddy Shift](https://github.com/magicapple123/workbuddy-shift): multi-account switching, session copy/sync, credit and usage statistics.
- [workbuddy-account-migrate](https://github.com/xiaoliuzhuan666/workbuddy-account-migrate): cross-account and cross-device session migration, data recovery, backup and rollback.
- [WorkBuddy Switch](https://github.com/changexbc/workbuddy-switch): local account switching, session retention/automatic restoration, account isolation and linked-session sync.

## Product direction

BuddyPool combines these capabilities into one coherent product:

1. Multi-account profile and account/session isolation.
2. Safe account switching with session continuity.
3. Copy or migrate conversations between accounts, with clear copy-vs-move semantics.
4. Cross-device project/session export and import.
5. Incremental synchronization with checkpoints, deduplication, retries, and sync status.
6. Unified conversation search, source-account attribution, and open-original-session routing.
7. Usage/credit statistics and quota/expiry reminders when the provider exposes reliable data.
8. Backup, restore, conflict handling, dry-run, and rollback for local data operations.

## Safety and integration boundaries

- Treat local WorkBuddy data formats as versioned and potentially changing.
- Inspect, validate, and back up data before modifying it; require explicit confirmation for destructive operations.
- Never store account passwords or access tokens in plaintext or logs.
- Verify supported authorization and API routes before cloud sync. Do not bypass login, security controls, or provider restrictions.
- Clearly distinguish local data synchronization from provider-side conversation sync.
- Credit/usage aggregation is reporting only unless official provider functionality explicitly supports transfer or pooling.

## Proposed architecture (initial)

- Desktop: Tauri + React
- Mobile: React Native + Expo
- Backend: FastAPI + PostgreSQL (only for opt-in cloud sync and shared workspace)
- Core: provider/local-data adapters, account-scoped normalized store, sync engine, backup/migration engine

## Initial milestones

1. Reference-project audit and product/technical specification.
2. Local account inventory, safe switching, and backup/restore foundation.
3. Session copy/move and cross-device export/import.
4. Incremental sync, checkpoints, deduplication, conflict handling.
5. Unified search and source-account session routing.
6. Usage statistics, desktop/mobile UI, tests, packaging and deployment.

## Status

Project initialized with the selected reference-project scope. Detailed source-code audit and compatibility checks are required before implementation decisions are finalized.
