import glob
import os
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse

from ...schemas.ai_video import (
    AiVideoGenerateRequest,
    AiVideoHistoryResponse,
    AiVideoStatusResponse,
    AiVideoUsageResponse,
    ObservabilityMetricsResponse,
    HealthResponse,
)
from ...services import ai_video_service
from ...services.autoshorts_skill_adapter import (
    build_autoshorts_review_bundle,
    build_autoshorts_review_bundle_zip,
    build_autoshorts_publish_plan,
    bulk_update_autoshorts_approvals,
    export_autoshorts_approval_report,
    get_autoshorts_candidate_artifacts,
    get_autoshorts_approval_summary,
    get_autoshorts_status,
    list_autoshorts_artifacts,
    read_autoshorts_approvals,
    read_autoshorts_publish_plan,
    read_autoshorts_review_bundle_manifest,
    get_autoshorts_review_bundle_zip_path,
    read_autoshorts_preview_image,
    read_autoshorts_clips,
    read_autoshorts_transcript,
    import_video_to_autoshorts_input,
    import_uploaded_video_to_autoshorts_input,
    list_autoshorts_input_videos,
    run_autoshorts_extract,
    run_autoshorts_hook,
    run_autoshorts_preview,
    run_autoshorts_command,
    run_autoshorts_preflight,
    validate_autoshorts_bridge_ready,
    update_autoshorts_publish_plan_item,
    update_autoshorts_approval,
)
from ...services.observability_metrics import get_observability_metrics_service
from ...core.config import get_settings, is_truthy
from ...core.security import require_admin

router = APIRouter(tags=["ai-video"])
settings = get_settings()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.post("/api/ai-video/generate")
async def ai_video_generate(req: AiVideoGenerateRequest, request: Request):
    return await ai_video_service.generate(req, request)


@router.get("/api/ai-video/status/{job_id}", response_model=AiVideoStatusResponse)
async def ai_video_status(job_id: str, request: Request):
    return await ai_video_service.status(job_id, request)


@router.get("/api/ai-video/history", response_model=AiVideoHistoryResponse)
async def ai_video_history(request: Request, limit: int = 20):
    return await ai_video_service.history(limit=limit, request=request)


@router.get("/api/ai-video/usage", response_model=AiVideoUsageResponse)
async def ai_video_usage(request: Request):
    return await ai_video_service.usage(request)


@router.post("/api/ai-video/jobs/{job_id}/retry")
async def ai_video_retry(job_id: str, request: Request):
    return await ai_video_service.retry(job_id, request)


@router.post("/api/ai-video/webhook/google-veo")
async def ai_video_google_veo_webhook(request: Request):
    return await ai_video_service.webhook(request)


@router.get("/api/ops/metrics", response_model=ObservabilityMetricsResponse)
async def get_observability_metrics(
    request: Request,
    window: str = "7d",
    limit: int = 100,
    include_jobs: bool = False
):
    require_admin(request)
    service = get_observability_metrics_service()
    return service.get_metrics(window=window, limit=limit, include_jobs=include_jobs)


@router.get("/api/ops/health", response_model=HealthResponse)
async def get_ops_health(request: Request):
    require_admin(request)
    service = get_observability_metrics_service()
    return service.get_health()


@router.get("/api/config")
async def get_frontend_config():
    # Compatibility endpoint for frontend upload mode toggle.
    disable_youtube_url = is_truthy(os.environ.get("DISABLE_YOUTUBE_URL", "false"))
    try:
        max_file_size_mb = int(os.environ.get("MAX_FILE_SIZE_MB", "4096"))
    except (ValueError, TypeError):
        max_file_size_mb = 4096
    return {
        "youtubeUrlEnabled": not disable_youtube_url,
        "maxFileSizeMb": max_file_size_mb,
        "serverKeys": {
            "gemini": bool(os.environ.get("GEMINI_API_KEY")),
            "openai": bool(os.environ.get("OPENAI_API_KEY")),
            "qwen": bool(os.environ.get("QWEN_API_KEY")),
            "elevenlabs": bool(os.environ.get("ELEVENLABS_API_KEY")),
            "fal": bool(os.environ.get("FAL_KEY")),
            "uploadpost": bool(os.environ.get("UPLOAD_POST_API_KEY")),
        },
    }


