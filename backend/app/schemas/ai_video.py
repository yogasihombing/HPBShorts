from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel

AiVideoJobStatus = Literal["queued", "processing", "completed", "failed"]
AiVideoStyle = Literal["cinematic", "realistic", "animation", "product_promo", "social_media"]
AiVideoAspectRatio = Literal["9:16", "16:9", "1:1"]
AiVideoResolution = Literal["720p", "1080p"]
AiVideoErrorCode = Literal[
    "invalid_prompt",
    "provider_timeout",
    "quota_exceeded",
    "safety_rejected",
    "unsupported_parameter",
    "provider_network_error",
    "provider_unknown_error",
    "insufficient_credit",
    "daily_limit_exceeded",
    "storage_error",
    "config_error",
    "provider_config_error",
    "retry_not_allowed",
    "retry_limit_exceeded",
    "invalid_state",
    "not_found",
    "cancelled",
]


class AiVideoGenerateRequest(BaseModel):
    prompt: str
    style: AiVideoStyle = "cinematic"
    aspectRatio: AiVideoAspectRatio = "9:16"
    duration: Literal[5, 8, 10] = 5
    resolution: AiVideoResolution = "720p"
    withAudio: bool = True


class AiVideoRetryRequest(BaseModel):
    jobId: str


class AiVideoWebhookRequest(BaseModel):
    event: Optional[str] = None
    data: Optional[Dict[str, Any]] = None


class AiVideoErrorResponse(BaseModel):
    errorCode: str
    message: str
    details: Optional[Dict[str, Any]] = None
    detail: str


class AiVideoGenerateResponse(BaseModel):
    jobId: str
    status: Literal["queued"]


class AiVideoStatusResponse(BaseModel):
    jobId: Optional[str] = None
    status: str
    progress: int = 0
    videoUrl: Optional[str] = None
    thumbnailUrl: Optional[str] = None
    errorMessage: Optional[str] = None
    errorCode: Optional[str] = None
    retryCount: int = 0
    createdAt: Optional[str] = None
    completedAt: Optional[str] = None
    prompt: Optional[str] = None


class AiVideoHistoryItem(AiVideoStatusResponse):
    pass


class AiVideoHistoryResponse(BaseModel):
    jobs: List[AiVideoHistoryItem]


class AiVideoUsageResponse(BaseModel):
    dailyLimit: int
    usedToday: int
    remainingToday: int
    creditBalance: int
    requireCredit: bool


class AiVideoRetryResponse(AiVideoGenerateResponse):
    pass


class AdminAiVideoJobItem(AiVideoStatusResponse):
    pass


class AdminAiVideoJobDetail(AiVideoStatusResponse):
    pass


class AdminAiVideoJobsResponse(BaseModel):
    jobs: List[AdminAiVideoJobItem]
    total: int
    summary: List[Dict[str, Any]]


class AdminAiVideoActionResponse(BaseModel):
    jobId: str
    status: str


class AdminAiVideoCleanupResponse(BaseModel):
    scanned: int
    removed: int


class AiVideoWebhookResponse(BaseModel):
    ok: bool
    received: bool
    event: Optional[str] = None
