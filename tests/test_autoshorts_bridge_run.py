import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import autoshorts_skill_adapter as adapter


class AutoShortsBridgeRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def _make_skill(self, root: Path) -> Path:
        (root / "autoshorts.py").write_text(
            """\
import pathlib
import sys

cmd = sys.argv[1] if len(sys.argv) > 1 else ""
video = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
slug = video.stem.replace(' ', '_') if video else ""
out = pathlib.Path("output") / slug
out.mkdir(parents=True, exist_ok=True)
if cmd == "transcribe" and video:
    (out / "transcript.json").write_text("{}", encoding="utf-8")
if cmd == "analyze" and video:
    (out / "clips.json").write_text("[]", encoding="utf-8")
print("done sk-1234567890abcdef")
""",
            encoding="utf-8",
        )
        (root / "input").mkdir(parents=True, exist_ok=True)
        (root / "output").mkdir(parents=True, exist_ok=True)
        (root / ".env").write_text(
            "\n".join(
                [
                    "GEMINI_API_KEY=x",
                    "UPLOAD_POST_API_KEY=x",
                    "UPLOAD_POST_PROFILE=x",
                    "INPUT_FOLDER=input",
                    "OUTPUT_FOLDER=output",
                    "WHISPER_MODEL=small",
                    "TIMEZONE=Asia/Jakarta",
                ]
            ),
            encoding="utf-8",
        )
        return root / "input"

    def test_transcribe_without_video_path_rejected(self):
        resp = self.client.post("/api/autoshorts/run", json={"command": "transcribe", "dry_run": False})
        self.assertEqual(resp.status_code, 422)

    def test_analyze_without_video_path_rejected(self):
        resp = self.client.post("/api/autoshorts/run", json={"command": "analyze", "dry_run": False})
        self.assertEqual(resp.status_code, 422)

    def test_video_path_outside_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            self._make_skill(root)
            outside = Path(tmpdir) / "outside.mp4"
            outside.write_bytes(b"x")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root), "AUTOSHORTS_ENABLED": "true"}, clear=False):
                resp = self.client.post(
                    "/api/autoshorts/run",
                    json={"command": "transcribe", "dry_run": False, "args": {"video_path": str(outside)}},
                )
        self.assertEqual(resp.status_code, 403)

    def test_safe_command_whitelist_works(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            input_dir = self._make_skill(root)
            video = input_dir / "demo.mp4"
            video.write_bytes(b"demo")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root), "AUTOSHORTS_ENABLED": "true"}, clear=False):
                for cmd in ("pick", "list-processed", "transcribe", "analyze"):
                    payload = {"command": cmd, "dry_run": True, "args": {}}
                    if cmd in {"transcribe", "analyze"}:
                        payload["args"] = {"video_path": str(video)}
                    resp = self.client.post("/api/autoshorts/run", json=payload)
                    self.assertEqual(resp.status_code, 200)
                    self.assertEqual(resp.json().get("command"), cmd)

    def test_publish_still_blocked(self):
        resp = self.client.post("/api/autoshorts/run", json={"command": "publish", "dry_run": False})
        self.assertEqual(resp.status_code, 403)

    def test_output_sanitization_hides_token_like_strings(self):
        masked = adapter.sanitize_autoshorts_output("secret sk-1234567890abcdef and AIzaSyReallyLongSecret")
        self.assertNotIn("sk-1234567890abcdef", masked)
        self.assertNotIn("AIzaSyReallyLongSecret", masked)

    def test_artifact_detection_for_transcript_and_clips(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            input_dir = self._make_skill(root)
            video = input_dir / "phase2-demo.mp4"
            video.write_bytes(b"demo")
            with patch.dict(os.environ, {"AUTOSHORTS_PATH": str(root), "AUTOSHORTS_ENABLED": "true"}, clear=False):
                t = adapter.run_autoshorts_command("transcribe", args={"video_path": str(video)}, dry_run=False)
                a = adapter.run_autoshorts_command("analyze", args={"video_path": str(video)}, dry_run=False)
            self.assertTrue(any(p.endswith("transcript.json") for p in t.get("artifacts", [])))
            self.assertTrue(any(p.endswith("clips.json") for p in a.get("artifacts", [])))

    def test_timeout_returns_safe_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "skill"
            root.mkdir()
            input_dir = self._make_skill(root)
            video = input_dir / "slow.mp4"
            video.write_bytes(b"demo")
            with patch.dict(
                os.environ,
                {"AUTOSHORTS_PATH": str(root), "AUTOSHORTS_ENABLED": "true", "AUTOSHORTS_TIMEOUT_SEC": "1"},
                clear=False,
            ):
                with patch("backend.app.services.autoshorts_skill_adapter.subprocess.run", side_effect=TimeoutError("timeout")):
                    resp = self.client.post(
                        "/api/autoshorts/run",
                        json={"command": "transcribe", "dry_run": False, "args": {"video_path": str(video)}},
                    )
            self.assertEqual(resp.status_code, 408)


if __name__ == "__main__":
    unittest.main()
