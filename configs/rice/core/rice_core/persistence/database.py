"""Banco SQLite local com migrations, integridade, retenção e backup.

O banco guarda histórico da plataforma: jobs, auditoria, eventos selecionados,
execuções de workflows, preferências e traces. NetworkManager, MPRIS, systemd
e Hyprland continuam sendo as fontes de verdade dos seus domínios.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from rice_core import paths

SCHEMA_VERSION = 2

MIGRATIONS: list[tuple[int, str]] = [
    (1, """
    CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY,
        type TEXT NOT NULL,
        module TEXT NOT NULL,
        state TEXT NOT NULL,
        progress REAL NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        started_at TEXT,
        finished_at TEXT,
        result TEXT,
        error TEXT,
        timeout REAL,
        correlation_id TEXT,
        idempotency_key TEXT,
        cancel_requested INTEGER NOT NULL DEFAULT 0,
        pid INTEGER,
        params TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_jobs_state ON jobs(state);
    CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at);
    CREATE UNIQUE INDEX IF NOT EXISTS idx_jobs_idempotency ON jobs(idempotency_key) WHERE idempotency_key IS NOT NULL;

    CREATE TABLE IF NOT EXISTS job_logs (
        job_id TEXT NOT NULL,
        seq INTEGER NOT NULL,
        timestamp TEXT NOT NULL,
        stream TEXT NOT NULL,
        line TEXT NOT NULL,
        PRIMARY KEY (job_id, seq)
    );

    CREATE TABLE IF NOT EXISTS audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        operation TEXT NOT NULL,
        capability TEXT,
        classification TEXT,
        client TEXT,
        outcome TEXT NOT NULL,
        exit_code INTEGER,
        correlation_id TEXT,
        request_id TEXT,
        duration_ms REAL,
        detail TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit(timestamp);

    CREATE TABLE IF NOT EXISTS events (
        sequence INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        schema_version TEXT NOT NULL,
        occurred_at TEXT NOT NULL,
        source TEXT NOT NULL,
        correlation_id TEXT,
        payload TEXT NOT NULL,
        persisted INTEGER NOT NULL DEFAULT 1
    );
    CREATE INDEX IF NOT EXISTS idx_events_name ON events(name);

    CREATE TABLE IF NOT EXISTS workflow_runs (
        id TEXT PRIMARY KEY,
        workflow TEXT NOT NULL,
        state TEXT NOT NULL,
        started_at TEXT NOT NULL,
        finished_at TEXT,
        correlation_id TEXT,
        result TEXT,
        job_id TEXT
    );

    CREATE TABLE IF NOT EXISTS preferences (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """),
    (2, """
    CREATE TABLE IF NOT EXISTS traces (
        trace_id TEXT NOT NULL,
        span_id TEXT NOT NULL,
        parent_span_id TEXT,
        name TEXT NOT NULL,
        started_at TEXT NOT NULL,
        duration_ms REAL,
        status TEXT,
        attributes TEXT,
        PRIMARY KEY (trace_id, span_id)
    );
    CREATE INDEX IF NOT EXISTS idx_traces_started ON traces(started_at);

    CREATE TABLE IF NOT EXISTS operations_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        operation TEXT NOT NULL,
        exit_code INTEGER,
        duration_ms REAL,
        correlation_id TEXT,
        transport TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_operations_history_timestamp ON operations_history(timestamp);
    """),
]

RETENTION = {
    "jobs_days": 30,
    "jobs_max": 1000,
    "job_log_lines": 2000,
    "audit_days": 90,
    "audit_max": 20000,
    "events_max": 5000,
    "events_days": 30,
    "traces_max": 2000,
    "workflow_runs_max": 500,
    "operations_history_max": 10000,
    "max_database_bytes": 64 * 1024 * 1024,
}

_INSTANCES: dict[str, "Database"] = {}
_INSTANCES_LOCK = threading.Lock()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def default_path() -> Path:
    override = os.environ.get("RICE_DATABASE")
    if override:
        return Path(override)
    if os.environ.get("RICE_MOCK") == "1":
        return paths.rice_state() / "mock" / "rice-mock.db"
    return paths.rice_state() / "platform" / "rice.db"


class DatabaseUnavailable(RuntimeError):
    pass


class Database:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else default_path()
        self._lock = threading.RLock()
        self._connection: sqlite3.Connection | None = None
        self.recovery: dict[str, Any] | None = None
        self.last_error: str | None = None

    def connect(self) -> sqlite3.Connection:
        with self._lock:
            if self._connection is not None:
                return self._connection
            if self.path.is_symlink():
                raise DatabaseUnavailable(f"O banco não pode ser um link simbólico: {self.path}")
            paths.ensure_private_dir(self.path.parent)
            try:
                connection = self._open()
                self._check(connection)
            except sqlite3.DatabaseError as exc:
                self._quarantine(str(exc))
                connection = self._open()
            self._migrate(connection)
            for suffix in ("", "-wal", "-shm"):
                candidate = Path(str(self.path) + suffix)
                if candidate.exists() and not candidate.is_symlink():
                    os.chmod(candidate, 0o600)
            self._connection = connection
            return connection

    def _open(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.path), timeout=10, check_same_thread=False, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=NORMAL")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")
        return connection

    def _check(self, connection: sqlite3.Connection) -> None:
        row = connection.execute("PRAGMA quick_check").fetchone()
        if row is None or row[0] != "ok":
            raise sqlite3.DatabaseError(f"verificação de integridade: {row[0] if row else 'sem resultado'}")

    def _quarantine(self, reason: str) -> None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        target = self.path.with_name(f"{self.path.name}.corrupt-{stamp}")
        moved = []
        for suffix in ("", "-wal", "-shm"):
            source = Path(str(self.path) + suffix)
            if source.exists() and not source.is_symlink():
                destination = Path(str(target) + suffix)
                shutil.move(str(source), str(destination))
                moved.append(str(destination))
        self.recovery = {"reason": reason, "quarantined": moved, "at": utc_now()}

    def _migrate(self, connection: sqlite3.Connection) -> None:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        applied = {row[0] for row in connection.execute("SELECT version FROM schema_migrations")}
        if applied and max(applied) > SCHEMA_VERSION:
            raise DatabaseUnavailable(
                f"O banco usa o schema {max(applied)}, mais novo que o suportado ({SCHEMA_VERSION})."
            )
        for version, script in MIGRATIONS:
            if version in applied:
                continue
            connection.execute("BEGIN IMMEDIATE")
            try:
                for statement in [part.strip() for part in script.split(";") if part.strip()]:
                    connection.execute(statement)
                connection.execute(
                    "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (version, utc_now())
                )
                connection.execute("COMMIT")
            except Exception:
                connection.execute("ROLLBACK")
                raise

    def execute(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Cursor:
        with self._lock:
            try:
                return self.connect().execute(sql, tuple(params))
            except sqlite3.DatabaseError as exc:
                self.last_error = str(exc)
                raise DatabaseUnavailable(str(exc)) from exc

    def query(self, sql: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
        with self._lock:
            cursor = self.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]

    def transaction(self, statements: list[tuple[str, Iterable[Any]]]) -> None:
        with self._lock:
            connection = self.connect()
            connection.execute("BEGIN IMMEDIATE")
            try:
                for sql, params in statements:
                    connection.execute(sql, tuple(params))
                connection.execute("COMMIT")
            except Exception:
                connection.execute("ROLLBACK")
                raise

    def schema_version(self) -> int:
        rows = self.query("SELECT MAX(version) AS version FROM schema_migrations")
        return int(rows[0]["version"] or 0)

    def integrity(self) -> dict[str, Any]:
        rows = self.query("PRAGMA integrity_check")
        result = rows[0][next(iter(rows[0]))] if rows else "unknown"
        return {"ok": result == "ok", "result": result, "schema_version": self.schema_version(), "path": str(self.path)}

    def backup(self, destination: Path) -> dict[str, Any]:
        destination = Path(destination)
        if destination.is_symlink():
            raise DatabaseUnavailable("O destino do backup não pode ser um link simbólico.")
        paths.ensure_private_dir(destination.parent)
        with self._lock:
            source = self.connect()
            target = sqlite3.connect(str(destination))
            try:
                source.backup(target)
            finally:
                target.close()
        os.chmod(destination, 0o600)
        check = sqlite3.connect(str(destination))
        try:
            status = check.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            check.close()
        return {"destination": str(destination), "integrity": status, "bytes": destination.stat().st_size}

    def size_bytes(self) -> int:
        total = 0
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(str(self.path) + suffix)
            if candidate.exists():
                total += candidate.stat().st_size
        return total

    def apply_retention(self, policy: dict[str, Any] | None = None) -> dict[str, int]:
        policy = {**RETENTION, **(policy or {})}
        removed: dict[str, int] = {}
        now = time.time()

        def cutoff(days: float) -> str:
            return datetime.fromtimestamp(now - days * 86400, timezone.utc).isoformat()

        with self._lock:
            connection = self.connect()
            connection.execute("BEGIN IMMEDIATE")
            try:
                finished = "('SUCCEEDED','FAILED','CANCELLED','TIMED_OUT')"
                cursor = connection.execute(
                    f"DELETE FROM jobs WHERE state IN {finished} AND COALESCE(finished_at, created_at) < ?",
                    (cutoff(policy["jobs_days"]),),
                )
                removed["jobs_expired"] = cursor.rowcount
                cursor = connection.execute(
                    f"""DELETE FROM jobs WHERE id IN (
                        SELECT id FROM jobs WHERE state IN {finished}
                        ORDER BY created_at DESC LIMIT -1 OFFSET ?)""",
                    (policy["jobs_max"],),
                )
                removed["jobs_excess"] = cursor.rowcount
                cursor = connection.execute("DELETE FROM job_logs WHERE job_id NOT IN (SELECT id FROM jobs)")
                removed["job_logs_orphaned"] = cursor.rowcount
                cursor = connection.execute("DELETE FROM audit WHERE timestamp < ?", (cutoff(policy["audit_days"]),))
                removed["audit_expired"] = cursor.rowcount
                cursor = connection.execute(
                    "DELETE FROM audit WHERE id IN (SELECT id FROM audit ORDER BY id DESC LIMIT -1 OFFSET ?)",
                    (policy["audit_max"],),
                )
                removed["audit_excess"] = cursor.rowcount
                cursor = connection.execute(
                    "DELETE FROM events WHERE occurred_at < ? OR sequence IN (SELECT sequence FROM events ORDER BY sequence DESC LIMIT -1 OFFSET ?)",
                    (cutoff(policy["events_days"]), policy["events_max"]),
                )
                removed["events"] = cursor.rowcount
                cursor = connection.execute(
                    "DELETE FROM traces WHERE trace_id IN (SELECT trace_id FROM traces GROUP BY trace_id ORDER BY MAX(started_at) DESC LIMIT -1 OFFSET ?)",
                    (policy["traces_max"],),
                )
                removed["traces"] = cursor.rowcount
                cursor = connection.execute(
                    "DELETE FROM workflow_runs WHERE id IN (SELECT id FROM workflow_runs ORDER BY started_at DESC LIMIT -1 OFFSET ?)",
                    (policy["workflow_runs_max"],),
                )
                removed["workflow_runs"] = cursor.rowcount
                cursor = connection.execute(
                    "DELETE FROM operations_history WHERE id IN (SELECT id FROM operations_history ORDER BY id DESC LIMIT -1 OFFSET ?)",
                    (policy["operations_history_max"],),
                )
                removed["operations_history"] = cursor.rowcount
                connection.execute("COMMIT")
            except Exception:
                connection.execute("ROLLBACK")
                raise
        if self.size_bytes() > policy["max_database_bytes"]:
            with self._lock:
                connection = self.connect()
                connection.execute("DELETE FROM traces")
                connection.execute("DELETE FROM operations_history WHERE id IN (SELECT id FROM operations_history ORDER BY id LIMIT (SELECT COUNT(*)/2 FROM operations_history))")
                connection.execute("VACUUM")
            removed["size_limit_cleanup"] = 1
        return removed

    def close(self) -> None:
        with self._lock:
            if self._connection is not None:
                try:
                    self._connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except sqlite3.DatabaseError:
                    pass
                self._connection.close()
                self._connection = None

    def set_preference(self, key: str, value: Any) -> None:
        self.execute(
            "INSERT INTO preferences(key, value, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, json.dumps(value, ensure_ascii=False), utc_now()),
        )

    def get_preference(self, key: str, default: Any = None) -> Any:
        rows = self.query("SELECT value FROM preferences WHERE key = ?", (key,))
        if not rows:
            return default
        return json.loads(rows[0]["value"])


def get_database(path: Path | None = None) -> Database:
    target = str(Path(path) if path else default_path())
    with _INSTANCES_LOCK:
        if target not in _INSTANCES:
            _INSTANCES[target] = Database(Path(target))
        return _INSTANCES[target]


def close_all() -> None:
    with _INSTANCES_LOCK:
        for database in _INSTANCES.values():
            database.close()
        _INSTANCES.clear()
