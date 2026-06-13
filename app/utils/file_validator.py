from pathlib import Path

from fastapi import UploadFile

from app.core.exceptions import bad_request

try:
    import magic
except ImportError:
    magic = None

ALLOWED_EXTS = {".mp3", ".m4a", ".wav"}
ALLOWED_MIME_PREFIXES = ("audio/",)
# m4a containers are sometimes detected as video/mp4.
ALLOWED_MIME_EXTRAS = {"video/mp4", "video/x-m4v", "application/octet-stream"}
MAX_BYTES = 100 * 1024 * 1024  # 100MB


def _detect_mime(data: bytes, fallback_mime: str | None = None) -> str:
    fallback = (fallback_mime or "").strip() or "application/octet-stream"
    if magic is None:
        return fallback

    try:
        detected = magic.from_buffer(data[:8192], mime=True)
    except Exception:
        return fallback
    return (detected or fallback).strip() or fallback


def _match_ext(filename: str | None) -> str:
    suffix = Path((filename or "").strip()).suffix.lower().strip()
    return suffix if suffix in ALLOWED_EXTS else ""


def validate_audio_upload(file: UploadFile, data: bytes) -> tuple[str, str]:
    if not data:
        raise bad_request("Empty audio file")
    if len(data) > MAX_BYTES:
        raise bad_request(f"File too large (max {MAX_BYTES // (1024 * 1024)}MB)")

    ext = _match_ext(file.filename)
    if not ext:
        raise bad_request(
            f"Unsupported file extension. Allowed: {sorted(ALLOWED_EXTS)}"
        )

    detected = _detect_mime(data, file.content_type)
    if any(detected.startswith(prefix) for prefix in ALLOWED_MIME_PREFIXES):
        return ext, detected
    if ext == ".m4a" and detected in ALLOWED_MIME_EXTRAS:
        return ext, detected
    raise bad_request(f"File content is not audio (detected: {detected})")
