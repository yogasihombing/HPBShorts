"""Compat routes for /api/saasshorts/* endpoints."""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, File, Header, UploadFile
from pydantic import ValidationError

router = APIRouter(tags=["saasshorts"])


def _parse_model(model_cls, body: Dict[str, Any]):
    try:
        return model_cls(**body)
    except ValidationError as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail=exc.errors()) from exc


@router.post("/api/saasshorts/analyze")
async def saasshorts_analyze_compat(
    body: Dict[str, Any] = Body(...),
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key"),
):
    from ...legacy_app import SaaSAnalyzeRequest, saasshorts_analyze as _handler
    return await _handler(req=_parse_model(SaaSAnalyzeRequest, body), x_gemini_key=x_gemini_key)


@router.post("/api/saasshorts/actor-upload")
async def saasshorts_actor_upload_compat(file: UploadFile = File(...)):
    from ...legacy_app import saasshorts_actor_upload as _handler
    return await _handler(file=file)


@router.post("/api/saasshorts/actor-options")
async def saasshorts_actor_options_compat(
    body: Dict[str, Any] = Body(...),
    x_fal_key: Optional[str] = Header(None, alias="X-Fal-Key"),
):
    from ...legacy_app import SaaSActorRequest, saasshorts_actor_options as _handler
    return await _handler(req=_parse_model(SaaSActorRequest, body), x_fal_key=x_fal_key)


@router.get("/api/saasshorts/gallery")
async def saasshorts_gallery_compat(limit: int = 50):
    from ...legacy_app import saasshorts_video_gallery as _handler
    return await _handler(limit=limit)


@router.post("/api/saasshorts/post")
async def saasshorts_post_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import SaaSPostRequest, saasshorts_post_to_socials as _handler
    return await _handler(req=_parse_model(SaaSPostRequest, body))


@router.get("/api/saasshorts/actor-gallery")
async def saasshorts_actor_gallery_compat():
    from ...legacy_app import saasshorts_actor_gallery as _handler
    return await _handler()


@router.post("/api/saasshorts/generate")
async def saasshorts_generate_compat(
    body: Dict[str, Any] = Body(...),
    x_fal_key: Optional[str] = Header(None, alias="X-Fal-Key"),
    x_elevenlabs_key: Optional[str] = Header(None, alias="X-ElevenLabs-Key"),
):
    from ...legacy_app import SaaSGenerateRequest, saasshorts_generate as _handler
    return await _handler(
        req=_parse_model(SaaSGenerateRequest, body),
        x_fal_key=x_fal_key,
        x_elevenlabs_key=x_elevenlabs_key,
    )


@router.get("/api/saasshorts/status/{job_id}")
async def saasshorts_status_compat(job_id: str):
    from ...legacy_app import saasshorts_status as _handler
    return await _handler(job_id=job_id)


@router.get("/api/saasshorts/voices")
async def saasshorts_voices_compat(
    x_elevenlabs_key: Optional[str] = Header(None, alias="X-ElevenLabs-Key"),
):
    from ...legacy_app import saasshorts_voices as _handler
    return await _handler(x_elevenlabs_key=x_elevenlabs_key)
