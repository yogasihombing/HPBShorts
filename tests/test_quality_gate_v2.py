import os
import unittest

from backend.app.services.quality_gate_v2 import evaluate_quality_gate_v2, resolve_quality_gate_config


class QualityGateV2Tests(unittest.TestCase):
    def test_subtitle_safe_zone_pass(self):
        cfg = resolve_quality_gate_config({})
        clip = {"subtitle_meta": {"y_norm": 0.86}}
        out = evaluate_quality_gate_v2(clip, cfg)
        ids = {c["id"]: c for c in out["checks"]}
        self.assertEqual(ids["subtitle_safe_zone"]["status"], "pass")

    def test_subtitle_safe_zone_warning_fail(self):
        cfg = resolve_quality_gate_config({})
        warn = evaluate_quality_gate_v2({"subtitle_meta": {"y_norm": 0.95}}, cfg)
        fail = evaluate_quality_gate_v2({"subtitle_meta": {"y_norm": 0.99}}, cfg)
        checks_warn = {c["id"]: c for c in warn["checks"]}
        checks_fail = {c["id"]: c for c in fail["checks"]}
        self.assertEqual(checks_warn["subtitle_safe_zone"]["status"], "warning")
        self.assertEqual(checks_fail["subtitle_safe_zone"]["status"], "fail")

    def test_subtitle_max_chars_pass_warning_fail(self):
        cfg = resolve_quality_gate_config({"QG_SUBTITLE_MAX_CHARS_PER_LINE": "20"})
        out_pass = evaluate_quality_gate_v2({"subtitle_lines": ["short line"]}, cfg)
        out_warn = evaluate_quality_gate_v2({"subtitle_lines": ["x" * 25]}, cfg)
        out_fail = evaluate_quality_gate_v2({"subtitle_lines": ["x" * 35]}, cfg)
        get = lambda o: {c["id"]: c for c in o["checks"]}["subtitle_max_chars_per_line"]["status"]
        self.assertEqual(get(out_pass), "pass")
        self.assertEqual(get(out_warn), "warning")
        self.assertEqual(get(out_fail), "fail")

    def test_audio_clipping_pass_fail(self):
        cfg = resolve_quality_gate_config({"QG_AUDIO_CLIPPING_THRESHOLD": "0.98"})
        out_pass = evaluate_quality_gate_v2({"audio_meta": {"peak": 0.7}}, cfg)
        out_fail = evaluate_quality_gate_v2({"audio_meta": {"peak": 0.99}}, cfg)
        get = lambda o: {c["id"]: c for c in o["checks"]}["audio_clipping_threshold"]["status"]
        self.assertEqual(get(out_pass), "pass")
        self.assertEqual(get(out_fail), "fail")

    def test_black_frame_pass_fail(self):
        cfg = resolve_quality_gate_config({"QG_BLACK_FRAME_THRESHOLD": "0.92"})
        out_pass = evaluate_quality_gate_v2({"visual_meta": {"opening_black_ratio": 0.5, "ending_black_ratio": 0.6}}, cfg)
        out_fail = evaluate_quality_gate_v2({"visual_meta": {"opening_black_ratio": 0.95, "ending_black_ratio": 0.2}}, cfg)
        get = lambda o: {c["id"]: c for c in o["checks"]}["black_frame_edges"]["status"]
        self.assertEqual(get(out_pass), "pass")
        self.assertEqual(get(out_fail), "fail")

    def test_missing_metadata_no_crash(self):
        cfg = resolve_quality_gate_config({})
        out = evaluate_quality_gate_v2({}, cfg)
        self.assertIn(out["status"], {"passed", "warning", "blocked"})

    def test_env_invalid_fallback_default(self):
        cfg = resolve_quality_gate_config(
            {
                "QG_SUBTITLE_MAX_CHARS_PER_LINE": "abc",
                "QG_AUDIO_CLIPPING_THRESHOLD": "abc",
                "QG_BLACK_FRAME_THRESHOLD": "abc",
                "QG_BLACK_FRAME_EDGE_SECONDS": "abc",
            }
        )
        self.assertEqual(cfg.subtitle_max_chars_per_line, 32)
        self.assertEqual(cfg.audio_clipping_threshold, 0.98)

    def test_disabled_gate(self):
        cfg = resolve_quality_gate_config({"QUALITY_GATE_V2_ENABLED": "false"})
        out = evaluate_quality_gate_v2({}, cfg)
        self.assertEqual(out["status"], "passed")
        self.assertEqual(out["checks"][0]["status"], "skipped")


if __name__ == "__main__":
    unittest.main()
