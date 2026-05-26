from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict


ALLOWED_STYLES = {"cinematic", "realistic", "animation", "product_promo", "social_media"}
ALLOWED_ASPECT_RATIOS = {"9:16", "16:9", "1:1"}
ALLOWED_DURATIONS = {5, 8, 10}
ALLOWED_RESOLUTIONS = {"720p", "1080p"}


@dataclass(frozen=True)
class PromptValidationResult:
    ok: bool
    error_code: str = ""
    message: str = ""


def sanitize_prompt(text: str) -> str:
    cleaned = re.sub(r"[\x00-\x1F\x7F]", " ", str(text or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def validate_prompt(prompt: str) -> PromptValidationResult:
    if len(prompt) < 10:
        return PromptValidationResult(False, "invalid_prompt", "Prompt minimal 10 karakter")
    if len(prompt) > 1000:
        return PromptValidationResult(False, "invalid_prompt", "Prompt maksimal 1000 karakter")
    return PromptValidationResult(True)


def normalize_video_options(payload: Any) -> Dict[str, Any]:
    return {
        "style": getattr(payload, "style", "cinematic"),
        "aspectRatio": getattr(payload, "aspectRatio", "9:16"),
        "duration": int(getattr(payload, "duration", 5)),
        "resolution": getattr(payload, "resolution", "720p"),
        "withAudio": bool(getattr(payload, "withAudio", True)),
    }


def validate_video_options(payload: Any) -> PromptValidationResult:
    opts = normalize_video_options(payload)
    if opts["style"] not in ALLOWED_STYLES:
        return PromptValidationResult(False, "unsupported_parameter", "Style tidak valid")
    if opts["aspectRatio"] not in ALLOWED_ASPECT_RATIOS:
        return PromptValidationResult(False, "unsupported_parameter", "Aspect ratio tidak valid")
    if opts["duration"] not in ALLOWED_DURATIONS:
        return PromptValidationResult(False, "unsupported_parameter", "Durasi tidak valid")
    if opts["resolution"] not in ALLOWED_RESOLUTIONS:
        return PromptValidationResult(False, "unsupported_parameter", "Resolusi tidak valid")
    return PromptValidationResult(True)


def build_enhanced_video_prompt(user_prompt: str, style: str, aspect_ratio: str, with_audio: bool) -> str:
    audio_direction = (
        "Include natural ambient audio and subtle cinematic sound design."
        if with_audio else
        "No audio track, visual-only output."
    )
    return (
        f"{str(user_prompt or '').strip()}. Style: {style}. Aspect ratio: {aspect_ratio}. "
        "Add clear scene composition, gentle camera movement, coherent mood, and high visual detail. "
        f"{audio_direction}"
    )
