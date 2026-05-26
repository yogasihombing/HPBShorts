import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.config import get_settings
from backend.app.db.ai_video_repo import AiVideoRepository
from backend.app.db.session import initialize_database_if_needed


class AiVideoRepoContractTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.old_db_env = os.environ.get("AI_VIDEO_DB_PATH")
        self.old_admin_env = os.environ.get("ADMIN_API_KEY")
        self.db_path = os.path.join(self.tmpdir.name, "repo_contract.db")
        os.environ["AI_VIDEO_DB_PATH"] = self.db_path
        os.environ["ADMIN_API_KEY"] = "adminkey"
        get_settings.cache_clear()
        initialize_database_if_needed(db_path=self.db_path)
        self.repo = AiVideoRepository(db_path=self.db_path)
        self.client = TestClient(app)

    def tearDown(self):
        if self.old_db_env is None:
            os.environ.pop("AI_VIDEO_DB_PATH", None)
        else:
            os.environ["AI_VIDEO_DB_PATH"] = self.old_db_env
        if self.old_admin_env is None:
            os.environ.pop("ADMIN_API_KEY", None)
        else:
            os.environ["ADMIN_API_KEY"] = self.old_admin_env
        get_settings.cache_clear()
        self.tmpdir.cleanup()

    def test_status_shape_stable(self):
        self.repo.create_job({
            "jobId": "job-contract-1",
            "id": "job-contract-1",
            "requesterKey": "",
            "status": "completed",
            "progress": 100,
            "videoUrl": "/videos/ai_video_job-contract-1/result.mp4",
            "thumbnailUrl": None,
            "errorMessage": None,
            "errorCode": None,
            "retryCount": 0,
            "createdAt": "2026-01-01T00:00:00+00:00",
            "completedAt": "2026-01-01T00:00:00+00:00",
            "prompt": "prompt",
            "enhancedPrompt": "enhanced",
            "style": "cinematic",
            "aspectRatio": "9:16",
            "duration": 5,
            "resolution": "720p",
            "withAudio": True,
            "provider": "google_veo",
            "providerModel": "veo-3.1-generate-preview",
        })
        resp = self.client.get("/api/ai-video/status/job-contract-1", headers={"X-User-Id": "u1"})
        data = resp.json()
        if resp.status_code == 200:
            for k in ["jobId", "status", "progress", "videoUrl", "thumbnailUrl", "errorMessage", "createdAt"]:
                self.assertIn(k, data)
        else:
            self.assertEqual(resp.status_code, 404)
            self.assertIn("errorCode", data)

    def test_history_shape_stable(self):
        resp = self.client.get("/api/ai-video/history", headers={"X-User-Id": "u2"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("jobs", resp.json())

    def test_usage_shape_stable(self):
        resp = self.client.get("/api/ai-video/usage", headers={"X-User-Id": "u3"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        for k in ["dailyLimit", "usedToday", "remainingToday", "creditBalance", "requireCredit"]:
            self.assertIn(k, data)

    def test_admin_jobs_unauthorized_stable(self):
        resp = self.client.get("/api/admin/ai-video/jobs")
        self.assertIn(resp.status_code, (401, 403, 503))

    def test_admin_jobs_authorized_stable(self):
        resp = self.client.get("/api/admin/ai-video/jobs", headers={"X-Admin-Api-Key": "adminkey"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("jobs", data)
        self.assertIn("total", data)
        self.assertIn("summary", data)


if __name__ == "__main__":
    unittest.main()
