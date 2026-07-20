from __future__ import annotations

import json
import re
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


def clean_model_json_text(text: str) -> str:
    cleaned = str(text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end >= start:
        cleaned = cleaned[start : end + 1]
    return cleaned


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


def build_platform_package_prompt(clip: Dict[str, Any], platforms: List[str]) -> str:
    transcript = str(
        clip.get("transcript_snippet")
        or clip.get("snippet")
        or clip.get("text")
        or ""
    ).strip()
    if not transcript:
        transcript = str(
            clip.get("video_description_for_tiktok")
            or clip.get("video_description_for_instagram")
            or clip.get("selection_reason")
            or ""
        ).strip()

    context = {
        "platforms": platforms,
        "clip": {
            "start": clip.get("start"),
            "end": clip.get("end"),
            "title": clip.get("video_title_for_youtube_short"),
            "hook": clip.get("viral_hook_text"),
            "tiktok_caption": clip.get("video_description_for_tiktok"),
            "instagram_caption": clip.get("video_description_for_instagram"),
            "selection_reason": clip.get("selection_reason"),
            "transcript_snippet": transcript[:1200],
        },
    }
    return (
        "Buat paket caption social media untuk short-form video berdasarkan konteks clip berikut.\n"
        "Gunakan Bahasa Indonesia natural, spesifik terhadap isi clip, dan jangan generik seperti "
        "'Viral Clip Part 3'. Jangan mengarang fakta di luar konteks.\n\n"
        "Aturan per platform:\n"
        "- tiktok: hook-first, 1-2 kalimat, ada CTA komentar ringan, maksimal 280 karakter.\n"
        "- instagram: storytelling ringan, 1-3 kalimat, maksimal 350 karakter.\n"
        "- youtube: judul jelas + caption/deskripsi Shorts, maksimal 420 karakter.\n"
        "- hashtags: 3-6 tag relevan, lowercase, wajib diawali #.\n"
        "- title: bukan generic, maksimal 90 karakter.\n\n"
        "Return JSON valid saja, tanpa markdown, dengan schema:\n"
        "{\"tiktok\":{\"title\":\"...\",\"caption\":\"...\",\"hashtags\":[\"#...\"]},"
        "\"instagram\":{\"title\":\"...\",\"caption\":\"...\",\"hashtags\":[\"#...\"]},"
        "\"youtube\":{\"title\":\"...\",\"caption\":\"...\",\"hashtags\":[\"#...\"]}}\n\n"
        f"INPUT={json.dumps(context, ensure_ascii=False)}"
    )


def parse_ai_platform_packages(text: str) -> Dict[str, Dict[str, Any]]:
    parsed = json.loads(clean_model_json_text(text))
    if not isinstance(parsed, dict):
        return {}
    out: Dict[str, Dict[str, Any]] = {}
    for platform in SUPPORTED_PLATFORMS:
        item = parsed.get(platform)
        if isinstance(item, dict):
            out[platform] = item
    return out
