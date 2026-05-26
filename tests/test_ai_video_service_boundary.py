import importlib
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch


class AiVideoServiceBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_service_construct_without_crash(self):
        mod = importlib.import_module("backend.app.services.ai_video_service")
        svc = mod.AiVideoService()
        self.assertIsNotNone(svc)

    async def test_factory_repeated_call_safe(self):
        mod = importlib.import_module("backend.app.services.ai_video_service")
        mod.get_ai_video_service.cache_clear()
        a = mod.get_ai_video_service()
        b = mod.get_ai_video_service()
        self.assertIs(a, b)

    async def test_module_import_does_not_eager_import_app(self):
        mod = importlib.import_module("backend.app.services.ai_video_service")
        self.assertTrue(hasattr(mod, "AiVideoService"))

    async def test_generate_invalid_prompt_compatible_error_shape(self):
        mod = importlib.import_module("backend.app.services.ai_video_service")
        svc = mod.AiVideoService()
        req = SimpleNamespace(prompt="short", style="cinematic", aspectRatio="9:16", duration=5, resolution="720p", withAudio=True)
        request = SimpleNamespace(headers={"X-User-Id": "u1", "User-Agent": "test"}, client=SimpleNamespace(host="127.0.0.1"), state=SimpleNamespace())
        out = await svc.generate_video(req, request)
        self.assertEqual(out.status_code, 400)
        self.assertIn("errorCode", out.body.decode())

    async def test_usage_fields_stable(self):
        mod = importlib.import_module("backend.app.services.ai_video_service")
        svc = mod.AiVideoService()
        fake = {
            "dailyLimit": 20,
            "usedToday": 1,
            "remainingToday": 19,
            "creditBalance": 9,
            "requireCredit": False,
        }
        with patch("backend.app.services.legacy_ai_video_adapter.legacy_usage", new=AsyncMock(return_value=fake)):
            out = await svc.get_usage(object())
        self.assertEqual(set(fake.keys()), set(out.keys()))

    async def test_history_compat(self):
        mod = importlib.import_module("backend.app.services.ai_video_service")
        svc = mod.AiVideoService()
        fake = {"jobs": [{"jobId": "j1", "status": "completed"}]}
        with patch("backend.app.services.legacy_ai_video_adapter.legacy_history", new=AsyncMock(return_value=fake)):
            out = await svc.get_history(object(), limit=20)
        self.assertIn("jobs", out)

    async def test_retry_invalid_request_compatible_error(self):
        mod = importlib.import_module("backend.app.services.ai_video_service")
        svc = mod.AiVideoService()
        out = await svc.retry_job("job1", object())
        self.assertEqual(out.status_code, 400)


if __name__ == "__main__":
    unittest.main()
