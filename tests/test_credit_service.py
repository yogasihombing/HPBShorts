import os
import tempfile
import unittest

from backend.app.core.config import get_settings
from backend.app.db.ai_video_repo import AiVideoRepository
from backend.app.db.session import initialize_database_if_needed
from backend.app.services.credit_service import AiVideoCreditService


class CreditServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.old_db_env = os.environ.get("AI_VIDEO_DB_PATH")
        self.db_path = os.path.join(self.tmpdir.name, "credit.db")
        os.environ["AI_VIDEO_DB_PATH"] = self.db_path
        get_settings.cache_clear()
        initialize_database_if_needed(db_path=self.db_path)
        self.repo = AiVideoRepository(db_path=self.db_path)
        self.svc = AiVideoCreditService()

    def tearDown(self):
        if self.old_db_env is None:
            os.environ.pop("AI_VIDEO_DB_PATH", None)
        else:
            os.environ["AI_VIDEO_DB_PATH"] = self.old_db_env
        get_settings.cache_clear()
        self.tmpdir.cleanup()

    def test_estimate_cost_defaults(self):
        settings = get_settings()
        self.assertEqual(self.svc.estimate_cost(5, "720p", False), max(1, settings.ai_video_cost_5s))

    def test_estimate_cost_duration_variants(self):
        settings = get_settings()
        self.assertEqual(self.svc.estimate_cost(8, "720p", False), max(1, settings.ai_video_cost_8s))
        self.assertEqual(self.svc.estimate_cost(10, "720p", False), max(1, settings.ai_video_cost_10s))

    def test_estimate_cost_1080p_multiplier(self):
        base = self.svc.estimate_cost(5, "720p", False)
        hi = self.svc.estimate_cost(5, "1080p", False)
        self.assertGreaterEqual(hi, base)

    def test_estimate_cost_with_audio_extra(self):
        no_audio = self.svc.estimate_cost(5, "720p", False)
        with_audio = self.svc.estimate_cost(5, "720p", True)
        self.assertGreaterEqual(with_audio, no_audio)

    def test_deduct_and_refund(self):
        identity = {"requester_key": "u1"}
        before = self.svc.get_balance(identity)["balance"]
        self.svc.deduct_credit(identity, 1)
        mid = self.svc.get_balance(identity)["balance"]
        self.svc.refund_credit(identity, 1)
        after = self.svc.get_balance(identity)["balance"]
        self.assertEqual(mid, before - 1)
        self.assertEqual(after, before)

    def test_insufficient_credit(self):
        identity = {"requester_key": "u2"}
        self.svc.ensure_wallet(identity)
        self.repo.deduct_credit(requester_key="u2", amount=self.repo.get_credit_balance(requester_key="u2"))
        with self.assertRaises(ValueError):
            self.svc.deduct_credit(identity, 1)

    def test_should_refund_for_error(self):
        self.assertFalse(self.svc.should_refund_for_error("safety_rejected"))
        self.assertTrue(self.svc.should_refund_for_error("provider_network_error"))


if __name__ == "__main__":
    unittest.main()
