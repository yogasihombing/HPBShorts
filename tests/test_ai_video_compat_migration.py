import inspect
import unittest
from unittest.mock import AsyncMock, patch

from backend.app.services.legacy import ai_video_compat


class AiVideoCompatMigrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_import_ok(self):
        self.assertTrue(hasattr(ai_video_compat, "legacy_generate"))

    async def test_no_legacy_app_import(self):
        src = inspect.getsource(ai_video_compat)
        self.assertNotIn("backend.app.legacy_app", src)

    async def test_generate_delegates_to_service(self):
        with patch("backend.app.services.ai_video_service.AiVideoService.generate_video", new=AsyncMock(return_value={"jobId": "j1", "status": "queued"})) as m:
            out = await ai_video_compat.legacy_generate(object(), object())
        self.assertEqual(out["status"], "queued")
        self.assertTrue(m.called)

    async def test_retry_delegates_to_service(self):
        with patch("backend.app.services.ai_video_service.AiVideoService.retry_job", new=AsyncMock(return_value={"jobId": "j2", "status": "queued"})) as m:
            out = await ai_video_compat.legacy_retry("j2", object())
        self.assertEqual(out["jobId"], "j2")
        self.assertTrue(m.called)

    async def test_webhook_delegates_to_service(self):
        with patch("backend.app.services.ai_video_service.AiVideoService.handle_webhook", new=AsyncMock(return_value={"ok": True, "received": True, "event": "done"})) as m:
            out = await ai_video_compat.legacy_webhook(object())
        self.assertTrue(out["ok"])
        self.assertTrue(m.called)

    async def test_admin_retry_delegates_to_service(self):
        with patch("backend.app.services.ai_video_service.AiVideoService.retry_admin_job", new=AsyncMock(return_value={"jobId": "j3", "status": "queued"})) as m:
            out = await ai_video_compat.legacy_admin_retry("j3", object())
        self.assertEqual(out["jobId"], "j3")
        self.assertTrue(m.called)


if __name__ == "__main__":
    unittest.main()
