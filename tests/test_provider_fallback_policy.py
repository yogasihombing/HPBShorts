import unittest

from backend.app.services.provider_fallback_policy import (
    ProviderFallbackExhaustedError,
    build_provider_chain,
    resolve_provider_fallback_config,
    run_provider_with_fallback,
)


class ProviderFallbackPolicyTests(unittest.TestCase):
    def test_env_empty_uses_legacy_behavior(self):
        cfg = resolve_provider_fallback_config({}, legacy_provider="gemini")
        self.assertTrue(cfg.use_legacy_behavior)
        self.assertEqual(build_provider_chain(cfg, "gemini"), ["gemini"])

    def test_primary_and_fallback_parsed(self):
        cfg = resolve_provider_fallback_config(
            {
                "CLIP_PROVIDER_PRIMARY": "gemini",
                "CLIP_PROVIDER_FALLBACKS": "openai,qwen",
                "CLIP_PROVIDER_TIMEOUT_SEC": "20",
            },
            legacy_provider="gemini",
        )
        self.assertFalse(cfg.use_legacy_behavior)
        self.assertEqual(cfg.primary, "gemini")
        self.assertEqual(cfg.fallbacks, ["openai", "qwen"])
        self.assertEqual(build_provider_chain(cfg, "gemini"), ["gemini", "openai", "qwen"])

    def test_duplicate_provider_and_primary_not_called_twice(self):
        cfg = resolve_provider_fallback_config(
            {
                "CLIP_PROVIDER_PRIMARY": "gemini",
                "CLIP_PROVIDER_FALLBACKS": "gemini,openai,openai,qwen",
            },
            legacy_provider="gemini",
        )
        self.assertEqual(build_provider_chain(cfg, "gemini"), ["gemini", "openai", "qwen"])

    def test_invalid_timeout_fallback_safe(self):
        cfg = resolve_provider_fallback_config(
            {
                "CLIP_PROVIDER_PRIMARY": "gemini",
                "CLIP_PROVIDER_TIMEOUT_SEC": "abc",
            },
            legacy_provider="gemini",
        )
        self.assertGreater(cfg.timeout_sec, 0)

    def test_primary_success_no_fallback_call(self):
        calls = []

        def invoke(provider):
            calls.append(provider)
            return {"provider": provider}

        out = run_provider_with_fallback(["gemini", "openai"], 5, invoke)
        self.assertEqual(out["provider_used"], "gemini")
        self.assertEqual(calls, ["gemini"])

    def test_timeout_triggers_fallback(self):
        calls = []

        def invoke(provider):
            calls.append(provider)
            if provider == "gemini":
                raise TimeoutError("timeout")
            return {"provider": provider}

        out = run_provider_with_fallback(["gemini", "openai"], 5, invoke)
        self.assertEqual(out["provider_used"], "openai")
        self.assertEqual(calls, ["gemini", "openai"])

    def test_rate_limit_and_5xx_triggers_fallback(self):
        class RateLimitErr(Exception):
            status_code = 429

        class ServerErr(Exception):
            status_code = 503

        calls = []

        def invoke(provider):
            calls.append(provider)
            if provider == "gemini":
                raise RateLimitErr("quota exceeded")
            if provider == "openai":
                raise ServerErr("server down")
            return {"provider": provider}

        out = run_provider_with_fallback(["gemini", "openai", "qwen"], 5, invoke)
        self.assertEqual(out["provider_used"], "qwen")
        self.assertEqual(calls, ["gemini", "openai", "qwen"])

    def test_401_403_do_not_fallback(self):
        class AuthErr(Exception):
            status_code = 401

        calls = []

        def invoke(provider):
            calls.append(provider)
            raise AuthErr("invalid api key")

        with self.assertRaises(ProviderFallbackExhaustedError):
            run_provider_with_fallback(["gemini", "openai"], 5, invoke)
        self.assertEqual(calls, ["gemini"])

    def test_all_providers_fail_error_summary(self):
        class TempErr(Exception):
            status_code = 503

        def invoke(_provider):
            raise TempErr("temporary unavailable")

        with self.assertRaises(ProviderFallbackExhaustedError) as ctx:
            run_provider_with_fallback(["gemini", "openai"], 5, invoke)
        self.assertIn("All clip providers failed", str(ctx.exception))
        self.assertEqual(len(ctx.exception.attempts), 2)


if __name__ == "__main__":
    unittest.main()

