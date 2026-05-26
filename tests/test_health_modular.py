import unittest
from fastapi.testclient import TestClient

from backend.app.main import app


class ModularHealthTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_live(self):
        resp = self.client.get('/api/health/live')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get('status'), 'ok')
        self.assertIn('timestamp', data)

    def test_health_ready_shape(self):
        resp = self.client.get('/api/health/ready')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn('status', data)
        self.assertIn('appEnv', data)
        self.assertIn('database', data)
        self.assertIn('storage', data)
        self.assertIn('providerConfigured', data)
        self.assertIn('timestamp', data)


if __name__ == '__main__':
    unittest.main()
