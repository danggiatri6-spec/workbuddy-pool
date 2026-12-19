"""Read-only local WorkBuddy source discovery and SQLite schema inspection.

No credentials are read, no source DB is modified, and no schema is assumed.
This adapter reports discovered candidates so a version-specific parser can be
added only after the installed client's schema is verified.
"""
from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class SourceCandidate:
    variant_hint: str
    data_root: str
    database_path: str
    database_size: int
    tables: tuple[str, ...]
    session_table_candidates: tuple[str, ...]
    account_uid_candidates: tuple[str, ...]


@dataclass(frozen=True)
class DiscoveryReport:
    roots_checked: tuple[str, ...]
    candidates: tuple[SourceCandidate, ...]
    warnings: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "roots_checked": list(self.roots_checked),
            "candidates": [asdict(item) for item in self.candidates],
            "warnings": list(self.warnings),
        }


def default_roots(home: Path | None = None, env: dict | None = None) -> list[tuple[str, Path]]:
    """Return common candidate roots; callers can pass custom roots for testing."""
    home = home or Path.home()
    env = env or os.environ
    roots: list[tuple[str, Path]] = []
    local = env.get("LOCALAPPDATA")
    roaming = env.get("APPDATA")
    if local:
        roots.extend([
            ("windows-local", Path(local) / "WorkBuddy"),
            ("windows-local", Path(local) / "Tencent" / "WorkBuddy"),
            ("windows-local", Path(local) / "CodeBuddy"),
        ])
    if roaming:
        roots.extend([
            ("windows-roaming", Path(roaming) / "WorkBuddy"),
            ("windows-roaming", Path(roaming) / "Tencent" / "WorkBuddy"),
        ])
    roots.extend([
        ("user-data", home / ".workbuddy"),
        ("user-data", home / ".config" / "WorkBuddy"),
        ("user-data", home / "Library" / "Application Support" / "WorkBuddy"),
        ("user-data", home / "Library" / "Application Support" / "CodeBuddy"),
    ])
    return roots


def _sqlite_tables(db_path: Path) -> tuple[str, ...]:
    # URI mode=ro prevents accidental writes. Do not checkpoint or alter WAL.
    uri = db_path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        return tuple(row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ))
    finally:
        conn.close()


def _table_columns(db_path: Path, table: str) -> tuple[str, ...]:
    # Table name comes from sqlite_master; quote safely for PRAGMA.
    escaped = table.replace('"', '""')
    uri = db_path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        return tuple(row[1] for row in conn.execute(f'PRAGMA table_info("{escaped}")'))
    finally:
        conn.close()


def inspect_database(db_path: Path, data_root: Path, variant_hint: str = "unknown") -> SourceCandidate:
    tables = _sqlite_tables(db_path)
    session_candidates = []
    uid_candidates = []
    for table in tables:
        columns = {c.lower() for c in _table_columns(db_path, table)}
        if columns.intersection({"session_id", "conversation_id", "id"}) and columns.intersection(
            {"title", "name", "updated_at", "created_at", "cwd", "project_path"}
        ):
            session_candidates.append(table)
        if columns.intersection({"user_id", "uid", "account_uid", "owner_uid"}):
            uid_candidates.append(table)
    return SourceCandidate(
        variant_hint=variant_hint,
        data_root=str(data_root),
        database_path=str(db_path),
        database_size=db_path.stat().st_size,
        tables=tables,
        session_table_candidates=tuple(session_candidates),
        account_uid_candidates=tuple(uid_candidates),
    )


def discover_sources(roots: Iterable[tuple[str, Path]] | None = None) -> DiscoveryReport:
    roots = list(roots if roots is not None else default_roots())
    checked: list[str] = []
    found: list[SourceCandidate] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for variant, root in roots:
        checked.append(str(root))
        if not root.exists():
            continue
        try:
            # Keep bounded and skip symlinks to avoid unexpected traversal.
            for path in root.rglob("*.db"):
                if path.is_symlink() or not path.is_file():
                    continue
                resolved = str(path.resolve())
                if resolved in seen:
                    continue
                seen.add(resolved)
                try:
                    found.append(inspect_database(path, root, variant))
                except (sqlite3.Error, OSError, ValueError) as exc:
                    warnings.append(f"Unreadable candidate skipped: {path.name} ({type(exc).__name__})")
        except OSError as exc:
            warnings.append(f"Root scan incomplete: {root} ({type(exc).__name__})")
    return DiscoveryReport(tuple(checked), tuple(found), tuple(warnings))


def read_json_uid_candidates(path: Path) -> tuple[str, ...]:
    """Extract UID-like identifiers from a non-secret JSON profile only.

    Callers must explicitly select a profile file; this never scans auth/token files.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return ()
    keys = {"uid", "user_id", "account_uid"}
    values: list[str] = []

    def walk(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key.lower() in keys and isinstance(value, (str, int)):
                    text = str(value).strip()
                    if text and len(text) <= 128:
                        values.append(text)
                else:
                    walk(value)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    walk(data)
    return tuple(dict.fromkeys(values))
