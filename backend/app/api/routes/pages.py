"""Compat routes for HTML SEO pages (gallery and individual video)."""

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["pages"])


@router.get("/gallery", response_class=HTMLResponse)
async def gallery_page_compat():
    from ...legacy_app import gallery_html_page as _handler
    return await _handler()


@router.get("/video/{video_id}", response_class=HTMLResponse)
async def video_page_compat(video_id: str):
    from ...legacy_app import video_html_page as _handler
    return await _handler(video_id=video_id)
