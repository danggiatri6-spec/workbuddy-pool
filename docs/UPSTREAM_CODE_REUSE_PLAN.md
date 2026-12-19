# Upstream Code Reuse Plan

Status: **WorkBuddy Shift is the primary upstream codebase and architectural foundation.** Other projects are secondary references only.

BuddyPool must prefer verified implementations from the upstream projects below over
inventing WorkBuddy storage formats, account switching behavior, or migration rules.
Do not copy code until the exact source files, current upstream revision, license,
dependencies, platform assumptions, and safety behavior have been reviewed.

## Source priority and product direction

WorkBuddy Shift is the primary base for BuddyPool. Audit and reuse its working modules first, keeping its Rust/Tauri stack and established behavior wherever practical. BuddyPool should become a focused productized extension of Shift rather than a parallel reimplementation.

- Primary: WorkBuddy Shift — inspect its full current source, module boundaries, storage model, account/session operations, UI, packaging, and tests. Prefer adapting its code directly over rewriting equivalent functionality.
- Secondary: workbuddy-account-migrate — consult only for migration, export/import, integrity checks, backup and rollback gaps not already solved by Shift.
- Tertiary: WorkBuddy Switch — use for historical comparison or to understand inherited behavior where Shift source/comments/tests are unclear. Do not build duplicate implementations from it.

Implementation priority: first establish a reproducible build of the pinned Shift revision; then create a BuddyPool integration branch/fork baseline; then make small, tested changes for product-specific features. Avoid adding new Python architecture unless a verified integration boundary requires it.

## Upstream projects

| Project | Primary reuse area | Initial integration stance |
|---|---|---|
| [workbuddy-shift](https://github.com/magicapple123/workbuddy-shift) | Multi-account orchestration, account switching, linked session copies/sync, usage reporting | Inspect its current Rust/Tauri implementation and tests; adapt modules behind BuddyPool interfaces. Its README identifies it as derived from workbuddy-switch and says its user data/update channel are incompatible with the original. |
| [workbuddy-account-migrate](https://github.com/xiaoliuzhuan666/workbuddy-account-migrate) | SQLite/session migration, project export/import, backup/rollback, conflict handling | Treat as the strongest behavioral reference for data layout and migration safety. Reuse only after checking current source and MIT license obligations. |
| [workbuddy-switch](https://github.com/changexbc/workbuddy-switch) | Local account isolation/switching, session copy and linked-session synchronization | Inspect as the upstream foundation for WorkBuddy Shift and as a second implementation reference. Avoid duplicating behavior already evolved in Shift. |

## Required source audit before implementation

For each candidate module, record:
- repository commit SHA and source path;
- license and required attribution;
- public interfaces, data structures, and dependencies;
- platform-specific behavior and supported WorkBuddy editions;
- tests and known limitations;
- whether BuddyPool can call/adapt it, vendor it, or should reimplement the interface.

## Integration architecture

1. Keep BuddyPool as the product shell and unified local-first session library.
2. Add provider adapters around verified upstream behavior; do not assume an undocumented schema.
3. Preserve account provenance and original session IDs. Model copy, move, and linked sync as distinct operations.
4. Treat migration and account-switch operations as transactional workflows with preflight checks, backups, verification, and rollback.
5. Keep usage/credit reporting read-only unless an official supported API is documented.
6. Never copy credentials/tokens into BuddyPool's cloud sync. Never write directly to a live source database without a verified safe procedure and explicit user confirmation.
7. Keep an upstream compatibility matrix with tested app version, OS, edition, and source commit.

## Current implementation boundary

The current BuddyPool Python sync engine and metadata inspection tools are scaffolding,
not authoritative WorkBuddy parsers. Do not expand them into guessed schema mappings.
The next implementation milestone is a file-by-file audit of the three upstream
repositories, followed by a tested adapter that reuses verified migration/session
semantics. The privacy-safe JSONL shape profiler is optional diagnostic tooling only.

## Source references

- https://github.com/magicapple123/workbuddy-shift
- https://github.com/xiaoliuzhuan666/workbuddy-account-migrate
- https://github.com/changexbc/workbuddy-switch