@router.get("/api/storage/usage")
async def get_storage_usage_compat():
    # Compatibility endpoint for older frontend bundles.
    output_dir = settings.output_dir
    total_bytes = 0
    total_files = 0
    total_dirs = 0

    for root, dirs, files in os.walk(output_dir):
        total_dirs += len(dirs)
        for name in files:
            path = os.path.join(root, name)
            try:
                total_bytes += os.path.getsize(path)
                total_files += 1
            except OSError:
                continue

    deleted_markers = len(glob.glob(os.path.join(output_dir, "external_deleted", "*.deleted")))
    return {
        "output_dir": output_dir,
        "total_bytes": total_bytes,
        "total_files": total_files,
        "total_dirs": total_dirs,
        "deleted_markers": deleted_markers,
        "updated_at": _now_iso(),
    }


@router.get("/api/autoshorts/status")
async def autoshorts_status():
    return get_autoshorts_status()


@router.post("/api/autoshorts/preflight")
async def autoshorts_preflight():
    return run_autoshorts_preflight()


@router.post("/api/autoshorts/run")
async def autoshorts_run(request: Request):
    body = await request.json()
    cmd = str(body.get("command") or "").strip().lower()
    args = body.get("args") or {}
    dry_run = bool(body.get("dry_run", True))
    try:
        result = run_autoshorts_command(command=cmd, args=args, dry_run=dry_run)
        return result
    except ValueError as exc:
        detail = str(exc)
        if detail == "video_path_required":
            raise HTTPException(status_code=422, detail="video_path wajib diisi untuk command ini")
        if detail == "unsupported_extension":
            raise HTTPException(status_code=400, detail="unsupported file extension")
        raise HTTPException(status_code=400, detail="invalid command")
    except PermissionError as exc:
        detail = str(exc)
        if detail == "publish_blocked":
            raise HTTPException(status_code=403, detail="publish command blocked by AUTOSHORTS_ALLOW_PUBLISH=false")
        if detail == "video_outside_input_folder":
            raise HTTPException(status_code=403, detail="video_path harus berada di folder input autoshorts")
        raise HTTPException(status_code=403, detail="command not allowed in safe mode")
    except FileNotFoundError as exc:
        if str(exc) == "video_path_not_found":
            raise HTTPException(status_code=404, detail="video_path tidak ditemukan")
        raise HTTPException(status_code=422, detail="autoshorts skill not installed")
    except TimeoutError:
        raise HTTPException(status_code=408, detail="autoshorts command timeout")
    except RuntimeError as exc:
        msg = str(exc)
        if msg == "skill_env_missing":
            raise HTTPException(status_code=422, detail="autoshorts .env not found")
        if msg == "python_not_found":
            raise HTTPException(status_code=422, detail="python runtime not available for autoshorts skill")
        raise HTTPException(status_code=422, detail="autoshorts preflight failed")


@router.get("/api/autoshorts/input-videos")
async def autoshorts_input_videos():
    return list_autoshorts_input_videos()


@router.post("/api/autoshorts/import-video")
async def autoshorts_import_video(request: Request):
    body = await request.json()
    source_path = str(body.get("source_path") or "").strip()
    overwrite = bool(body.get("overwrite", False))
    if not source_path:
        raise HTTPException(status_code=422, detail="source_path wajib diisi")
    try:
        return import_video_to_autoshorts_input(source_path=source_path, overwrite=overwrite)
    except FileNotFoundError as exc:
        msg = str(exc)
        if msg == "skill_not_installed":
            raise HTTPException(status_code=422, detail="autoshorts skill not installed")
        raise HTTPException(status_code=404, detail="source file not found")
    except FileExistsError:
        raise HTTPException(status_code=409, detail="destination file already exists (set overwrite=true)")
    except ValueError as exc:
        msg = str(exc)
        if msg == "unsupported_extension":
            raise HTTPException(status_code=400, detail="unsupported file extension")
        raise HTTPException(status_code=400, detail="invalid import path")


@router.post("/api/autoshorts/import-video-file")
async def autoshorts_import_video_file(
    file: UploadFile = File(...),
    overwrite: bool = Form(False),
):
    if not file:
        raise HTTPException(status_code=422, detail="file wajib diisi")
    try:
        content = await file.read()
        return import_uploaded_video_to_autoshorts_input(
            filename=file.filename or "video.mp4",
            content=content,
            overwrite=bool(overwrite),
        )
    except FileNotFoundError as exc:
        if str(exc) == "skill_not_installed":
            raise HTTPException(status_code=422, detail="autoshorts skill not installed")
        raise HTTPException(status_code=404, detail="source file not found")
    except FileExistsError:
        raise HTTPException(status_code=409, detail="destination file already exists (set overwrite=true)")
    except ValueError as exc:
        msg = str(exc)
        if msg == "unsupported_extension":
            raise HTTPException(status_code=400, detail="unsupported file extension")
        if msg == "empty_file":
            raise HTTPException(status_code=400, detail="file kosong")
        raise HTTPException(status_code=400, detail="invalid uploaded file")


