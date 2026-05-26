from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Protocol


@dataclass
class AiVideoProviderError(Exception):
    error_code: str
    message: str
    provider_detail: Optional[str] = None
    retryable: bool = False

    def __str__(self) -> str:
        return f"{self.error_code}:{self.message}"


@dataclass
class AiVideoProviderOperation:
    provider: str
    operation_id: str
    status: str
    raw: Optional[Dict[str, Any]] = None


@dataclass
class AiVideoProviderResult:
    status: str
    operation_id: Optional[str] = None
    video_url: Optional[str] = None
    video_bytes_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    local_video_path: Optional[str] = None
    local_thumbnail_path: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    raw: Optional[Dict[str, Any]] = None


@dataclass
class AiVideoProviderRequest:
    request_payload: Dict[str, Any]
    enhanced_prompt: str
    job_id: str


@dataclass
class ProviderHealth:
    provider: str
    status: str
    details: Dict[str, Any] = field(default_factory=dict)


class AiVideoProvider(Protocol):
    async def submit(self, request: AiVideoProviderRequest) -> AiVideoProviderOperation:
        ...

    async def get_status(self, operation_id: str) -> AiVideoProviderResult:
        ...

    async def download_result_new(self, result: AiVideoProviderResult, output_dir: str) -> AiVideoProviderResult:
        ...

    def health_check(self) -> Dict[str, Any]:
        ...

    # Compatibility contract with legacy app.py run loop.
    async def generate_video(self, request_payload: Dict[str, Any], enhanced_prompt: str, job_id: str) -> Dict[str, Any]:
        ...

    async def get_job_status(self, provider_job_id: str) -> Dict[str, Any]:
        ...

    async def download_result(self, provider_job_id: str, output_dir: str, output_name: str) -> Dict[str, Any]:
        ...
