import unittest

from backend.app.services.viral_score_policy import build_hook_variants, ensure_hook_variants


class HookVariantsPolicyTests(unittest.TestCase):
    def test_generate_three_hook_variants(self):
        clip = {"viral_hook_text": "Kenapa rupiah terus melemah?"}
        out = ensure_hook_variants(clip)
        self.assertEqual(len(out["hook_variants"]), 3)
        self.assertIn(out["selected_hook_id"], {"hook_a", "hook_b", "hook_c"})

    def test_selected_hook_fallback(self):
        clip = {
            "viral_hook_text": "Base hook",
            "hook_variants": [{"id": "x1", "text": "Hook X", "style": "custom", "score_hint": 90}],
            "selected_hook_id": "unknown",
        }
        out = ensure_hook_variants(clip)
        self.assertEqual(out["selected_hook_id"], "x1")
        self.assertEqual(out["viral_hook_text"], "Hook X")

    def test_build_hook_variants_is_deterministic(self):
        variants = build_hook_variants({"viral_hook_text": "Test hook"})
        self.assertEqual(variants[0]["id"], "hook_a")
        self.assertTrue(variants[0]["text"])


if __name__ == "__main__":
    unittest.main()

