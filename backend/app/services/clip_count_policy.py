from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Tuple


DEFAULT_CLIP_MIN_PER_JOB = 3
DEFAULT_CLIP_MAX_PER_JOB = 6
ABSOLUTE_CLIP_MAX_PER_JOB = 6
ALLOWED_CLIP_MODES = {"quality_first", "balanced", "volume"}


@dataclass(frozen=True)
class ClipCountConfig:
    min_per_job: int
    max_per_job: int
    mode: str


def _parse_int(raw: Any, fallback: int) -> int:
    try:
        return int(str(raw).strip())
    except Exception:
        return int(fallback)


def resolve_clip_count_config(env: Dict[str, Any]) -> ClipCountConfig:
    min_raw = _parse_int(env.get("CLIP_MIN_PER_JOB"), DEFAULT_CLIP_MIN_PER_JOB)
    max_raw = _parse_int(env.get("CLIP_MAX_PER_JOB"), DEFAULT_CLIP_MAX_PER_JOB)

    if min_raw < 1:
        min_raw = DEFAULT_CLIP_MIN_PER_JOB

    if max_raw < 1:
        max_raw = DEFAULT_CLIP_MAX_PER_JOB

    max_raw = min(max_raw, ABSOLUTE_CLIP_MAX_PER_JOB)

    if min_raw > max_raw:
        min_raw = max_raw

    mode_raw = str(env.get("CLIP_MODE", "balanced") or "balanced").strip().lower()
    if mode_raw not in ALLOWED_CLIP_MODES:
        mode_raw = "balanced"

    return ClipCountConfig(min_per_job=min_raw, max_per_job=max_raw, mode=mode_raw)


def clip_rank_score(clip: Dict[str, Any]) -> float:
    # Use known score fields first.
    for key in ("confidence", "score", "viral_score", "relevance_score"):
        value = clip.get(key)
        try:
            if value is not None:
                return float(value)
        except Exception:
            continue

    # Fallback: slightly prefer richer hooks/titles for deterministic ranking.
    hook = str(clip.get("viral_hook_text") or "")
    title = str(clip.get("video_title_for_youtube_short") or "")
    return min(1.0, (len(hook.split()) * 0.06) + (len(title.split()) * 0.03))


def _estimate_target_count(
    config: ClipCountConfig,
    video_duration_sec: float,
    candidate_count: int,
    ranked_scores: Iterable[float],
) -> int:
    candidate_count = max(0, int(candidate_count))
    if candidate_count <= 0:
        return 0

    if config.mode == "quality_first":
        # Conservative count: stay near min unless many high-confidence candidates exist.
        high_quality = sum(1 for s in ranked_scores if s >= 0.8)
        target = max(config.min_per_job, min(config.max_per_job, high_quality))
        return max(1, target)

    if config.mode == "volume":
        return max(1, min(config.max_per_job, candidate_count))

    # balanced mode
    base = config.min_per_job
    duration_bonus = 0
    if video_duration_sec >= 8 * 60:
        duration_bonus = 1
    if video_duration_sec >= 16 * 60:
        duration_bonus = 2
    if video_duration_sec >= 28 * 60:
        duration_bonus = 3

    strong = sum(1 for s in ranked_scores if s >= 0.65)
    quality_bonus = 1 if strong >= max(2, config.min_per_job) else 0
    if strong >= max(4, config.min_per_job + 1):
        quality_bonus += 1

    target = base + duration_bonus + quality_bonus
    target = min(target, config.max_per_job)
    target = min(target, candidate_count)
    return max(1, target)


def select_dynamic_clips(
    clips: List[Dict[str, Any]],
    config: ClipCountConfig,
    video_duration_sec: float,
) -> Tuple[List[Dict[str, Any]], int]:
    if not clips:
        return [], 0

    ranked = sorted(clips, key=clip_rank_score, reverse=True)
    ranked_scores = [clip_rank_score(c) for c in ranked]
    target = _estimate_target_count(
        config=config,
        video_duration_sec=float(video_duration_sec or 0.0),
        candidate_count=len(ranked),
        ranked_scores=ranked_scores,
    )

    selected = ranked[:target]

    # Enforce minimum only when candidates are available.
    if len(selected) < config.min_per_job and len(ranked) >= config.min_per_job:
        selected = ranked[: config.min_per_job]

    return selected, target

