from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class RequesterIdentity:
    user_id: Optional[str]
    requester_key: str
    ip_hash: Optional[str] = None
    source: str = "ip_ua_hash"

    def as_dict(self) -> Dict[str, Optional[str]]:
        return {
            "user_id": self.user_id,
            "requester_key": self.requester_key,
            "ip_hash": self.ip_hash,
            "source": self.source,
        }


def get_requester_identity(request: Any) -> Dict[str, Optional[str]]:
    user_id = ""
    headers = getattr(request, "headers", {}) or {}
    if hasattr(headers, "get"):
        user_id = str(headers.get("X-User-Id", "") or "").strip()

    client = getattr(request, "client", None)
    ip = str(getattr(client, "host", "unknown") or "unknown").strip()
    ua = str(headers.get("User-Agent", "") if hasattr(headers, "get") else "").strip()

    source = "x_user_id" if user_id else "ip_ua_hash"
    digest = hashlib.sha256(f"{ip}|{ua}".encode("utf-8")).hexdigest()
    requester_key = user_id or digest[:40]

    identity = RequesterIdentity(
        user_id=(user_id or None),
        requester_key=requester_key,
        ip_hash=digest[:16],
        source=source,
    )
    return identity.as_dict()
