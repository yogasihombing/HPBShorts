from __future__ import annotations

from typing import Any, Dict, Optional

from .base import StorageResult
from ..core.config import settings


class S3CompatibleStorageProvider:
    def __init__(
        self,
        *,
        bucket: Optional[str] = None,
        region: Optional[str] = None,
        endpoint_url: Optional[str] = None,
        access_key_id: Optional[str] = None,
        secret_access_key: Optional[str] = None,
        public_base_url: Optional[str] = None,
        signed_url_expiry: Optional[int] = None,
        client: Any = None,
    ):
        self.bucket = (bucket if bucket is not None else settings.ai_video_storage_bucket).strip()
        self.region = (region if region is not None else settings.ai_video_storage_region).strip()
        self.endpoint_url = (endpoint_url if endpoint_url is not None else settings.ai_video_storage_endpoint_url).strip()
        self.access_key_id = (access_key_id if access_key_id is not None else settings.ai_video_storage_access_key_id).strip()
        self.secret_access_key = (secret_access_key if secret_access_key is not None else settings.ai_video_storage_secret_access_key).strip()
        self.public_base_url = (public_base_url if public_base_url is not None else settings.ai_video_storage_public_base_url).strip().rstrip("/")
        self.signed_url_expiry = int(signed_url_expiry if signed_url_expiry is not None else settings.ai_video_signed_url_expires_seconds)

        if not self.bucket or not self.access_key_id or not self.secret_access_key:
            raise RuntimeError("S3 storage config belum lengkap")

        if client is not None:
            self.client = client
        else:
            try:
                import boto3  # pyright: ignore[reportMissingImports]
            except Exception:
                raise RuntimeError("S3 storage dependency belum terpasang")
            self.client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url or None,
                region_name=self.region or None,
                aws_access_key_id=self.access_key_id,
                aws_secret_access_key=self.secret_access_key,
            )

    def _upload(self, local_path: str, key: str, content_type: str) -> StorageResult:
        self.client.upload_file(local_path, self.bucket, key, ExtraArgs={"ContentType": content_type})
        url = f"{self.public_base_url}/{key}" if self.public_base_url else self.get_signed_url(key)
        return StorageResult(url=url, storage_key=key, local_path=local_path, content_type=content_type)

    def save_video(self, local_path: str, job_id: str) -> StorageResult:
        key = f"ai-video/{job_id}/result.mp4"
        return self._upload(local_path, key, "video/mp4")

    def save_thumbnail(self, local_path: str, job_id: str) -> Optional[StorageResult]:
        if not local_path:
            return StorageResult(url=None, storage_key=None)
        key = f"ai-video/{job_id}/thumbnail.jpg"
        return self._upload(local_path, key, "image/jpeg")

    def get_signed_url(self, storage_key: str) -> Optional[str]:
        if not storage_key:
            return None
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": storage_key},
            ExpiresIn=self.signed_url_expiry,
        )

    def delete(self, storage_key: str) -> bool:
        if not storage_key:
            return False
        self.client.delete_object(Bucket=self.bucket, Key=storage_key)
        return True

    def health_check(self) -> Dict[str, Any]:
        has_config = bool(self.bucket and self.access_key_id and self.secret_access_key)
        return {
            "status": "ok" if has_config else "error",
            "provider": "s3",
            "bucketConfigured": bool(self.bucket),
            "endpointConfigured": bool(self.endpoint_url),
            "publicBaseUrlConfigured": bool(self.public_base_url),
        }
