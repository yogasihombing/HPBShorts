from __future__ import annotations

from fastapi import Request

from ..core.security import require_admin


def require_admin_request(request: Request) -> None:
    require_admin(request)
