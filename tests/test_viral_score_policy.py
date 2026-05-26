import unittest

from backend.app.services.viral_score_policy import normalize_clip_scoring


class ViralScorePolicyTests(unittest.TestCase):
    def test_complete_score_kept_valid(self):
        clip = {
            "viral_hook_text": "Stop doing this now",
            "score_breakdown": {
                "hook_strength": 88,
                "emotion_shift": 75,
                "clarity": 80,
                "cta_presence": 72,
                "novelty": 68,
                "total_score": 79,
            },
            "selection_reason": "Hook kuat dan payoff jelas.",
        }
        out = normalize_clip_scoring(clip)
        self.assertEqual(out["score_breakdown"]["total_score"], 79.0)
        self.assertEqual(out["selection_reason"], "Hook kuat dan payoff jelas.")

    def test_partial_score_fills_missing(self):
        clip = {"score_breakdown": {"hook_strength": 70}}
        out = normalize_clip_scoring(clip)
        keys = out["score_breakdown"].keys()
        self.assertIn("emotion_shift", keys)
        self.assertIn("clarity", keys)
        self.assertIn("cta_presence", keys)
        self.assertIn("novelty", keys)
        self.assertIn("total_score", keys)

    def test_invalid_values_normalized_and_clamped(self):
        clip = {
            "score_breakdown": {
                "hook_strength": "200",
                "emotion_shift": "-10",
                "clarity": None,
                "cta_presence": "abc",
                "novelty": 50,
            }
        }
        out = normalize_clip_scoring(clip)
        self.assertEqual(out["score_breakdown"]["hook_strength"], 100.0)
        self.assertEqual(out["score_breakdown"]["emotion_shift"], 0.0)
        self.assertGreaterEqual(out["score_breakdown"]["clarity"], 0.0)
        self.assertLessEqual(out["score_breakdown"]["clarity"], 100.0)

    def test_total_score_missing_is_computed(self):
        clip = {
            "score_breakdown": {
                "hook_strength": 100,
                "emotion_shift": 50,
                "clarity": 50,
                "cta_presence": 50,
                "novelty": 50,
            }
        }
        out = normalize_clip_scoring(clip)
        self.assertEqual(out["score_breakdown"]["total_score"], 60.0)

    def test_selection_reason_missing_fallback(self):
        out = normalize_clip_scoring({"viral_hook_text": "Wait for this"})
        self.assertTrue(out["selection_reason"])
        self.assertIsInstance(out["selection_reason"], str)


if __name__ == "__main__":
    unittest.main()

