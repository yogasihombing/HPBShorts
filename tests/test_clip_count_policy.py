import unittest

from backend.app.services.clip_count_policy import (
    DEFAULT_CLIP_MAX_PER_JOB,
    DEFAULT_CLIP_MIN_PER_JOB,
    DEFAULT_CLIP_MIN_SCORE_TO_SURFACE,
    DEFAULT_CLIP_HARD_REJECT_BELOW,
    resolve_clip_count_config,
    resolve_clip_score_threshold_config,
    select_dynamic_clips,
    split_clips_by_score_threshold,
)


def _mk_clip(score: float):
    return {
        "start": 0.0,
        "end": 20.0,
        "confidence": score,
        "video_title_for_youtube_short": f"clip-{score}",
    }


class ClipCountPolicyTests(unittest.TestCase):
    def test_env_default_when_not_set(self):
        cfg = resolve_clip_count_config({})
        self.assertEqual(cfg.min_per_job, DEFAULT_CLIP_MIN_PER_JOB)
        self.assertEqual(cfg.max_per_job, DEFAULT_CLIP_MAX_PER_JOB)
        self.assertEqual(cfg.mode, "quality_first")

    def test_clip_max_never_more_than_four(self):
        cfg = resolve_clip_count_config({"CLIP_MAX_PER_JOB": "99"})
        self.assertEqual(cfg.max_per_job, 4)

    def test_invalid_mode_fallback_to_quality_first(self):
        cfg = resolve_clip_count_config({"CLIP_MODE": "unknown_mode"})
        self.assertEqual(cfg.mode, "quality_first")

    def test_min_larger_than_max_fallback_safe(self):
        cfg = resolve_clip_count_config({"CLIP_MIN_PER_JOB": "9", "CLIP_MAX_PER_JOB": "2"})
        self.assertEqual(cfg.min_per_job, 2)
        self.assertEqual(cfg.max_per_job, 2)

    def test_quality_first_prefers_minimum_with_high_scores(self):
        cfg = resolve_clip_count_config(
            {
                "CLIP_MIN_PER_JOB": "3",
                "CLIP_MAX_PER_JOB": "4",
                "CLIP_MODE": "quality_first",
            }
        )
        clips = [_mk_clip(s) for s in (0.95, 0.91, 0.87, 0.60, 0.42, 0.33)]
        selected, target = select_dynamic_clips(clips, cfg, video_duration_sec=1200)
        self.assertEqual(target, 3)
        self.assertEqual(len(selected), 3)
        self.assertGreaterEqual(selected[0]["confidence"], selected[-1]["confidence"])

    def test_balanced_adaptive_count(self):
        cfg = resolve_clip_count_config(
            {
                "CLIP_MIN_PER_JOB": "3",
                "CLIP_MAX_PER_JOB": "4",
                "CLIP_MODE": "balanced",
            }
        )
        clips = [_mk_clip(s) for s in (0.91, 0.88, 0.77, 0.69, 0.66, 0.51)]
        selected, target = select_dynamic_clips(clips, cfg, video_duration_sec=1500)
        self.assertGreaterEqual(target, 3)
        self.assertLessEqual(target, 4)
        self.assertEqual(len(selected), target)

    def test_volume_takes_up_to_max(self):
        cfg = resolve_clip_count_config(
            {
                "CLIP_MIN_PER_JOB": "3",
                "CLIP_MAX_PER_JOB": "4",
                "CLIP_MODE": "volume",
            }
        )
        clips = [_mk_clip(s) for s in (0.91, 0.88, 0.77, 0.69, 0.66, 0.51, 0.49)]
        selected, target = select_dynamic_clips(clips, cfg, video_duration_sec=480)
        self.assertEqual(target, 4)
        self.assertEqual(len(selected), 4)

    def test_threshold_defaults(self):
        cfg = resolve_clip_score_threshold_config({})
        self.assertEqual(cfg.min_score_to_surface, DEFAULT_CLIP_MIN_SCORE_TO_SURFACE)
        self.assertEqual(cfg.hard_reject_below, DEFAULT_CLIP_HARD_REJECT_BELOW)

    def test_threshold_split_respects_hard_reject_and_surface(self):
        clips = [
            {"score_breakdown": {"total_score": 85}},
            {"score_breakdown": {"total_score": 58}},
            {"score_breakdown": {"total_score": 39}},
        ]
        threshold_cfg = resolve_clip_score_threshold_config(
            {"CLIP_MIN_SCORE_TO_SURFACE": "60", "CLIP_HARD_REJECT_BELOW": "40"}
        )
        surfaced, fallback = split_clips_by_score_threshold(clips, threshold_cfg)
        self.assertEqual(len(surfaced), 1)
        self.assertEqual(len(fallback), 2)
        self.assertEqual(fallback[0]["surface_status"], "fallback")
        self.assertEqual(fallback[1]["surface_status"], "hard_rejected")


if __name__ == "__main__":
    unittest.main()
