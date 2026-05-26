import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from backend.app.core.config import get_settings
from backend.app.db.ai_video_repo import AiVideoRepository
from backend.app.db.session import initialize_database_if_needed
from backend.app.services.ai_video_service import AiVideoService


class AiVideoMutationServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.old_env = {k: os.environ.get(k) for k in (
            "AI_VIDEO_DB_PATH", "AI_VIDEO_PROVIDER", "AI_VIDEO_USE_FALLBACK",
            "AI_VIDEO_REQUIRE_CREDIT", "ADMIN_API_KEY",
        )}
        self.db_path = os.path.join(self.tmpdir.name, "mutation.db")
        os.environ["AI_VIDEO_DB_PATH"] = self.db_path
        os.environ["AI_VIDEO_PROVIDER"] = "google_veo"
        os.environ["AI_VIDEO_USE_FALLBACK"] = "true"
        os.environ["AI_VIDEO_REQUIRE_CREDIT"] = "false"
        os.environ["ADMIN_API_KEY"] = "adminkey"
        get_settings.cache_clear()
        initialize_database_if_needed(db_path=self.db_path)
        self.repo = AiVideoRepository(db_path=self.db_path)

    def tearDown(self):
        for key, value in self.old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        get_settings.cache_clear()
        self.tmpdir.cleanup()

    def _request(self, user_id="u1", admin=False):
        headers = {"X-User-Id": user_id, "User-Agent": "test"}
        if admin:
            headers["X-Admin-Api-Key"] = "adminkey"
        req = SimpleNamespace()
        req.headers = headers
        req.client = SimpleNamespace(host="127.0.0.1")
        req.state = SimpleNamespace()
        return req

    async def test_generate_invalid_prompt_error_shape(self):
        svc = AiVideoService()
        req = SimpleNamespace(prompt="short", style="cinematic", aspectRatio="9:16", duration=5, resolution="720p", withAudio=True)
        resp = await svc.generate_video(req, self._request("u1"))
        self.assertEqual(resp.status_code, 400)
        data = resp.body.decode()
        self.assertIn("errorCode", data)
        self.assertIn("detail", data)

    async def test_generate_valid_fallback_returns_job(self):
        svc = AiVideoService()
        req = SimpleNamespace(prompt="ini prompt valid sangat panjang untuk testing service", style="cinematic", aspectRatio="9:16", duration=5, resolution="720p", withAudio=True)
        with patch("backend.app.services.legacy_ai_video_adapter.legacy_dispatch_background_job", return_value=None) as dispatched:
            out = await svc.generate_video(req, self._request("u1"))
        self.assertIn("jobId", out)
        self.assertEqual(out["status"], "queued")
        self.assertTrue(dispatched.called)

    async def test_generate_daily_limit_exceeded(self):
        old_limit = os.environ.get("AI_VIDEO_DAILY_LIMIT")
        os.environ["AI_VIDEO_DAILY_LIMIT"] = "0"
        get_settings.cache_clear()
        try:
            svc = AiVideoService()
            req = SimpleNamespace(prompt="ini prompt valid sangat panjang untuk testing service", style="cinematic", aspectRatio="9:16", duration=5, resolution="720p", withAudio=True)
            resp = await svc.generate_video(req, self._request("u2"))
            self.assertEqual(resp.status_code, 429)
        finally:
            if old_limit is None:
                os.environ.pop("AI_VIDEO_DAILY_LIMIT", None)
            else:
                os.environ["AI_VIDEO_DAILY_LIMIT"] = old_limit
            get_settings.cache_clear()

    async def test_generate_insufficient_credit(self):
        os.environ["AI_VIDEO_REQUIRE_CREDIT"] = "true"
        get_settings.cache_clear()
        self.repo.get_or_create_wallet(requester_key="u3")
        self.repo.deduct_credit(requester_key="u3", amount=self.repo.get_credit_balance(requester_key="u3"))
        svc = AiVideoService()
        req = SimpleNamespace(prompt="ini prompt valid sangat panjang untuk testing service", style="cinematic", aspectRatio="9:16", duration=10, resolution="1080p", withAudio=True)
        resp = await svc.generate_video(req, self._request("u3"))
        self.assertEqual(resp.status_code, 402)

    async def test_retry_safety_rejected_blocked(self):
        job_id = "mut-retry-1"
        self.repo.create_job({
            "jobId": job_id, "id": job_id, "userId": "u4", "requesterKey": "u4",
            "prompt": "prompt valid retry satu dua tiga empat", "enhancedPrompt": "enhanced",
            "style": "cinematic", "aspectRatio": "9:16", "duration": 5, "resolution": "720p",
            "withAudio": True, "status": "failed", "progress": 100, "errorCategory": "safety_rejected",
            "retryCount": 0, "createdAt": "2026-01-01T00:00:00+00:00", "completedAt": "2026-01-01T00:00:00+00:00",
            "provider": "google_veo", "providerModel": "veo-3.1-generate-preview",
        })
        svc = AiVideoService()
        resp = await svc.retry_job(job_id, self._request("u4"))
        self.assertEqual(resp.status_code, 400)

    async def test_admin_cancel_compatible(self):
        job_id = "mut-cancel-1"
        self.repo.create_job({
            "jobId": job_id, "id": job_id, "userId": "admin", "requesterKey": "admin",
            "prompt": "prompt", "enhancedPrompt": "enhanced", "style": "cinematic", "aspectRatio": "9:16",
            "duration": 5, "resolution": "720p", "withAudio": True, "status": "processing", "progress": 50,
            "createdAt": "2026-01-01T00:00:00+00:00", "provider": "google_veo", "providerModel": "veo-3.1-generate-preview",
        })
        svc = AiVideoService()
        out = await svc.cancel_admin_job(job_id, self._request("admin", admin=True))
        self.assertIn("jobId", out)
        self.assertIn("status", out)

    async def test_admin_cleanup_compatible(self):
        svc = AiVideoService()
        out = await svc.cleanup_old_jobs(self._request("admin", admin=True))
        self.assertIn("scanned", out)
        self.assertIn("removed", out)


if __name__ == "__main__":
    unittest.main()
