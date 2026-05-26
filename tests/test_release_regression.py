import asyncio
import json
import os
import tempfile
import unittest
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app import legacy_app
from backend.app.services.observability_metrics import ObservabilityMetricsService


class ReleaseRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_legacy_and_new_routes_registered(self):
        expected = {
            "/api/process",
            "/api/status/{job_id}",
            "/api/subtitle",
            "/api/hook",
            "/api/effects/generate",
            "/api/edit",
            "/api/social/post",
            "/api/batch/approve",
            "/api/batch/subtitle",
            "/api/batch/hook",
            "/api/batch/publish",
            "/api/platform-packages/generate",
            "/api/platform-packages/update",
            "/api/platform-packages/{job_id}/{clip_id}",
            "/api/ops/metrics",
            "/api/ops/health",
        }
        route_paths = {r.path for r in app.routes}
        for path in expected:
            self.assertIn(path, route_paths, f"route missing: {path}")

    def test_old_and_new_metadata_readable(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            old_job = os.path.join(tmpdir, "job-old")
            new_job = os.path.join(tmpdir, "job-new")
            os.makedirs(old_job, exist_ok=True)
            os.makedirs(new_job, exist_ok=True)
            with open(os.path.join(old_job, "old_metadata.json"), "w", encoding="utf-8") as f:
                json.dump({"shorts": [{"video_url": "/videos/job-old/a.mp4", "start": 1, "end": 9}]}, f)
            with open(os.path.join(old_job, "a.mp4"), "wb") as f:
                f.write(b"00")
            with open(os.path.join(new_job, "new_metadata.json"), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "shorts": [
                            {
                                "video_url": "/videos/job-new/a.mp4",
                                "start": 1,
                                "end": 9,
                                "score_breakdown": {"total_score": 80},
                                "selection_reason": "ok",
                                "platform_packages": {"tiktok": {"title": "t", "caption": "c", "hashtags": ["#a"]}},
                                "quality_gate_v2_by_platform": {"tiktok": {"status": "warning", "checks": []}},
                                "publish_status": {"tiktok": {"status": "published"}},
                            }
                        ],
                        "batch_action_history": [{"action_type": "approve"}],
                    },
                    f,
                )
            with open(os.path.join(new_job, "a.mp4"), "wb") as f:
                f.write(b"00")

            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir):
                old = legacy_app._read_draft_from_disk("job-old")
                new = legacy_app._read_draft_from_disk("job-new")
            self.assertIsNotNone(old)
            self.assertIsNotNone(new)
            self.assertGreaterEqual(len(old["clips"]), 1)
            self.assertGreaterEqual(len(new["clips"]), 1)

    def test_ops_metrics_read_only_no_crash_with_old_metadata(self):
        svc = ObservabilityMetricsService()
        job_id = f"job-ops-{uuid.uuid4().hex[:8]}"
        job = os.path.join(svc.settings.output_dir, job_id)
        os.makedirs(job, exist_ok=True)
        meta = os.path.join(job, "ops_metadata.json")
        try:
            with open(meta, "w", encoding="utf-8") as f:
                json.dump({"shorts": [{"video_url": "/videos/job-ops/a.mp4"}]}, f)
            before = os.path.getmtime(meta)
            out = svc.get_metrics(window="7d", include_jobs=False)
            after = os.path.getmtime(meta)
            self.assertIn("summary", out)
            self.assertEqual(before, after)
        finally:
            try:
                os.remove(meta)
                os.rmdir(job)
            except OSError:
                pass

    def test_batch_response_shape_summary_results(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            job_dir = os.path.join(tmpdir, "job-batch")
            os.makedirs(job_dir, exist_ok=True)
            with open(os.path.join(job_dir, "meta_metadata.json"), "w", encoding="utf-8") as f:
                json.dump({"shorts": [{"video_url": "/videos/job-batch/a.mp4"}]}, f)
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir):
                out = asyncio.run(
                    legacy_app.batch_approve(
                        legacy_app.BatchApproveRequest(job_id="job-batch", clip_ids=["clip_1"], approved=True)
                    )
                )
            self.assertIn("summary", out)
            self.assertIn("results", out)
            self.assertIsInstance(out["results"], list)


if __name__ == "__main__":
    unittest.main()
