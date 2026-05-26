import os
import tempfile
import unittest
from unittest.mock import patch

import httpx

from backend.app.core.config import get_settings
from backend.app.providers.ai_video.factory import get_ai_video_provider
from backend.app.providers.ai_video.fallback import FallbackAiVideoProvider
from backend.app.providers.ai_video.google_veo import GoogleVeoVideoProvider


class _MockResponse:
    def __init__(self, status_code=200, json_data=None, text="", content=b""):
        self.status_code = status_code
        self._json_data = json_data or {}
        self.text = text
        self.content = content

    def json(self):
        return self._json_data

    def raise_for_status(self):
        if self.status_code >= 400:
            req = httpx.Request("GET", "https://example.test")
            resp = httpx.Response(self.status_code, request=req, text=self.text)
            raise httpx.HTTPStatusError("boom", request=req, response=resp)


class _MockAsyncClient:
    queue = []

    def __init__(self, *args, **kwargs):
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, json=None):
        self.calls.append(("post", url, json))
        item = self.__class__.queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    async def get(self, url):
        self.calls.append(("get", url, None))
        item = self.__class__.queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class ProviderFallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_fallback_health_ok_when_demo_exists(self):
        with tempfile.TemporaryDirectory() as td:
            demo = os.path.join(td, "demo-openshorts.mp4")
            with open(demo, "wb") as f:
                f.write(b"123")
            provider = FallbackAiVideoProvider(demo_path=demo)
            health = provider.health_check()
            self.assertEqual(health["status"], "ok")

    async def test_fallback_submit_status_download_completed(self):
        with tempfile.TemporaryDirectory() as td:
            demo = os.path.join(td, "demo-openshorts.mp4")
            with open(demo, "wb") as f:
                f.write(b"123")
            provider = FallbackAiVideoProvider(demo_path=demo)
            created = await provider.generate_video({"aspectRatio": "9:16"}, "prompt", "job-1")
            status = await provider.get_job_status(created["providerJobId"])
            result = await provider.download_result(created["providerJobId"], td, "result.mp4")
            self.assertEqual(status["status"], "completed")
            self.assertTrue(result["localPath"].endswith("result.mp4"))

    async def test_fallback_missing_demo_raises_compatible_error(self):
        provider = FallbackAiVideoProvider(demo_path="/tmp/not-found-demo.mp4")
        created = await provider.generate_video({}, "prompt", "job-2")
        with self.assertRaises(RuntimeError) as ctx:
            await provider.download_result(created["providerJobId"], "/tmp", "result.mp4")
        self.assertIn("demo_fallback_not_found", str(ctx.exception))


class ProviderFactoryTests(unittest.TestCase):
    def setUp(self):
        get_settings.cache_clear()

    def tearDown(self):
        get_settings.cache_clear()

    def test_factory_fallback_true_returns_fallback_provider(self):
        prev = os.environ.get("AI_VIDEO_USE_FALLBACK")
        os.environ["AI_VIDEO_USE_FALLBACK"] = "true"
        try:
            provider = get_ai_video_provider()
            self.assertIsInstance(provider, FallbackAiVideoProvider)
        finally:
            if prev is None:
                os.environ.pop("AI_VIDEO_USE_FALLBACK", None)
            else:
                os.environ["AI_VIDEO_USE_FALLBACK"] = prev

    def test_factory_google_with_key(self):
        old_fallback = os.environ.get("AI_VIDEO_USE_FALLBACK")
        old_provider = os.environ.get("AI_VIDEO_PROVIDER")
        old_key = os.environ.get("AI_VIDEO_PROVIDER_API_KEY")
        os.environ["AI_VIDEO_USE_FALLBACK"] = "false"
        os.environ["AI_VIDEO_PROVIDER"] = "google_veo"
        os.environ["AI_VIDEO_PROVIDER_API_KEY"] = "abc123"
        try:
            provider = get_ai_video_provider()
            self.assertIsInstance(provider, GoogleVeoVideoProvider)
        finally:
            if old_fallback is None:
                os.environ.pop("AI_VIDEO_USE_FALLBACK", None)
            else:
                os.environ["AI_VIDEO_USE_FALLBACK"] = old_fallback
            if old_provider is None:
                os.environ.pop("AI_VIDEO_PROVIDER", None)
            else:
                os.environ["AI_VIDEO_PROVIDER"] = old_provider
            if old_key is None:
                os.environ.pop("AI_VIDEO_PROVIDER_API_KEY", None)
            else:
                os.environ["AI_VIDEO_PROVIDER_API_KEY"] = old_key

    def test_factory_missing_key_when_no_fallback_raises(self):
        old_fallback = os.environ.get("AI_VIDEO_USE_FALLBACK")
        old_provider = os.environ.get("AI_VIDEO_PROVIDER")
        old_key = os.environ.get("AI_VIDEO_PROVIDER_API_KEY")
        os.environ["AI_VIDEO_USE_FALLBACK"] = "false"
        os.environ["AI_VIDEO_PROVIDER"] = "google_veo"
        os.environ["AI_VIDEO_PROVIDER_API_KEY"] = ""
        try:
            with self.assertRaises(Exception) as ctx:
                get_ai_video_provider()
            self.assertIn("provider", str(ctx.exception).lower())
            self.assertNotIn("abc", str(ctx.exception).lower())
        finally:
            if old_fallback is None:
                os.environ.pop("AI_VIDEO_USE_FALLBACK", None)
            else:
                os.environ["AI_VIDEO_USE_FALLBACK"] = old_fallback
            if old_provider is None:
                os.environ.pop("AI_VIDEO_PROVIDER", None)
            else:
                os.environ["AI_VIDEO_PROVIDER"] = old_provider
            if old_key is None:
                os.environ.pop("AI_VIDEO_PROVIDER_API_KEY", None)
            else:
                os.environ["AI_VIDEO_PROVIDER_API_KEY"] = old_key


