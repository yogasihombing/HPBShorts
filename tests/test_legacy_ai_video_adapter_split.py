import inspect
import unittest

from backend.app.services import legacy_ai_video_adapter as adapter


class LegacyAiVideoAdapterSplitTests(unittest.TestCase):
    def test_import_ok(self):
        self.assertTrue(hasattr(adapter, "ai_error_response"))

    def test_no_legacy_app_top_level_import(self):
        src = inspect.getsource(adapter)
        self.assertNotIn("import backend.app.legacy_app", src)

    def test_identity_helper_compatible(self):
        class Req:
            headers = {"X-User-Id": "u1", "User-Agent": "ua"}
            client = type("C", (), {"host": "127.0.0.1"})()

        out = adapter.get_requester_identity(Req())
        self.assertEqual(out["requester_key"], "u1")

    def test_error_payload_compatible(self):
        resp = adapter.ai_error_response(400, "invalid_prompt", "bad")
        body = resp.body.decode("utf-8")
        self.assertIn("errorCode", body)
        self.assertIn("detail", body)


if __name__ == "__main__":
    unittest.main()
