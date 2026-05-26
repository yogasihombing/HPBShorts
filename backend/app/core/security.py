from __future__ import annotations

from fastapi import HTTPException, Request

from .config import get_settings


def require_admin(request: Request) -> None:
    settings = get_settings()
    expected = (settings.admin_api_key or "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="ADMIN_API_KEY belum dikonfigurasi")
    provided = (request.headers.get("X-Admin-Api-Key") or request.headers.get("x-admin-api-key") or "").strip()
    if not provided:
        raise HTTPException(status_code=401, detail="Missing admin api key")
    if provided != expected:
        raise HTTPException(status_code=403, detail="Forbidden")
