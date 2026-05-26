from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Dict

from .base import AiVideoProviderOperation, AiVideoProviderRequest, AiVideoProviderResult


class FallbackAiVideoProvider:
    """Deterministic local fallback provider for AI Video."""

    def __init__(self, demo_path: str | None = None):
        self.demo_path = demo_path or os.path.join(os.getcwd(), "demo-openshorts.mp4")
        self._operations: Dict[str, Dict[str, Any]] = {}

    async def submit(self, request: AiVideoProviderRequest) -> AiVideoProviderOperation:
        operation_id = f"fallback_{request.job_id}"
        self._operations[operation_id] = {
            "mode": "fallback",
            "status": "completed",
            "request": request.request_payload,
            "prompt": request.enhanced_prompt,
        }
        return AiVideoProviderOperation(provider="fallback", operation_id=operation_id, status="completed")

    async def get_status(self, operation_id: str) -> AiVideoProviderResult:
        return AiVideoProviderResult(status="completed", operation_id=operation_id)

    async def _download_to_output(self, result: AiVideoProviderResult, output_dir: str, output_name: str = "result.mp4") -> AiVideoProviderResult:
        demo = Path(self.demo_path)
        if not demo.exists():
            raise RuntimeError("provider_unknown_error:demo_fallback_not_found")

        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / output_name
        shutil.copyfile(str(demo), str(target))
        return AiVideoProviderResult(
            status="completed",
            operation_id=result.operation_id,
            local_video_path=str(target),
            local_thumbnail_path=None,
        )

    def health_check(self) -> Dict[str, Any]:
        exists = Path(self.demo_path).exists()
        return {
            "provider": "fallback",
            "status": "ok" if exists else "error",
            "demo_file_exists": exists,
        }

    # Legacy compatibility methods.
    async def generate_video(self, request_payload: Dict[str, Any], enhanced_prompt: str, job_id: str) -> Dict[str, Any]:
        op = await self.submit(AiVideoProviderRequest(request_payload=request_payload, enhanced_prompt=enhanced_prompt, job_id=job_id))
        return {
            "providerJobId": op.operation_id,
            "status": "processing",
            "prompt": enhanced_prompt,
            "request": request_payload,
        }

    async def get_job_status(self, provider_job_id: str) -> Dict[str, Any]:
        result = await self.get_status(provider_job_id)
        return {
            "status": result.status,
            "progress": 100,
        }

    async def download_result(self, provider_job_id: str, output_dir: str, output_name: str) -> Dict[str, Any]:
        result = await self._download_to_output(
            AiVideoProviderResult(status="completed", operation_id=provider_job_id),
            output_dir=output_dir,
            output_name=output_name or "result.mp4",
        )
        return {"localPath": result.local_video_path, "thumbnailPath": result.local_thumbnail_path}

    async def download_result_new(self, result: AiVideoProviderResult, output_dir: str) -> AiVideoProviderResult:
        return await self._download_to_output(result, output_dir=output_dir)
