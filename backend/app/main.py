"""Backend modular entrypoint (source-of-truth)."""

import asyncio
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .api.routes.health import router as health_router
from .api.routes.ai_video import router as ai_video_router
from .api.routes.admin_ai_video import router as admin_ai_video_router
from .api.routes.legacy_clip_compat import router as legacy_clip_compat_router
from .api.routes.budget import router as budget_router
from .api.routes.clip_export import router as clip_export_router
from .api.routes.pages import router as pages_router
from .api.routes.thumbnail import router as thumbnail_router
from .api.routes.saasshorts import router as saasshorts_router
from .api.routes.job_ws import router as job_ws_router
from .core.config import get_settings
from .core.errors import AppError, app_error_handler
from . import legacy_app as legacy

settings = get_settings()

app = FastAPI(
    title="Hits Pemuda Batak Backend",
    docs_url="/docs" if settings.enable_api_docs else None,
    redoc_url="/redoc" if settings.enable_api_docs else None,
    openapi_url="/openapi.json" if settings.enable_api_docs else None,
)
app.add_exception_handler(AppError, app_error_handler)

# Preserve public URL contract for generated videos.
Path(settings.output_dir).mkdir(parents=True, exist_ok=True)
app.mount("/videos", StaticFiles(directory=settings.output_dir), name="videos")

app.include_router(health_router)
app.include_router(ai_video_router)
app.include_router(admin_ai_video_router)
app.include_router(legacy_clip_compat_router)
app.include_router(budget_router)
app.include_router(clip_export_router)
app.include_router(pages_router)
app.include_router(thumbnail_router)
app.include_router(saasshorts_router)
app.include_router(job_ws_router)


@app.on_event("startup")
async def startup_legacy_clip_runtime() -> None:
    # Compat path /api/process still relies on legacy clip queue runtime.
    if getattr(legacy, "RUN_INTERNAL_WORKER", False):
        app.state.legacy_clip_worker_task = asyncio.create_task(legacy.process_queue())
    else:
        app.state.legacy_clip_worker_task = None
    app.state.legacy_clip_cleanup_task = asyncio.create_task(legacy.cleanup_jobs())


@app.on_event("shutdown")
async def shutdown_legacy_clip_runtime() -> None:
    for task_name in ("legacy_clip_worker_task", "legacy_clip_cleanup_task"):
        task = getattr(app.state, task_name, None)
        if task and not task.done():
            task.cancel()
