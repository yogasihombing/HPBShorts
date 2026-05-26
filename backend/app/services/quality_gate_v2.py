from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


DEFAULTS = {
    "QUALITY_GATE_V2_ENABLED": True,
    "QG_SUBTITLE_SAFE_ZONE_ENABLED": True,
    "QG_SUBTITLE_MAX_CHARS_PER_LINE": 32,
    "QG_AUDIO_CLIPPING_THRESHOLD": 0.98,
    "QG_BLACK_FRAME_THRESHOLD": 0.92,
    "QG_BLACK_FRAME_EDGE_SECONDS": 1.0,
}


@dataclass(frozen=True)
class QualityGateConfig:
    enabled: bool
    subtitle_safe_zone_enabled: bool
    subtitle_max_chars_per_line: int
    audio_clipping_threshold: float
    black_frame_threshold: float
    black_frame_edge_seconds: float


def _to_bool(value: Any, fallback: bool) -> bool:
    if value is None:
        return fallback
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _to_int(value: Any, fallback: int, min_value: int = 1) -> int:
    try:
        out = int(str(value).strip())
    except Exception:
        return fallback
    if out < min_value:
        return fallback
    return out


def _to_float(value: Any, fallback: float, min_value: float = 0.0, max_value: float = 9999.0) -> float:
    try:
        out = float(str(value).strip())
    except Exception:
        return fallback
    if out < min_value or out > max_value:
        return fallback
    return out


def resolve_quality_gate_config(env: Dict[str, Any]) -> QualityGateConfig:
    return QualityGateConfig(
        enabled=_to_bool(env.get("QUALITY_GATE_V2_ENABLED"), DEFAULTS["QUALITY_GATE_V2_ENABLED"]),
        subtitle_safe_zone_enabled=_to_bool(
            env.get("QG_SUBTITLE_SAFE_ZONE_ENABLED"), DEFAULTS["QG_SUBTITLE_SAFE_ZONE_ENABLED"]
        ),
        subtitle_max_chars_per_line=_to_int(
            env.get("QG_SUBTITLE_MAX_CHARS_PER_LINE"), DEFAULTS["QG_SUBTITLE_MAX_CHARS_PER_LINE"], min_value=8
        ),
        audio_clipping_threshold=_to_float(
            env.get("QG_AUDIO_CLIPPING_THRESHOLD"), DEFAULTS["QG_AUDIO_CLIPPING_THRESHOLD"], min_value=0.1, max_value=1.5
        ),
        black_frame_threshold=_to_float(
            env.get("QG_BLACK_FRAME_THRESHOLD"), DEFAULTS["QG_BLACK_FRAME_THRESHOLD"], min_value=0.1, max_value=1.0
        ),
        black_frame_edge_seconds=_to_float(
            env.get("QG_BLACK_FRAME_EDGE_SECONDS"), DEFAULTS["QG_BLACK_FRAME_EDGE_SECONDS"], min_value=0.1, max_value=10.0
        ),
    )


def _check_subtitle_safe_zone(clip: Dict[str, Any], cfg: QualityGateConfig) -> Dict[str, Any]:
    if not cfg.subtitle_safe_zone_enabled:
        return {
            "id": "subtitle_safe_zone",
            "label": "Subtitle safe zone",
            "status": "skipped",
            "severity": "low",
            "reason": "subtitle_safe_zone_disabled",
            "details": {},
        }
    subtitle_meta = clip.get("subtitle_meta") if isinstance(clip.get("subtitle_meta"), dict) else {}
    y_norm = subtitle_meta.get("y_norm")
    if y_norm is None:
        return {
            "id": "subtitle_safe_zone",
            "label": "Subtitle safe zone",
            "status": "skipped",
            "severity": "low",
            "reason": "subtitle_position_unavailable",
            "details": {},
        }
    try:
        yv = float(y_norm)
    except Exception:
        yv = 0.9
    if yv < 0.04 or yv > 0.96:
        return {
            "id": "subtitle_safe_zone",
            "label": "Subtitle safe zone",
            "status": "fail",
            "severity": "high",
            "reason": "subtitle_outside_safe_zone",
            "details": {"y_norm": yv},
        }
    if yv < 0.08 or yv > 0.92:
        return {
            "id": "subtitle_safe_zone",
            "label": "Subtitle safe zone",
            "status": "warning",
            "severity": "medium",
            "reason": "subtitle_near_safe_zone_edge",
            "details": {"y_norm": yv},
        }
    return {
        "id": "subtitle_safe_zone",
        "label": "Subtitle safe zone",
        "status": "pass",
        "severity": "low",
        "reason": "subtitle_safe_zone_ok",
        "details": {"y_norm": yv},
    }


