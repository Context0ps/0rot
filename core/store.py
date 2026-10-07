"""SQLite persistence for sessions, scratchpad versions, and append-only audit."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from typing import Any, Dict, List, Optional

from core.locks import FileLock
from core.models import SessionNotFoundError, StateConflictError, ZeroRotError


_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    created_at REAL NOT NULL,
    workload_type TEXT,
    immutable_paths TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS state_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    state_json TEXT NOT NULL,
    created_at REAL NOT NULL,
    UNIQUE(session_id, version),
    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
);

CREATE TABLE IF NOT EXISTS session_head (
    session_id TEXT PRIMARY KEY,
    version INTEGER NOT NULL,
    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
);

CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    version INTEGER,
    timestamp REAL NOT NULL,
    status TEXT NOT NULL,
    diff_json TEXT NOT NULL,
    message TEXT,
    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
);
"""


class ZeroRotStore:
    """Local, append-only state store. Source of truth is SQLite.

    JSON scratchpad and JSONL audit files are optional exports for inspection.
    """

    def __init__(self, data_dir: str):
        self.data_dir = os.path.abspath(data_dir)
        os.makedirs(self.data_dir, exist_ok=True)
        self.db_path = os.path.join(self.data_dir, "zerorot.db")
        self._lock = threading.RLock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(_SCHEMA)
                conn.commit()
            finally:
                conn.close()

    def has_session(self, session_id: str) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT 1 FROM sessions WHERE session_id = ?", (session_id,)
                ).fetchone()
                return row is not None
            finally:
                conn.close()

    def create_session(
        self,
        session_id: str,
        initial_state: Dict[str, Any],
        immutable_paths: List[str],
        workload_type: Optional[str] = None,
    ) -> int:
        if not isinstance(initial_state, dict):
            raise ZeroRotError("initial_state must be a dictionary.")
        now = time.time()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                existing = conn.execute(
                    "SELECT 1 FROM sessions WHERE session_id = ?", (session_id,)
                ).fetchone()
                if existing:
                    conn.execute("ROLLBACK")
                    return self.get_version(session_id)
                conn.execute(
                    "INSERT INTO sessions (session_id, created_at, workload_type, immutable_paths) "
                    "VALUES (?, ?, ?, ?)",
                    (session_id, now, workload_type, json.dumps(list(immutable_paths))),
                )
                conn.execute(
                    "INSERT INTO state_versions (session_id, version, state_json, created_at) "
                    "VALUES (?, ?, ?, ?)",
                    (session_id, 1, json.dumps(initial_state), now),
                )
                conn.execute(
                    "INSERT INTO session_head (session_id, version) VALUES (?, ?)",
                    (session_id, 1),
                )
                conn.execute(
                    "INSERT INTO audit_events (session_id, version, timestamp, status, diff_json, message) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        session_id,
                        1,
                        now,
                        "INIT",
                        json.dumps({"changed": {}, "added": {}, "removed": {}}),
                        "Session created.",
                    ),
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        self.export_session(session_id)
        return 1

    def get_immutable_paths(self, session_id: str) -> List[str]:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT immutable_paths FROM sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if row is None:
                    raise SessionNotFoundError(f"Unknown session '{session_id}'.")
                return json.loads(row["immutable_paths"])
            finally:
                conn.close()

    def get_state(self, session_id: str) -> Dict[str, Any]:
        state, _ = self.get_state_with_version(session_id)
        return state

    def get_state_with_version(self, session_id: str) -> tuple[Dict[str, Any], int]:
        """Read a session's current state and version from one SQLite snapshot."""
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT v.state_json, h.version FROM session_head h "
                    "JOIN state_versions v ON v.session_id = h.session_id AND v.version = h.version "
                    "WHERE h.session_id = ?",
                    (session_id,),
                ).fetchone()
                if row is None:
                    raise SessionNotFoundError(f"Unknown session '{session_id}'.")
                return json.loads(row["state_json"]), int(row["version"])
            finally:
                conn.close()

    def get_state_at(self, session_id: str, version: int) -> Dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT state_json FROM state_versions WHERE session_id = ? AND version = ?",
                    (session_id, version),
                ).fetchone()
                if row is None:
                    raise SessionNotFoundError(
                        f"Session '{session_id}' has no version {version}."
                    )
                return json.loads(row["state_json"])
            finally:
                conn.close()

    def get_version(self, session_id: str) -> int:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT version FROM session_head WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if row is None:
                    raise SessionNotFoundError(f"Unknown session '{session_id}'.")
                return int(row["version"])
            finally:
                conn.close()

    def commit_state(
        self,
        session_id: str,
        new_state: Dict[str, Any],
        diff: Dict[str, Any],
        message: str,
        expected_version: Optional[int] = None,
    ) -> int:
        now = time.time()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                head = conn.execute(
                    "SELECT version FROM session_head WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if head is None:
                    conn.execute("ROLLBACK")
                    raise SessionNotFoundError(f"Unknown session '{session_id}'.")
                current_version = int(head["version"])
                if expected_version is not None and current_version != expected_version:
                    conn.execute("ROLLBACK")
                    raise StateConflictError(
                        f"Session '{session_id}' advanced from version {expected_version} "
                        f"to {current_version}; reload the state and retry."
                    )
                max_row = conn.execute(
                    "SELECT MAX(version) AS max_version FROM state_versions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                next_version = int(max_row["max_version"]) + 1
                conn.execute(
                    "INSERT INTO state_versions (session_id, version, state_json, created_at) "
                    "VALUES (?, ?, ?, ?)",
                    (session_id, next_version, json.dumps(new_state), now),
                )
                conn.execute(
                    "UPDATE session_head SET version = ? WHERE session_id = ?",
                    (next_version, session_id),
                )
                conn.execute(
                    "INSERT INTO audit_events (session_id, version, timestamp, status, diff_json, message) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        session_id,
                        next_version,
                        now,
                        "SUCCESS",
                        json.dumps(diff),
                        message,
                    ),
                )
                conn.commit()
            except SessionNotFoundError:
                raise
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        self.export_session(session_id)
        return next_version

    def record_rejection(
        self,
        session_id: str,
        diff: Dict[str, Any],
        message: str,
    ) -> None:
        now = time.time()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                head = conn.execute(
                    "SELECT version FROM session_head WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                version = int(head["version"]) if head else None
                conn.execute(
                    "INSERT INTO audit_events (session_id, version, timestamp, status, diff_json, message) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (session_id, version, now, "REJECTED", json.dumps(diff), message),
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        self.export_session(session_id)

    def rollback(self, session_id: str, to_version: int) -> Dict[str, Any]:
        state = self.get_state_at(session_id, to_version)
        now = time.time()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    "UPDATE session_head SET version = ? WHERE session_id = ?",
                    (to_version, session_id),
                )
                conn.execute(
                    "INSERT INTO audit_events (session_id, version, timestamp, status, diff_json, message) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        session_id,
                        to_version,
                        now,
                        "ROLLBACK",
                        json.dumps({"changed": {}, "added": {}, "removed": {}}),
                        f"Rolled back to version {to_version}.",
                    ),
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        self.export_session(session_id)
        return state

    def list_audit(self, session_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT version, timestamp, status, diff_json, message "
                    "FROM audit_events WHERE session_id = ? ORDER BY id ASC",
                    (session_id,),
                ).fetchall()
                events = []
                for row in rows:
                    events.append(
                        {
                            "version": row["version"],
                            "timestamp": row["timestamp"],
                            "status": row["status"],
                            "diff": json.loads(row["diff_json"]),
                            "message": row["message"],
                        }
                    )
                return events
            finally:
                conn.close()

    def session_dir(self, session_id: str) -> str:
        safe = session_id.replace("/", "_").replace("\\", "_")
        path = os.path.join(self.data_dir, "sessions", safe)
        os.makedirs(path, exist_ok=True)
        return path

    def export_session(self, session_id: str) -> None:
        """Write inspectable JSON/JSONL mirrors of the current head and audit."""
        try:
            state = self.get_state(session_id)
            events = self.list_audit(session_id)
        except SessionNotFoundError:
            return

        target = self.session_dir(session_id)
        scratchpad = os.path.join(target, "active_scratchpad.json")
        audit = os.path.join(target, "harness_audit.jsonl")
        lock_path = os.path.join(target, "active_scratchpad.lock")

        with FileLock(lock_path):
            with open(scratchpad, "w", encoding="utf-8") as handle:
                json.dump(state, handle, indent=2)
                handle.write("\n")
            with open(audit, "w", encoding="utf-8") as handle:
                for event in events:
                    handle.write(json.dumps(event, ensure_ascii=False) + "\n")
