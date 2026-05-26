import unittest

import app as legacy_app
from fastapi.testclient import TestClient

from backend.app.main import app as modular_app


class LegacyCompatibilityWrapperTests(unittest.TestCase):
    def test_import_legacy_app_module_ok(self):
        self.assertTrue(hasattr(legacy_app, "app"))

    def test_legacy_exposes_fastapi_app(self):
        self.assertIsNotNone(legacy_app.app)
        self.assertIs(legacy_app.app, modular_app)
        self.assertEqual(getattr(legacy_app, "__all__", []), ["app"])

    def test_run_ai_video_job_not_exposed(self):
        self.assertFalse(hasattr(legacy_app, "_run_ai_video_job"))

    def test_legacy_symbols_no_longer_exposed(self):
        self.assertFalse(hasattr(legacy_app, "GoogleVeoVideoProvider"))
        self.assertFalse(hasattr(legacy_app, "LocalStorageProvider"))
        self.assertFalse(hasattr(legacy_app, "S3CompatibleStorageProvider"))
        self.assertFalse(hasattr(legacy_app, "_ai_error_response"))
        self.assertFalse(hasattr(legacy_app, "_map_ai_video_error_to_user_message"))

    def test_modular_health_still_works(self):
        client = TestClient(modular_app)
        resp = client.get("/api/health/live")
        self.assertEqual(resp.status_code, 200)


if __name__ == "__main__":
    unittest.main()
