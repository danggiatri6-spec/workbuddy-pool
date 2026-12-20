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

## Deployment workflow

`.github/workflows/buddycheck-pages.yml` publishes only `apps/buddycheck` to GitHub Pages when changes reach `main`, or when manually dispatched. Merge this feature branch into the repository's default branch, then set **Settings → Pages → Build and deployment → Source: GitHub Actions** if Pages is not already configured. The workflow deploys the static site only; it does not sign in, claim points, or run a background check-in.

## Reminder behavior

Browser notifications work only while the site is open in a supported browser and notification permission is granted. GitHub Pages cannot run a persistent browser reminder after the page is closed.
