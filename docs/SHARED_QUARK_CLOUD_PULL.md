# Shared Quark account and cloud-computer pull queue

Status: implemented local registry and unit-tested queue state model. Provider login,
Quark transfer, cloud-computer agent installation, and WorkBuddy restore are not
implemented by this module.

## Binding rule

All WorkBuddy accounts use exactly one shared Quark identity. Quark authorization
is recorded once in the registry; credentials, cookies, access tokens and refresh
tokens are never stored in this database. A different Quark identity is rejected
until an explicit unlink/rebind flow is designed.

Each WorkBuddy account receives a randomly generated opaque remote prefix that
is persisted in the registry and reused on later registrations. This is a storage
and ownership namespace, **not a read-permission boundary**:

`BuddyPool/accounts/<random-opaque-namespace>/`

The original WorkBuddy account identifier is not embedded or hashed into the remote path.
Every account also retains its own cloud-computer profile mapping. Any registered
WorkBuddy account can enumerate and read every other registered account's binding
metadata through `list_accessible_bindings(requesting_account_id)` and
`get_accessible_binding(requesting_account_id, owner_account_id)`. The source
account remains visible as the owner of each backup.

## Automatic account discovery and pull scheduling

Run the account watcher alongside the WorkBuddy Shift data directory:

```bash
PYTHONPATH=backend python -m buddypool.account_watch
```

By default it follows Shift's `WB_SHIFT_HOME` override and watches
`<home>/.workbuddy-shift/accounts.json`; the registry is stored separately at
`<home>/.buddypool/registry.sqlite3`. Both paths can be overridden with
`--accounts-file` and `--registry`.

The watcher fully re-reads the small account index every five seconds by default
and reconciles it idempotently. It deliberately does not rely on file mtime/size
as a correctness boundary. When a new account ID appears, the registry creates
its independent binding and pull job.

- If a WorkBuddy account is registered before Quark authorization, it enters
  `awaiting_quark_auth`.
- When the shared Quark account is connected once, all waiting accounts receive
  one queued pull job each.
- If Quark is already connected, registering a new WorkBuddy account queues its
  pull immediately.
- Re-registering an account does not duplicate an active pull job.
- A pull job must advance through downloading -> verifying -> applying ->
  available. Skipping verification or applying is rejected.
- Failed jobs are retained for diagnostics; retries must be explicit.

## Pull worker pipeline

`buddypool.cloud_pull_worker.CloudPullWorker` now consumes queued jobs through
injected adapters. It atomically claims one job, asks the Quark provider adapter
to download that WorkBuddy account's remote prefix, verifies and stages the
manifest/chunks, then passes the staged directory to the cloud-profile restorer.
A corrupt or cross-account snapshot is rejected before the restorer is called.
The worker requires an explicit cloud profile ID mapping for each WorkBuddy
account; it will fail closed rather than guess a target.

The worker and fake-adapter tests exercise the pipeline, but there is not yet a
production Quark provider adapter or a WorkBuddy cloud-computer restorer.

## Integration boundary

The provider adapter must use an officially supported Quark authorization and
download capability. It must fetch only the manifest and data belonging to the
mapped account, verify hashes, stage restore data, back up the destination, and
only then apply it to the mapped WorkBuddy cloud-computer profile. Do not use
reverse-engineered private endpoints or copy credentials into backup payloads.

The WorkBuddy cloud-computer runtime must be able to run an authorized BuddyPool
pull agent or expose a supported persistent file/API integration. Until that is
verified against the actual WorkBuddy cloud-computer product, automatic remote
transfer and restore must not be reported as complete.


## Shared read policy and restore boundaries

Account switching changes the active WorkBuddy identity only; it must not filter the shared data pool down to that account's own records. `owner_account_id` and the opaque Quark prefix identify where a record came from and which account's backup namespace it belongs to. They do not deny another registered account read access. The registry now implements cross-account binding discovery plus a shared session index (`upsert_shared_session`, `list_accessible_sessions`, `get_accessible_session`). The index retains source ownership and an opaque content reference; it does not itself download or decrypt the conversation payload. Full-text message indexing/search and production encrypted blob storage remain subsequent integration steps.

Cross-account read does not automatically grant cross-account mutation, deletion, overwrite or restore. A restore must separately name its source owner and destination cloud profile, show a dry-run, and preserve a rollback point. The current pull worker restores a backup into the cloud profile mapped to that backup's account; it does not yet implement cross-account copy/merge into a different destination profile.
