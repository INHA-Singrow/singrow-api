import uuid
from pathlib import Path

from app.config import get_settings


def _local_root() -> Path:
    root = Path(get_settings().local_storage_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_upload_bytes(data: bytes, *, ext: str, prefix: str = "challenges") -> str:
    settings = get_settings()
    if settings.storage_mode != "local":
        # S3 모드는 Step 8 (AWS 배포)에서 추가.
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
    """로컬 스토리지에서 키에 해당하는 실제 파일 경로를 반환한다.

    analysis_engine_mode=local 어댑터가 vendor `final_match_engine(audio_path, ...)` 에
    파일 경로를 넘기기 위해 사용한다. S3 모드에서는 사전 다운로드 단계가 별도로 필요하므로
    NotImplementedError 로 명확히 막는다 (Phase 2 이관 시 구현).
    """
    if get_settings().storage_mode != "local":
        raise NotImplementedError("S3 path resolution not implemented")
    return _local_root() / key
