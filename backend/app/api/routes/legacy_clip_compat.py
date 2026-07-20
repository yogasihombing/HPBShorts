"""Compatibility routes for legacy Clip Generator endpoints.

These endpoints preserve existing frontend contracts while runtime uses modular app.
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, File, Form, Header, Request, UploadFile
from pydantic import ValidationError

router = APIRouter(tags=["legacy-clip-compat"])


def _parse_legacy_model(model_cls, body: Dict[str, Any]):
    try:
        return model_cls(**body)
    except ValidationError as exc:
        # Keep compat behavior explicit for malformed payloads.
        from fastapi import HTTPException

        raise HTTPException(status_code=422, detail=exc.errors()) from exc


@router.post("/api/process")
async def process_endpoint_compat(
    request: Request,
    file: Optional[UploadFile] = File(None),
    url: Optional[str] = Form(None),
    acknowledged: Optional[str] = Form(None),
    x_ai_provider: Optional[str] = Header(None, alias="X-AI-Provider"),
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key"),
    x_openai_key: Optional[str] = Header(None, alias="X-OpenAI-Key"),
    x_qwen_key: Optional[str] = Header(None, alias="X-Qwen-Key"),
):
    # Lazy import to keep compatibility path isolated from modular startup.
    from ...legacy_app import process_endpoint as legacy_process_endpoint

    return await legacy_process_endpoint(
        request=request,
        file=file,
        url=url,
        acknowledged=acknowledged,
        x_ai_provider=x_ai_provider,
        x_gemini_key=x_gemini_key,
        x_openai_key=x_openai_key,
        x_qwen_key=x_qwen_key,
    )


@router.post("/api/process/{job_id}/rerank")
async def rerank_candidates_compat(job_id: str, body: Dict[str, Any] = Body(default_factory=dict)):
    from ...legacy_app import rerank_candidates as legacy_rerank_candidates

    return await legacy_rerank_candidates(job_id=job_id, body=body or {})


@router.get("/api/status/{job_id}")
async def status_endpoint_compat(job_id: str):
    # Lazy import to keep compatibility path isolated from modular startup.
    from ...legacy_app import get_status as legacy_get_status

    return await legacy_get_status(job_id)


@router.get("/api/source-video/download/{job_id}")
async def source_video_download_compat(job_id: str):
    from ...legacy_app import source_video_download as legacy_source_video_download

    return await legacy_source_video_download(job_id=job_id)


@router.get("/api/drafts")
async def list_drafts_compat(limit: int = 50, offset: int = 0):
    # Lazy import to keep compatibility path isolated from modular startup.
    from ...legacy_app import list_drafts as legacy_list_drafts

    return await legacy_list_drafts(limit=limit, offset=offset)


@router.get("/api/drafts/{job_id}")
async def get_draft_compat(job_id: str):
    # Lazy import to keep compatibility path isolated from modular startup.
    from ...legacy_app import get_draft as legacy_get_draft

    return await legacy_get_draft(job_id=job_id)


@router.get("/api/gallery/clips")
async def gallery_clips_compat(limit: int = 20, offset: int = 0, refresh: bool = False):
    """Compat endpoint for Clip Generator gallery list used by dashboard UI."""
    from fastapi import HTTPException
    from s3_uploader import list_all_clips

    try:
        safe_limit = min(max(1, int(limit)), 100)
        safe_offset = max(0, int(offset))
        all_clips = list_all_clips(limit=safe_limit + safe_offset, force_refresh=refresh)
        clips = all_clips[safe_offset : safe_offset + safe_limit]
        return {
            "clips": clips,
            "total": len(all_clips),
            "limit": safe_limit,
            "offset": safe_offset,
            "has_more": len(all_clips) > (safe_offset + safe_limit),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/api/retry/{job_id}")
async def retry_job_compat(job_id: str, body: Dict[str, Any] = Body(...)):
    from ...legacy_app import RetryStageRequest, retry_job_from_stage as legacy_retry_job

    return await legacy_retry_job(
        job_id=job_id,
        body=_parse_legacy_model(RetryStageRequest, body),
    )


@router.delete("/api/clip/{job_id}/{clip_index}")
async def delete_clip_compat(job_id: str, clip_index: int):
    from ...legacy_app import delete_clip as legacy_delete_clip

    return await legacy_delete_clip(job_id=job_id, clip_index=clip_index)


@router.get("/api/clip/{job_id}/{clip_index}/transcript")
async def clip_transcript_compat(job_id: str, clip_index: int):
    from ...legacy_app import get_clip_transcript as legacy_get_clip_transcript

    return await legacy_get_clip_transcript(job_id=job_id, clip_index=clip_index)


@router.post("/api/edit")
async def edit_clip_compat(
    body: Dict[str, Any] = Body(...),
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key"),
):
    from ...legacy_app import EditRequest, edit_clip as legacy_edit_clip

    return await legacy_edit_clip(
        req=_parse_legacy_model(EditRequest, body),
        x_gemini_key=x_gemini_key,
    )


@router.post("/api/effects/generate")
async def effects_generate_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import (
        EffectsGenerateRequest,
        generate_effects_config as legacy_generate_effects_config,
    )

    return await legacy_generate_effects_config(
        req=_parse_legacy_model(EffectsGenerateRequest, body),
    )


@router.post("/api/subtitle")
async def subtitle_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import SubtitleRequest, add_subtitles as legacy_add_subtitles

    return await legacy_add_subtitles(req=_parse_legacy_model(SubtitleRequest, body))


@router.post("/api/hook")
async def hook_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import HookRequest, add_hook as legacy_add_hook

    return await legacy_add_hook(req=_parse_legacy_model(HookRequest, body))


@router.post("/api/clip/hook/select")
async def select_hook_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import SelectHookRequest, select_hook_variant as legacy_select_hook_variant

    return await legacy_select_hook_variant(req=_parse_legacy_model(SelectHookRequest, body))


@router.get("/api/translate/languages")
async def translate_languages_compat():
    from ...legacy_app import get_languages as legacy_get_languages

    return await legacy_get_languages()


@router.post("/api/translate")
async def translate_compat(
    body: Dict[str, Any] = Body(...),
    x_elevenlabs_key: Optional[str] = Header(None, alias="X-ElevenLabs-Key"),
):
    from ...legacy_app import TranslateRequest, translate_clip as legacy_translate_clip

    return await legacy_translate_clip(
        req=_parse_legacy_model(TranslateRequest, body),
        x_elevenlabs_key=x_elevenlabs_key,
    )


@router.post("/api/social/post")
async def social_post_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import SocialPostRequest, post_to_socials as legacy_post_to_socials

    return await legacy_post_to_socials(
        req=_parse_legacy_model(SocialPostRequest, body),
    )


@router.post("/api/batch/approve")
async def batch_approve_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import BatchApproveRequest, batch_approve as legacy_batch_approve

    return await legacy_batch_approve(req=_parse_legacy_model(BatchApproveRequest, body))


@router.post("/api/batch/subtitle")
async def batch_subtitle_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import BatchSubtitleRequest, batch_subtitle as legacy_batch_subtitle

    return await legacy_batch_subtitle(req=_parse_legacy_model(BatchSubtitleRequest, body))


@router.post("/api/batch/hook")
async def batch_hook_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import BatchHookRequest, batch_hook as legacy_batch_hook

    return await legacy_batch_hook(req=_parse_legacy_model(BatchHookRequest, body))


@router.post("/api/batch/publish")
async def batch_publish_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import BatchPublishRequest, batch_publish as legacy_batch_publish

    return await legacy_batch_publish(req=_parse_legacy_model(BatchPublishRequest, body))


@router.post("/api/platform-packages/generate")
async def platform_packages_generate_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import (
        PlatformPackagesGenerateRequest,
        generate_platform_packages as legacy_generate_platform_packages,
    )

    return await legacy_generate_platform_packages(
        req=_parse_legacy_model(PlatformPackagesGenerateRequest, body)
    )


@router.post("/api/platform-packages/update")
async def platform_packages_update_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import (
        PlatformPackagesUpdateRequest,
        update_platform_package as legacy_update_platform_package,
    )

    return await legacy_update_platform_package(
        req=_parse_legacy_model(PlatformPackagesUpdateRequest, body)
    )


@router.get("/api/platform-packages/{job_id}/{clip_id}")
async def platform_packages_get_compat(job_id: str, clip_id: str):
    from ...legacy_app import get_platform_packages as legacy_get_platform_packages

    return await legacy_get_platform_packages(job_id=job_id, clip_id=clip_id)


@router.get("/api/social/user")
async def social_user_compat(
    x_upload_post_key: Optional[str] = Header(None, alias="X-Upload-Post-Key"),
):
    from ...legacy_app import get_social_user as legacy_get_social_user

    return await legacy_get_social_user(api_key=x_upload_post_key)


@router.post("/api/job/{job_id}/stop")
async def stop_job_compat(job_id: str):
    from ...legacy_app import stop_job as legacy_stop_job

    return await legacy_stop_job(job_id=job_id)


@router.post("/api/job/{job_id}/resume")
async def resume_job_compat(job_id: str, body: Dict[str, Any] = Body(...)):
    from ...legacy_app import ResumeJobRequest, resume_job as legacy_resume_job

    return await legacy_resume_job(
        job_id=job_id,
        body=_parse_legacy_model(ResumeJobRequest, body),
    )


@router.delete("/api/job/{job_id}")
async def delete_job_compat(job_id: str):
    from ...legacy_app import delete_job_output as legacy_delete_job_output

    return await legacy_delete_job_output(job_id=job_id)
