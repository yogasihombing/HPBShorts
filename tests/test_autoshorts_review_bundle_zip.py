import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import autoshorts_skill_adapter as adapter


class AutoShortsReviewBundleZipTests(unittest.TestCase):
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

    def test_missing_bundle_returns_safe_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.post('/api/autoshorts/review-bundle/zip', json={'video_path': str(video)})
            self.assertEqual(resp.status_code, 404)

    def test_zip_generated_from_bundle(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                adapter.build_autoshorts_review_bundle(str(video), include_previews=False)
                out = adapter.build_autoshorts_review_bundle_zip(str(video))
            self.assertTrue(out['ok'])
            self.assertTrue(Path(out['zip_path']).exists())

    def test_zip_contains_manifest_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                adapter.build_autoshorts_review_bundle(str(video), include_previews=False)
                out = adapter.build_autoshorts_review_bundle_zip(str(video))
            with zipfile.ZipFile(out['zip_path'], 'r') as zf:
                self.assertIn('manifest.json', zf.namelist())

    def test_zip_prevents_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                adapter.build_autoshorts_review_bundle(str(video), include_previews=False)
                # Simulasi file di luar bundle; tidak boleh ikut zip
                (out_dir / 'outside.txt').write_text('outside', encoding='utf-8')
                out = adapter.build_autoshorts_review_bundle_zip(str(video))
            with zipfile.ZipFile(out['zip_path'], 'r') as zf:
                self.assertNotIn('../outside.txt', zf.namelist())
                self.assertTrue(all(not name.startswith('..') for name in zf.namelist()))

    def test_get_zip_missing_returns_404(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.get('/api/autoshorts/review-bundle/zip', params={'video_path': str(video)})
            self.assertEqual(resp.status_code, 404)

    def test_readiness_false_when_missing_artifacts(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                out = adapter.validate_autoshorts_bridge_ready(str(video))
            self.assertTrue(out['ok'])
            self.assertFalse(out['ready'])

    def test_readiness_true_when_required_artifacts_exist(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                adapter.build_autoshorts_publish_plan(str(video))
                adapter.build_autoshorts_review_bundle(str(video), include_previews=False)
                (out_dir / 'preview_clip_1_final.png').write_bytes(b'png')
                out = adapter.validate_autoshorts_bridge_ready(str(video))
            self.assertTrue(out['ok'])
            self.assertTrue(out['ready'])

    def test_video_path_outside_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            outside = Path(tmpdir) / 'outside.mp4'
            outside.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.get('/api/autoshorts/bridge-ready', params={'video_path': str(outside)})
            self.assertEqual(resp.status_code, 403)


if __name__ == '__main__':
    unittest.main()
