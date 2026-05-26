import unittest

from backend.app.services.viral_score_policy import normalize_clip_scoring


class ViralScoreContractTests(unittest.TestCase):
    def test_legacy_payload_without_scores_still_safe(self):
        legacy_clip = {
            "start": 12.3,
            "end": 45.8,
            "video_title_for_youtube_short": "Legacy title",
            "video_description_for_tiktok": "Legacy desc",
            "viral_hook_text": "Legacy hook",
        }
        out = normalize_clip_scoring(legacy_clip)
        self.assertIn("score_breakdown", out)
        self.assertIn("selection_reason", out)
        self.assertEqual(out["start"], 12.3)
        self.assertEqual(out["end"], 45.8)

    def test_flat_old_score_fields_are_accepted(self):
        clip = {
            "hook_strength": 70,
            "emotion_shift": 71,
            "clarity": 72,
            "cta_presence": 73,
            "novelty": 74,
        }
        out = normalize_clip_scoring(clip)
        self.assertEqual(out["score_breakdown"]["hook_strength"], 70.0)
        self.assertEqual(out["score_breakdown"]["novelty"], 74.0)
        self.assertEqual(out["score_breakdown"]["total_score"], 72.0)

    def test_scores_are_always_in_range(self):
        out = normalize_clip_scoring({"score_breakdown": {"hook_strength": -99, "novelty": 999}})
        for key, value in out["score_breakdown"].items():
            self.assertGreaterEqual(value, 0.0, key)
            self.assertLessEqual(value, 100.0, key)


if __name__ == "__main__":
    unittest.main()

