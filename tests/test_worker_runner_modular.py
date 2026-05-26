import os
import unittest
from unittest.mock import AsyncMock, patch


class WorkerRunnerModularTests(unittest.TestCase):
    def test_worker_boundary_import(self):
        import backend.app.workers.runner as runner

        self.assertTrue(callable(getattr(runner, "cli", None)))

    def test_worker_runner_import_no_crash(self):
        import worker_runner  # noqa: F401

    def test_ai_video_mode_calls_modular_runner(self):
        import backend.app.workers.runner as runner

        with patch.dict(os.environ, {"WORKER_MODE": "ai_video", "AI_VIDEO_JOB_ID": "job-test-1"}, clear=False):
            with patch("backend.app.workers.runner.run_ai_video_job", new=AsyncMock(return_value=None)) as mocked:
                code = runner.cli()
                self.assertEqual(code, 0)
                mocked.assert_awaited_once_with("job-test-1")

    def test_ai_video_mode_requires_job_id(self):
        import backend.app.workers.runner as runner

        with patch.dict(os.environ, {"WORKER_MODE": "ai_video"}, clear=False):
            os.environ.pop("AI_VIDEO_JOB_ID", None)
            code = runner.cli()
            self.assertEqual(code, 1)

    def test_worker_runner_source_does_not_import_app(self):
        with open("worker_runner.py", "r", encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("import app", text)
        self.assertNotIn("legacy_app", text)


if __name__ == "__main__":
    unittest.main()