@router.get("/api/autoshorts/artifacts")
async def autoshorts_artifacts(video_path: str):
    try:
        return list_autoshorts_artifacts(video_path)
    except ValueError as exc:
        msg = str(exc)
        if msg == "video_path_required":
            raise HTTPException(status_code=422, detail="video_path wajib diisi")
        if msg == "unsupported_extension":
            raise HTTPException(status_code=400, detail="unsupported file extension")
        raise HTTPException(status_code=400, detail="invalid video_path")
    except PermissionError:
        raise HTTPException(status_code=403, detail="video_path harus berada di folder input autoshorts")
    except FileNotFoundError as exc:
        if str(exc) == "skill_not_installed":
            raise HTTPException(status_code=422, detail="autoshorts skill not installed")
        raise HTTPException(status_code=404, detail="video_path tidak ditemukan")


@router.get("/api/autoshorts/transcript")
async def autoshorts_transcript(video_path: str, limit: int = 20):
    try:
        return read_autoshorts_transcript(video_path, limit_segments=limit)
    except ValueError as exc:
        msg = str(exc)
        if msg == "video_path_required":
            raise HTTPException(status_code=422, detail="video_path wajib diisi")
        if msg == "unsupported_extension":
            raise HTTPException(status_code=400, detail="unsupported file extension")
        raise HTTPException(status_code=400, detail="invalid video_path")
    except PermissionError:
        raise HTTPException(status_code=403, detail="video_path harus berada di folder input autoshorts")
    except FileNotFoundError as exc:
        if str(exc) == "skill_not_installed":
            raise HTTPException(status_code=422, detail="autoshorts skill not installed")
        raise HTTPException(status_code=404, detail="video_path tidak ditemukan")


@router.get("/api/autoshorts/clips")
async def autoshorts_clips(video_path: str, limit: int = 20):
    try:
        return read_autoshorts_clips(video_path, limit_clips=limit)
    except ValueError as exc:
        msg = str(exc)
        if msg == "video_path_required":
            raise HTTPException(status_code=422, detail="video_path wajib diisi")
        if msg == "unsupported_extension":
            raise HTTPException(status_code=400, detail="unsupported file extension")
        raise HTTPException(status_code=400, detail="invalid video_path")
    except PermissionError:
        raise HTTPException(status_code=403, detail="video_path harus berada di folder input autoshorts")
    except FileNotFoundError as exc:
        if str(exc) == "skill_not_installed":
            raise HTTPException(status_code=422, detail="autoshorts skill not installed")
        raise HTTPException(status_code=404, detail="video_path tidak ditemukan")


@router.get("/api/autoshorts/candidate-artifacts")
async def autoshorts_candidate_artifacts(video_path: str, clip_id: str):
    try:
        return get_autoshorts_candidate_artifacts(video_path=video_path, clip_id=clip_id)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError, TimeoutError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.get("/api/autoshorts/preview-image")
async def autoshorts_preview_image(video_path: str, clip_id: str):
    try:
        preview = read_autoshorts_preview_image(video_path=video_path, clip_id=clip_id)
        if not preview.get("ok"):
            raise HTTPException(status_code=404, detail="preview image not found")
        return FileResponse(path=preview["path"], media_type=preview.get("content_type") or "image/png")
    except HTTPException:
        raise
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError, TimeoutError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.get("/api/autoshorts/approvals")
async def autoshorts_approvals(video_path: str):
    try:
        return read_autoshorts_approvals(video_path=video_path)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.post("/api/autoshorts/approval")
async def autoshorts_approval(request: Request):
    body = await request.json()
    video_path = str(body.get("video_path") or "").strip()
    clip_id = body.get("clip_id")
    approved = bool(body.get("approved", False))
    note = body.get("note", "")
    if not video_path:
        raise HTTPException(status_code=422, detail="video_path wajib diisi")
    if clip_id is None or str(clip_id).strip() == "":
        raise HTTPException(status_code=422, detail="clip_id wajib diisi")
    try:
        return update_autoshorts_approval(video_path=video_path, clip_id=clip_id, approved=approved, note=note)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.post("/api/autoshorts/approvals/bulk")
