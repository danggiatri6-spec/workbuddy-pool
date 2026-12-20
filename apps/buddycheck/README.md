# BuddyCheck — WorkBuddy CN Check-in Center

A static, browser-local account and check-in tracker for WorkBuddy (国内版).

## Current MVP

- Multiple account profiles (display name and note only).
- Daily per-account check-in status ledger.
- Manually recorded points and history.
- Local browser reminder while the page remains open.
- JSON export/import backup.
- Responsive Chinese dashboard.

## Important security and platform boundary

This MVP deliberately does **not** collect passwords, cookies, access tokens, refresh tokens, or local client credential files. It does not call undocumented/private WorkBuddy endpoints, replay client sessions, bypass anti-abuse controls, or automate account switching.

The WorkBuddy service rules restrict unauthorized reverse engineering, credential/session reuse, and automation intended to evade authentication, risk controls, rate limits, billing, or client integrity checks. Before adding an automatic claim adapter, obtain and verify a documented, explicitly permitted authorization/API path from the provider. The adapter must be opt-in, least-privilege, rate-limited, auditable, and must never log credentials.

## Run locally

Open `index.html` in a modern browser, or serve this directory:

```bash
python -m http.server 8080
```

Then visit `http://localhost:8080`.

## GitHub Pages

The workflow at `.github/workflows/buddycheck-pages.yml` deploys this directory to GitHub Pages after it is merged to the default branch. Enable Pages with **GitHub Actions** as the build and deployment source in repository settings if required.

## Data and privacy

- Data is stored in this browser's `localStorage`; it is not synchronized across browsers/devices.
- Export a JSON backup before clearing browser data or changing devices.
- Never enter provider credentials into this static page.
- Do not publish personal account identifiers or private check-in data in a public repository.

## Scheduled reminder

GitHub Actions can run a daily reminder workflow, but a scheduled workflow does not itself sign in to WorkBuddy. GitHub scheduled events run on the default branch and can be delayed during high load. See GitHub's workflow syntax documentation.
