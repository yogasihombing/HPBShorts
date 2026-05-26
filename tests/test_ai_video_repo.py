import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from backend.app.db.ai_video_repo import AiVideoRepository
from backend.app.db.session import initialize_database_if_needed


class AiVideoRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "repo_test.db")
        initialize_database_if_needed(db_path=self.db_path)
        self.repo = AiVideoRepository(db_path=self.db_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def _job(self, job_id="j1", requester_key="u1"):
        now = datetime.now(timezone.utc).isoformat()
        return {
            "jobId": job_id,
            "id": job_id,
            "userId": requester_key,
            "requesterKey": requester_key,
            "originalJobId": None,
            "prompt": "prompt valid panjang sekali",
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
            "createdAt": now,
            "completedAt": None,
        }

    def test_initialize_database_no_crash(self):
        initialize_database_if_needed(db_path=self.db_path)

    def test_create_and_get_job(self):
        self.repo.create_job(self._job("j-create"))
        job = self.repo.get_job("j-create")
        self.assertIsNotNone(job)
        self.assertEqual(job["jobId"], "j-create")

    def test_update_job_status(self):
        self.repo.create_job(self._job("j-status"))
        self.repo.update_job_status("j-status", "processing", progress=55)
        job = self.repo.get_job("j-status")
        self.assertEqual(job["status"], "processing")
        self.assertEqual(job["progress"], 55)

    def test_set_job_result(self):
        self.repo.create_job(self._job("j-result"))
        self.repo.set_job_result("j-result", video_url="/videos/x.mp4", thumbnail_url="/videos/x.jpg", storage_key="k1")
        job = self.repo.get_job("j-result")
        self.assertEqual(job["videoUrl"], "/videos/x.mp4")
        self.assertEqual(job["storageKey"], "k1")

    def test_list_history_compatible_fields(self):
        self.repo.create_job(self._job("j-h1", "rk"))
        rows = self.repo.list_history(requester_key="rk", limit=20)
        self.assertTrue(rows)
        self.assertIn("jobId", rows[0])
        self.assertIn("status", rows[0])

    def test_usage_and_wallet(self):
        self.repo.increment_usage(requester_key="rk2", user_id="rk2", generated_delta=1)
        usage = self.repo.get_usage(requester_key="rk2")
        self.assertIn("total_generated", usage)
        wallet = self.repo.get_or_create_wallet(requester_key="rk2")
        self.assertIn("balance", wallet)

    def test_deduct_and_refund_credit(self):
        self.repo.get_or_create_wallet(requester_key="rk3")
        before = self.repo.get_credit_balance(requester_key="rk3")
        self.repo.deduct_credit(requester_key="rk3", amount=1)
        mid = self.repo.get_credit_balance(requester_key="rk3")
        self.repo.refund_credit(requester_key="rk3", amount=1)
        after = self.repo.get_credit_balance(requester_key="rk3")
        self.assertEqual(mid, before - 1)
        self.assertEqual(after, before)

    def test_write_audit_log(self):
        self.repo.create_job(self._job("j-audit"))
        self.repo.write_audit_log("j-audit", "status_transition", "queued", "processing", {"x": 1})

    def test_admin_list_and_detail(self):
        self.repo.create_job(self._job("j-admin"))
        data = self.repo.list_admin_jobs(limit=20)
        self.assertIn("jobs", data)
        detail = self.repo.get_admin_job_detail("j-admin")
        self.assertEqual(detail["jobId"], "j-admin")

    def test_cancel_job(self):
        self.repo.create_job(self._job("j-cancel"))
        job = self.repo.cancel_job("j-cancel")
        self.assertEqual(job["status"], "failed")

    def test_cleanup_old_jobs_keeps_active(self):
        old_job = self._job("j-old")
        old_job["createdAt"] = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()
        self.repo.create_job(old_job)
        self.repo.update_job_status("j-old", "processing", progress=10)
        result = self.repo.cleanup_old_jobs(retention_days=30)
        self.assertGreaterEqual(result["scanned"], 1)
        self.assertIsNotNone(self.repo.get_job("j-old"))


if __name__ == "__main__":
    unittest.main()
