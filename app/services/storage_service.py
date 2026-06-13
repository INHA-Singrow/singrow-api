import mimetypes
import uuid
from pathlib import Path

import boto3

from app.config import get_settings


def _local_root() -> Path:
    root = Path(get_settings().local_storage_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_upload_bytes(data: bytes, *, ext: str, prefix: str = "challenges") -> str:
    settings = get_settings()
    if settings.storage_mode != "local":
        # S3 mode still keeps local upload as the analysis input path in this flow.
        raise RuntimeError(f"storage_mode={settings.storage_mode} not implemented")
    safe_ext = ext if ext.startswith(".") else f".{ext}"
    key = f"{prefix}/{uuid.uuid4().hex}{safe_ext}"
    target = _local_root() / key
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return key


def delete(key: str) -> None:
    if get_settings().storage_mode != "local":
        return
    target = _local_root() / key
    if target.exists():
        target.unlink()


def read_bytes(key: str) -> bytes:
    target = _local_root() / key
    return target.read_bytes()


def local_path(key: str) -> Path:
    """Return the local filesystem path for a stored key."""
    if get_settings().storage_mode != "local":
        raise NotImplementedError("S3 path resolution not implemented")
    return _local_root() / key


def _s3_client():
    settings = get_settings()
    return boto3.client("s3", region_name=settings.aws_region)


def upload_to_s3(local_path: str, key: str, content_type: str | None = None) -> None:
    settings = get_settings()
    if not getattr(settings, "s3_upload_bucket", None):
        return

    if not content_type:
        content_type = mimetypes.guess_type(local_path)[0] or "audio/wav"

    _s3_client().upload_file(
        local_path,
        settings.s3_upload_bucket,
        key,
        ExtraArgs={"ContentType": content_type},
    )


def generate_presigned_audio_url(key: str) -> str | None:
    settings = get_settings()
    if not key or not getattr(settings, "s3_upload_bucket", None):
        return None

    client = _s3_client()
    client.head_object(
        Bucket=settings.s3_upload_bucket,
        Key=key,
    )

    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_upload_bucket, "Key": key},
        ExpiresIn=settings.voice_file_url_expires_sec,
        HttpMethod="GET",
    )
