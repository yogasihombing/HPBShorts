import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app import legacy_app


class BatchActionsIntegrationTests(unittest.TestCase):
    def test_batch_approve_updates_status_via_api(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            job_id = "job-int"
            job_dir = os.path.join(tmpdir, job_id)
            os.makedirs(job_dir, exist_ok=True)
            metadata_path = os.path.join(job_dir, "sample_metadata.json")
            with open(metadata_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "shorts": [
                            {"video_url": "/videos/job-int/a.mp4"},
                            {"video_url": "/videos/job-int/b.mp4"},
                        ]
                    },
                    f,
                )

            client = TestClient(app)
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir):
                resp = client.post(
                    "/api/batch/approve",
                    json={"job_id": job_id, "clip_ids": ["clip_1", "clip_2"], "approved": True},
                )
                self.assertEqual(resp.status_code, 200, resp.text)

            with open(metadata_path, "r", encoding="utf-8") as f:
                updated = json.load(f)
            self.assertTrue(updated["shorts"][0]["approved"])
            self.assertTrue(updated["shorts"][1]["approved"])


if __name__ == "__main__":
    unittest.main()
