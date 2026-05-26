import unittest
import os
import tempfile
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.config import get_settings
from backend.app.db.session import initialize_database_if_needed


class AiVideoContractTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.old_db_env = os.environ.get("AI_VIDEO_DB_PATH")
        self.db_path = os.path.join(self.tmpdir.name, 'ai_video_contract.db')
        os.environ["AI_VIDEO_DB_PATH"] = self.db_path
        get_settings.cache_clear()
        initialize_database_if_needed(db_path=self.db_path)
        self.client = TestClient(app)

    def tearDown(self):
        if self.old_db_env is None:
            os.environ.pop("AI_VIDEO_DB_PATH", None)
        else:
            os.environ["AI_VIDEO_DB_PATH"] = self.old_db_env
        get_settings.cache_clear()
        self.tmpdir.cleanup()

    def test_usage_contract_fields(self):
        resp = self.client.get('/api/ai-video/usage', headers={'X-User-Id': 'contract-user'})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        for k in ['dailyLimit', 'usedToday', 'remainingToday', 'creditBalance', 'requireCredit']:
            self.assertIn(k, data)

    def test_generate_invalid_prompt_error_shape(self):
        payload = {
            'prompt': 'short',
            'style': 'cinematic',
            'aspectRatio': '9:16',
            'duration': 5,
            'resolution': '720p',
            'withAudio': True,
        }
        resp = self.client.post('/api/ai-video/generate', json=payload, headers={'X-User-Id': 'contract-user'})
        self.assertEqual(resp.status_code, 400)
        data = resp.json()
        for k in ['errorCode', 'message', 'details', 'detail']:
            self.assertIn(k, data)

    def test_history_contract_shape(self):
        resp = self.client.get('/api/ai-video/history', headers={'X-User-Id': 'contract-user'})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn('jobs', data)
        self.assertIsInstance(data['jobs'], list)

    def test_admin_without_key_contract(self):
        resp = self.client.get('/api/admin/ai-video/jobs')
        self.assertIn(resp.status_code, (401, 403, 503))


if __name__ == '__main__':
    unittest.main()
