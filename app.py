"""Thin compatibility wrapper for legacy `app:app` entrypoint."""

from backend.app.main import app

__all__ = [
    "app",
]
