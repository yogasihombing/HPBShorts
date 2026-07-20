"""Compat routes for /api/thumbnail/* endpoints."""

from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, Body, File, Form, Header, Request, UploadFile
from pydantic import ValidationError

router = APIRouter(tags=["thumbnail"])


def _parse_model(model_cls, body: Dict[str, Any]):
    try:
        return model_cls(**body)
    except ValidationError as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail=exc.errors()) from exc


@router.post("/api/thumbnail/upload")
async def thumbnail_upload_compat(
    file: Optional[UploadFile] = File(None),
    url: Optional[str] = Form(None),
):
    from ...legacy_app import thumbnail_upload as _handler
    return await _handler(file=file, url=url)


@router.post("/api/thumbnail/analyze")
async def thumbnail_analyze_compat(
    request: Request,
    file: Optional[UploadFile] = File(None),
    url: Optional[str] = Form(None),
    session_id: Optional[str] = Form(None),
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key"),
):
    from ...legacy_app import thumbnail_analyze as _handler
    return await _handler(
        request=request,
        file=file,
        url=url,
        session_id=session_id,
        x_gemini_key=x_gemini_key,
    )


@router.post("/api/thumbnail/titles")
async def thumbnail_titles_compat(
    body: Dict[str, Any] = Body(...),
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key"),
):
    from ...legacy_app import ThumbnailTitlesRequest, thumbnail_titles as _handler
    return await _handler(req=_parse_model(ThumbnailTitlesRequest, body), x_gemini_key=x_gemini_key)


@router.post("/api/thumbnail/generate")
async def thumbnail_generate_compat(
    request: Request,
    session_id: str = Form(...),
    title: str = Form(...),
    extra_prompt: str = Form(""),
    count: int = Form(3),
    face: Optional[UploadFile] = File(None),
    background: Optional[UploadFile] = File(None),
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key"),
):
    from ...legacy_app import thumbnail_generate as _handler
    return await _handler(
        request=request,
        session_id=session_id,
        title=title,
        extra_prompt=extra_prompt,
        count=count,
        face=face,
        background=background,
        x_gemini_key=x_gemini_key,
    )


@router.post("/api/thumbnail/describe")
async def thumbnail_describe_compat(
    body: Dict[str, Any] = Body(...),
    x_gemini_key: Optional[str] = Header(None, alias="X-Gemini-Key"),
):
    from ...legacy_app import ThumbnailDescribeRequest, thumbnail_describe as _handler
    return await _handler(req=_parse_model(ThumbnailDescribeRequest, body), x_gemini_key=x_gemini_key)


@router.post("/api/thumbnail/publish")
async def thumbnail_publish_compat(
    background_tasks: BackgroundTasks,
    session_id: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    thumbnail_url: str = Form(...),
    api_key: str = Form(...),
    user_id: str = Form(...),
):
    from ...legacy_app import thumbnail_publish as _handler
    return await _handler(
        background_tasks=background_tasks,
        session_id=session_id,
        title=title,
        description=description,
        thumbnail_url=thumbnail_url,
        api_key=api_key,
        user_id=user_id,
    )


@router.get("/api/thumbnail/publish/status/{publish_id}")
async def thumbnail_publish_status_compat(publish_id: str):
    from ...legacy_app import thumbnail_publish_status as _handler
    return await _handler(publish_id=publish_id)
