import os
import re
import unittest
from unittest.mock import AsyncMock, patch
from io import StringIO
from contextlib import redirect_stdout


class WorkerModesTests(unittest.TestCase):
    def test_worker_runner_and_boundary_import(self):
        import worker_runner  # noqa: F401
        import backend.app.workers.runner as runner

        self.assertTrue(callable(getattr(runner, "cli", None)))

    def test_ai_video_mode_dispatches_modular(self):
        import backend.app.workers.runner as runner

        with patch.dict(os.environ, {"WORKER_MODE": "ai_video", "AI_VIDEO_JOB_ID": "job-wm-1"}, clear=False):
            with patch("backend.app.workers.runner.run_ai_video_job", new=AsyncMock(return_value=None)) as mocked:
                code = runner.cli()
                self.assertEqual(code, 0)
                mocked.assert_awaited_once_with("job-wm-1")

    def test_default_mode_is_ai_video_when_unset(self):
        import backend.app.workers.runner as runner

        with patch.dict(os.environ, {"AI_VIDEO_JOB_ID": "job-wm-default"}, clear=True):
            with patch("backend.app.workers.runner.run_ai_video_job", new=AsyncMock(return_value=None)) as mocked:
                code = runner.cli()
                self.assertEqual(code, 0)
                mocked.assert_awaited_once_with("job-wm-default")

    def test_legacy_mode_dispatches_when_explicitly_enabled(self):
        import backend.app.workers.runner as runner

        with patch.dict(os.environ, {"WORKER_MODE": "legacy", "LEGACY_WORKER_ENABLED": "true"}, clear=False):
            with patch("backend.app.workers.legacy_worker_adapter.main", new=AsyncMock(return_value=None)) as mocked_legacy:
                captured = StringIO()
                with redirect_stdout(captured):
                    code = runner.cli()
                self.assertEqual(code, 0)
                mocked_legacy.assert_awaited_once()
                self.assertIn("Legacy worker mode is isolated/deprecated", captured.getvalue())

    def test_legacy_mode_disabled_returns_error(self):
        import backend.app.workers.runner as runner

        with patch.dict(os.environ, {"WORKER_MODE": "legacy", "LEGACY_WORKER_ENABLED": "false"}, clear=False):
            with patch("backend.app.workers.legacy_worker_adapter.main", new=AsyncMock(return_value=None)) as mocked_legacy:
                captured = StringIO()
                with redirect_stdout(captured):
                    code = runner.cli()
                self.assertEqual(code, 1)
                mocked_legacy.assert_not_awaited()
                self.assertIn("LEGACY_WORKER_ENABLED must be true", captured.getvalue())

    def test_unknown_mode_returns_error_without_legacy_fallback(self):
        import backend.app.workers.runner as runner

        with patch.dict(os.environ, {"WORKER_MODE": "unknown_mode"}, clear=False):
            with patch("backend.app.workers.legacy_worker_adapter.main", new=AsyncMock(return_value=None)) as mocked_legacy:
                captured = StringIO()
                with redirect_stdout(captured):
                    code = runner.cli()
                self.assertEqual(code, 1)
                mocked_legacy.assert_not_awaited()
                self.assertIn("Unsupported WORKER_MODE", captured.getvalue())

    def test_ai_video_mode_no_legacy_warning(self):
        import backend.app.workers.runner as runner

        with patch.dict(os.environ, {"WORKER_MODE": "ai_video", "AI_VIDEO_JOB_ID": "job-wm-2"}, clear=False):
            with patch("backend.app.workers.runner.run_ai_video_job", new=AsyncMock(return_value=None)) as mocked:
                captured = StringIO()
                with redirect_stdout(captured):
                    code = runner.cli()
                self.assertEqual(code, 0)
                mocked.assert_awaited_once_with("job-wm-2")
                self.assertNotIn("Legacy worker mode is isolated/deprecated", captured.getvalue())

    def test_worker_runner_no_legacy_import(self):
        with open("worker_runner.py", "r", encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("legacy_app", text)
        self.assertNotIn("import app", text)

    def test_legacy_worker_adapter_lazy_import_only(self):
        with open("backend/app/workers/legacy_worker_adapter.py", "r", encoding="utf-8") as fh:
            text = fh.read()
        self.assertRegex(text, r"def _legacy\(\):")
        # no top-level direct import statement for legacy_app
        self.assertIsNone(re.search(r"^import backend\\.app\\.legacy_app", text, re.MULTILINE))

    def test_smoke_script_supports_smoke_user_id_header(self):
        with open("scripts/smoke_ai_video.py", "r", encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("SMOKE_USER_ID", text)
        self.assertIn("X-User-Id", text)


if __name__ == "__main__":
    unittest.main()
