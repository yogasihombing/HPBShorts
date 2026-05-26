import os
import unittest

from backend.app.core import config as cfg


class CoreConfigTests(unittest.TestCase):
    def test_is_truthy_true_values(self):
        for v in ("true", "1", "yes", "on", "TRUE"):
            self.assertTrue(cfg.is_truthy(v))

    def test_is_truthy_false_values(self):
        for v in ("false", "0", "no", "off", "", None):
            self.assertFalse(cfg.is_truthy(v))

    def test_mask_secret(self):
        masked = cfg.mask_secret("supersecret")
        self.assertNotEqual(masked, "supersecret")
        self.assertTrue(masked.endswith("cret"))

    def test_parse_allowed_origins(self):
        data = cfg.parse_allowed_origins("http://a.com, http://b.com")
        self.assertEqual(data, ["http://a.com", "http://b.com"])

    def test_get_settings_no_crash_with_empty_env(self):
        cfg.get_settings.cache_clear()
        prev = os.environ.pop("AI_VIDEO_USE_FALLBACK", None)
        try:
            s = cfg.get_settings()
            self.assertIsNotNone(s)
        finally:
            if prev is not None:
                os.environ["AI_VIDEO_USE_FALLBACK"] = prev
            cfg.get_settings.cache_clear()

    def test_fallback_mode_parsing(self):
        cfg.get_settings.cache_clear()
        old = os.environ.get("AI_VIDEO_USE_FALLBACK")
        os.environ["AI_VIDEO_USE_FALLBACK"] = "true"
        try:
            s = cfg.get_settings()
            self.assertTrue(s.fallback_enabled)
        finally:
            if old is None:
                os.environ.pop("AI_VIDEO_USE_FALLBACK", None)
            else:
                os.environ["AI_VIDEO_USE_FALLBACK"] = old
            cfg.get_settings.cache_clear()


if __name__ == '__main__':
    unittest.main()
