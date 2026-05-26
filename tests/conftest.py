"""Shared test fixtures/helpers for incremental migration away from `app.py` internals.

Note: current suite runs with `unittest discover`; these helpers are provided for
new tests and future pytest-compatible migration, without changing runtime behavior.
"""

from __future__ import annotations

import os
import tempfile
from contextlib import contextmanager
from typing import Dict, Iterator


def sample_generate_payload() -> Dict[str, object]:
    return {
        "prompt": "Ini prompt valid untuk pengujian backend AI Video.",
        "style": "cinematic",
        "aspectRatio": "9:16",
        "duration": 5,
        "resolution": "720p",
        "withAudio": True,
    }


def sample_invalid_generate_payload() -> Dict[str, object]:
    payload = sample_generate_payload()
    payload["prompt"] = "short"
    return payload


def test_requester_headers(user_id: str = "test-user") -> Dict[str, str]:
    return {"X-User-Id": user_id, "User-Agent": "test"}


def admin_headers(key: str = "adminkey") -> Dict[str, str]:
    return {"X-Admin-Api-Key": key, "User-Agent": "test"}


@contextmanager
def temp_ai_video_db_env() -> Iterator[str]:
    old = os.environ.get("AI_VIDEO_DB_PATH")
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_ai_video.db")
        os.environ["AI_VIDEO_DB_PATH"] = db_path
        try:
            yield db_path
        finally:
            if old is None:
                os.environ.pop("AI_VIDEO_DB_PATH", None)
            else:
                os.environ["AI_VIDEO_DB_PATH"] = old
