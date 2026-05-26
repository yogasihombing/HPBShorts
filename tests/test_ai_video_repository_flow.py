import os
import tempfile
import unittest
from datetime import datetime, timezone

from backend.app.db.ai_video_repo import AiVideoRepository
from backend.app.db.session import initialize_database_if_needed
from backend.app.storage.local import LocalStorageProvider
from backend.app.storage.s3 import S3CompatibleStorageProvider


class AiVideoRepositoryFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "repo_flow.db")
        initialize_database_if_needed(db_path=self.db_path)
        self.repo = AiVideoRepository(db_path=self.db_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_create_get_update_job(self):
        job_id = "repo-flow-1"
        self.repo.create_job(
            {
                "jobId": job_id,
                "id": job_id,
                "userId": "u1",
                "requesterKey": "u1",
                "prompt": "prompt valid untuk repo flow",
                "enhancedPrompt": "enhanced",
                "style": "cinematic",
                "aspectRatio": "9:16",
                "duration": 5,
                "resolution": "720p",
                "withAudio": True,
                "status": "queued",
                "progress": 0,
                "provider": "google_veo",
                "providerModel": "veo-3.1-generate-preview",
                "createdAt": datetime.now(timezone.utc).isoformat(),
            }
        )
        row = self.repo.get_job(job_id)
        self.assertEqual(row.get("status"), "queued")
        self.repo.update_job_status(job_id, "processing", progress=25)
        row2 = self.repo.get_job(job_id)
        self.assertEqual(row2.get("status"), "processing")
        self.assertEqual(int(row2.get("progress") or 0), 25)

    def test_usage_and_wallet(self):
        self.repo.increment_usage(requester_key="u2", user_id="u2", generated_delta=1)
        usage = self.repo.get_usage(requester_key="u2")
        self.assertGreaterEqual(int(usage.get("total_generated") or 0), 1)

        wallet = self.repo.get_or_create_wallet(requester_key="u2")
        self.assertIn("balance", wallet)

    def test_local_storage_save_video(self):
        provider = LocalStorageProvider(output_dir=self.tmpdir.name)
        src = os.path.join(self.tmpdir.name, "abc.mp4")
        with open(src, "wb") as f:
            f.write(b"ok")
        saved = provider.save_video(src, "job1")
        self.assertTrue(str(saved.get("url") or "").endswith("/abc.mp4"))

    def test_s3_storage_missing_config(self):
        old = {
            "AI_VIDEO_STORAGE_BUCKET": os.environ.get("AI_VIDEO_STORAGE_BUCKET"),
            "AI_VIDEO_STORAGE_ACCESS_KEY_ID": os.environ.get("AI_VIDEO_STORAGE_ACCESS_KEY_ID"),
            "AI_VIDEO_STORAGE_SECRET_ACCESS_KEY": os.environ.get("AI_VIDEO_STORAGE_SECRET_ACCESS_KEY"),
        }
        try:
            os.environ["AI_VIDEO_STORAGE_BUCKET"] = ""
            os.environ["AI_VIDEO_STORAGE_ACCESS_KEY_ID"] = ""
            os.environ["AI_VIDEO_STORAGE_SECRET_ACCESS_KEY"] = ""
            with self.assertRaises(RuntimeError):
                S3CompatibleStorageProvider()
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
