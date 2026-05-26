from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, Optional

from ..core.config import get_settings
from ..db.ai_video_repo import AiVideoRepository
from ..db.session import resolve_ai_video_db_path


@dataclass
class AiVideoCreditService:
    def _repo(self) -> AiVideoRepository:
        return AiVideoRepository(db_path=resolve_ai_video_db_path())

    def _requester_key(self, requester_identity: Dict[str, Any]) -> str:
        return str((requester_identity or {}).get("requester_key") or "")

    def estimate_cost(self, duration: int, resolution: str, with_audio: bool) -> int:
        settings = get_settings()
        base = settings.ai_video_cost_5s
        if int(duration) == 8:
            base = settings.ai_video_cost_8s
        elif int(duration) == 10:
            base = settings.ai_video_cost_10s
        if str(resolution) == "1080p":
            base *= max(1, int(settings.ai_video_cost_1080p_multiplier))
        if bool(with_audio):
            base += max(0, int(settings.ai_video_with_audio_extra))
        return max(1, int(base))

    def ensure_wallet(self, requester_identity: Dict[str, Any]) -> Dict[str, Any]:
        return self._repo().get_or_create_wallet(requester_key=self._requester_key(requester_identity))

    def get_balance(self, requester_identity: Dict[str, Any]) -> Dict[str, Any]:
        key = self._requester_key(requester_identity)
        bal = self._repo().get_credit_balance(requester_key=key)
        return {"requester_key": key, "balance": int(bal)}

    def check_sufficient_credit(self, requester_identity: Dict[str, Any], cost: int) -> bool:
        return int(self.get_balance(requester_identity).get("balance") or 0) >= int(cost)

    def deduct_credit(
        self,
        requester_identity: Dict[str, Any],
        amount: int,
        reason: Optional[str] = None,
        job_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        del reason, job_id
        return self._repo().deduct_credit(requester_key=self._requester_key(requester_identity), amount=int(amount))

    def refund_credit(
        self,
        requester_identity: Dict[str, Any],
        amount: int,
        reason: Optional[str] = None,
        job_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        del reason, job_id
        return self._repo().refund_credit(requester_key=self._requester_key(requester_identity), amount=int(amount))

    def should_refund_for_error(self, error_code: str) -> bool:
        return str(error_code or "") not in {"safety_rejected"}


@lru_cache(maxsize=1)
def get_ai_video_credit_service() -> AiVideoCreditService:
    return AiVideoCreditService()
