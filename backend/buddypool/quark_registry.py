"""Shared Quark account binding and per-WorkBuddy-account cloud pull queue.

This is a local SQLite coordination layer. It deliberately stores no Quark
password, cookie, access token, or refresh token, and performs no network I/O.
A separately authorized provider adapter/cloud-computer agent must do transfers.
"""
from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


class QuarkAccountMismatch(ValueError):
    """Raised when a second, different Quark identity is bound to the singleton."""


@dataclass(frozen=True)
class AccountBinding:
    workbuddy_account_id: str
    cloud_profile_id: Optional[str]
    quark_account_key: Optional[str]
    remote_prefix: str
    state: str


@dataclass(frozen=True)
class SharedSessionRecord:
    record_id: str
    owner_account_id: str
    source_session_id: str
    title: str
    content_ref: str
    updated_at: str


@dataclass(frozen=True)
class SharedSessionRevision:
    revision_id: int
    record_id: str
    owner_account_id: str
    source_session_id: str
    title: str
    content_ref: str
    updated_at: str
    archived_at: str


@dataclass(frozen=True)
class PullJob:
    job_id: int
    workbuddy_account_id: str
    remote_prefix: str
    cloud_profile_id: Optional[str]
    status: str


class SharedQuarkRegistry:
    """Enforce one Quark identity and preserve independent account ownership metadata."""

    _TRANSITIONS = {
        "queued": {"downloading", "failed"},
        "downloading": {"verifying", "failed"},
        "verifying": {"applying", "failed"},
        "applying": {"available", "failed"},
        "failed": {"queued"},
        "available": set(),
    }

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
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS shared_quark_connection (
                    singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
                    account_key TEXT NOT NULL,
                    display_hint TEXT,
                    connected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS workbuddy_account_bindings (
                    workbuddy_account_id TEXT PRIMARY KEY,
                    cloud_profile_id TEXT,
                    remote_prefix TEXT NOT NULL UNIQUE,
                    state TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS cloud_pull_jobs (
                    job_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workbuddy_account_id TEXT NOT NULL
                        REFERENCES workbuddy_account_bindings(workbuddy_account_id),
                    status TEXT NOT NULL,
                    error_code TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_cloud_pull_jobs_status
                    ON cloud_pull_jobs(status, job_id);
                CREATE TABLE IF NOT EXISTS shared_session_index (
                    record_id TEXT PRIMARY KEY,
                    owner_account_id TEXT NOT NULL
                        REFERENCES workbuddy_account_bindings(workbuddy_account_id),
                    source_session_id TEXT NOT NULL,
                    title TEXT NOT NULL DEFAULT '',
                    content_ref TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(owner_account_id, source_session_id)
                );
                CREATE INDEX IF NOT EXISTS idx_shared_session_owner
                    ON shared_session_index(owner_account_id, updated_at);
                CREATE TABLE IF NOT EXISTS shared_session_revisions (
                    revision_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    record_id TEXT NOT NULL
                        REFERENCES shared_session_index(record_id),
                    title TEXT NOT NULL,
                    content_ref TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    archived_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_shared_session_revisions_record
                    ON shared_session_revisions(record_id, revision_id DESC);
            """)

    @staticmethod
    def _remote_prefix() -> str:
        # Persist a random namespace instead of exposing or hashing guessable IDs.
        return f"BuddyPool/accounts/{uuid.uuid4().hex}/"

    @staticmethod
    def _require_id(value: str, label: str) -> str:
        normalized = value.strip() if isinstance(value, str) else ""
        if not normalized or len(normalized) > 256:
            raise ValueError(f"{label} must be a non-empty string of at most 256 characters")
        return normalized

    def connect_shared_quark(self, account_key: str,
                             display_hint: Optional[str] = None) -> None:
        """Record the one authorized Quark identity; never accepts/stores credentials."""
        account_key = self._require_id(account_key, "account_key")
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            current = conn.execute(
                "SELECT account_key FROM shared_quark_connection WHERE singleton_id = 1"
            ).fetchone()
            if current and current["account_key"] != account_key:
                raise QuarkAccountMismatch(
                    "A different Quark account is already bound; explicit unlink/rebind is required"
                )
            conn.execute("""
                INSERT INTO shared_quark_connection
                    (singleton_id, account_key, display_hint)
                VALUES (1, ?, ?)
                ON CONFLICT(singleton_id) DO UPDATE SET
                    display_hint = excluded.display_hint
            """, (account_key, display_hint))
            waiting = conn.execute("""
                SELECT workbuddy_account_id FROM workbuddy_account_bindings
                WHERE state = 'awaiting_quark_auth'
            """).fetchall()
            for row in waiting:
                account_id = row["workbuddy_account_id"]
                self._enqueue_if_idle(conn, account_id)
                conn.execute("""
                    UPDATE workbuddy_account_bindings SET state = 'queued',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE workbuddy_account_id = ?
                """, (account_id,))

    def register_workbuddy_account(self, workbuddy_account_id: str,
                                   cloud_profile_id: Optional[str] = None) -> AccountBinding:
        """Register an account and queue its restore only when it is newly added."""
        account_id = self._require_id(workbuddy_account_id, "workbuddy_account_id")
        if cloud_profile_id is not None:
            cloud_profile_id = self._require_id(cloud_profile_id, "cloud_profile_id")
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            connected = conn.execute(
                "SELECT account_key FROM shared_quark_connection WHERE singleton_id = 1"
            ).fetchone()
            previous = conn.execute("""
                SELECT state FROM workbuddy_account_bindings
                WHERE workbuddy_account_id = ?
            """, (account_id,)).fetchone()
            initial_state = "queued" if connected else "awaiting_quark_auth"
            conn.execute("""
                INSERT INTO workbuddy_account_bindings
                    (workbuddy_account_id, cloud_profile_id, remote_prefix, state)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(workbuddy_account_id) DO UPDATE SET
                    cloud_profile_id = COALESCE(excluded.cloud_profile_id,
                                                workbuddy_account_bindings.cloud_profile_id),
                    updated_at = CURRENT_TIMESTAMP
            """, (account_id, cloud_profile_id, self._remote_prefix(), initial_state))
            if connected and (previous is None or previous["state"] == "awaiting_quark_auth"):
                self._enqueue_if_idle(conn, account_id)
                conn.execute("""
                    UPDATE workbuddy_account_bindings SET state = 'queued',
                        updated_at = CURRENT_TIMESTAMP WHERE workbuddy_account_id = ?
                """, (account_id,))
            row = conn.execute("""
                SELECT workbuddy_account_id, cloud_profile_id, remote_prefix, state
                FROM workbuddy_account_bindings WHERE workbuddy_account_id = ?
            """, (account_id,)).fetchone()
            return AccountBinding(
                row["workbuddy_account_id"], row["cloud_profile_id"],
                connected["account_key"] if connected else None,
                row["remote_prefix"], row["state"],
            )

    def _enqueue_if_idle(self, conn: sqlite3.Connection, account_id: str) -> None:
        active = conn.execute("""
            SELECT 1 FROM cloud_pull_jobs
            WHERE workbuddy_account_id = ? AND status IN
                ('queued', 'downloading', 'verifying', 'applying')
            LIMIT 1
        """, (account_id,)).fetchone()
        if not active:
            conn.execute("""
                INSERT INTO cloud_pull_jobs (workbuddy_account_id, status)
                VALUES (?, 'queued')
            """, (account_id,))

    def claim_next_job(self) -> Optional[PullJob]:
        """Atomically claim one queued job so multiple workers cannot download it twice."""
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("""
                SELECT j.job_id, j.workbuddy_account_id, b.remote_prefix,
                       b.cloud_profile_id
                FROM cloud_pull_jobs j JOIN workbuddy_account_bindings b
                  USING (workbuddy_account_id)
                WHERE j.status = 'queued'
                ORDER BY j.job_id LIMIT 1
            """).fetchone()
            if row is None:
                return None
            changed = conn.execute("""
                UPDATE cloud_pull_jobs SET status = 'downloading',
                    updated_at = CURRENT_TIMESTAMP
                WHERE job_id = ? AND status = 'queued'
            """, (row["job_id"],)).rowcount
            if changed != 1:
                return None
            conn.execute("""
                UPDATE workbuddy_account_bindings SET state = 'downloading',
                    updated_at = CURRENT_TIMESTAMP WHERE workbuddy_account_id = ?
            """, (row["workbuddy_account_id"],))
        return PullJob(row["job_id"], row["workbuddy_account_id"],
                       row["remote_prefix"], row["cloud_profile_id"], "downloading")

    def list_accessible_bindings(self, requesting_account_id: str) -> list[AccountBinding]:
        """Return every registered account binding to any registered account.

        Account IDs remain independent identities/ownership labels, not read
        boundaries. This is the shared-data-pool read policy used by account
        switching and cross-account session discovery.
        """
        requester = self._require_id(requesting_account_id, "requesting_account_id")
        with self._connect() as conn:
            exists = conn.execute(
                "SELECT 1 FROM workbuddy_account_bindings WHERE workbuddy_account_id = ?",
                (requester,),
            ).fetchone()
            if not exists:
                raise KeyError(f"Unknown WorkBuddy account: {requester}")
        return self.list_bindings()

    def get_accessible_binding(
        self, requesting_account_id: str, owner_account_id: str
    ) -> AccountBinding:
        """Read another account's ownership/binding metadata from the shared pool."""
        requester = self._require_id(requesting_account_id, "requesting_account_id")
        owner = self._require_id(owner_account_id, "owner_account_id")
        accessible = self.list_accessible_bindings(requester)
        for binding in accessible:
            if binding.workbuddy_account_id == owner:
                return binding
        raise KeyError(f"Unknown WorkBuddy account: {owner}")

    def upsert_shared_session(
        self, owner_account_id: str, source_session_id: str,
        title: str, content_ref: str,
    ) -> SharedSessionRecord:
        """Index a session for the shared pool while preserving its source owner.

        Conversation payloads stay in encrypted blob storage; this table stores
        only searchable attribution metadata and an opaque content reference.
        """
        owner = self._require_id(owner_account_id, "owner_account_id")
        source_id = self._require_id(source_session_id, "source_session_id")
        if not isinstance(title, str) or len(title) > 1024:
            raise ValueError("title must be a string of at most 1024 characters")
        if not isinstance(content_ref, str) or not content_ref.strip() or len(content_ref) > 2048:
            raise ValueError("content_ref must be a non-empty string of at most 2048 characters")
        record_id = uuid.uuid4().hex
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if not conn.execute(
                "SELECT 1 FROM workbuddy_account_bindings WHERE workbuddy_account_id = ?",
                (owner,),
            ).fetchone():
                raise KeyError(f"Unknown WorkBuddy account: {owner}")
            previous = conn.execute("""
                SELECT record_id, title, content_ref, updated_at
                FROM shared_session_index
                WHERE owner_account_id = ? AND source_session_id = ?
            """, (owner, source_id)).fetchone()
            if previous is None:
                conn.execute("""
                    INSERT INTO shared_session_index
                        (record_id, owner_account_id, source_session_id, title, content_ref)
                    VALUES (?, ?, ?, ?, ?)
                """, (record_id, owner, source_id, title, content_ref))
            elif previous["title"] != title or previous["content_ref"] != content_ref:
                conn.execute("""
                    INSERT INTO shared_session_revisions
                        (record_id, title, content_ref, updated_at)
                    VALUES (?, ?, ?, ?)
                """, (previous["record_id"], previous["title"],
                      previous["content_ref"], previous["updated_at"]))
                conn.execute("""
                    UPDATE shared_session_index SET title = ?, content_ref = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE record_id = ?
                """, (title, content_ref, previous["record_id"]))
            row = conn.execute("""
                SELECT record_id, owner_account_id, source_session_id, title,
                       content_ref, updated_at
                FROM shared_session_index
                WHERE owner_account_id = ? AND source_session_id = ?
            """, (owner, source_id)).fetchone()
        return SharedSessionRecord(
            row["record_id"], row["owner_account_id"], row["source_session_id"],
            row["title"], row["content_ref"], row["updated_at"],
        )

    def list_accessible_sessions(
        self, requesting_account_id: str, owner_account_id: Optional[str] = None,
        search: Optional[str] = None, limit: int = 100, offset: int = 0,
    ) -> list[SharedSessionRecord]:
        """Search/list shared sessions with stable pagination for any registered account."""
        requester = self._require_id(requesting_account_id, "requesting_account_id")
        owner = self._require_id(owner_account_id, "owner_account_id") if owner_account_id else None
        if not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        if not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        term = search.strip() if isinstance(search, str) else ""
        if len(term) > 256:
            raise ValueError("search must be at most 256 characters")
        with self._connect() as conn:
            if not conn.execute(
                "SELECT 1 FROM workbuddy_account_bindings WHERE workbuddy_account_id = ?",
                (requester,),
            ).fetchone():
                raise KeyError(f"Unknown WorkBuddy account: {requester}")
            clauses = []
            params = []
            if owner:
                clauses.append("owner_account_id = ?")
                params.append(owner)
            if term:
                escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                clauses.append("title LIKE ? ESCAPE '\\'")
                params.append(f"%{escaped}%")
            query = """
                SELECT record_id, owner_account_id, source_session_id, title,
                       content_ref, updated_at
                FROM shared_session_index
            """
            if clauses:
                query += " WHERE " + " AND ".join(clauses)
            query += " ORDER BY updated_at DESC, record_id LIMIT ? OFFSET ?"
            rows = conn.execute(query, (*params, limit, offset)).fetchall()
        return [SharedSessionRecord(
            row["record_id"], row["owner_account_id"], row["source_session_id"],
            row["title"], row["content_ref"], row["updated_at"],
        ) for row in rows]

    def list_accessible_session_revisions(
        self, requesting_account_id: str, record_id: str,
    ) -> list[SharedSessionRevision]:
        """Return prior immutable session references while retaining source ownership."""
        requester = self._require_id(requesting_account_id, "requesting_account_id")
        identifier = self._require_id(record_id, "record_id")
        with self._connect() as conn:
            if not conn.execute(
                "SELECT 1 FROM workbuddy_account_bindings WHERE workbuddy_account_id = ?",
                (requester,),
            ).fetchone():
                raise KeyError(f"Unknown WorkBuddy account: {requester}")
            if not conn.execute(
                "SELECT 1 FROM shared_session_index WHERE record_id = ?", (identifier,)
            ).fetchone():
                raise KeyError(f"Unknown shared session: {identifier}")
            rows = conn.execute("""
                SELECT r.revision_id, r.record_id, s.owner_account_id,
                       s.source_session_id, r.title, r.content_ref, r.updated_at, r.archived_at
                FROM shared_session_revisions r
                JOIN shared_session_index s ON s.record_id = r.record_id
                WHERE r.record_id = ? ORDER BY r.revision_id DESC
            """, (identifier,)).fetchall()
        return [SharedSessionRevision(
            row["revision_id"], row["record_id"], row["owner_account_id"],
            row["source_session_id"], row["title"], row["content_ref"],
            row["updated_at"], row["archived_at"],
        ) for row in rows]

    def get_accessible_session_revision(
        self, requesting_account_id: str, revision_id: int,
    ) -> SharedSessionRevision:
        """Read a historical session revision from the shared pool."""
        requester = self._require_id(requesting_account_id, "requesting_account_id")
        if not isinstance(revision_id, int) or revision_id < 1:
            raise ValueError("revision_id must be a positive integer")
        with self._connect() as conn:
            if not conn.execute(
                "SELECT 1 FROM workbuddy_account_bindings WHERE workbuddy_account_id = ?",
                (requester,),
            ).fetchone():
                raise KeyError(f"Unknown WorkBuddy account: {requester}")
            row = conn.execute("""
                SELECT r.revision_id, r.record_id, s.owner_account_id,
                       s.source_session_id, r.title, r.content_ref, r.updated_at, r.archived_at
                FROM shared_session_revisions r
                JOIN shared_session_index s ON s.record_id = r.record_id
                WHERE r.revision_id = ?
            """, (revision_id,)).fetchone()
        if not row:
            raise KeyError(f"Unknown shared session revision: {revision_id}")
        return SharedSessionRevision(
            row["revision_id"], row["record_id"], row["owner_account_id"],
            row["source_session_id"], row["title"], row["content_ref"],
            row["updated_at"], row["archived_at"],
        )

    def get_accessible_session(
        self, requesting_account_id: str, record_id: str,
    ) -> SharedSessionRecord:
        """Read a session index entry regardless of which account owns it."""
        requester = self._require_id(requesting_account_id, "requesting_account_id")
        identifier = self._require_id(record_id, "record_id")
        with self._connect() as conn:
            if not conn.execute(
                "SELECT 1 FROM workbuddy_account_bindings WHERE workbuddy_account_id = ?",
                (requester,),
            ).fetchone():
                raise KeyError(f"Unknown WorkBuddy account: {requester}")
            row = conn.execute("""
                SELECT record_id, owner_account_id, source_session_id, title,
                       content_ref, updated_at
                FROM shared_session_index WHERE record_id = ?
            """, (identifier,)).fetchone()
        if not row:
            raise KeyError(f"Unknown shared session: {identifier}")
        return SharedSessionRecord(
            row["record_id"], row["owner_account_id"], row["source_session_id"],
            row["title"], row["content_ref"], row["updated_at"],
        )

    def list_bindings(self) -> list[AccountBinding]:
        with self._connect() as conn:
            quark = conn.execute(
                "SELECT account_key FROM shared_quark_connection WHERE singleton_id = 1"
            ).fetchone()
            rows = conn.execute("""
                SELECT workbuddy_account_id, cloud_profile_id, remote_prefix, state
                FROM workbuddy_account_bindings ORDER BY created_at, workbuddy_account_id
            """).fetchall()
        return [AccountBinding(
            r["workbuddy_account_id"], r["cloud_profile_id"],
            quark["account_key"] if quark else None, r["remote_prefix"], r["state"]
        ) for r in rows]

    def list_jobs(self, status: Optional[str] = None) -> list[PullJob]:
        with self._connect() as conn:
            query = """
                SELECT j.job_id, j.workbuddy_account_id, b.remote_prefix,
                       b.cloud_profile_id, j.status
                FROM cloud_pull_jobs j JOIN workbuddy_account_bindings b
                  USING (workbuddy_account_id)
            """
            if status:
                rows = conn.execute(query + " WHERE j.status = ? ORDER BY j.job_id",
                                    (status,)).fetchall()
            else:
                rows = conn.execute(query + " ORDER BY j.job_id").fetchall()
        return [PullJob(
            r["job_id"], r["workbuddy_account_id"], r["remote_prefix"],
            r["cloud_profile_id"], r["status"]
        ) for r in rows]

    def transition_job(self, job_id: int, next_status: str,
                       error_code: Optional[str] = None) -> None:
        """Advance a pull job; invalid transitions fail closed."""
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT workbuddy_account_id, status FROM cloud_pull_jobs WHERE job_id = ?",
                (job_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"Unknown pull job: {job_id}")
            if next_status not in self._TRANSITIONS.get(row["status"], set()):
                raise ValueError(f"Invalid pull job transition: {row['status']} -> {next_status}")
            conn.execute("""
                UPDATE cloud_pull_jobs SET status = ?, error_code = ?,
                    updated_at = CURRENT_TIMESTAMP WHERE job_id = ?
            """, (next_status, error_code, job_id))
            binding_state = "available" if next_status == "available" else (
                "failed" if next_status == "failed" else next_status
            )
            conn.execute("""
                UPDATE workbuddy_account_bindings SET state = ?,
                    updated_at = CURRENT_TIMESTAMP WHERE workbuddy_account_id = ?
            """, (binding_state, row["workbuddy_account_id"]))

    def retry_failed(self, workbuddy_account_id: str) -> Optional[PullJob]:
        account_id = self._require_id(workbuddy_account_id, "workbuddy_account_id")
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            connected = conn.execute(
                "SELECT 1 FROM shared_quark_connection WHERE singleton_id = 1"
            ).fetchone()
            if not connected:
                return None
            exists = conn.execute("""
                SELECT 1 FROM workbuddy_account_bindings
                WHERE workbuddy_account_id = ?
            """, (account_id,)).fetchone()
            if not exists:
                raise KeyError(f"Unknown WorkBuddy account: {account_id}")
            self._enqueue_if_idle(conn, account_id)
            conn.execute("""
                UPDATE workbuddy_account_bindings SET state = 'queued',
                    updated_at = CURRENT_TIMESTAMP WHERE workbuddy_account_id = ?
            """, (account_id,))
            row = conn.execute("""
                SELECT j.job_id, j.workbuddy_account_id, b.remote_prefix,
                       b.cloud_profile_id, j.status
                FROM cloud_pull_jobs j JOIN workbuddy_account_bindings b
                  USING (workbuddy_account_id)
                WHERE j.workbuddy_account_id = ? AND j.status = 'queued'
                ORDER BY j.job_id DESC LIMIT 1
            """, (account_id,)).fetchone()
        if not row:
            return None
        return PullJob(row["job_id"], row["workbuddy_account_id"], row["remote_prefix"],
                       row["cloud_profile_id"], row["status"])
