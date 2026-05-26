import asyncio
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from backend.app import legacy_app


def _write_meta(tmpdir, job_id, clip):
    job_dir = os.path.join(tmpdir, job_id)
    os.makedirs(job_dir, exist_ok=True)
    with open(os.path.join(job_dir, "sample_metadata.json"), "w", encoding="utf-8") as f:
        json.dump({"shorts": [clip], "transcript": {"segments": []}}, f)
    with open(os.path.join(job_dir, "clip.mp4"), "wb") as f:
        f.write(b"00")


class _DummyResponse:
    status_code = 200

    def json(self):
        return {"ok": True}

    @property
    def text(self):
        return "ok"


class _DummyClient:
    captured = []

    def __init__(self, timeout=None):
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def post(self, url, headers=None, data=None, files=None):
        _DummyClient.captured.append({"url": url, "headers": headers, "data": dict(data or {})})
        return _DummyResponse()


class PublishPayloadContractTests(unittest.TestCase):
    def test_publish_uses_platform_packages_when_available(self):
        _DummyClient.captured = []
        with tempfile.TemporaryDirectory() as tmpdir:
            clip = {
                "video_url": "/videos/job-c/clip.mp4",
                "video_title_for_youtube_short": "Old YT",
                "video_description_for_tiktok": "Old TT",
                "video_description_for_instagram": "Old IG",
                "platform_packages": {
                    "tiktok": {"title": "TT Title", "caption": "TT Cap", "hashtags": ["#tt"], "tone": "hook_first", "source": "manual"},
                    "instagram": {"title": "IG Title", "caption": "IG Cap", "hashtags": ["#ig"], "tone": "light_storytelling", "source": "manual"},
                    "youtube": {"title": "YT Title", "caption": "YT Cap", "hashtags": ["#yt"], "tone": "clarity_keyword", "source": "manual"},
                },
            }
            _write_meta(tmpdir, "job-c", clip)
            req = legacy_app.SocialPostRequest(
                job_id="job-c",
                clip_index=0,
                api_key="k",
                user_id="u",
                platforms=["tiktok", "instagram", "youtube"],
            )
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(legacy_app, "PUBLISH_QA_ENABLED", False), patch.object(legacy_app.httpx, "Client", _DummyClient):
                asyncio.run(legacy_app.post_to_socials(req))
        payload = _DummyClient.captured[0]["data"]
        self.assertIn("#tt", payload.get("tiktok_title", ""))
        self.assertIn("#ig", payload.get("instagram_title", ""))
        self.assertEqual(payload.get("youtube_title"), "YT Title")
        self.assertIn("#yt", payload.get("youtube_description", ""))

    def test_publish_fallback_old_behavior_when_missing_package(self):
        _DummyClient.captured = []
        with tempfile.TemporaryDirectory() as tmpdir:
            clip = {
                "video_url": "/videos/job-d/clip.mp4",
                "video_title_for_youtube_short": "Old YT",
                "video_description_for_tiktok": "Old TT",
                "video_description_for_instagram": "Old IG",
            }
            _write_meta(tmpdir, "job-d", clip)
            req = legacy_app.SocialPostRequest(
                job_id="job-d",
                clip_index=0,
                api_key="k",
                user_id="u",
                platforms=["youtube"],
            )
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(legacy_app, "PUBLISH_QA_ENABLED", False), patch.object(legacy_app.httpx, "Client", _DummyClient):
                asyncio.run(legacy_app.post_to_socials(req))
        payload = _DummyClient.captured[0]["data"]
        self.assertEqual(payload.get("youtube_title"), "Old YT")


if __name__ == "__main__":
    unittest.main()