class ProviderGoogleVeoTests(unittest.IsolatedAsyncioTestCase):
    async def test_submit_calls_generate_endpoint(self):
        _MockAsyncClient.queue = [_MockResponse(200, {"name": "operations/123"})]
        provider = GoogleVeoVideoProvider(api_key="k", model="veo-3.1-generate-preview", use_fallback=False)
        with patch("backend.app.providers.ai_video.google_veo.httpx.AsyncClient", _MockAsyncClient):
            created = await provider.generate_video({"aspectRatio": "9:16", "duration": 5, "resolution": "720p", "withAudio": True}, "prompt", "job-3")
        self.assertEqual(created["providerJobId"], "operations/123")

    async def test_get_status_processing_completed_failed_mapping(self):
        provider = GoogleVeoVideoProvider(api_key="k", model="veo-3.1-generate-preview", use_fallback=False)
        provider._operations["operations/1"] = {"mode": "provider"}

        _MockAsyncClient.queue = [_MockResponse(200, {"done": False})]
        with patch("backend.app.providers.ai_video.google_veo.httpx.AsyncClient", _MockAsyncClient):
            processing = await provider.get_job_status("operations/1")
        self.assertEqual(processing["status"], "processing")

        _MockAsyncClient.queue = [_MockResponse(200, {"done": True, "response": {"generatedVideos": [{"uri": "https://video"}]}})]
        with patch("backend.app.providers.ai_video.google_veo.httpx.AsyncClient", _MockAsyncClient):
            completed = await provider.get_job_status("operations/1")
        self.assertEqual(completed["status"], "completed")

        _MockAsyncClient.queue = [_MockResponse(429, {}, "quota exceeded")]
        with patch("backend.app.providers.ai_video.google_veo.httpx.AsyncClient", _MockAsyncClient):
            failed = await provider.get_job_status("operations/1")
        self.assertEqual(failed["errorCategory"], "quota_exceeded")

    async def test_network_and_timeout_mapping(self):
        provider = GoogleVeoVideoProvider(api_key="k", model="veo-3.1-generate-preview", use_fallback=False)
        provider._operations["operations/2"] = {"mode": "provider"}

        _MockAsyncClient.queue = [httpx.ReadTimeout("timeout")]
        with patch("backend.app.providers.ai_video.google_veo.httpx.AsyncClient", _MockAsyncClient):
            timeout_resp = await provider.get_job_status("operations/2")
        self.assertEqual(timeout_resp["errorCategory"], "provider_timeout")

        _MockAsyncClient.queue = [httpx.ConnectError("network", request=httpx.Request("GET", "https://x"))]
        with patch("backend.app.providers.ai_video.google_veo.httpx.AsyncClient", _MockAsyncClient):
            network_resp = await provider.get_job_status("operations/2")
        self.assertEqual(network_resp["errorCategory"], "provider_network_error")


if __name__ == "__main__":
    unittest.main()
