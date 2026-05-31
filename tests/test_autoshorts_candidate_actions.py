import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import autoshorts_skill_adapter as adapter


class _Proc:
    def __init__(self, returncode=0, stdout='ok', stderr=''):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class AutoShortsCandidateActionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def _make_skill(self, root: Path):
        (root / 'autoshorts.py').write_text("print('ok')", encoding='utf-8')
        (root / 'input').mkdir(parents=True, exist_ok=True)
        (root / 'output').mkdir(parents=True, exist_ok=True)
        (root / '.env').write_text('INPUT_FOLDER=input\nOUTPUT_FOLDER=output\n', encoding='utf-8')

    def _write_clips(self, root: Path, video_name: str, payload):
        slug = Path(video_name).stem
        out_dir = root / 'output' / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / 'clips.json').write_text(json.dumps(payload), encoding='utf-8')

    def test_clip_id_missing_rejected(self):
        resp = self.client.post('/api/autoshorts/extract', json={'video_path': '/tmp/a.mp4'})
        self.assertEqual(resp.status_code, 422)

    def test_video_path_outside_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            outside = Path(tmpdir) / 'outside.mp4'
            outside.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.post('/api/autoshorts/extract', json={'video_path': str(outside), 'clip_id': 1})
            self.assertEqual(resp.status_code, 403)

    def test_clips_json_missing_returns_safe_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.post('/api/autoshorts/extract', json={'video_path': str(video), 'clip_id': 1})
            self.assertEqual(resp.status_code, 422)

    def test_clip_id_not_found_returns_safe_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4', [{'id': '2', 'start': 0, 'end': 2, 'hook_text': 'h'}])
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.post('/api/autoshorts/extract', json={'video_path': str(video), 'clip_id': 1})
            self.assertEqual(resp.status_code, 404)

    def test_extract_builds_safe_command_using_start_end(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4', [{'id': '1', 'start': 12.3, 'end': 34.5, 'hook_text': 'hello'}])

            calls = []
            def _fake_run(cmd, **kwargs):
                calls.append(cmd)
                return _Proc()

            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                with patch('backend.app.services.autoshorts_skill_adapter.subprocess.run', side_effect=_fake_run):
                    out = adapter.run_autoshorts_extract(str(video), '1')
            self.assertTrue(out['ok'])
            joined = ' '.join(calls[0])
            self.assertIn(' extract ', f' {joined} ')
            self.assertIn('--start 12.3', joined)
            self.assertIn('--end 34.5', joined)

    def test_hook_builds_safe_command_using_hook_text(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4', [{'id': '1', 'start': 1, 'end': 5, 'hook_text': 'My Hook Text'}])
            raw = root / 'output' / 'demo' / 'clip_1_raw.mp4'
            raw.write_bytes(b'raw')

            calls = []
            def _fake_run(cmd, **kwargs):
                calls.append(cmd)
                return _Proc()

            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                with patch('backend.app.services.autoshorts_skill_adapter.subprocess.run', side_effect=_fake_run):
                    out = adapter.run_autoshorts_hook(str(video), '1')
            self.assertTrue(out['ok'])
            joined = ' '.join(calls[0])
            self.assertIn(' hook ', f' {joined} ')
            self.assertIn('--text My Hook Text', joined)

    def test_preview_requires_final_clip(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4', [{'id': '1', 'start': 1, 'end': 5, 'hook_text': 'h'}])
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                with self.assertRaises(FileNotFoundError):
                    adapter.run_autoshorts_preview(str(video), '1')

    def test_publish_still_blocked(self):
        with self.assertRaises(PermissionError):
            adapter.run_autoshorts_command('publish', dry_run=False)


if __name__ == '__main__':
    unittest.main()
