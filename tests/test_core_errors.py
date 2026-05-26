import unittest

from backend.app.core.errors import AppError, get_user_message, make_error_payload


class CoreErrorsTests(unittest.TestCase):
    def test_get_user_message_known(self):
        self.assertIn("Prompt", get_user_message("invalid_prompt"))

    def test_get_user_message_unknown_fallback(self):
        self.assertEqual(get_user_message("unknown_code", "fallback msg"), "fallback msg")

    def test_make_error_payload_shape(self):
        payload = make_error_payload("invalid_prompt", "bad prompt", {"a": 1})
        self.assertIn("errorCode", payload)
        self.assertIn("message", payload)
        self.assertIn("details", payload)
        self.assertIn("detail", payload)

    def test_app_error_fields(self):
        err = AppError(error_code="invalid_prompt", message="x", status_code=422)
        self.assertEqual(err.error_code, "invalid_prompt")
        self.assertEqual(err.status_code, 422)

    def test_payload_scrubs_secrets(self):
        payload = make_error_payload("config_error", details={"api_key": "SECRET123", "nested": {"token": "abc"}})
        self.assertEqual(payload["details"]["api_key"], "***")
        self.assertEqual(payload["details"]["nested"]["token"], "***")


if __name__ == '__main__':
    unittest.main()
