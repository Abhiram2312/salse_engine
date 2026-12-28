import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings


_lock = threading.Lock()


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _db_path() -> Path:
    settings.data_path.mkdir(parents=True, exist_ok=True)
    return settings.data_path / "sdr.sqlite"


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(_db_path(), check_same_thread=False)
    connection.row_factory = sqlite3.Row
    return connection


def init_store() -> None:
    with _lock:
        connection = _connect()
        try:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    job_id TEXT NOT NULL,
                    task_name TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    attempt INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (job_id, task_name)
                );
                CREATE TABLE IF NOT EXISTS checkpoints (
                    job_id TEXT PRIMARY KEY,
                    task_name TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    event TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            connection.commit()
        finally:
            connection.close()


def record_task(job_id: str, task_name: str, status: str, attempt: int = 1, error: str | None = None) -> None:
    init_store()
    key = f"{job_id}:{task_name}"
    with _lock:
        connection = _connect()
        try:
            connection.execute(
                """
                INSERT INTO tasks (job_id, task_name, idempotency_key, status, attempt, error, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id, task_name) DO UPDATE SET
                    status=excluded.status,
                    attempt=excluded.attempt,
                    error=excluded.error,
                    updated_at=excluded.updated_at
                """,
                (job_id, task_name, key, status, attempt, error, utc_now()),
            )
            connection.commit()
        finally:
            connection.close()


def completed_tasks(job_id: str) -> set[str]:
    init_store()
    with _lock:
        connection = _connect()
        try:
            rows = connection.execute(
                "SELECT task_name FROM tasks WHERE job_id = ? AND status = 'completed'",
                (job_id,),
            ).fetchall()
        finally:
            connection.close()
    return {row["task_name"] for row in rows}


def save_checkpoint(job_id: str, task_name: str, state: dict) -> None:
    init_store()
    with _lock:
        connection = _connect()
        try:
            connection.execute(
                """
                INSERT INTO checkpoints (job_id, task_name, state_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    task_name=excluded.task_name,
                    state_json=excluded.state_json,
                    updated_at=excluded.updated_at
                """,
                (job_id, task_name, json.dumps(state), utc_now()),
            )
            connection.commit()
        finally:
            connection.close()


def load_checkpoint(job_id: str) -> dict | None:
    init_store()
    with _lock:
        connection = _connect()
        try:
            row = connection.execute(
                "SELECT state_json FROM checkpoints WHERE job_id = ?",
                (job_id,),
            ).fetchone()
        finally:
            connection.close()
    if row is None:
        return None
    return json.loads(row["state_json"])


def append_audit(job_id: str, event: str, detail: str = "") -> None:
    init_store()
    with _lock:
        connection = _connect()
        try:
            connection.execute(
                "INSERT INTO audit_events (job_id, event, detail, created_at) VALUES (?, ?, ?, ?)",
                (job_id, event, detail, utc_now()),
            )
            connection.commit()
        finally:
            connection.close()


def list_audit(job_id: str) -> list[dict]:
    init_store()
    with _lock:
        connection = _connect()
        try:
            rows = connection.execute(
                "SELECT event, detail, created_at FROM audit_events WHERE job_id = ? ORDER BY id",
                (job_id,),
            ).fetchall()
        finally:
            connection.close()
    return [dict(row) for row in rows]
