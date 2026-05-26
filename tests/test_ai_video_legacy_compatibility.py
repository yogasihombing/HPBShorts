import unittest

import app as legacy_app
from backend.app.main import app as modular_app


class AiVideoLegacyCompatibilityTests(unittest.TestCase):
    def test_legacy_app_import_ok(self):
        self.assertTrue(hasattr(legacy_app, "app"))
        self.assertIs(legacy_app.app, modular_app)

    def test_legacy_runner_wrapper_not_exposed(self):
        self.assertFalse(hasattr(legacy_app, "_run_ai_video_job"))

    def test_legacy_internal_helpers_not_exposed(self):
        self.assertFalse(hasattr(legacy_app, "_db_execute"))
        self.assertFalse(hasattr(legacy_app, "_db_fetchone"))
        self.assertFalse(hasattr(legacy_app, "_adjust_credit"))
        self.assertFalse(hasattr(legacy_app, "ai_video_generate"))


if __name__ == "__main__":
    unittest.main()
