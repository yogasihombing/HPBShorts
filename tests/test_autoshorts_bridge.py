import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import autoshorts_skill_adapter as adapter


class AutoShortsBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def _make_skill_root(self, root: Path) -> None:
        (root / "autoshorts.py").write_text("print('ok')", encoding="utf-8")
        (root / ".env").write_text("INPUT_FOLDER=input\n", encoding="utf-8")
        (root / "input").mkdir(exist_ok=True)

    def test_import_video_copy_only(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill_root(root)
            src = Path(tmpdir) / "source.mp4"
            src.write_bytes(b"demo-video")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                out = adapter.import_video_to_autoshorts_input(str(src), overwrite=False)
            self.assertTrue(out["copied"])
            dst = Path(out["destination_path"])
            self.assertTrue(src.exists())
            self.assertTrue(dst.exists())
            self.assertEqual(src.read_bytes(), dst.read_bytes())

    def test_import_unsupported_extension_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill_root(root)
            src = Path(tmpdir) / "bad.txt"
            src.write_text("x", encoding="utf-8")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                with self.assertRaises(ValueError):
                    adapter.import_video_to_autoshorts_input(str(src), overwrite=False)

    def test_input_videos_endpoint(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill_root(root)
            (root / "input" / "a.mp4").write_bytes(b"x")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                resp = self.client.get("/api/autoshorts/input-videos")
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertIn("videos", data)
            self.assertEqual(data["count"], 1)

    def test_import_endpoint_conflict_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill_root(root)
            src = Path(tmpdir) / "a.mp4"
            src.write_bytes(b"v1")
            (root / "input" / "a.mp4").write_bytes(b"v0")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                resp = self.client.post("/api/autoshorts/import-video", json={"source_path": str(src), "overwrite": False})
            self.assertEqual(resp.status_code, 409)

    def test_import_endpoint_overwrite_true(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill_root(root)
            src = Path(tmpdir) / "a.mp4"
            src.write_bytes(b"v2")
            (root / "input" / "a.mp4").write_bytes(b"v0")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                resp = self.client.post("/api/autoshorts/import-video", json={"source_path": str(src), "overwrite": True})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual((root / "input" / "a.mp4").read_bytes(), b"v2")


if __name__ == "__main__":
    unittest.main()

