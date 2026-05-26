from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from .base import StorageResult
from ..core.config import settings


class LocalStorageProvider:
    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = Path(output_dir or settings.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save_video(self, local_path: str, job_id: str) -> StorageResult:
        filename = Path(local_path).name
        storage_key = f"ai_video_{job_id}/{filename}"
        return StorageResult(
            url=f"/videos/{storage_key}",
            storage_key=storage_key,
            local_path=str(Path(local_path)),
            content_type="video/mp4",
        )

    def save_thumbnail(self, local_path: str, job_id: str) -> Optional[StorageResult]:
        if not local_path:
            return StorageResult(url=None, storage_key=None)
        filename = Path(local_path).name
        storage_key = f"ai_video_{job_id}/{filename}"
        return StorageResult(
            url=f"/videos/{storage_key}",
            storage_key=storage_key,
            local_path=str(Path(local_path)),
            content_type="image/jpeg",
        )

    def get_signed_url(self, storage_key: str) -> Optional[str]:
        return f"/videos/{storage_key}" if storage_key else None

    def delete(self, storage_key: str) -> bool:
        if not storage_key:
            return False
        target = self.output_dir / Path(storage_key).name
        try:
            if target.exists():
                target.unlink()
                return True
            return False
        except Exception:
            return False

    def health_check(self) -> Dict[str, Any]:
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            writable = self.output_dir.is_dir()
            return {"status": "ok" if writable else "error", "outputDir": str(self.output_dir), "writable": writable}
        except Exception:
            return {"status": "error", "outputDir": str(self.output_dir), "writable": False}
