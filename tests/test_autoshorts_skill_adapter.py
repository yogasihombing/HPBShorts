import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app.services import autoshorts_skill_adapter as adapter


class AutoShortsSkillAdapterTests(unittest.TestCase):
    def test_status_when_skill_missing(self):
        with patch.dict(os.environ, {"AUTOSHORTS_PATH": "/tmp/does-not-exist", "AUTOSHORTS_ENABLED": "true"}, clear=False):
            out = adapter.get_autoshorts_status()
        self.assertFalse(out["installed"])
        self.assertIn("missing_env", out)

    def test_status_folder_exists_env_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "autoshorts.py").write_text("print('ok')", encoding="utf-8")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root), "AUTOSHORTS_ENABLED": "true"}, clear=False):
                out = adapter.get_autoshorts_status()
            self.assertTrue(out["installed"])
            self.assertFalse(out["env_available"])
            self.assertGreater(len(out["missing_env"]), 0)

    def test_sanitize_output_masks_tokens(self):
        text = "token sk-1234567890abc and Apikey abcdefghijklmnop and AIzaSyDemoSecret"
        masked = adapter.sanitize_autoshorts_output(text)
        self.assertNotIn("sk-1234567890abc", masked)
        self.assertNotIn("Apikey abcdefghijklmnop", masked)
        self.assertNotIn("AIzaSyDemoSecret", masked)

    def test_invalid_command_rejected(self):
        with self.assertRaises(ValueError):
            adapter.run_autoshorts_command("invalid-cmd", dry_run=True)

    def test_publish_blocked_by_default(self):
        with patch.dict(os.environ, {"AUTOSHORTS_ALLOW_PUBLISH": "false"}, clear=False):
            with self.assertRaises(PermissionError):
                adapter.run_autoshorts_command("publish", dry_run=True)

    def test_preflight_structured_response(self):
        with patch.dict(os.environ, {"AUTOSHORTS_PATH": "/tmp/does-not-exist"}, clear=False):
            out = adapter.run_autoshorts_preflight()
        self.assertIn("ok", out)
        self.assertIn("checks", out)
        self.assertIn("missing_env", out)

    def test_no_heavy_dependency_import_on_module_import(self):
        self.assertNotIn("faster_whisper", sys.modules)
        self.assertNotIn("google.genai", sys.modules)


if __name__ == "__main__":
    unittest.main()

