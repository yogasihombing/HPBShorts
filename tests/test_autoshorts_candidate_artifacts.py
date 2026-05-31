import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import autoshorts_skill_adapter as adapter


class AutoShortsCandidateArtifactsTests(unittest.TestCase):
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
        return out_dir

    def test_missing_artifacts_return_exists_false(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4', [{'id': '1', 'start': 0, 'end': 2, 'hook_text': 'h'}])
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                out = adapter.get_autoshorts_candidate_artifacts(str(video), '1')
            self.assertTrue(out['ok'])
            self.assertFalse(out['artifacts']['raw_clip']['exists'])
            self.assertFalse(out['artifacts']['final_clip']['exists'])
            self.assertFalse(out['artifacts']['preview_image']['exists'])

    def test_existing_artifacts_return_exists_true(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4', [{'id': '1', 'start': 0, 'end': 2, 'hook_text': 'h'}])
            (out_dir / 'clip_1_raw.mp4').write_bytes(b'raw')
            (out_dir / 'clip_1_final.mp4').write_bytes(b'final')
            (out_dir / 'preview_clip_1_final.png').write_bytes(b'png')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                out = adapter.get_autoshorts_candidate_artifacts(str(video), '1')
            self.assertTrue(out['artifacts']['raw_clip']['exists'])
            self.assertTrue(out['artifacts']['final_clip']['exists'])
            self.assertTrue(out['artifacts']['preview_image']['exists'])

    def test_clip_id_not_found_returns_safe_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4', [{'id': '2', 'start': 0, 'end': 2, 'hook_text': 'h'}])
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.get('/api/autoshorts/candidate-artifacts', params={'video_path': str(video), 'clip_id': '1'})
            self.assertEqual(resp.status_code, 404)

    def test_video_path_outside_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            outside = Path(tmpdir) / 'outside.mp4'
            outside.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.get('/api/autoshorts/candidate-artifacts', params={'video_path': str(outside), 'clip_id': '1'})
            self.assertEqual(resp.status_code, 403)

    def test_endpoint_returns_structured_response(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4', [{'id': '1', 'start': 0, 'end': 2, 'hook_text': 'h'}])
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.get('/api/autoshorts/candidate-artifacts', params={'video_path': str(video), 'clip_id': '1'})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertIn('artifacts', data)
            self.assertIn('raw_clip', data['artifacts'])
            self.assertIn('preview_image', data['artifacts'])

    def test_no_command_execution_occurs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4', [{'id': '1', 'start': 0, 'end': 2, 'hook_text': 'h'}])
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                with patch('backend.app.services.autoshorts_skill_adapter.subprocess.run') as mock_run:
                    resp = self.client.get('/api/autoshorts/candidate-artifacts', params={'video_path': str(video), 'clip_id': '1'})
            self.assertEqual(resp.status_code, 200)
            mock_run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
