import asyncio
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import legacy_app


def _write_metadata(base_dir: str, job_id: str, shorts):
    job_dir = os.path.join(base_dir, job_id)
    os.makedirs(job_dir, exist_ok=True)
    metadata_path = os.path.join(job_dir, "sample_metadata.json")
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump({"shorts": shorts, "transcript": {"segments": []}}, f)
    return metadata_path


class BatchActionsTests(unittest.TestCase):
    def test_batch_approve_success_and_not_found(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_metadata(
                tmpdir,
                "job-a",
                [{"video_url": "/videos/job-a/a.mp4"}, {"video_url": "/videos/job-a/b.mp4"}],
            )
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir):
                out = asyncio.run(
                    legacy_app.batch_approve(
                        legacy_app.BatchApproveRequest(
                            job_id="job-a",
                            clip_ids=["clip_1", "clip_9"],
                            approved=True,
                        )
                    )
                )
            self.assertEqual(out["summary"]["success"], 1)
            self.assertEqual(out["summary"]["failed"], 1)

    def test_batch_subtitle_partial_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_metadata(
                tmpdir,
                "job-b",
                [{"video_url": "/videos/job-b/a.mp4"}, {"video_url": "/videos/job-b/b.mp4"}],
            )

            async def fake_subtitle(req):
                if req.clip_index == 1:
                    raise HTTPException(status_code=500, detail="subtitle failed")
                return {"success": True}

            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(
                legacy_app, "add_subtitles", side_effect=fake_subtitle
            ):
                out = asyncio.run(
                    legacy_app.batch_subtitle(
                        legacy_app.BatchSubtitleRequest(
                            job_id="job-b",
                            clip_ids=["clip_1", "clip_2"],
                            preset="default",
                        )
                    )
                )
            self.assertEqual(out["summary"]["success"], 1)
            self.assertEqual(out["summary"]["failed"], 1)

    def test_batch_hook_partial_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_metadata(
                tmpdir,
                "job-c",
                [{"video_url": "/videos/job-c/a.mp4"}, {"video_url": "/videos/job-c/b.mp4"}],
            )

            async def fake_hook(req):
                if req.clip_index == 1:
                    raise HTTPException(status_code=500, detail="hook failed")
                return {"success": True}

            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(
                legacy_app, "add_hook", side_effect=fake_hook
            ):
                out = asyncio.run(
                    legacy_app.batch_hook(
                        legacy_app.BatchHookRequest(
                            job_id="job-c",
                            clip_ids=["clip_1", "clip_2"],
                            preset="default",
                        )
                    )
                )
            self.assertEqual(out["summary"]["success"], 1)
            self.assertEqual(out["summary"]["failed"], 1)

    def test_batch_publish_idempotent(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_metadata(
                tmpdir,
                "job-d",
                [{"video_url": "/videos/job-d/a.mp4"}, {"video_url": "/videos/job-d/b.mp4"}],
            )
            calls = {"count": 0}

            async def fake_publish(_req):
                calls["count"] += 1
                return {"ok": True}

            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(
                legacy_app, "post_to_socials", side_effect=fake_publish
            ):
                req = legacy_app.BatchPublishRequest(
                    job_id="job-d",
                    clip_ids=["clip_1"],
                    api_key="k",
                    user_id="u",
                    platforms=["tiktok"],
                    schedule_at=None,
                )
                out1 = asyncio.run(legacy_app.batch_publish(req))
                out2 = asyncio.run(legacy_app.batch_publish(req))

            self.assertEqual(out1["summary"]["success"], 1)
            self.assertEqual(out2["summary"]["skipped"], 1)
            self.assertEqual(calls["count"], 1)

    def test_invalid_payload_validation(self):
        with self.assertRaises(HTTPException):
            legacy_app._normalize_clip_ids([])

        with tempfile.TemporaryDirectory() as tmpdir:
            _write_metadata(tmpdir, "job-e", [{"video_url": "/videos/job-e/a.mp4"}])
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir):
                with self.assertRaises(HTTPException):
                    asyncio.run(
                        legacy_app.batch_publish(
                            legacy_app.BatchPublishRequest(
                                job_id="job-e",
                                clip_ids=["clip_1"],
                                api_key="k",
                                user_id="u",
                                platforms=["unknown"],
                            )
                        )
                    )


if __name__ == "__main__":
    unittest.main()
