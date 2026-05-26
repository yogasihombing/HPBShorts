from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional


SUPPORTED_PLATFORMS = ("tiktok", "instagram", "youtube")
PLATFORM_TONES = {
    "tiktok": "hook_first",
    "instagram": "light_storytelling",
    "youtube": "clarity_keyword",
}


def _safe_text(value: Any, fallback: str) -> str:
    text = str(value or "").strip()
    return text if text else fallback


def _normalize_hashtags(value: Any, min_tags: int = 3, max_tags: int = 8) -> List[str]:
    items: List[str] = []
    if isinstance(value, str):
        value = value.split()
    if isinstance(value, Iterable):
        for raw in value:
            token = str(raw or "").strip()
            if not token:
                continue
            if not token.startswith("#"):
                token = f"#{token}"
            token = token.replace(" ", "")
            if len(token) <= 1:
                continue
            items.append(token.lower())
    deduped = list(dict.fromkeys(items))
    if len(deduped) < min_tags:
        defaults = ["#fyp", "#viral", "#shorts", "#batak", "#trending"]
        for item in defaults:
            if item not in deduped:
                deduped.append(item)
            if len(deduped) >= min_tags:
                break
    return deduped[:max_tags]


def _fallback_template(clip: Dict[str, Any], platform: str) -> Dict[str, Any]:
    base_title = str(clip.get("video_title_for_youtube_short") or "Klip Viral HPB").strip()
    base_desc = str(
        clip.get("video_description_for_tiktok")
        or clip.get("video_description_for_instagram")
        or clip.get("selection_reason")
        or "Konten singkat pilihan editor."
    ).strip()
    hook = str(clip.get("viral_hook_text") or "").strip()
    if platform == "tiktok":
        title = hook[:70] if hook else base_title[:70]
        caption = f"{hook or 'Lihat sampai habis!'} {base_desc}".strip()[:220]
        hashtags = ["#fyp", "#viral", "#hitspemudabatak", "#batak"]
    elif platform == "instagram":
        title = base_title[:90]
        caption = f"{base_desc} Setuju? Pernah ngalamin?".strip()[:320]
        hashtags = ["#reels", "#batak", "#cerita", "#viral"]
    else:
        title = base_title[:100]
        caption = f"{base_desc} #Shorts".strip()[:380]
        hashtags = ["#shorts", "#batak", "#viral", "#trending"]
    return {
        "title": title,
        "caption": caption,
        "hashtags": hashtags,
        "tone": PLATFORM_TONES.get(platform, "generic"),
        "source": "static_fallback",
    }


def normalize_platform_package(platform: str, package_data: Dict[str, Any], clip: Dict[str, Any]) -> Dict[str, Any]:
    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError("unsupported_platform")
    fallback = _fallback_template(clip, platform)
    merged = dict(fallback)
    merged.update(package_data or {})
    merged["title"] = _safe_text(merged.get("title"), fallback["title"])
    merged["caption"] = _safe_text(merged.get("caption"), fallback["caption"])
    merged["hashtags"] = _normalize_hashtags(merged.get("hashtags"))
    merged["tone"] = _safe_text(merged.get("tone"), fallback["tone"])
    source = str(merged.get("source") or "").strip().lower()
    if source not in {"ai", "static_fallback", "manual"}:
        source = fallback["source"]
    merged["source"] = source
    merged["updated_at"] = datetime.now(timezone.utc).isoformat()
    return merged


def generate_platform_packages_for_clip(
    clip: Dict[str, Any],
    platforms: List[str],
    ai_result: Optional[Dict[str, Any]] = None,
) -> Dict[str, Dict[str, Any]]:
    ai_packages = ai_result if isinstance(ai_result, dict) else {}
    out: Dict[str, Dict[str, Any]] = {}
    for platform in platforms:
        raw = ai_packages.get(platform) if isinstance(ai_packages.get(platform), dict) else {}
        if raw:
            raw = dict(raw)
            raw["source"] = "ai"
        out[platform] = normalize_platform_package(platform, raw, clip)
    return out

