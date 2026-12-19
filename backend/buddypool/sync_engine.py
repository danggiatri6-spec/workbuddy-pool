"""Provider-agnostic, checkpointed session ingestion for BuddyPool.

This module stores normalized session snapshots in BuddyPool's own SQLite database.
It does not modify WorkBuddy source files or call provider/cloud APIs.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional


@dataclass(frozen=True)
class SessionSnapshot:
    account_id: str
    provider_session_id: str
    title: str
    updated_at: str
    source_locator: str
    payload: dict
    project_ref: Optional[str] = None

    @property
    def stable_key(self) -> str:
        return f"{self.account_id}:{self.provider_session_id}"

    @property
    def content_hash(self) -> str:
        canonical = json.dumps(self.payload, ensure_ascii=False, sort_keys=True,
                               separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SyncResult:
    imported: int
    updated: int
    unchanged: int
    checkpoint: str


class SessionSyncEngine:
    """Idempotently ingest session snapshots and advance a source checkpoint."""

    def __init__(self, database: str | Path):
        self.database = str(database)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.database, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    stable_key TEXT PRIMARY KEY,
                    account_id TEXT NOT NULL,
                    provider_session_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    project_ref TEXT,
                    updated_at TEXT NOT NULL,
                    source_locator TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sync_checkpoints (
                    source_key TEXT PRIMARY KEY,
                    checkpoint TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def get_checkpoint(self, source_key: str) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT checkpoint FROM sync_checkpoints WHERE source_key = ?",
                (source_key,),
            ).fetchone()
            return row["checkpoint"] if row else None

    def ingest(self, source_key: str, snapshots: Iterable[SessionSnapshot],
               next_checkpoint: str) -> SyncResult:
        """Persist a batch atomically; checkpoint moves only if all writes succeed.

        The caller is responsible for obtaining a safe/consistent source snapshot and
        choosing a checkpoint value that represents the complete scanned batch.
        """
        imported = updated = unchanged = 0
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            for item in snapshots:
                payload_json = json.dumps(item.payload, ensure_ascii=False,
                                          sort_keys=True, separators=(",", ":"))
                old = conn.execute(
                    "SELECT content_hash FROM sessions WHERE stable_key = ?",
                    (item.stable_key,),
                ).fetchone()
                if old is None:
                    conn.execute("""
                        INSERT INTO sessions
                        (stable_key, account_id, provider_session_id, title,
                         project_ref, updated_at, source_locator, content_hash,
                         payload_json)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (item.stable_key, item.account_id, item.provider_session_id,
                          item.title, item.project_ref, item.updated_at,
                          item.source_locator, item.content_hash, payload_json))
                    imported += 1
                elif old["content_hash"] == item.content_hash:
                    unchanged += 1
                else:
                    conn.execute("""
                        UPDATE sessions SET title = ?, project_ref = ?, updated_at = ?,
                            source_locator = ?, content_hash = ?, payload_json = ?,
                            imported_at = CURRENT_TIMESTAMP
                        WHERE stable_key = ?
                    """, (item.title, item.project_ref, item.updated_at,
                          item.source_locator, item.content_hash, payload_json,
                          item.stable_key))
                    updated += 1

            conn.execute("""
                INSERT INTO sync_checkpoints (source_key, checkpoint, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(source_key) DO UPDATE SET
                    checkpoint = excluded.checkpoint,
                    updated_at = CURRENT_TIMESTAMP
            """, (source_key, next_checkpoint))
        return SyncResult(imported, updated, unchanged, next_checkpoint)

    def list_sessions(self, account_id: Optional[str] = None) -> list[dict]:
        with self._connect() as conn:
            if account_id:
                rows = conn.execute(
                    "SELECT * FROM sessions WHERE account_id = ? ORDER BY updated_at DESC",
                    (account_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM sessions ORDER BY updated_at DESC"
                ).fetchall()
        return [dict(row) for row in rows]
