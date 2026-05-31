import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app


class AutoShortsSkillEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_status_endpoint_200(self):
        resp = self.client.get("/api/autoshorts/status")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("installed", data)
        self.assertIn("safe_to_run", data)

    def test_preflight_structured_response(self):
        resp = self.client.post("/api/autoshorts/preflight")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("ok", data)
        self.assertIn("checks", data)

    def test_run_invalid_command_returns_400(self):
        resp = self.client.post("/api/autoshorts/run", json={"command": "unknown", "dry_run": True})
        self.assertEqual(resp.status_code, 400)

    def test_publish_blocked_by_default(self):
        resp = self.client.post("/api/autoshorts/run", json={"command": "publish", "dry_run": True})
        self.assertEqual(resp.status_code, 403)

    def test_run_safe_command_dry_run(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "autoshorts.py").write_text("print('ok')", encoding="utf-8")
            (root / ".env").write_text("GEMINI_API_KEY=x\nUPLOAD_POST_API_KEY=x\nUPLOAD_POST_PROFILE=x\nINPUT_FOLDER=a\nOUTPUT_FOLDER=b\nWHISPER_MODEL=medium\nTIMEZONE=Asia/Jakarta\n", encoding="utf-8")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root), "AUTOSHORTS_ENABLED": "true"}, clear=False):
                resp = self.client.post("/api/autoshorts/run", json={"command": "pick", "dry_run": True})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data.get("dry_run"))
        self.assertIn("command", data)


if __name__ == "__main__":
    unittest.main()

