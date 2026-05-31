import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import autoshorts_skill_adapter as adapter


class AutoShortsArtifactViewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def _make_skill(self, root: Path):
        (root / "autoshorts.py").write_text("print('ok')", encoding="utf-8")
        (root / "input").mkdir(parents=True, exist_ok=True)
        (root / "output").mkdir(parents=True, exist_ok=True)
        (root / ".env").write_text("INPUT_FOLDER=input\nOUTPUT_FOLDER=output\n", encoding="utf-8")

    def test_missing_transcript_returns_safe_response(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill(root)
            video = root / "input" / "a.mp4"
            video.write_bytes(b"x")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                out = adapter.read_autoshorts_transcript(str(video), limit_segments=20)
            self.assertFalse(out["ok"])
            self.assertEqual(out["reason"], "transcript_not_found")

    def test_missing_clips_returns_safe_response(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill(root)
            video = root / "input" / "a.mp4"
            video.write_bytes(b"x")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                out = adapter.read_autoshorts_clips(str(video), limit_clips=20)
            self.assertFalse(out["ok"])
            self.assertEqual(out["reason"], "clips_not_found")

    def test_read_transcript_fixture_with_limit(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill(root)
            video = root / "input" / "demo.mp4"
            video.write_bytes(b"x")
            out_dir = root / "output" / "demo"
            out_dir.mkdir(parents=True, exist_ok=True)
            payload = {"segments": [{"start": i, "end": i + 1, "text": f"seg-{i}"} for i in range(5)]}
            (out_dir / "transcript.json").write_text(json.dumps(payload), encoding="utf-8")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                out = adapter.read_autoshorts_transcript(str(video), limit_segments=2)
            self.assertTrue(out["ok"])
            self.assertEqual(out["count"], 2)

    def test_read_clips_fixture_with_limit(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill(root)
            video = root / "input" / "demo.mp4"
            video.write_bytes(b"x")
            out_dir = root / "output" / "demo"
            out_dir.mkdir(parents=True, exist_ok=True)
            payload = [
                {"id": "c1", "start": 1, "end": 5, "hook_text": "h1", "viral_score": 88, "reason": "r1"},
                {"id": "c2", "start": 6, "end": 10, "hook_text": "h2", "viral_score": 77, "reason": "r2"},
            ]
            (out_dir / "clips.json").write_text(json.dumps(payload), encoding="utf-8")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                out = adapter.read_autoshorts_clips(str(video), limit_clips=1)
            self.assertTrue(out["ok"])
            self.assertEqual(out["count"], 1)
            self.assertEqual(out["clips"][0]["id"], "c1")

    def test_video_path_outside_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill(root)
            outside = Path(tmpdir) / "outside.mp4"
            outside.write_bytes(b"x")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                resp = self.client.get("/api/autoshorts/artifacts", params={"video_path": str(outside)})
            self.assertEqual(resp.status_code, 403)

    def test_malformed_json_returns_safe_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill(root)
            video = root / "input" / "demo.mp4"
            video.write_bytes(b"x")
            out_dir = root / "output" / "demo"
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "transcript.json").write_text("{bad-json", encoding="utf-8")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                out = adapter.read_autoshorts_transcript(str(video), limit_segments=2)
            self.assertFalse(out["ok"])
            self.assertEqual(out["reason"], "transcript_malformed_json")

    def test_endpoints_return_structured_response(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill(root)
            video = root / "input" / "demo.mp4"
            video.write_bytes(b"x")
            out_dir = root / "output" / "demo"
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "transcript.json").write_text(json.dumps({"segments": [{"start": 0, "end": 1, "text": "a"}]}), encoding="utf-8")
            (out_dir / "clips.json").write_text(json.dumps([{"id": "c1", "start": 0, "end": 2}]), encoding="utf-8")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root)}, clear=False):
                r1 = self.client.get("/api/autoshorts/artifacts", params={"video_path": str(video)})
                r2 = self.client.get("/api/autoshorts/transcript", params={"video_path": str(video), "limit": 1})
                r3 = self.client.get("/api/autoshorts/clips", params={"video_path": str(video), "limit": 1})
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r3.status_code, 200)
            self.assertIn("artifacts", r1.json())
            self.assertIn("segments", r2.json())
            self.assertIn("clips", r3.json())


if __name__ == "__main__":
    unittest.main()
