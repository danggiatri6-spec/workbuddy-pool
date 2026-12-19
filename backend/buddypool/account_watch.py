"""Poll Shift's account index and enqueue newly discovered accounts.

The account index is intentionally re-read and reconciled on every poll. We do
not trust mtime/size as a correctness boundary: the registry makes reconciliation
idempotent, so a missed filesystem notification cannot permanently miss an account.
"""
from __future__ import annotations

import argparse
import logging
import os
import signal
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from .account_reconciler import ReconcileResult, reconcile_accounts_file
from .quark_registry import SharedQuarkRegistry


@dataclass(frozen=True)
class WatchCycle:
    result: ReconcileResult
    completed_at: float


class AccountFileWatcher:
    def __init__(
        self,
        accounts_file: str | Path,
        registry: SharedQuarkRegistry,
        cloud_profile_ids: Optional[dict[str, str]] = None,
    ):
        self.accounts_file = Path(accounts_file)
        self.registry = registry
        self.cloud_profile_ids = cloud_profile_ids or {}

    def poll_once(self) -> WatchCycle:
        """Re-read the full account index and idempotently register its accounts."""
        result = reconcile_accounts_file(
            self.accounts_file, self.registry, self.cloud_profile_ids
        )
        return WatchCycle(result=result, completed_at=time.time())

    def run(
        self,
        stop_event: threading.Event,
        interval_seconds: float = 5.0,
        on_cycle: Optional[Callable[[WatchCycle], None]] = None,
        on_error: Optional[Callable[[Exception], None]] = None,
    ) -> None:
        """Run until stopped; transient file writes/errors are retried next cycle."""
        if interval_seconds < 0.25:
            raise ValueError("interval_seconds must be at least 0.25")
        while not stop_event.is_set():
            try:
                cycle = self.poll_once()
                if on_cycle:
                    on_cycle(cycle)
            except Exception as exc:
                if on_error:
                    on_error(exc)
                else:
                    raise
            stop_event.wait(interval_seconds)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Watch WorkBuddy Shift accounts.json and queue shared-Quark cloud pulls"
    )
    home = Path(os.environ.get("WB_SHIFT_HOME") or Path.home())
    default_accounts = home / ".workbuddy-shift" / "accounts.json"
    default_registry = home / ".buddypool" / "registry.sqlite3"
    parser.add_argument("--accounts-file", default=str(default_accounts),
                        help="Path to Shift accounts.json (defaults to WB_SHIFT_HOME/.workbuddy-shift/accounts.json)")
    parser.add_argument("--registry", default=str(default_registry),
                        help="BuddyPool SQLite registry path (defaults to WB_SHIFT_HOME/.buddypool/registry.sqlite3)")
    parser.add_argument("--interval", type=float, default=5.0)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    Path(args.registry).parent.mkdir(parents=True, exist_ok=True)
    registry = SharedQuarkRegistry(args.registry)
    watcher = AccountFileWatcher(args.accounts_file, registry)
    stop = threading.Event()

    def request_stop(_signum, _frame):
        stop.set()

    signal.signal(signal.SIGINT, request_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, request_stop)

    def report(cycle: WatchCycle):
        result = cycle.result
        logging.info(
            "accounts=%d queued=%d awaiting_shared_quark=%d",
            result.discovered, result.queued, result.awaiting_quark_auth,
        )

    def report_error(exc: Exception):
        logging.warning("account index scan failed; will retry: %s", exc)

    watcher.run(stop, interval_seconds=args.interval,
                on_cycle=report, on_error=report_error)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
