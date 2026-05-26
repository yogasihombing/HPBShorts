import unittest
from datetime import datetime, timezone

from backend.app.db.ai_video_repo import AiVideoRepository
from backend.app.services.ai_video_job_runner import AiVideoJobRunner
from backend.app.services.credit_service import AiVideoCreditService


class _ProviderCompleted:
    async def generate_video(self, request_payload, enhanced_prompt, job_id):
        return {"providerJobId": f"fallback_{job_id}", "status": "processing"}

    async def get_job_status(self, provider_job_id):
        return {"status": "completed", "progress": 100}

    async def download_result(self, provider_job_id, output_dir, output_name):
        return {"localPath": "/tmp/fake.mp4", "thumbnailPath": None}


class _ProviderFailBeforeStart:
    async def generate_video(self, request_payload, enhanced_prompt, job_id):
        raise RuntimeError("provider_network_error:connection refused")

    async def get_job_status(self, provider_job_id):
        return {"status": "failed"}

    async def download_result(self, provider_job_id, output_dir, output_name):
        return {}


class AiVideoRunnerIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.repo = AiVideoRepository()
        self.credit = AiVideoCreditService()

    def _create_job(self, job_id: str, requester_key: str = "runner-int"):
        self.repo.create_job(
            {
                "jobId": job_id,
                "id": job_id,
                "userId": requester_key,
                "requesterKey": requester_key,
                "prompt": "prompt valid untuk runner integration",
                "enhancedPrompt": "enhanced",
                "style": "cinematic",
                "aspectRatio": "9:16",
                "duration": 5,
                "resolution": "720p",
                "withAudio": True,
                "status": "queued",
                "progress": 0,
                "costCredit": 2,
                "provider": "google_veo",
                "providerModel": "veo-3.1-generate-preview",
                "createdAt": datetime.now(timezone.utc).isoformat(),
            }
        )

    async def test_runner_completed_updates_status(self):
        job_id = f"runner-int-ok-{int(datetime.now(timezone.utc).timestamp())}"
        self._create_job(job_id)
        runner = AiVideoJobRunner()

        async def fake_save_result(job, provider, operation_id):
            return {
                "videoUrl": f"/videos/ai_video_{job_id}/result.mp4",
                "thumbnailUrl": None,
                "storageKey": f"ai_video/{job_id}/result.mp4",
                "thumbnailStorageKey": None,
            }

        runner.save_result = fake_save_result
        await runner.run_job(job_id, provider=_ProviderCompleted())
        row = self.repo.get_job(job_id)
        self.assertEqual(row.get("status"), "completed")
        self.assertEqual(int(row.get("progress") or 0), 100)

    async def test_runner_refund_when_fail_before_start(self):
        requester = f"runner-refund-{int(datetime.now(timezone.utc).timestamp())}"
        job_id = f"runner-int-fail-{int(datetime.now(timezone.utc).timestamp())}"
        self._create_job(job_id, requester_key=requester)
        self.credit.ensure_wallet({"requester_key": requester})
        self.credit.deduct_credit({"requester_key": requester}, 2)
        before = self.credit.get_balance({"requester_key": requester})["balance"]

        await AiVideoJobRunner().run_job(job_id, provider=_ProviderFailBeforeStart())

        after = self.credit.get_balance({"requester_key": requester})["balance"]
        self.assertEqual(after, before + 2)
        row = self.repo.get_job(job_id)
        self.assertEqual(row.get("status"), "failed")


if __name__ == "__main__":
    unittest.main()
