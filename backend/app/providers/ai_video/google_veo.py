from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

from ...core.config import Settings, get_settings
from .base import AiVideoProviderOperation, AiVideoProviderRequest, AiVideoProviderResult
from .fallback import FallbackAiVideoProvider


class GoogleVeoVideoProvider:
    """Google Veo provider extracted from legacy app.py with compatible method contracts."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        use_fallback: bool = False,
        settings: Optional[Settings] = None,
        fallback_provider: Optional[FallbackAiVideoProvider] = None,
    ):
        s = settings or get_settings()
        self.api_key = api_key if api_key is not None else s.ai_video_provider_api_key
        self.model = model or s.ai_video_model
        self.use_fallback = bool(use_fallback)
        self._operations: Dict[str, Dict[str, Any]] = {}
        self._fallback = fallback_provider or FallbackAiVideoProvider()

    def _supports_request(self, request_payload: Dict[str, Any]) -> Dict[str, Any]:
        aspect_ratio = request_payload.get("aspectRatio")
        duration = int(request_payload.get("duration") or 0)
        resolution = request_payload.get("resolution")
        with_audio = bool(request_payload.get("withAudio", True))

        if aspect_ratio not in {"16:9", "9:16", "1:1"}:
            raise ValueError("unsupported_parameter:aspect_ratio")
        if duration not in {5, 8, 10}:
            raise ValueError("unsupported_parameter:duration")

        mapped_resolution = resolution
        if str(self.model).startswith("veo-3") and resolution == "1080p":
            mapped_resolution = "720p"
        if str(self.model).startswith("veo-3") and with_audio:
            with_audio = False

        return {
            "aspectRatio": aspect_ratio,
            "duration": duration,
            "resolution": mapped_resolution,
            "withAudio": with_audio,
        }

    def _build_provider_payload(self, request_payload: Dict[str, Any], enhanced_prompt: str) -> Dict[str, Any]:
        mapped = self._supports_request(request_payload)
        return {
            "model": self.model,
            "prompt": enhanced_prompt,
            "config": {
                "aspectRatio": mapped["aspectRatio"],
                "durationSeconds": mapped["duration"],
                "resolution": mapped["resolution"],
                "generateAudio": mapped["withAudio"],
            },
        }

    @staticmethod
    def _extract_operation_name(response_json: Dict[str, Any]) -> Optional[str]:
        return response_json.get("name") or (response_json.get("operation") or {}).get("name")

    async def _submit_google_operation(self, payload: Dict[str, Any]) -> str:
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateVideos?key={self.api_key}"
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(endpoint, json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"provider_http_{resp.status_code}:{resp.text[:200]}")
        data = resp.json()
        operation_name = self._extract_operation_name(data)
        if not operation_name:
            raise RuntimeError("provider_unknown_error:missing_operation_id")
        return operation_name

    async def submit(self, request: AiVideoProviderRequest) -> AiVideoProviderOperation:
        if not self.api_key and not self.use_fallback:
            raise RuntimeError("provider_config_error:missing_api_key")

        if self.use_fallback:
            op = await self._fallback.submit(request)
            self._operations[op.operation_id] = {"mode": "fallback", "status": "completed"}
            return AiVideoProviderOperation(provider="google_veo", operation_id=op.operation_id, status="processing")

        payload = self._build_provider_payload(request.request_payload, request.enhanced_prompt)
        operation_id = await self._submit_google_operation(payload)
        self._operations[operation_id] = {"mode": "provider", "status": "processing"}
        return AiVideoProviderOperation(provider="google_veo", operation_id=operation_id, status="processing")

    async def get_status(self, operation_id: str) -> AiVideoProviderResult:
        operation_meta = self._operations.get(operation_id, {})
        if operation_meta.get("mode") == "fallback" or operation_id.startswith("fallback_"):
            return AiVideoProviderResult(status="completed", operation_id=operation_id)

        endpoint = f"https://generativelanguage.googleapis.com/v1beta/{operation_id}?key={self.api_key}"
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.get(endpoint)
        except (httpx.ReadTimeout, httpx.ConnectTimeout):
            return AiVideoProviderResult(status="failed", operation_id=operation_id, error_code="provider_timeout", error_message="Timeout from provider")
        except httpx.HTTPError:
            return AiVideoProviderResult(status="failed", operation_id=operation_id, error_code="provider_network_error", error_message="Provider network error")

        if resp.status_code >= 400:
            raw = resp.text.lower()
            if "quota" in raw or "resource_exhausted" in raw:
                return AiVideoProviderResult(status="failed", operation_id=operation_id, error_code="quota_exceeded", error_message="Quota exceeded")
            if "safety" in raw or "blocked" in raw:
                return AiVideoProviderResult(status="failed", operation_id=operation_id, error_code="safety_rejected", error_message="Safety blocked")
            if "invalid" in raw:
                return AiVideoProviderResult(status="failed", operation_id=operation_id, error_code="invalid_prompt", error_message="Invalid prompt")
            return AiVideoProviderResult(status="failed", operation_id=operation_id, error_code="provider_unknown_error", error_message=f"Provider HTTP {resp.status_code}")

        data = resp.json()
        if data.get("done") is not True:
            return AiVideoProviderResult(status="processing", operation_id=operation_id, raw={"progress": 75})

        if data.get("error"):
            message = str((data.get("error") or {}).get("message") or "")
            lowered = message.lower()
            if "quota" in lowered:
                category = "quota_exceeded"
            elif "safety" in lowered or "blocked" in lowered:
                category = "safety_rejected"
            elif "invalid" in lowered:
                category = "invalid_prompt"
            else:
                category = "provider_unknown_error"
            return AiVideoProviderResult(status="failed", operation_id=operation_id, error_code=category, error_message=message)

        response = data.get("response") or {}
        candidates = response.get("generatedVideos") or response.get("videos") or []
        first = candidates[0] if candidates else {}
        return AiVideoProviderResult(
            status="completed",
            operation_id=operation_id,
            video_url=first.get("uri") or first.get("videoUri") or first.get("url"),
            thumbnail_url=first.get("thumbnailUri") or first.get("thumbnailUrl"),
            raw={"progress": 100},
        )

    async def download_result_from_operation(self, result: AiVideoProviderResult, output_dir: str) -> AiVideoProviderResult:
        operation_id = str(result.operation_id or "")
        operation_meta = self._operations.get(operation_id, {})
        if operation_meta.get("mode") == "fallback" or operation_id.startswith("fallback_"):
            return await self._fallback.download_result_new(result, output_dir)

        source_url = result.video_url or operation_meta.get("videoSourceUrl")
        if not source_url:
            raise RuntimeError("provider_unknown_error:missing_video_url")

        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        target_path = out_dir / "result.mp4"
        thumbnail_path: Optional[Path] = None

        try:
            async with httpx.AsyncClient(timeout=180.0, follow_redirects=True) as client:
                r = await client.get(source_url)
                r.raise_for_status()
                target_path.write_bytes(r.content)
                thumb_src = result.thumbnail_url or operation_meta.get("thumbnailSourceUrl")
                if thumb_src:
                    t = await client.get(thumb_src)
                    if t.status_code < 400:
                        thumbnail_path = out_dir / "thumbnail.jpg"
                        thumbnail_path.write_bytes(t.content)
        except httpx.TimeoutException as exc:
            raise RuntimeError(f"provider_timeout:{exc}")
        except httpx.HTTPError as exc:
            raise RuntimeError(f"provider_network_error:{exc}")

        return AiVideoProviderResult(
            status="completed",
            operation_id=operation_id,
            local_video_path=str(target_path),
            local_thumbnail_path=str(thumbnail_path) if thumbnail_path else None,
        )

    async def download_result_new(self, result: AiVideoProviderResult, output_dir: str) -> AiVideoProviderResult:
        return await self.download_result_from_operation(result, output_dir)

    def health_check(self) -> Dict[str, Any]:
        if self.use_fallback:
            return {
                "provider": "google_veo",
                "status": "ok",
                "mode": "fallback",
                "fallback": self._fallback.health_check(),
            }

        configured = bool(self.api_key)
        return {
            "provider": "google_veo",
            "status": "ok" if configured else "error",
            "mode": "provider",
            "configured": configured,
            "model": self.model,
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
        if result.status == "processing":
            return {
                "status": "processing",
                "progress": int((result.raw or {}).get("progress") or 75),
            }
        if result.status == "failed":
            return {
                "status": "failed",
                "errorCategory": result.error_code or "provider_unknown_error",
                "errorMessage": result.error_message or "Provider error",
            }
        payload = {
            "status": "completed",
            "progress": 100,
            "videoSourceUrl": result.video_url,
            "thumbnailSourceUrl": result.thumbnail_url,
        }
        self._operations[provider_job_id] = {
            **self._operations.get(provider_job_id, {}),
            "videoSourceUrl": result.video_url,
            "thumbnailSourceUrl": result.thumbnail_url,
        }
        return payload

    async def download_result_legacy(self, provider_job_id: str, output_dir: str, output_name: str) -> Dict[str, Any]:
        result = await self.download_result_from_operation(
            AiVideoProviderResult(
                status="completed",
                operation_id=provider_job_id,
                video_url=(self._operations.get(provider_job_id, {}) or {}).get("videoSourceUrl"),
                thumbnail_url=(self._operations.get(provider_job_id, {}) or {}).get("thumbnailSourceUrl"),
            ),
            output_dir,
        )
        if output_name and Path(result.local_video_path or "").name != output_name:
            target = Path(output_dir) / output_name
            if result.local_video_path:
                Path(target).write_bytes(Path(result.local_video_path).read_bytes())
            result.local_video_path = str(target)
        return {
            "localPath": result.local_video_path,
            "thumbnailPath": result.local_thumbnail_path,
        }

    async def download_result(self, provider_job_id: str, output_dir: str, output_name: str) -> Dict[str, Any]:
        """Compatibility signature expected by legacy run loop in app.py."""
        return await self.download_result_legacy(provider_job_id, output_dir, output_name)
