import logging

from fastapi import APIRouter, Path, Query, Request

from app.config import get_settings
from app.core.exceptions import not_found
from app.deps import CurrentUser, DbSession
from app.schemas.history import (
    FeedbackHistoryScores,
    FeedbackHistoryItem,
    FeedbackHistoryResponse,
    HistorySortLiteral,
    HistoryStatusLiteral,
    ScorePoint,
    ScoreSeriesResponse,
    SongHistoryItem,
    SongHistoryListResponse,
)
from app.services import history_service, song_service, storage_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/history", tags=["history"])


def _audio_url(
    request: Request,
    challenge_id: int,
    audio_storage_key: str | None = None,
) -> str | None:
    if not audio_storage_key:
        return None

    try:
        presigned = storage_service.generate_presigned_audio_url(audio_storage_key)
        if presigned:
            return presigned
    except Exception:
        logger.exception(
            "Failed to generate presigned audio URL for challenge=%s",
            challenge_id,
        )
        return None

    settings = get_settings()
    base_url = getattr(settings, "public_base_url", None)
    if base_url:
        return f"{base_url.rstrip('/')}/api/v1/challenges/{challenge_id}/audio"

    return str(request.url_for("get_challenge_audio", challengeId=str(challenge_id)))


@router.get(
    "/songs",
    response_model=SongHistoryListResponse,
    summary="도전 노래 목록 조회 (완창/도전중 필터)",
)
def list_song_history(
    db: DbSession,
    current_user: CurrentUser,
    status: HistoryStatusLiteral = Query(
        "all",
        description=(
            "필터: all=전체, attempting=도전중, "
            "mastered=해당 곡 최고 점수 90.0점 이상"
        ),
    ),
    sort: HistorySortLiteral = Query("recent"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> SongHistoryListResponse:
    rows, _total = history_service.list_user_song_history(
        db, current_user, status=status, sort=sort, page=page, size=size
    )
    items = [
        SongHistoryItem(
            id=row["id"],
            title=row["title"],
            artist=row["artist"],
            cover_image_url=row["cover_image_url"],
            practice_date=row["practice_date"],
            recent_score=row["recent_score"],
            best_score=row["best_score"],
        )
        for row in rows
    ]
    return SongHistoryListResponse(items=items)


@router.get(
    "/songs/{songId}/feedbacks",
    response_model=FeedbackHistoryResponse,
    summary="노래별 도전 피드백 목록 조회 (피드백 탭)",
)
def list_feedback_history(
    db: DbSession,
    current_user: CurrentUser,
    request: Request,
    song_id: int = Path(..., alias="songId"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> FeedbackHistoryResponse:
    if song_service.get_song(db, song_id) is None:
        raise not_found(f"Song {song_id} not found")

    rows, _total = history_service.list_feedback_history(
        db, current_user, song_id, page=page, size=size
    )
    items = [
        FeedbackHistoryItem(
            challenge_id=row["challenge_id"],
            attempt_no=row["attempt_no"],
            practice_date=row["practice_date"],
            scores=FeedbackHistoryScores(**row["scores"]),
            is_best_challenge=row["is_best_challenge"],
            voice_file_url=_audio_url(
                request,
                row["challenge_id"],
                row.get("audio_storage_key"),
            ),
        )
        for row in rows
    ]
    return FeedbackHistoryResponse(items=items)


@router.get(
    "/songs/{songId}/scores",
    response_model=ScoreSeriesResponse,
    summary="노래별 점수 추이 조회 (그래프 탭)",
)
def get_score_series(
    db: DbSession,
    current_user: CurrentUser,
    song_id: int = Path(..., alias="songId"),
    limit: int = Query(20, ge=1, le=100),
) -> ScoreSeriesResponse:
    if song_service.get_song(db, song_id) is None:
        raise not_found(f"Song {song_id} not found")

    rows = history_service.get_score_series(
        db, current_user, song_id, limit=limit
    )
    return ScoreSeriesResponse(items=[ScorePoint(**row) for row in rows])
