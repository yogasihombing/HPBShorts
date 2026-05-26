from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Protocol


@dataclass
class StorageResult:
    url: Optional[str]
    storage_key: Optional[str]
    local_path: Optional[str] = None
    content_type: Optional[str] = None

    # Keep compatibility with existing app.py code that uses dict-like `.get(...)`.
    def get(self, key: str, default: Any = None) -> Any:
        return self.to_dict().get(key, default)

    def __getitem__(self, key: str) -> Any:
        return self.to_dict()[key]

    def to_dict(self) -> Dict[str, Optional[str]]:
        return {
            "url": self.url,
            "storage_key": self.storage_key,
            "local_path": self.local_path,
            "content_type": self.content_type,
        }


class AiVideoStorage(Protocol):
    def save_video(self, local_path: str, job_id: str) -> StorageResult:
        ...

    def save_thumbnail(self, local_path: str, job_id: str) -> Optional[StorageResult]:
        ...

    def get_signed_url(self, storage_key: str) -> Optional[str]:
        ...

    def delete(self, storage_key: str) -> bool:
        ...

    def health_check(self) -> Dict[str, Any]:
        ...


__all__ = ["AiVideoStorage", "StorageResult", "Path"]
