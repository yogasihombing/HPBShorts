import asyncio
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import legacy_app


def _meta(tmpdir, job_id, shorts):
    job_dir = os.path.join(tmpdir, job_id)
    os.makedirs(job_dir, exist_ok=True)
    with open(os.path.join(job_dir, "sample_metadata.json"), "w", encoding="utf-8") as f:
        json.dump({"shorts": shorts, "transcript": {"segments": []}}, f)
    for idx in range(len(shorts)):
        with open(os.path.join(job_dir, f"clip{idx+1}.mp4"), "wb") as fp:
            fp.write(b"00")


class _DummyResp:
    status_code = 200

    def json(self):
        return {"ok": True}

    @property
    def text(self):
        return "ok"


class _DummyClient:
    calls = 0

    def __init__(self, timeout=None):
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def post(self, *args, **kwargs):
        _DummyClient.calls += 1
        return _DummyResp()


class QualityGatePublishIntegrationTests(unittest.TestCase):
    def test_publish_blocked_on_high_severity(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _meta(
                tmpdir,
                "job-q1",
                [{"video_url": "/videos/job-q1/clip1.mp4", "audio_meta": {"peak": 0.99}}],
            )
            req = legacy_app.SocialPostRequest(
                job_id="job-q1", clip_index=0, api_key="k", user_id="u", platforms=["tiktok"]
            )
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(legacy_app, "PUBLISH_QA_ENABLED", False), patch.object(legacy_app.httpx, "Client", _DummyClient):
                with self.assertRaises(HTTPException) as ctx:
                    asyncio.run(legacy_app.post_to_socials(req))
            self.assertEqual(ctx.exception.status_code, 422)

    def test_publish_warning_allows_publish(self):
        _DummyClient.calls = 0
        with tempfile.TemporaryDirectory() as tmpdir:
            _meta(
                tmpdir,
                "job-q2",
                [{"video_url": "/videos/job-q2/clip1.mp4", "subtitle_lines": ["x" * 35]}],
            )
            req = legacy_app.SocialPostRequest(
                job_id="job-q2", clip_index=0, api_key="k", user_id="u", platforms=["youtube"]
            )
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(legacy_app, "PUBLISH_QA_ENABLED", False), patch.object(legacy_app.httpx, "Client", _DummyClient):
                out = asyncio.run(legacy_app.post_to_socials(req))
            self.assertEqual(out["quality_gate_v2"]["status"], "warning")
            self.assertEqual(out["qa_status"], "warning")
            self.assertEqual(_DummyClient.calls, 1)

    def test_batch_publish_partial_with_blocked_warning_passed(self):
        _DummyClient.calls = 0
        with tempfile.TemporaryDirectory() as tmpdir:
            _meta(
                tmpdir,
                "job-q3",
                [
                    {"video_url": "/videos/job-q3/clip1.mp4", "audio_meta": {"peak": 0.4}},  # passed
                    {"video_url": "/videos/job-q3/clip2.mp4", "audio_meta": {"peak": 0.99}},  # blocked
                    {"video_url": "/videos/job-q3/clip3.mp4", "subtitle_lines": ["x" * 35]},  # warning
                ],
            )
            req = legacy_app.BatchPublishRequest(
                job_id="job-q3",
                clip_ids=["clip_1", "clip_2", "clip_3"],
                api_key="k",
                user_id="u",
                platforms=["tiktok"],
            )
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(legacy_app, "PUBLISH_QA_ENABLED", False), patch.object(legacy_app.httpx, "Client", _DummyClient):
                out = asyncio.run(legacy_app.batch_publish(req))
            self.assertEqual(out["summary"]["failed"], 1)
            self.assertEqual(out["summary"]["success"], 2)
            qa_map = {item["clip_id"]: item.get("qa_status") for item in out["results"]}
            self.assertEqual(qa_map.get("clip_2"), "blocked")

    def test_idempotent_already_published(self):
        _DummyClient.calls = 0
        with tempfile.TemporaryDirectory() as tmpdir:
            _meta(tmpdir, "job-q4", [{"video_url": "/videos/job-q4/clip1.mp4", "audio_meta": {"peak": 0.4}}])
            req = legacy_app.BatchPublishRequest(
                job_id="job-q4",
                clip_ids=["clip_1"],
                api_key="k",
                user_id="u",
                platforms=["tiktok"],
            )
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(legacy_app, "PUBLISH_QA_ENABLED", False), patch.object(legacy_app.httpx, "Client", _DummyClient):
                first = asyncio.run(legacy_app.batch_publish(req))
                second = asyncio.run(legacy_app.batch_publish(req))
            self.assertEqual(first["summary"]["success"], 1)
            self.assertEqual(second["summary"]["skipped"], 1)


if __name__ == "__main__":
    unittest.main()