def _check_subtitle_chars(clip: Dict[str, Any], cfg: QualityGateConfig) -> Dict[str, Any]:
    lines = clip.get("subtitle_lines")
    if not isinstance(lines, list) or len(lines) == 0:
        return {
            "id": "subtitle_max_chars_per_line",
            "label": "Max chars per line subtitle",
            "status": "skipped",
            "severity": "low",
            "reason": "subtitle_lines_unavailable",
            "details": {},
        }
    max_len = max(len(str(line or "")) for line in lines)
    threshold = cfg.subtitle_max_chars_per_line
    if max_len > int(threshold * 1.5):
        status = "fail"
        severity = "high"
        reason = "subtitle_line_too_long_high"
    elif max_len > threshold:
        status = "warning"
        severity = "medium"
        reason = "subtitle_line_too_long"
    else:
        status = "pass"
        severity = "low"
        reason = "subtitle_line_length_ok"
    return {
        "id": "subtitle_max_chars_per_line",
        "label": "Max chars per line subtitle",
        "status": status,
        "severity": severity,
        "reason": reason,
        "details": {"max_len": max_len, "threshold": threshold},
    }


def _check_audio_clipping(clip: Dict[str, Any], cfg: QualityGateConfig) -> Dict[str, Any]:
    audio_meta = clip.get("audio_meta") if isinstance(clip.get("audio_meta"), dict) else {}
    peak = audio_meta.get("peak")
    if peak is None:
        return {
            "id": "audio_clipping_threshold",
            "label": "Audio clipping threshold",
            "status": "skipped",
            "severity": "low",
            "reason": "audio_peak_unavailable",
            "details": {},
        }
    try:
        value = float(peak)
    except Exception:
        value = 0.0
    threshold = cfg.audio_clipping_threshold
    if value >= threshold:
        status = "fail"
        severity = "high"
        reason = "audio_clipping_detected"
    elif value >= (threshold - 0.03):
        status = "warning"
        severity = "medium"
        reason = "audio_near_clipping"
    else:
        status = "pass"
        severity = "low"
        reason = "audio_safe"
    return {
        "id": "audio_clipping_threshold",
        "label": "Audio clipping threshold",
        "status": status,
        "severity": severity,
        "reason": reason,
        "details": {"peak": value, "threshold": threshold},
    }


def _check_black_frame(clip: Dict[str, Any], cfg: QualityGateConfig) -> Dict[str, Any]:
    visual_meta = clip.get("visual_meta") if isinstance(clip.get("visual_meta"), dict) else {}
    opening = visual_meta.get("opening_black_ratio")
    ending = visual_meta.get("ending_black_ratio")
    if opening is None or ending is None:
        return {
            "id": "black_frame_edges",
            "label": "Black frame opening/ending threshold",
            "status": "skipped",
            "severity": "low",
            "reason": "black_frame_metadata_unavailable",
            "details": {},
        }
    try:
        open_val = float(opening)
        end_val = float(ending)
    except Exception:
        open_val = 0.0
        end_val = 0.0
    threshold = cfg.black_frame_threshold
    worst = max(open_val, end_val)
    if worst >= threshold:
        status = "fail"
        severity = "high"
        reason = "black_frame_dominant"
    elif worst >= (threshold - 0.08):
        status = "warning"
        severity = "medium"
        reason = "black_frame_near_threshold"
    else:
        status = "pass"
        severity = "low"
        reason = "black_frame_ok"
    return {
        "id": "black_frame_edges",
        "label": "Black frame opening/ending threshold",
        "status": status,
        "severity": severity,
        "reason": reason,
        "details": {
            "opening_black_ratio": open_val,
            "ending_black_ratio": end_val,
            "threshold": threshold,
            "edge_seconds": cfg.black_frame_edge_seconds,
        },
    }


def evaluate_quality_gate_v2(clip: Dict[str, Any], cfg: QualityGateConfig) -> Dict[str, Any]:
    if not cfg.enabled:
        return {
            "status": "passed",
            "summary": {"high": 0, "medium": 0, "low": 0},
            "checks": [
                {
                    "id": "quality_gate_v2",
                    "label": "Quality Gate v2",
                    "status": "skipped",
                    "severity": "low",
                    "reason": "quality_gate_v2_disabled",
                    "details": {},
                }
            ],
        }

    checks: List[Dict[str, Any]] = [
        _check_subtitle_safe_zone(clip, cfg),
        _check_subtitle_chars(clip, cfg),
        _check_audio_clipping(clip, cfg),
        _check_black_frame(clip, cfg),
    ]
    high = sum(1 for c in checks if c.get("severity") == "high" and c.get("status") == "fail")
    medium = sum(1 for c in checks if c.get("severity") == "medium" and c.get("status") == "warning")
    low = sum(1 for c in checks if c.get("severity") == "low")
    status = "blocked" if high > 0 else ("warning" if medium > 0 else "passed")
    return {
        "status": status,
        "summary": {"high": high, "medium": medium, "low": low},
        "checks": checks,
    }

