import asyncio
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import legacy_app
from backend.app.services.platform_packaging import normalize_platform_package


def _write_meta(tmpdir, job_id, shorts):
    job_dir = os.path.join(tmpdir, job_id)
    os.makedirs(job_dir, exist_ok=True)
    path = os.path.join(job_dir, "sample_metadata.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"shorts": shorts, "transcript": {"segments": []}}, f)
    return path


class PlatformPackagingTests(unittest.TestCase):
    def test_generate_package_success_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_meta(tmpdir, "job-p1", [{"video_url": "/videos/job-p1/a.mp4"}])
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(
                legacy_app, "_generate_ai_platform_package_payload", return_value=None
            ):
                out = asyncio.run(
                    legacy_app.generate_platform_packages(
                        legacy_app.PlatformPackagesGenerateRequest(
                            job_id="job-p1",
                            clip_ids=["clip_1"],
                            platforms=["tiktok", "instagram", "youtube"],
                            force_regenerate=True,
                        )
                    )
                )
            self.assertEqual(out["summary"]["success"], 1)
            pkg = out["results"][0]["platforms"]["tiktok"]
            self.assertIn("title", pkg)
            self.assertEqual(pkg["source"], "static_fallback")

    def test_generate_package_uses_ai_payload_when_available(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_meta(tmpdir, "job-ai", [{"video_url": "/videos/job-ai/a.mp4"}])
            ai_payload = {
                "tiktok": {
                    "title": "Hook Spesifik",
                    "caption": "Caption AI yang relevan.",
                    "hashtags": ["#ai", "#shorts", "#viral"],
                }
            }
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir), patch.object(
                legacy_app, "_generate_ai_platform_package_payload", return_value=ai_payload
            ):
                out = asyncio.run(
                    legacy_app.generate_platform_packages(
                        legacy_app.PlatformPackagesGenerateRequest(
                            job_id="job-ai",
                            clip_ids=["clip_1"],
                            platforms=["tiktok"],
                            force_regenerate=True,
                        )
                    )
                )
            pkg = out["results"][0]["platforms"]["tiktok"]
            self.assertEqual(pkg["source"], "ai")
            self.assertEqual(pkg["title"], "Hook Spesifik")

    def test_force_regenerate_false_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_meta(
                tmpdir,
                "job-p2",
                [{"video_url": "/videos/job-p2/a.mp4", "platform_packages": {"tiktok": {"title": "Keep", "caption": "Keep", "hashtags": ["#keep"], "tone": "hook_first", "source": "manual"}}}],
            )
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir):
                out = asyncio.run(
                    legacy_app.generate_platform_packages(
                        legacy_app.PlatformPackagesGenerateRequest(
                            job_id="job-p2",
                            clip_ids=["clip_1"],
                            platforms=["tiktok"],
                            force_regenerate=False,
                        )
                    )
                )
            self.assertEqual(out["results"][0]["platforms"]["tiktok"]["title"], "Keep")

    def test_update_manual_package_sets_source_manual(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_meta(tmpdir, "job-p3", [{"video_url": "/videos/job-p3/a.mp4"}])
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir):
                out = asyncio.run(
                    legacy_app.update_platform_package(
                        legacy_app.PlatformPackagesUpdateRequest(
                            job_id="job-p3",
                            clip_id="clip_1",
                            platform="tiktok",
                            package={"title": "A", "caption": "B", "hashtags": ["viral", "#batak"]},
                        )
                    )
                )
            self.assertEqual(out["package"]["source"], "manual")
            self.assertTrue(out["package"]["hashtags"][0].startswith("#"))

    def test_invalid_platform_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _write_meta(tmpdir, "job-p4", [{"video_url": "/videos/job-p4/a.mp4"}])
            with patch.object(legacy_app, "OUTPUT_DIR", tmpdir):
                with self.assertRaises(HTTPException):
                    asyncio.run(
                        legacy_app.update_platform_package(
                            legacy_app.PlatformPackagesUpdateRequest(
                                job_id="job-p4",
                                clip_id="clip_1",
                                platform="x",
                                package={},
                            )
                        )
                    )

    def test_normalizer_handles_partial_invalid(self):
        out = normalize_platform_package("tiktok", {"title": "", "hashtags": [None, " viral "]}, {})
        self.assertTrue(out["title"])
        self.assertGreaterEqual(len(out["hashtags"]), 3)


if __name__ == "__main__":
    unittest.main()
