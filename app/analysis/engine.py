"""분석 엔진 모드 라우터.

settings.analysis_engine_mode 값에 따라 stub / local 어댑터로 분기한다.
celery 모드는 Phase 2 별도 PR (큐 분리) 에서 구현.
"""

import logging
from pathlib import Path

from app.analysis import local_engine, stub
from app.analysis.result import AnalysisError, AnalysisResult
from app.config import get_settings


logger = logging.getLogger(__name__)


def _resolve_audio_path(audio_storage_key: str) -> str:
    """storage_service 로컬 키 → 실제 파일 경로 (절대경로)."""
    from app.services import storage_service

    return str(storage_service.local_path(audio_storage_key).resolve())


def _resolve_guide_npz_path(song_id: int) -> str:
    """song_id 에 매핑되는 가이드 npz 경로.

    Phase 1 임시 매핑: f"{guide_npz_dir}/{song_id}.npz"
    Song.guide_npz_key 컬럼 도입 후 (PR 7-2e) 그쪽으로 교체.
    """
    settings = get_settings()
    return str((Path(settings.guide_npz_dir) / f"{song_id}.npz").resolve())


def run(
    *,
    song_id: int,
    attempt_no: int,
    mode: str,
    audio_storage_key: str | None = None,
    demo_mode: bool = False,
) -> AnalysisResult:
    """challenge_service 가 호출하는 단일 진입점.

    - analysis_engine_mode=stub: 결정적 가짜 결과 (기존 동작)
    - analysis_engine_mode=local: vendor `final_match_engine` 호출 (audio_storage_key 필수)
    - analysis_engine_mode=celery: 미구현. RuntimeError.
    """
    settings = get_settings()
    engine_mode = settings.analysis_engine_mode

    if engine_mode == "stub":
        return stub.run(song_id=song_id, attempt_no=attempt_no, mode=mode)

    if engine_mode == "local":
        if not audio_storage_key:
            raise AnalysisError(
                code="missing_audio",
                message="audio_storage_key is required for local analysis mode",
            )
        audio_path = _resolve_audio_path(audio_storage_key)
        guide_path = _resolve_guide_npz_path(song_id)
        return local_engine.run_analysis(
            audio_path=audio_path,
            guide_npz_path=guide_path,
            mode="demo" if demo_mode else "normal",
        )

    raise RuntimeError(f"analysis_engine_mode={engine_mode} not implemented")
