from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Tuple


DEFAULT_CLIP_MIN_PER_JOB = 3
DEFAULT_CLIP_MAX_PER_JOB = 4
ABSOLUTE_CLIP_MAX_PER_JOB = 4
ALLOWED_CLIP_MODES = {"quality_first", "balanced", "volume"}
DEFAULT_CLIP_MODE = "quality_first"
DEFAULT_CLIP_MIN_SCORE_TO_SURFACE = 60.0
DEFAULT_CLIP_HARD_REJECT_BELOW = 40.0


@dataclass(frozen=True)
class ClipCountConfig:
    min_per_job: int
    max_per_job: int
    mode: str


@dataclass(frozen=True)
class ClipScoreThresholdConfig:
    min_score_to_surface: float
    hard_reject_below: float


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

    mode_raw = str(env.get("CLIP_MODE", DEFAULT_CLIP_MODE) or DEFAULT_CLIP_MODE).strip().lower()
    if mode_raw not in ALLOWED_CLIP_MODES:
        mode_raw = DEFAULT_CLIP_MODE

    return ClipCountConfig(min_per_job=min_raw, max_per_job=max_raw, mode=mode_raw)


def _parse_float(raw: Any, fallback: float) -> float:
    try:
        return float(str(raw).strip())
    except Exception:
        return float(fallback)


def resolve_clip_score_threshold_config(env: Dict[str, Any]) -> ClipScoreThresholdConfig:
    min_score = _parse_float(
        env.get("CLIP_MIN_SCORE_TO_SURFACE"),
        DEFAULT_CLIP_MIN_SCORE_TO_SURFACE,
    )
    hard_reject = _parse_float(
        env.get("CLIP_HARD_REJECT_BELOW"),
        DEFAULT_CLIP_HARD_REJECT_BELOW,
    )

    if min_score < 0:
        min_score = DEFAULT_CLIP_MIN_SCORE_TO_SURFACE
    if min_score > 100:
        min_score = 100.0

    if hard_reject < 0:
        hard_reject = DEFAULT_CLIP_HARD_REJECT_BELOW
    if hard_reject > 100:
        hard_reject = 100.0

    if hard_reject > min_score:
        hard_reject = min_score

    return ClipScoreThresholdConfig(
        min_score_to_surface=float(min_score),
        hard_reject_below=float(hard_reject),
    )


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


def split_clips_by_score_threshold(
    clips: List[Dict[str, Any]],
    threshold_cfg: ClipScoreThresholdConfig,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    surfaced: List[Dict[str, Any]] = []
    fallback: List[Dict[str, Any]] = []

    for clip in clips:
        item = dict(clip)
        score = float(item.get("score_breakdown", {}).get("total_score") or 0.0)
        if score < threshold_cfg.hard_reject_below:
            item["surface_status"] = "hard_rejected"
            item["viral_recommended"] = False
            fallback.append(item)
            continue
        if score < threshold_cfg.min_score_to_surface:
            item["surface_status"] = "fallback"
            item["viral_recommended"] = False
            fallback.append(item)
            continue
        item["surface_status"] = "recommended"
        item["viral_recommended"] = True
        surfaced.append(item)

    return surfaced, fallback
