import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import autoshorts_skill_adapter as adapter


class AutoShortsReviewBundleTests(unittest.TestCase):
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
            {'id': '1', 'start': 0, 'end': 2, 'hook_text': 'h1', 'viral_score': 8, 'reason': 'r1'},
            {'id': '2', 'start': 3, 'end': 6, 'hook_text': 'h2', 'viral_score': 7, 'reason': 'r2'},
        ]}
        (out_dir / 'clips.json').write_text(json.dumps(payload), encoding='utf-8')
        return out_dir

    def test_no_approvals_or_no_approved_returns_safe_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.post('/api/autoshorts/review-bundle', json={'video_path': str(video), 'include_previews': True})
            self.assertEqual(resp.status_code, 422)

    def test_bundle_manifest_generated(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                out = adapter.build_autoshorts_review_bundle(str(video), include_previews=True)
            self.assertTrue(out['ok'])
            self.assertTrue((out_dir / 'review_bundle' / 'manifest.json').exists())

    def test_includes_approval_report_if_exists(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4')
            (out_dir / 'approval_report.json').write_text('{}', encoding='utf-8')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                out = adapter.build_autoshorts_review_bundle(str(video), include_previews=False)
            files = out.get('files', [])
            approval = next((f for f in files if f.get('type') == 'approval_report'), None)
            self.assertIsNotNone(approval)
            self.assertTrue(approval.get('exists'))

    def test_includes_publish_plan_if_exists(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4')
            (out_dir / 'publish_plan.json').write_text('{}', encoding='utf-8')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                out = adapter.build_autoshorts_review_bundle(str(video), include_previews=False)
            files = out.get('files', [])
            plan = next((f for f in files if f.get('type') == 'publish_plan'), None)
            self.assertIsNotNone(plan)
            self.assertTrue(plan.get('exists'))

    def test_includes_approved_preview_if_exists(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4')
            (out_dir / 'preview_clip_1_final.png').write_bytes(b'png')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                out = adapter.build_autoshorts_review_bundle(str(video), include_previews=True)
            previews = [f for f in out.get('files', []) if f.get('type') == 'preview_image']
            self.assertEqual(len(previews), 1)
            self.assertTrue(previews[0].get('exists'))

    def test_missing_preview_becomes_warning_not_failure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                out = adapter.build_autoshorts_review_bundle(str(video), include_previews=True)
            self.assertTrue(out['ok'])
            self.assertTrue(any(str(w).startswith('preview_missing:') for w in out.get('warnings', [])))

    def test_video_path_outside_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            outside = Path(tmpdir) / 'outside.mp4'
            outside.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.post('/api/autoshorts/review-bundle', json={'video_path': str(outside), 'include_previews': True})
            self.assertEqual(resp.status_code, 403)


if __name__ == '__main__':
    unittest.main()
