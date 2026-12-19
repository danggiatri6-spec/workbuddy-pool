"""Reconcile WorkBuddy's local account index into the shared Quark registry.

Only stable account IDs are passed to the registry. Credential fields in the
source accounts file are never copied, logged, or returned by this module.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .quark_registry import AccountBinding, SharedQuarkRegistry


@dataclass(frozen=True)
class ReconcileResult:
    discovered: int
    registered: int
    awaiting_quark_auth: int
    queued: int
    bindings: tuple[AccountBinding, ...]


def reconcile_accounts_file(
    accounts_file: str | Path,
    registry: SharedQuarkRegistry,
    cloud_profile_ids: Optional[dict[str, str]] = None,
) -> ReconcileResult:
    """Register every account ID in Shift's accounts.json; safe to call repeatedly."""
    path = Path(accounts_file)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"WorkBuddy account index not found: {path}") from exc
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("WorkBuddy account index is unreadable or invalid JSON") from exc
    if not isinstance(raw, list):
        raise ValueError("WorkBuddy account index must be a JSON array")

    profile_map = cloud_profile_ids or {}
    seen: set[str] = set()
    bindings: list[AccountBinding] = []
    for record in raw:
        if not isinstance(record, dict):
            continue
        account_id = record.get("id")
        if not isinstance(account_id, str) or not account_id.strip():
            continue
        account_id = account_id.strip()
        if account_id in seen:
            continue
        seen.add(account_id)
        profile_id = profile_map.get(account_id)
        bindings.append(registry.register_workbuddy_account(account_id, profile_id))

    return ReconcileResult(
        discovered=len(seen),
        registered=len(bindings),
        awaiting_quark_auth=sum(b.state == "awaiting_quark_auth" for b in bindings),
        queued=sum(b.state == "queued" for b in bindings),
        bindings=tuple(bindings),
    )
