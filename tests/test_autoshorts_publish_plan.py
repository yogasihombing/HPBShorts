import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import autoshorts_skill_adapter as adapter


class AutoShortsPublishPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def _make_skill(self, root: Path):
        (root / 'autoshorts.py').write_text("print('ok')", encoding='utf-8')
        (root / 'input').mkdir(parents=True, exist_ok=True)
        (root / 'output').mkdir(parents=True, exist_ok=True)
        (root / '.env').write_text('INPUT_FOLDER=input\nOUTPUT_FOLDER=output\nTIMEZONE=Asia/Jakarta\n', encoding='utf-8')

    def _write_clips(self, root: Path, video_name: str):
        slug = Path(video_name).stem
        out_dir = root / 'output' / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        payload = {'clips': [
            {'id': '1', 'start': 0, 'end': 2, 'hook_text': 'h1', 'viral_score': 8, 'reason': 'r1'},
            {'id': '2', 'start': 3, 'end': 6, 'hook_text': 'h2', 'viral_score': 7, 'reason': 'r2'},
        ]}
        (out_dir / 'clips.json').write_text(json.dumps(payload), encoding='utf-8')
        return out_dir

    def test_no_approved_candidates_returns_safe_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.post('/api/autoshorts/publish-plan', json={'video_path': str(video), 'format': 'json'})
            self.assertEqual(resp.status_code, 422)

    def test_build_plan_from_approved_candidates(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4')
            (out_dir / 'clip_1_final.mp4').write_bytes(b'final')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                out = adapter.build_autoshorts_publish_plan(str(video))
            self.assertTrue(out['ok'])
            self.assertEqual(len(out['items']), 1)

    def test_missing_final_clip_creates_warning_but_included(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                out = adapter.build_autoshorts_publish_plan(str(video))
            self.assertEqual(len(out['items']), 1)
            self.assertTrue(any('final_clip_missing' in w for w in out.get('warnings', [])))

    def test_schedule_defaults_one_per_day(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                adapter.update_autoshorts_approval(str(video), '2', True, 'ok')
                out = adapter.build_autoshorts_publish_plan(str(video))
            self.assertEqual(len(out['items']), 2)
            a = out['items'][0]['schedule_at']
            b = out['items'][1]['schedule_at']
            self.assertNotEqual(a, b)

    def test_invalid_platform_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                resp = self.client.post('/api/autoshorts/publish-plan', json={'video_path': str(video), 'platforms': ['x']})
            self.assertEqual(resp.status_code, 400)

    def test_update_item_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                adapter.build_autoshorts_publish_plan(str(video))
                out = adapter.update_autoshorts_publish_plan_item(str(video), '1', {'title': 'New Title'})
            item = next(i for i in out['items'] if str(i.get('clip_id')) == '1')
            self.assertEqual(item['title'], 'New Title')

    def test_update_unapproved_clip_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                adapter.build_autoshorts_publish_plan(str(video))
                resp = self.client.post('/api/autoshorts/publish-plan/item', json={'video_path': str(video), 'clip_id': '2', 'updates': {'title': 'x'}})
            self.assertEqual(resp.status_code, 422)

    def test_read_missing_plan_returns_safe_response(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                out = adapter.read_autoshorts_publish_plan(str(video))
            self.assertTrue(out['ok'])
            self.assertEqual(out.get('items'), [])

    def test_video_path_outside_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            outside = Path(tmpdir) / 'outside.mp4'
            outside.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.get('/api/autoshorts/publish-plan', params={'video_path': str(outside)})
            self.assertEqual(resp.status_code, 403)


if __name__ == '__main__':
    unittest.main()
