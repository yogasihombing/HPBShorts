import unittest
from types import SimpleNamespace

from backend.app.core.identity import get_requester_identity


class CoreIdentityTests(unittest.TestCase):
    def _req(self, headers=None, host="127.0.0.1"):
        r = SimpleNamespace()
        r.headers = headers or {}
        r.client = SimpleNamespace(host=host)
        return r

    def test_user_id_priority(self):
        out = get_requester_identity(self._req({"X-User-Id": "user-1", "User-Agent": "ua"}))
        self.assertEqual(out["user_id"], "user-1")
        self.assertEqual(out["requester_key"], "user-1")

    def test_ip_ua_fallback_hash(self):
        out = get_requester_identity(self._req({"User-Agent": "ua"}, host="10.0.0.1"))
        self.assertIsNone(out["user_id"])
        self.assertTrue(len(out["requester_key"]) == 40)


if __name__ == "__main__":
    unittest.main()
