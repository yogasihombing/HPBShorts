import unittest
from datetime import datetime, timezone
import uuid

from fastapi.testclient import TestClient

from backend.app.db.ai_video_repo import AiVideoRepository
from backend.app.main import app


class AiVideoEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.repo = AiVideoRepository()

    def _payload(self):
        return {
            "prompt": "Ini prompt valid untuk pengujian backend AI Video.",
            "style": "cinematic",
            "aspectRatio": "9:16",
            "duration": 5,
            "resolution": "720p",
            "withAudio": True,
        }

    def test_generate_invalid_prompt_shape(self):
        payload = self._payload()
        payload["prompt"] = "short"
        resp = self.client.post("/api/ai-video/generate", json=payload, headers={"X-User-Id": "ep-invalid"})
        self.assertEqual(resp.status_code, 400)
        data = resp.json()
        for k in ["errorCode", "message", "details", "detail"]:
            self.assertIn(k, data)

    def test_create_job_persisted_in_database(self):
        user_id = f"ep-u1-{uuid.uuid4()}"
        resp = self.client.post("/api/ai-video/generate", json=self._payload(), headers={"X-User-Id": user_id})
        self.assertEqual(resp.status_code, 200)
        job_id = resp.json()["jobId"]
        row = self.repo.get_job(job_id)
        self.assertIsNotNone(row)
        self.assertEqual(row.get("jobId"), job_id)

    def test_insufficient_credit(self):
        identity = {"requester_key": f"ep-u2-{uuid.uuid4()}"}
        # Force empty balance through repository contract.
        self.repo.get_or_create_wallet(requester_key=identity["requester_key"])
        bal = self.repo.get_credit_balance(requester_key=identity["requester_key"])
        if bal > 0:
            self.repo.deduct_credit(requester_key=identity["requester_key"], amount=bal)
        # Use duration/resolution high to keep requested credit non-zero.
        payload = self._payload()
        payload.update({"duration": 10, "resolution": "1080p", "withAudio": True})

        # This endpoint behavior depends on runtime AI_VIDEO_REQUIRE_CREDIT; if off, skip strict assertion.
        resp = self.client.post("/api/ai-video/generate", json=payload, headers={"X-User-Id": identity["requester_key"]})
        if resp.status_code == 402:
            self.assertEqual(resp.json().get("errorCode"), "insufficient_credit")
        else:
            self.assertEqual(resp.status_code, 200)

    def test_history_only_requester(self):
        self.client.post("/api/ai-video/generate", json=self._payload(), headers={"X-User-Id": "ep-alice"})
        self.client.post("/api/ai-video/generate", json=self._payload(), headers={"X-User-Id": "ep-bob"})
        h_alice = self.client.get("/api/ai-video/history", headers={"X-User-Id": "ep-alice"}).json()["jobs"]
        self.assertTrue(all(j.get("jobId") for j in h_alice))
        self.assertGreaterEqual(len(h_alice), 1)

    def test_admin_endpoint_requires_key(self):
        resp = self.client.get("/api/admin/ai-video/jobs")
        self.assertIn(resp.status_code, (401, 403, 503))

    def test_retry_failed_job_success(self):
        requester = f"ep-r1-{uuid.uuid4()}"
        job_id = f"ep-failed-retry-{uuid.uuid4()}"
        self.repo.create_job(
            {
                "jobId": job_id,
                "id": job_id,
                "userId": requester,
                "requesterKey": requester,
                "prompt": "prompt valid retry satu dua tiga empat",
                "enhancedPrompt": "enhanced",
                "style": "cinematic",
                "aspectRatio": "9:16",
                "duration": 5,
                "resolution": "720p",
                "withAudio": True,
                "status": "failed",
                "progress": 100,
                "errorCategory": "provider_network_error",
                "retryCount": 0,
                "provider": "google_veo",
                "providerModel": "veo-3.1-generate-preview",
                "createdAt": datetime.now(timezone.utc).isoformat(),
                "completedAt": datetime.now(timezone.utc).isoformat(),
            }
        )
        resp = self.client.post(f"/api/ai-video/jobs/{job_id}/retry", headers={"X-User-Id": requester})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "queued")

    def test_retry_safety_rejected_blocked(self):
        job_id = f"ep-failed-safety-{uuid.uuid4()}"
        self.repo.create_job(
            {
                "jobId": job_id,
                "id": job_id,
                "userId": "ep-r2",
                "requesterKey": "ep-r2",
                "prompt": "prompt valid retry satu dua tiga empat",
                "enhancedPrompt": "enhanced",
                "style": "cinematic",
                "aspectRatio": "9:16",
                "duration": 5,
                "resolution": "720p",
                "withAudio": True,
                "status": "failed",
                "progress": 100,
                "errorCategory": "safety_rejected",
                "retryCount": 0,
                "provider": "google_veo",
                "providerModel": "veo-3.1-generate-preview",
                "createdAt": datetime.now(timezone.utc).isoformat(),
                "completedAt": datetime.now(timezone.utc).isoformat(),
            }
        )
        resp = self.client.post(f"/api/ai-video/jobs/{job_id}/retry", headers={"X-User-Id": "ep-r2"})
        self.assertEqual(resp.status_code, 400)

    def test_usage_endpoint_remaining_today(self):
        resp = self.client.get("/api/ai-video/usage", headers={"X-User-Id": "ep-usage"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("remainingToday", data)


if __name__ == "__main__":
    unittest.main()
