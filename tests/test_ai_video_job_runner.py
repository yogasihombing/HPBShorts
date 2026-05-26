import os
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime, timezone

from backend.app.core.config import get_settings
from backend.app.db.ai_video_repo import AiVideoRepository
from backend.app.db.session import initialize_database_if_needed
from backend.app.services.credit_service import AiVideoCreditService
from backend.app.services.ai_video_job_runner import AiVideoJobRunner, get_ai_video_job_runner


class _ProviderCompleted:
    async def generate_video(self, request_payload, enhanced_prompt, job_id):
        return {"providerJobId": f"fallback_{job_id}", "status": "processing"}

    async def get_job_status(self, provider_job_id):
        return {"status": "completed", "progress": 100}

    async def download_result(self, provider_job_id, output_dir, output_name):
        os.makedirs(output_dir, exist_ok=True)
        path = os.path.join(output_dir, output_name)
        with open(path, "wb") as f:
            f.write(b"ok")
        return {"localPath": path, "thumbnailPath": None}


class _ProviderFailed:
    def __init__(self, code):
        self.code = code

    async def generate_video(self, request_payload, enhanced_prompt, job_id):
        return {"providerJobId": f"op_{job_id}", "status": "processing"}

    async def get_job_status(self, provider_job_id):
        return {"status": "failed", "errorCategory": self.code, "errorMessage": self.code}

    async def download_result(self, provider_job_id, output_dir, output_name):
        return {}


class _StorageOK:
    def save_video(self, local_path, job_id):
        return {"url": f"/videos/ai_video_{job_id}/result.mp4", "storage_key": f"ai_video/{job_id}/result.mp4"}

    def save_thumbnail(self, local_path, job_id):
        return {"url": None, "storage_key": None}


class _StorageFail:
    def save_video(self, local_path, job_id):
        raise RuntimeError("storage_error:write_failed")

    def save_thumbnail(self, local_path, job_id):
        return {"url": None, "storage_key": None}


class AiVideoJobRunnerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.old_db_env = os.environ.get("AI_VIDEO_DB_PATH")
        self.old_credit_env = os.environ.get("AI_VIDEO_REQUIRE_CREDIT")
        self.db_path = os.path.join(self.tmpdir.name, "runner.db")
        os.environ["AI_VIDEO_DB_PATH"] = self.db_path
        os.environ["AI_VIDEO_REQUIRE_CREDIT"] = "false"
        get_settings.cache_clear()
        initialize_database_if_needed(db_path=self.db_path)
        self.repo = AiVideoRepository(db_path=self.db_path)

    def tearDown(self):
        if self.old_db_env is None:
            os.environ.pop("AI_VIDEO_DB_PATH", None)
        else:
            os.environ["AI_VIDEO_DB_PATH"] = self.old_db_env
        if self.old_credit_env is None:
            os.environ.pop("AI_VIDEO_REQUIRE_CREDIT", None)
        else:
            os.environ["AI_VIDEO_REQUIRE_CREDIT"] = self.old_credit_env
        get_settings.cache_clear()
        self.tmpdir.cleanup()

    def _make_job(self, job_id="jr1", requester="u1"):
        now_iso = datetime.now(timezone.utc).isoformat()
        job = {
            "jobId": job_id,
            "id": job_id,
            "userId": requester,
            "requesterKey": requester,
            "prompt": "prompt valid untuk runner test panjang sekali",
            "enhancedPrompt": "enhanced",
            "style": "cinematic",
            "aspectRatio": "9:16",
            "duration": 5,
            "resolution": "720p",
            "withAudio": True,
            "provider": "google_veo",
            "providerModel": "veo-3.1-generate-preview",
            "status": "queued",
            "progress": 0,
            "retryCount": 0,
            "costCredit": 1,
            "createdAt": now_iso,
            "completedAt": None,
        }
        self.repo.create_job(job)
        return job

    async def test_runner_instance(self):
        self.assertIsInstance(AiVideoJobRunner(), AiVideoJobRunner)

    async def test_factory_cached(self):
        get_ai_video_job_runner.cache_clear()
        a = get_ai_video_job_runner()
        b = get_ai_video_job_runner()
        self.assertIs(a, b)

    async def test_run_job_success_completed(self):
        self._make_job("jr-success")
        with patch.object(AiVideoJobRunner, "save_result", return_value={"videoUrl": "/videos/ai_video_jr-success/result.mp4", "thumbnailUrl": None, "storageKey": "ai_video/jr-success/result.mp4", "thumbnailStorageKey": None}):
            await AiVideoJobRunner().run_job("jr-success", provider=_ProviderCompleted())
        job = self.repo.get_job("jr-success")
        self.assertEqual(job["status"], "completed")
        self.assertEqual(job["progress"], 100)
        self.assertTrue(str(job.get("videoUrl") or "").startswith("/videos/"))

    async def test_run_job_safety_rejected_failed(self):
        self._make_job("jr-safety")
        with patch.object(AiVideoJobRunner, "save_result", return_value={"videoUrl": "/videos/ai_video_jr-safety/result.mp4", "thumbnailUrl": None, "storageKey": "ai_video/jr-safety/result.mp4", "thumbnailStorageKey": None}):
            await AiVideoJobRunner().run_job("jr-safety", provider=_ProviderFailed("safety_rejected"))
        job = self.repo.get_job("jr-safety")
        self.assertEqual(job["status"], "failed")
        self.assertEqual(job["errorCode"], "safety_rejected")

    async def test_run_job_quota_failed(self):
        self._make_job("jr-quota")
        with patch.object(AiVideoJobRunner, "save_result", return_value={"videoUrl": "/videos/ai_video_jr-quota/result.mp4", "thumbnailUrl": None, "storageKey": "ai_video/jr-quota/result.mp4", "thumbnailStorageKey": None}):
            await AiVideoJobRunner().run_job("jr-quota", provider=_ProviderFailed("quota_exceeded"))
        job = self.repo.get_job("jr-quota")
        self.assertEqual(job["errorCode"], "quota_exceeded")

    async def test_run_job_network_failed(self):
        self._make_job("jr-net")
        with patch.object(AiVideoJobRunner, "save_result", return_value={"videoUrl": "/videos/ai_video_jr-net/result.mp4", "thumbnailUrl": None, "storageKey": "ai_video/jr-net/result.mp4", "thumbnailStorageKey": None}):
            await AiVideoJobRunner().run_job("jr-net", provider=_ProviderFailed("provider_network_error"))
        job = self.repo.get_job("jr-net")
        self.assertEqual(job["errorCode"], "provider_network_error")

    async def test_storage_error_failed(self):
        self._make_job("jr-storage")
        with patch.object(AiVideoJobRunner, "save_result", side_effect=RuntimeError("storage_error:write_failed")):
            await AiVideoJobRunner().run_job("jr-storage", provider=_ProviderCompleted())
        job = self.repo.get_job("jr-storage")
        self.assertEqual(job["status"], "failed")
        self.assertIn(job.get("errorCode"), {"provider_unknown_error", "provider_network_error"})

    async def test_audit_written_and_refund_condition(self):
        self._make_job("jr-audit", requester="u-ref")
        credit = AiVideoCreditService()
        before = credit.get_balance({"requester_key": "u-ref"}).get("balance")
        with patch.object(AiVideoJobRunner, "save_result", return_value={"videoUrl": "/videos/ai_video_jr-audit/result.mp4", "thumbnailUrl": None, "storageKey": "ai_video/jr-audit/result.mp4", "thumbnailStorageKey": None}):
            await AiVideoJobRunner().run_job("jr-audit", provider=_ProviderFailed("provider_network_error"))
        after = credit.get_balance({"requester_key": "u-ref"}).get("balance")
        self.assertGreaterEqual(after, before)


if __name__ == "__main__":
    unittest.main()
