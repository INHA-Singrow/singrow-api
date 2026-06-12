from fastapi import UploadFile

from app.core.exceptions import bad_request

try:
    import magic
except ImportError:
    magic = None

ALLOWED_EXTS = {".mp3", ".m4a", ".wav"}
ALLOWED_MIME_PREFIXES = ("audio/",)
# m4a 컨테이너가 video/mp4로 잡힐 수 있으므로 예외 허용
ALLOWED_MIME_EXTRAS = {"video/mp4", "video/x-m4v"}
MAX_BYTES = 30 * 1024 * 1024  # 30MB


def _detect_mime(data: bytes, fallback_mime: str | None = None) -> str:
    if magic is None:
        return fallback_mime or "application/octet-stream"

    try:
        return magic.from_buffer(data[:8192], mime=True)
    except Exception:
        return fallback_mime or "application/octet-stream"


def _match_ext(filename: str) -> str:
    name = filename.lower()
    for ext in ALLOWED_EXTS:
        if name.endswith(ext):
            return ext
    return ""


def validate_audio_upload(file: UploadFile, data: bytes) -> tuple[str, str]:
    if not data:
        raise bad_request("Empty audio file")
    if len(data) > MAX_BYTES:
        raise bad_request(f"File too large (max {MAX_BYTES // (1024 * 1024)}MB)")

    ext = _match_ext(file.filename or "")
    if not ext:
        raise bad_request(
            f"Unsupported file extension. Allowed: {sorted(ALLOWED_EXTS)}"
        )

    detected = _detect_mime(data, file.content_type)
    if any(detected.startswith(p) for p in ALLOWED_MIME_PREFIXES):
        return ext, detected
    if ext == ".m4a" and detected in ALLOWED_MIME_EXTRAS:
        return ext, detected
    raise bad_request(f"File content is not audio (detected: {detected})")
