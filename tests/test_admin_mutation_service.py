import os
import tempfile
import unittest

from backend.app.core.config import get_settings
from backend.app.db.ai_video_repo import AiVideoRepository
from backend.app.db.session import initialize_database_if_needed
from backend.app.services.ai_video_service import AiVideoService


class _Req:
    def __init__(self, admin_key="adminkey"):
        self.headers = {"X-Admin-Api-Key": admin_key, "User-Agent": "test"}
        self.client = type("C", (), {"host": "127.0.0.1"})()
        self.state = type("S", (), {})()


class AdminMutationServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.old_env = {k: os.environ.get(k) for k in ("AI_VIDEO_DB_PATH", "ADMIN_API_KEY")}
        self.db_path = os.path.join(self.tmpdir.name, "admin_mut.db")
        os.environ["AI_VIDEO_DB_PATH"] = self.db_path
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

    async def test_admin_cancel_existing(self):
        job_id = "adm-cancel-1"
        self.repo.create_job({
            "jobId": job_id, "id": job_id, "userId": "u", "requesterKey": "u",
            "prompt": "p", "enhancedPrompt": "e", "style": "cinematic", "aspectRatio": "9:16",
            "duration": 5, "resolution": "720p", "withAudio": True, "status": "processing", "progress": 30,
            "createdAt": "2026-01-01T00:00:00+00:00", "provider": "google_veo", "providerModel": "veo-3.1-generate-preview",
        })
        out = await AiVideoService().cancel_admin_job(job_id, _Req())
        self.assertEqual(out["jobId"], job_id)
        self.assertIn(out["status"], {"failed", "completed"})

    async def test_admin_cancel_missing(self):
        with self.assertRaises(Exception):
            await AiVideoService().cancel_admin_job("missing", _Req())

    async def test_cleanup_keeps_active(self):
        job_id = "active-job"
        folder = os.path.join(get_settings().output_dir, f"ai_video_{job_id}")
        os.makedirs(folder, exist_ok=True)
        self.repo.create_job({
            "jobId": job_id, "id": job_id, "userId": "u", "requesterKey": "u",
            "prompt": "p", "enhancedPrompt": "e", "style": "cinematic", "aspectRatio": "9:16",
            "duration": 5, "resolution": "720p", "withAudio": True, "status": "processing", "progress": 30,
            "createdAt": "2026-01-01T00:00:00+00:00", "provider": "google_veo", "providerModel": "veo-3.1-generate-preview",
        })
        out = await AiVideoService().cleanup_old_jobs(_Req())
        self.assertIn("scanned", out)
        self.assertIn("removed", out)
        self.assertTrue(os.path.isdir(folder))


if __name__ == "__main__":
    unittest.main()
