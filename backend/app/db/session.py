"""Database session helpers for AI Video repository (Phase 6G).

Compatibility-first: keep raw SQL and SQLite behavior aligned with legacy app.py.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

from ..core.config import Settings, get_settings, mask_secret


def get_database_url(settings: Optional[Settings] = None) -> str:
    s = settings or get_settings()
    return (s.database_url or "").strip()


def is_sqlite_url(database_url: str) -> bool:
    lower = (database_url or "").strip().lower()
    return lower.startswith("sqlite")


def _default_sqlite_path(settings: Optional[Settings] = None) -> str:
    s = settings or get_settings()
    env_override = (os.environ.get("AI_VIDEO_DB_PATH") or "").strip()
    if env_override:
        return env_override
    return s.ai_video_db_path


def resolve_ai_video_db_path(settings: Optional[Settings] = None, explicit_path: Optional[str] = None) -> str:
    if explicit_path:
        return explicit_path
    database_url = get_database_url(settings)
    if is_sqlite_url(database_url):
        # sqlite:///relative/path.db or sqlite:////abs/path.db
        cleaned = database_url.split("sqlite:///")[-1] if "sqlite:///" in database_url else ""
        if cleaned:
            return cleaned
    return _default_sqlite_path(settings)


def _ensure_parent(path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)


def get_connection(settings: Optional[Settings] = None, db_path: Optional[str] = None) -> sqlite3.Connection:
    path = resolve_ai_video_db_path(settings=settings, explicit_path=db_path)
    _ensure_parent(path)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def close_connection_safe(conn: Optional[sqlite3.Connection]) -> None:
    if conn is None:
        return
    try:
        conn.close()
    except Exception:
        pass


@contextmanager
def connection_scope(settings: Optional[Settings] = None, db_path: Optional[str] = None) -> Iterator[sqlite3.Connection]:
    conn: Optional[sqlite3.Connection] = None
    try:
        conn = get_connection(settings=settings, db_path=db_path)
        yield conn
        conn.commit()
    finally:
        close_connection_safe(conn)


def initialize_database_if_needed(settings: Optional[Settings] = None, db_path: Optional[str] = None) -> None:
    path = resolve_ai_video_db_path(settings=settings, explicit_path=db_path)
    _ensure_parent(path)
    with connection_scope(settings=settings, db_path=path) as conn:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_video_jobs (
              id TEXT PRIMARY KEY,
              user_id TEXT NULL,
              requester_key TEXT NOT NULL,
              original_job_id TEXT NULL,
              prompt TEXT NOT NULL,
              enhanced_prompt TEXT NOT NULL,
              style TEXT NOT NULL,
              aspect_ratio TEXT NOT NULL,
              duration INTEGER NOT NULL,
              resolution TEXT NOT NULL,
              with_audio INTEGER NOT NULL,
              provider TEXT NOT NULL,
              provider_model TEXT NOT NULL,
              provider_operation_id TEXT NULL,
              status TEXT NOT NULL,
              progress INTEGER NOT NULL DEFAULT 0,
              video_url TEXT NULL,
              thumbnail_url TEXT NULL,
              storage_key TEXT NULL,
              thumbnail_storage_key TEXT NULL,
              error_code TEXT NULL,
              error_message TEXT NULL,
              provider_error_category TEXT NULL,
              provider_error_detail TEXT NULL,
              retry_count INTEGER NOT NULL DEFAULT 0,
              cost_credit INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              completed_at TEXT NULL,
              failed_at TEXT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_video_usage (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_id TEXT NULL,
              requester_key TEXT NOT NULL,
              date TEXT NOT NULL,
              total_generated INTEGER NOT NULL DEFAULT 0,
              total_failed INTEGER NOT NULL DEFAULT 0,
              total_credit_used INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              UNIQUE(requester_key, date)
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_video_audit_logs (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              job_id TEXT NOT NULL,
              user_id TEXT NULL,
              action TEXT NOT NULL,
              previous_status TEXT NULL,
              new_status TEXT NULL,
              metadata_json TEXT NULL,
              created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_video_credit_wallets (
              requester_key TEXT PRIMARY KEY,
              balance INTEGER NOT NULL DEFAULT 0,
              updated_at TEXT NOT NULL
            )
            """
        )


def masked_database_url(settings: Optional[Settings] = None) -> str:
    raw = get_database_url(settings)
    if not raw:
        return ""
    if "@" not in raw:
        return raw
    head, tail = raw.rsplit("@", 1)
    return f"{mask_secret(head, visible=2)}@{tail}"
