import sqlite3
from datetime import datetime, timezone
from typing import Dict

from ..core.config import (
    settings,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _database_health() -> str:
    try:
        if settings.database_url and settings.database_url.startswith("postgresql"):
            # Optional dependency in production deployments.
            import sqlalchemy  # pyright: ignore[reportMissingImports]
            from sqlalchemy import text  # pyright: ignore[reportMissingImports]

            eng = sqlalchemy.create_engine(settings.database_url.replace("+asyncpg", "+psycopg2"), pool_pre_ping=True)
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            eng.dispose()
            return "ok"

        conn = sqlite3.connect(settings.ai_video_db_path, check_same_thread=False)
        try:
            cur = conn.cursor()
            cur.execute("SELECT 1")
            row = cur.fetchone()
            return "ok" if row else "error"
        finally:
            conn.close()
    except Exception:
        return "error"


def _storage_health() -> str:
    try:
        if settings.storage_mode == "s3":
            # Keep readiness conservative: config for S3 must exist.
            req = [
                settings.ai_video_storage_bucket,
                settings.ai_video_storage_access_key_id,
                settings.ai_video_storage_secret_access_key,
            ]
            if not all(req):
                return "error"
        return "ok"
    except Exception:
        return "error"


def health_live_payload() -> Dict[str, str]:
    return {"status": "ok", "timestamp": _now_iso()}


def health_ready_payload() -> Dict[str, object]:
    db_status = _database_health()
    storage_status = _storage_health()
    provider_configured = settings.provider_configured
    overall = "ok" if db_status == "ok" and storage_status == "ok" and provider_configured else "error"
    return {
        "status": overall,
        "appEnv": settings.app_env,
        "database": db_status,
        "storage": storage_status,
        "providerConfigured": provider_configured,
        "timestamp": _now_iso(),
    }
