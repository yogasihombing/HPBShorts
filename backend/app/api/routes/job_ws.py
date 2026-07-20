"""WebSocket endpoint for realtime job status updates."""

import asyncio
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.exceptions import HTTPException as StarletteHTTPException

router = APIRouter(tags=["job-ws"])

_TERMINAL = frozenset({"completed", "failed", "paused"})


def _change_key(data: dict) -> str:
    """Lightweight fingerprint for change detection — avoids re-sending identical snapshots."""
    logs = data.get("logs") or []
    result = data.get("result")
    result_clips = len(result.get("clips", [])) if isinstance(result, dict) else 0
    return (
        f"{data.get('status')}|{data.get('stage')}|{data.get('progress_pct')}"
        f"|{data.get('rendered_clips')}|{len(logs)}|{result_clips}"
    )


@router.websocket("/api/ws/job/{job_id}")
async def job_status_ws(websocket: WebSocket, job_id: str):
    await websocket.accept()

    # Same source as GET /api/status/{job_id} — no new state.
    from ...legacy_app import get_status as _get_status  # noqa: PLC0415

    last_key: Optional[str] = None

    try:
        while True:
            try:
                data = await _get_status(job_id)
            except StarletteHTTPException as exc:
                await websocket.send_json({"error": exc.detail, "status": "not_found"})
                await websocket.close(1008)
                return
            except Exception:  # noqa: BLE001
                await asyncio.sleep(1.0)
                continue

            current_key = _change_key(data)
            if current_key != last_key:
                await websocket.send_json(data)
                last_key = current_key

            if data.get("status") in _TERMINAL:
                await websocket.close(1000)
                return

            await asyncio.sleep(0.75)

    except WebSocketDisconnect:
        pass
