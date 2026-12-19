"""Safe, non-content local WorkBuddy inspection CLI.

Reports SQLite schema names and JSONL file metadata only. It never prints session
contents, credential/token values, or modifies source files.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from .local_adapter import inspect_database


def inspect_root(root: Path, max_files: int = 200) -> dict:
    root = root.expanduser()
    databases = []
    warnings = []
    if not root.exists():
        return {"root": str(root), "databases": [], "jsonl_files": [],
                "warnings": [f"Root does not exist: {root}"]}
    for db in sorted(root.rglob("*.db")):
        if db.is_symlink() or not db.is_file():
            continue
        try:
            candidate = inspect_database(db, root)
            columns = {}
            for table in candidate.tables:
                escaped = table.replace('"', '""')
                uri = db.resolve().as_uri() + "?mode=ro"
                with sqlite3.connect(uri, uri=True, timeout=5) as conn:
                    columns[table] = [row[1] for row in conn.execute(
                        f'PRAGMA table_info("{escaped}")')]
            databases.append({
                "path": str(db.relative_to(root)),
                "size_bytes": candidate.database_size,
                "tables": columns,
                "session_table_candidates": list(candidate.session_table_candidates),
                "account_uid_candidates": list(candidate.account_uid_candidates),
            })
        except (sqlite3.Error, OSError, ValueError) as exc:
            warnings.append(f"Skipped {db.name}: {type(exc).__name__}")

    jsonl_files = []
    for path in sorted(root.rglob("*.jsonl")):
        if len(jsonl_files) >= max_files:
            warnings.append(f"JSONL inventory capped at {max_files} files")
            break
        if path.is_symlink() or not path.is_file():
            continue
        try:
            # Metadata-only count: no line contents are retained or emitted.
            with path.open("rb") as stream:
                line_count = sum(1 for _ in stream)
            jsonl_files.append({
                "path": str(path.relative_to(root)),
                "size_bytes": path.stat().st_size,
                "line_count": line_count,
            })
        except OSError as exc:
            warnings.append(f"Skipped JSONL {path.name}: {type(exc).__name__}")
    return {"root": str(root), "databases": databases,
            "jsonl_files": jsonl_files, "warnings": warnings}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inspect WorkBuddy local file structure without exposing session contents.")
    parser.add_argument("root", type=Path, help="Explicit WorkBuddy data directory")
    parser.add_argument("--max-jsonl-files", type=int, default=200,
                        help="Maximum JSONL files inventoried (default: 200)")
    args = parser.parse_args()
    if args.max_jsonl_files < 1:
        parser.error("--max-jsonl-files must be positive")
    print(json.dumps(inspect_root(args.root, args.max_jsonl_files),
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
