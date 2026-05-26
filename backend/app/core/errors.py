from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from fastapi import Request
from fastapi.responses import JSONResponse

ERROR_MESSAGES: Dict[str, str] = {
    "invalid_prompt": "Prompt tidak valid.",
    "provider_timeout": "Video gagal dibuat karena koneksi ke provider bermasalah.",
    "quota_exceeded": "Kuota generate video sedang habis.",
    "safety_rejected": "Prompt ditolak oleh sistem keamanan AI.",
    "unsupported_parameter": "Konfigurasi video belum didukung.",
    "provider_network_error": "Video gagal dibuat karena koneksi ke provider bermasalah.",
    "provider_unknown_error": "Video gagal dibuat. Silakan coba lagi.",
    "insufficient_credit": "Credit Anda tidak cukup untuk membuat video ini.",
    "daily_limit_exceeded": "Batas generate video harian sudah tercapai.",
    "storage_error": "Penyimpanan video sedang bermasalah.",
    "config_error": "Konfigurasi layanan belum lengkap. Hubungi admin.",
    "provider_config_error": "Konfigurasi layanan belum lengkap. Hubungi admin.",
    "cancelled": "Job dibatalkan.",
}

_SENSITIVE_KEYS = {"api_key", "apikey", "secret", "password", "token", "authorization", "access_key", "private_key"}


def get_user_message(error_code: str, fallback: Optional[str] = None) -> str:
    return ERROR_MESSAGES.get(str(error_code or ""), fallback or ERROR_MESSAGES["provider_unknown_error"])


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            key_lower = str(k).lower()
            if any(s in key_lower for s in _SENSITIVE_KEYS):
                out[k] = "***"
            else:
                out[k] = _scrub(v)
        return out
    if isinstance(value, list):
        return [_scrub(v) for v in value]
    if isinstance(value, str):
        if len(value) > 2048:
            return value[:2048]
    return value


def make_error_payload(
    error_code: str,
    message: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    legacy_detail: bool = True,
) -> Dict[str, Any]:
    msg = message or get_user_message(error_code)
    safe_details = _scrub(details) if details is not None else None
    payload: Dict[str, Any] = {
        "errorCode": error_code,
        "message": msg,
        "details": safe_details,
    }
    if legacy_detail:
        payload["detail"] = msg
    return payload


@dataclass
class AppError(Exception):
    error_code: str
    message: str
    status_code: int = 400
    details: Optional[Dict[str, Any]] = None

    def __str__(self) -> str:
        return f"{self.error_code}: {self.message}"


def raise_app_error(error_code: str, status_code: int, message: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
    raise AppError(
        error_code=error_code,
        message=message or get_user_message(error_code),
        status_code=status_code,
        details=details,
    )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    payload = make_error_payload(exc.error_code, exc.message, exc.details, legacy_detail=True)
    return JSONResponse(status_code=exc.status_code, content=payload, headers={"X-Error-Code": exc.error_code})


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    payload = make_error_payload("provider_unknown_error", "Internal server error", None, legacy_detail=True)
    return JSONResponse(status_code=500, content=payload, headers={"X-Error-Code": "provider_unknown_error"})