async def autoshorts_approvals_bulk(request: Request):
    body = await request.json()
    video_path = str(body.get("video_path") or "").strip()
    approvals = body.get("approvals") or []
    if not video_path:
        raise HTTPException(status_code=422, detail="video_path wajib diisi")
    try:
        return bulk_update_autoshorts_approvals(video_path=video_path, approvals=approvals)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.get("/api/autoshorts/approval-summary")
async def autoshorts_approval_summary(video_path: str):
    try:
        return get_autoshorts_approval_summary(video_path=video_path)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.post("/api/autoshorts/approval-report")
async def autoshorts_approval_report(request: Request):
    body = await request.json()
    video_path = str(body.get("video_path") or "").strip()
    fmt = str(body.get("format") or "json").strip().lower()
    if not video_path:
        raise HTTPException(status_code=422, detail="video_path wajib diisi")
    try:
        return export_autoshorts_approval_report(video_path=video_path, format=fmt)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.get("/api/autoshorts/publish-plan")
async def autoshorts_publish_plan(video_path: str):
    try:
        return read_autoshorts_publish_plan(video_path=video_path)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.post("/api/autoshorts/publish-plan")
async def autoshorts_publish_plan_build(request: Request):
    body = await request.json()
    video_path = str(body.get("video_path") or "").strip()
    platforms = body.get("platforms")
    tz = body.get("timezone")
    start_at = body.get("start_at")
    if not video_path:
        raise HTTPException(status_code=422, detail="video_path wajib diisi")
    try:
        return build_autoshorts_publish_plan(video_path=video_path, platforms=platforms, timezone=tz, start_at=start_at)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.post("/api/autoshorts/publish-plan/item")
async def autoshorts_publish_plan_item(request: Request):
    body = await request.json()
    video_path = str(body.get("video_path") or "").strip()
    clip_id = body.get("clip_id")
    updates = body.get("updates") or {}
    if not video_path:
        raise HTTPException(status_code=422, detail="video_path wajib diisi")
    if clip_id is None or str(clip_id).strip() == "":
        raise HTTPException(status_code=422, detail="clip_id wajib diisi")
    try:
        return update_autoshorts_publish_plan_item(video_path=video_path, clip_id=clip_id, updates=updates)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.get("/api/autoshorts/review-bundle")
async def autoshorts_review_bundle(video_path: str):
    try:
        return read_autoshorts_review_bundle_manifest(video_path=video_path)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.post("/api/autoshorts/review-bundle")
async def autoshorts_review_bundle_export(request: Request):
    body = await request.json()
    video_path = str(body.get("video_path") or "").strip()
    include_previews = bool(body.get("include_previews", True))
    if not video_path:
        raise HTTPException(status_code=422, detail="video_path wajib diisi")
    try:
        return build_autoshorts_review_bundle(video_path=video_path, include_previews=include_previews)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.post("/api/autoshorts/review-bundle/zip")
async def autoshorts_review_bundle_zip_export(request: Request):
    body = await request.json()
    video_path = str(body.get("video_path") or "").strip()
    if not video_path:
        raise HTTPException(status_code=422, detail="video_path wajib diisi")
    try:
        return build_autoshorts_review_bundle_zip(video_path=video_path)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.get("/api/autoshorts/review-bundle/zip")
async def autoshorts_review_bundle_zip(video_path: str):
    try:
        zip_path = get_autoshorts_review_bundle_zip_path(video_path=video_path)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)
    if not os.path.exists(zip_path):
        raise HTTPException(status_code=404, detail="review bundle zip belum tersedia")
    return FileResponse(path=zip_path, media_type="application/zip", filename=os.path.basename(zip_path))


@router.get("/api/autoshorts/bridge-ready")
async def autoshorts_bridge_ready(video_path: str):
    try:
        return validate_autoshorts_bridge_ready(video_path=video_path)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError) as exc:
        raise _map_autoshorts_candidate_error(exc)


def _extract_candidate_body(payload: dict) -> tuple[str, str]:
    video_path = str(payload.get("video_path") or "").strip()
    clip_id = str(payload.get("clip_id") or "").strip()
    if not video_path:
        raise HTTPException(status_code=422, detail="video_path wajib diisi")
    if not clip_id:
        raise HTTPException(status_code=422, detail="clip_id wajib diisi")
    return video_path, clip_id


