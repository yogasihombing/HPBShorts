from __future__ import annotations

from typing import Any, Dict, List

from .clip_count_policy import clip_rank_score


SCORE_KEYS = (
    "hook_strength",
    "emotion_shift",
    "clarity",
    "cta_presence",
    "novelty",
)

DEFAULT_SELECTION_REASON = "Dipilih karena memiliki potensi hook dan alur pesan yang cukup kuat."


def _to_float(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except Exception:
        return None


def _clamp_score(value: Any, fallback: float) -> float:
    num = _to_float(value)
    if num is None:
        num = float(fallback)
    if num < 0.0:
        num = 0.0
    if num > 100.0:
        num = 100.0
    return round(float(num), 2)


def _base_score_0_100(clip: Dict[str, Any]) -> float:
    # clip_rank_score can be arbitrary; normalize to a practical 0..100 scale.
    raw = float(clip_rank_score(clip))
    if raw <= 1.0:
        return max(0.0, min(100.0, raw * 100.0))
    return max(0.0, min(100.0, raw))


def _default_component_scores(clip: Dict[str, Any]) -> Dict[str, float]:
    base = _base_score_0_100(clip)
    hook = str(clip.get("viral_hook_text") or "")
    tiktok_desc = str(clip.get("video_description_for_tiktok") or "")
    title = str(clip.get("video_title_for_youtube_short") or "")

    hook_bonus = 6.0 if len(hook.split()) >= 4 else 0.0
    cta_bonus = 8.0 if any(token in tiktok_desc.lower() for token in ("follow", "comment", "komentar", "cek", "link")) else 0.0
    title_bonus = 4.0 if len(title.split()) >= 4 else 0.0

    return {
        "hook_strength": max(0.0, min(100.0, base + hook_bonus)),
        "emotion_shift": max(0.0, min(100.0, base)),
        "clarity": max(0.0, min(100.0, base + title_bonus)),
        "cta_presence": max(0.0, min(100.0, base + cta_bonus)),
        "novelty": max(0.0, min(100.0, base - 3.0)),
    }


def normalize_clip_scoring(clip: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(clip)
    breakdown_raw = normalized.get("score_breakdown")
    breakdown = breakdown_raw if isinstance(breakdown_raw, dict) else {}

    defaults = _default_component_scores(normalized)
    score_breakdown: Dict[str, float] = {}

    # Accept both nested score_breakdown.* and legacy flat fields.
    for key in SCORE_KEYS:
        source_value = breakdown.get(key)
        if source_value is None:
            source_value = normalized.get(key)
        score_breakdown[key] = _clamp_score(source_value, defaults[key])

    total_input = breakdown.get("total_score")
    if total_input is None:
        total_input = normalized.get("total_score")

    if _to_float(total_input) is None:
        avg = sum(score_breakdown[k] for k in SCORE_KEYS) / float(len(SCORE_KEYS))
        score_breakdown["total_score"] = round(avg, 2)
    else:
        score_breakdown["total_score"] = _clamp_score(total_input, 0.0)

    # Preserve extra scoring dimensions (AI-returned or computed post-processing)
    # so pacing_score, surprise_factor, context_independence, audio_energy, etc. survive normalization.
    _RESERVED = set(SCORE_KEYS) | {"total_score"}
    for key, val in breakdown.items():
        if key not in _RESERVED:
            score_breakdown[key] = val

    reason = str(normalized.get("selection_reason") or "").strip()
    if not reason:
        reason = DEFAULT_SELECTION_REASON

    normalized["score_breakdown"] = score_breakdown
    normalized["selection_reason"] = reason[:180]
    return normalized


def build_hook_variants(clip: Dict[str, Any]) -> List[Dict[str, Any]]:
    base = str(clip.get("viral_hook_text") or "").strip() or "Wait for this part"
    clean_base = " ".join(base.split())[:72]
    variants = [
        {"id": "hook_a", "text": clean_base, "style": "direct", "score_hint": 82},
        {"id": "hook_b", "text": f"POV: {clean_base}"[:72], "style": "pov", "score_hint": 78},
        {"id": "hook_c", "text": f"{clean_base}?"[:72], "style": "question", "score_hint": 75},
    ]
    return variants


def ensure_hook_variants(clip: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(clip)
    variants_raw = normalized.get("hook_variants")
    variants: List[Dict[str, Any]]
    if isinstance(variants_raw, list) and variants_raw:
        variants = []
        for idx, item in enumerate(variants_raw[:3]):
            if not isinstance(item, dict):
                continue
            text = str(item.get("text") or "").strip()
            if not text:
                continue
            variants.append(
                {
                    "id": str(item.get("id") or f"hook_{idx+1}"),
                    "text": text[:72],
                    "style": str(item.get("style") or "custom"),
                    "score_hint": int(float(item.get("score_hint") or 70)),
                }
            )
        if not variants:
            variants = build_hook_variants(normalized)
    else:
        variants = build_hook_variants(normalized)

    selected = str(normalized.get("selected_hook_id") or "").strip()
    valid_ids = {v["id"] for v in variants}
    if selected not in valid_ids:
        selected = variants[0]["id"]

    selected_hook = next((v for v in variants if v["id"] == selected), variants[0])
    normalized["hook_variants"] = variants
    normalized["selected_hook_id"] = selected
    normalized["viral_hook_text"] = selected_hook["text"]
    return normalized
