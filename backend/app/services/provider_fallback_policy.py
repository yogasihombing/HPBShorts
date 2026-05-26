from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Callable, Dict, List, Optional


DEFAULT_TIMEOUT_SEC = 30
SUPPORTED_PROVIDERS = {"gemini", "openai", "qwen"}


@dataclass(frozen=True)
class ProviderFallbackConfig:
    primary: Optional[str]
    fallbacks: List[str]
    timeout_sec: int
    use_legacy_behavior: bool


class ProviderFallbackExhaustedError(RuntimeError):
    def __init__(self, message: str, attempts: List[Dict[str, Any]]):
        super().__init__(message)
        self.attempts = attempts


def _normalize_provider(value: Any) -> Optional[str]:
    name = str(value or "").strip().lower()
    if name in SUPPORTED_PROVIDERS:
        return name
    return None


def _parse_timeout(raw: Any, fallback: int = DEFAULT_TIMEOUT_SEC) -> int:
    try:
        val = int(str(raw).strip())
    except Exception:
        return int(fallback)
    if val <= 0:
        return int(fallback)
    return val


def resolve_provider_fallback_config(env: Dict[str, Any], legacy_provider: str) -> ProviderFallbackConfig:
    raw_primary = env.get("CLIP_PROVIDER_PRIMARY")
    raw_fallbacks = str(env.get("CLIP_PROVIDER_FALLBACKS", "") or "").strip()
    raw_timeout = env.get("CLIP_PROVIDER_TIMEOUT_SEC")

    # Backward compatible mode when no new env is configured.
    if not raw_primary and not raw_fallbacks and not raw_timeout:
        return ProviderFallbackConfig(
            primary=None,
            fallbacks=[],
            timeout_sec=DEFAULT_TIMEOUT_SEC,
            use_legacy_behavior=True,
        )

    primary = _normalize_provider(raw_primary) or _normalize_provider(legacy_provider) or "gemini"
    timeout_sec = _parse_timeout(raw_timeout, fallback=DEFAULT_TIMEOUT_SEC)

    seen = {primary}
    fallbacks: List[str] = []
    for item in raw_fallbacks.split(","):
        p = _normalize_provider(item)
        if not p or p in seen:
            continue
        seen.add(p)
        fallbacks.append(p)

    return ProviderFallbackConfig(
        primary=primary,
        fallbacks=fallbacks,
        timeout_sec=timeout_sec,
        use_legacy_behavior=False,
    )


def build_provider_chain(cfg: ProviderFallbackConfig, legacy_provider: str) -> List[str]:
    if cfg.use_legacy_behavior:
        base = _normalize_provider(legacy_provider) or "gemini"
        return [base]
    chain = [cfg.primary or (_normalize_provider(legacy_provider) or "gemini")]
    for p in cfg.fallbacks:
        if p not in chain:
            chain.append(p)
    return chain


def classify_provider_error(exc: Exception) -> Dict[str, Any]:
    text = str(exc or "").lower()
    status_code = getattr(exc, "status_code", None)

    if isinstance(exc, TimeoutError):
        return {"retryable": True, "reason": "timeout", "error_type": "timeout"}

    if status_code in (401, 403) or "unauthorized" in text or "forbidden" in text or "invalid api key" in text:
        return {"retryable": False, "reason": "auth_error", "error_type": "auth_error"}

    if status_code == 400 or "bad request" in text or "invalid prompt" in text:
        return {"retryable": False, "reason": "bad_request", "error_type": "bad_request"}

    if status_code == 429 or "rate limit" in text or "quota" in text:
        return {"retryable": True, "reason": "rate_limited", "error_type": "rate_limited"}

    if isinstance(status_code, int) and 500 <= status_code <= 599:
        return {"retryable": True, "reason": "server_error", "error_type": "server_error"}

    if "timeout" in text or "temporarily unavailable" in text or "service unavailable" in text:
        return {"retryable": True, "reason": "temporary_unavailable", "error_type": "temporary_unavailable"}

    # Conservative default: unknown errors are retryable for multi-provider resilience.
    return {"retryable": True, "reason": "unknown_error", "error_type": "unknown_error"}


def run_provider_with_fallback(
    provider_chain: List[str],
    timeout_sec: int,
    invoke_provider: Callable[[str], Any],
) -> Dict[str, Any]:
    attempts: List[Dict[str, Any]] = []
    final_exc: Optional[Exception] = None

    for idx, provider in enumerate(provider_chain):
        start = perf_counter()
        try:
            with ThreadPoolExecutor(max_workers=1) as ex:
                future = ex.submit(invoke_provider, provider)
                result = future.result(timeout=timeout_sec)
            duration_ms = int((perf_counter() - start) * 1000)
            attempts.append(
                {
                    "provider": provider,
                    "status": "success",
                    "reason": "ok",
                    "error_type": None,
                    "duration_ms": duration_ms,
                }
            )
            return {
                "result": result,
                "attempts": attempts,
                "provider_used": provider,
                "fallback_reason": attempts[0]["reason"] if idx > 0 else None,
            }
        except FutureTimeoutError:
            duration_ms = int((perf_counter() - start) * 1000)
            err = TimeoutError(f"Provider {provider} timed out after {timeout_sec}s")
            final_exc = err
            meta = classify_provider_error(err)
            attempts.append(
                {
                    "provider": provider,
                    "status": "failed",
                    "reason": meta["reason"],
                    "error_type": meta["error_type"],
                    "duration_ms": duration_ms,
                }
            )
            if not meta["retryable"] or idx == len(provider_chain) - 1:
                break
        except Exception as exc:
            duration_ms = int((perf_counter() - start) * 1000)
            final_exc = exc
            meta = classify_provider_error(exc)
            attempts.append(
                {
                    "provider": provider,
                    "status": "failed",
                    "reason": meta["reason"],
                    "error_type": meta["error_type"],
                    "duration_ms": duration_ms,
                }
            )
            if not meta["retryable"] or idx == len(provider_chain) - 1:
                break

    summary = ", ".join(f"{a['provider']}:{a['reason']}" for a in attempts) or "no_attempts"
    message = f"All clip providers failed ({summary})"
    if final_exc:
        message = f"{message}. Last error: {final_exc}"
    raise ProviderFallbackExhaustedError(message=message, attempts=attempts)

