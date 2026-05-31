import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import autoshorts_skill_adapter as adapter


class AutoShortsApprovalsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def _make_skill(self, root: Path):
        (root / 'autoshorts.py').write_text("print('ok')", encoding='utf-8')
        (root / 'input').mkdir(parents=True, exist_ok=True)
        (root / 'output').mkdir(parents=True, exist_ok=True)
        (root / '.env').write_text('INPUT_FOLDER=input\nOUTPUT_FOLDER=output\n', encoding='utf-8')

    def _write_clips(self, root: Path, video_name: str):
        slug = Path(video_name).stem
        out_dir = root / 'output' / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        payload = {'clips': [
            {'id': '1', 'start': 0, 'end': 2, 'hook_text': 'h1'},
            {'id': '2', 'start': 3, 'end': 5, 'hook_text': 'h2'},
        ]}
        (out_dir / 'clips.json').write_text(json.dumps(payload), encoding='utf-8')
        return out_dir

    def test_missing_approvals_returns_empty(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                out = adapter.read_autoshorts_approvals(str(video))
            self.assertTrue(out['ok'])
            self.assertEqual(out['approvals'], [])

    def test_approve_candidate_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                out = adapter.update_autoshorts_approval(str(video), '1', True, '')
            self.assertTrue(out['ok'])
            self.assertTrue(any(str(x.get('clip_id')) == '1' and x.get('approved') for x in out['approvals']))

    def test_reject_candidate_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                out = adapter.update_autoshorts_approval(str(video), '2', False, 'Weak hook')
            self.assertTrue(out['ok'])
            self.assertTrue(any(str(x.get('clip_id')) == '2' and x.get('approved') is False for x in out['approvals']))

    def test_invalid_clip_id_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.post('/api/autoshorts/approval', json={'video_path': str(video), 'clip_id': '99', 'approved': True, 'note': ''})
            self.assertEqual(resp.status_code, 404)

    def test_note_too_long_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            long_note = 'x' * 501
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.post('/api/autoshorts/approval', json={'video_path': str(video), 'clip_id': '1', 'approved': True, 'note': long_note})
            self.assertIn(resp.status_code, (400, 422))

    def test_bulk_update_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.post('/api/autoshorts/approvals/bulk', json={
                    'video_path': str(video),
                    'approvals': [
                        {'clip_id': '1', 'approved': True, 'note': ''},
                        {'clip_id': '2', 'approved': False, 'note': 'Weak hook'},
                    ],
                })
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertTrue(data.get('ok'))
            self.assertEqual(len(data.get('approvals', [])), 2)

    def test_approvals_file_schema_valid(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
            approval_file = out_dir / 'approvals.json'
            self.assertTrue(approval_file.exists())
            payload = json.loads(approval_file.read_text(encoding='utf-8'))
            self.assertIn('video', payload)
            self.assertIn('updated_at', payload)
            self.assertIsInstance(payload.get('approvals'), list)

    def test_video_path_outside_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            outside = Path(tmpdir) / 'outside.mp4'
            outside.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.get('/api/autoshorts/approvals', params={'video_path': str(outside)})
            self.assertEqual(resp.status_code, 403)


if __name__ == '__main__':
    unittest.main()