def _map_autoshorts_candidate_error(exc: Exception) -> HTTPException:
    msg = str(exc)
    if msg == "video_path_required":
        return HTTPException(status_code=422, detail="video_path wajib diisi")
    if msg == "clip_id_required":
        return HTTPException(status_code=422, detail="clip_id wajib diisi")
    if msg == "unsupported_extension":
        return HTTPException(status_code=400, detail="unsupported file extension")
    if msg == "video_outside_input_folder":
        return HTTPException(status_code=403, detail="video_path harus berada di folder input autoshorts")
    if msg == "video_path_not_found":
        return HTTPException(status_code=404, detail="video_path tidak ditemukan")
    if msg == "clip_id_not_found":
        return HTTPException(status_code=404, detail="clip_id tidak ditemukan di clips.json")
    if msg == "clips_not_found":
        return HTTPException(status_code=422, detail="clips.json belum tersedia, jalankan analyze dulu")
    if msg == "clips_malformed_json":
        return HTTPException(status_code=422, detail="clips.json tidak valid")
    if msg == "approvals_required":
        return HTTPException(status_code=422, detail="approvals wajib diisi")
    if msg == "approval_item_invalid":
        return HTTPException(status_code=422, detail="approval item tidak valid")
    if msg == "note_too_long":
        return HTTPException(status_code=400, detail="note terlalu panjang (maks 500 karakter)")
    if msg == "unsupported_report_format":
        return HTTPException(status_code=400, detail="format report tidak didukung")
    if msg == "invalid_platforms":
        return HTTPException(status_code=400, detail="platform tidak valid")
    if msg == "invalid_schedule_at":
        return HTTPException(status_code=400, detail="schedule_at harus ISO datetime valid")
    if msg == "title_too_long":
        return HTTPException(status_code=400, detail="title terlalu panjang")
    if msg == "description_too_long":
        return HTTPException(status_code=400, detail="description terlalu panjang")
    if msg == "hook_text_too_long":
        return HTTPException(status_code=400, detail="hook_text terlalu panjang")
    if msg == "no_approved_candidates":
        return HTTPException(status_code=422, detail="tidak ada candidate approved untuk membuat publish plan")
    if msg == "bundle_manifest_not_found":
        return HTTPException(status_code=404, detail="review bundle belum dibuat")
    if msg == "review_bundle_not_found":
        return HTTPException(status_code=404, detail="review bundle folder belum tersedia")
    if msg == "clip_not_approved":
        return HTTPException(status_code=422, detail="clip_id belum approved")
    if msg == "plan_item_not_found":
        return HTTPException(status_code=404, detail="plan item tidak ditemukan")
    if msg == "clip_range_missing":
        return HTTPException(status_code=422, detail="clip candidate tidak punya start/end valid")
    if msg == "raw_clip_not_found":
        return HTTPException(status_code=422, detail="raw clip belum ada, jalankan extract dulu")
    if msg == "final_clip_not_found":
        return HTTPException(status_code=422, detail="final clip belum ada, jalankan hook dulu")
    if msg == "skill_not_installed":
        return HTTPException(status_code=422, detail="autoshorts skill not installed")
    if msg == "skill_env_missing":
        return HTTPException(status_code=422, detail="autoshorts .env not found")
    if msg == "python_not_found":
        return HTTPException(status_code=422, detail="python runtime not available for autoshorts skill")
    if msg.startswith("command_timeout:"):
        return HTTPException(status_code=408, detail="autoshorts command timeout")
    return HTTPException(status_code=422, detail="autoshorts candidate action failed")


@router.post("/api/autoshorts/extract")
async def autoshorts_extract(request: Request):
    body = await request.json()
    video_path, clip_id = _extract_candidate_body(body)
    try:
        return run_autoshorts_extract(video_path=video_path, clip_id=clip_id)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError, TimeoutError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.post("/api/autoshorts/hook")
async def autoshorts_hook(request: Request):
    body = await request.json()
    video_path, clip_id = _extract_candidate_body(body)
    try:
        return run_autoshorts_hook(video_path=video_path, clip_id=clip_id)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError, TimeoutError) as exc:
        raise _map_autoshorts_candidate_error(exc)


@router.post("/api/autoshorts/preview")
async def autoshorts_preview(request: Request):
    body = await request.json()
    video_path, clip_id = _extract_candidate_body(body)
    try:
        return run_autoshorts_preview(video_path=video_path, clip_id=clip_id)
    except (ValueError, PermissionError, FileNotFoundError, RuntimeError, TimeoutError) as exc:
        raise _map_autoshorts_candidate_error(exc)
