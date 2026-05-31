import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import autoshorts_skill_adapter as adapter


class AutoShortsApprovalReportTests(unittest.TestCase):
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

    def test_summary_with_missing_approvals_pending(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                out = adapter.get_autoshorts_approval_summary(str(video))
            self.assertEqual(out['summary']['total_candidates'], 2)
            self.assertEqual(out['summary']['pending'], 2)

    def test_summary_approved_rejected_pending_correct(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, '')
                adapter.update_autoshorts_approval(str(video), '2', False, 'weak')
                out = adapter.get_autoshorts_approval_summary(str(video))
            self.assertEqual(out['summary']['approved'], 1)
            self.assertEqual(out['summary']['rejected'], 1)
            self.assertEqual(out['summary']['pending'], 0)

    def test_report_json_generated(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                out = adapter.export_autoshorts_approval_report(str(video), format='json')
            self.assertTrue(out['ok'])
            self.assertTrue((out_dir / 'approval_report.json').exists())

    def test_report_includes_candidate_approval_artifact_status(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            out_dir = self._write_clips(root, 'demo.mp4')
            (out_dir / 'clip_1_raw.mp4').write_bytes(b'raw')
            (out_dir / 'clip_1_final.mp4').write_bytes(b'final')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                adapter.update_autoshorts_approval(str(video), '1', True, 'ok')
                out = adapter.export_autoshorts_approval_report(str(video), format='json')
            payload = json.loads(Path(out['json_report_path']).read_text(encoding='utf-8'))
            self.assertGreaterEqual(len(payload.get('rows', [])), 1)
            row = payload['rows'][0]
            self.assertIn('approved', row)
            self.assertIn('raw_clip_exists', row)

    def test_missing_clips_json_safe_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            video = root / 'input' / 'demo.mp4'
            video.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.get('/api/autoshorts/approval-summary', params={'video_path': str(video)})
            self.assertEqual(resp.status_code, 422)

    def test_video_path_outside_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / 'skill'
            root.mkdir()
            self._make_skill(root)
            outside = Path(tmpdir) / 'outside.mp4'
            outside.write_bytes(b'x')
            with patch.dict(os.environ, {'AUTOSHORTS_PATH': str(root)}, clear=False):
                resp = self.client.get('/api/autoshorts/approval-summary', params={'video_path': str(outside)})
            self.assertEqual(resp.status_code, 403)


if __name__ == '__main__':
    unittest.main()
