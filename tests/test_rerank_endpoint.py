import asyncio
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from backend.app import legacy_app


def _write_metadata(tmpdir: str, job_id: str, shorts):
    job_dir = os.path.join(tmpdir, job_id)
    os.makedirs(job_dir, exist_ok=True)
    with open(os.path.join(job_dir, "sample_metadata.json"), "w", encoding="utf-8") as f:
        json.dump({"shorts": shorts}, f)


class RerankEndpointTests(unittest.TestCase):
    def test_rerank_reuses_existing_metadata_without_render(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_metadata(
                tmpdir,
                "job-rerank-1",
                [
                    {"start": 0, "end": 40, "viral_hook_text": "A", "score_breakdown": {"total_score": 82}},
                    {"start": 50, "end": 90, "viral_hook_text": "B", "score_breakdown": {"total_score": 59}},
                    {"start": 100, "end": 130, "viral_hook_text": "C", "score_breakdown": {"total_score": 33}},
                ],
            )
            req = legacy_app.RerankRequest(clip_mode="quality_first", min_score=60)
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir):
                out = asyncio.run(legacy_app.rerank_candidates("job-rerank-1", req))

            self.assertTrue(out["ok"])
            self.assertEqual(out["action"], "rerank")
            self.assertGreaterEqual(len(out["result"]["clips"]), 1)
            self.assertIn("fallback_clips", out["result"])

    def test_rerank_all_below_threshold_yields_empty_surfaced(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_metadata(
                tmpdir,
                "job-rerank-2",
                [
                    {"start": 0, "end": 40, "viral_hook_text": "A", "score_breakdown": {"total_score": 45}},
                    {"start": 50, "end": 90, "viral_hook_text": "B", "score_breakdown": {"total_score": 38}},
                ],
            )
            req = legacy_app.RerankRequest(clip_mode="quality_first", min_score=60)
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir):
                out = asyncio.run(legacy_app.rerank_candidates("job-rerank-2", req))

            self.assertTrue(out["ok"])
            self.assertEqual(out["result"]["clips"], [])
            self.assertEqual(len(out["result"]["fallback_clips"]), 2)


if __name__ == "__main__":
    unittest.main()

