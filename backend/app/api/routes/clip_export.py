"""Compat routes for final export, Remotion render proxy, and clip QA endpoints."""

from typing import Any, Dict

from fastapi import APIRouter, Body, Request
from pydantic import ValidationError

router = APIRouter(tags=["clip-export"])


def _parse_model(model_cls, body: Dict[str, Any]):
    try:
        return model_cls(**body)
    except ValidationError as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail=exc.errors()) from exc


@router.post("/api/final-export")
async def final_export_compat(body: Dict[str, Any] = Body(...)):
    from ...legacy_app import FinalExportRequest, final_export_clip as _handler
    return await _handler(req=_parse_model(FinalExportRequest, body))


@router.get("/api/final-export/download/{job_id}/{filename}")
async def final_export_download_compat(job_id: str, filename: str):
    from ...legacy_app import final_export_download as _handler
    return await _handler(job_id=job_id, filename=filename)


@router.post("/api/render")
async def render_proxy_compat(request: Request):
    from ...legacy_app import proxy_render as _handler
    return await _handler(request=request)


@router.get("/api/render/{render_id}")
async def render_status_compat(render_id: str):
    from ...legacy_app import proxy_render_status as _handler
    return await _handler(render_id=render_id)


@router.get("/api/qa/{job_id}/{clip_index}")
async def qa_clip_compat(job_id: str, clip_index: int):
    from ...legacy_app import qa_clip_before_publish as _handler
    return await _handler(job_id=job_id, clip_index=clip_index)
