from fastapi import APIRouter, Query

from app.core.exceptions import not_found
from app.deps import CurrentUser, DbSession
from app.schemas.challenge import FeedbackScores
from app.schemas.history import (
    FeedbackHistoryItem,
    FeedbackHistoryResponse,
    HistorySortLiteral,
    HistoryStatusLiteral,
    ScorePoint,
    ScoreSeriesResponse,
    SongHistoryItem,
    SongHistoryListResponse,
)
from app.schemas.song import Pagination
from app.services import history_service, song_service

router = APIRouter(prefix="/history", tags=["history"])


@router.get(
    "/songs",
    response_model=SongHistoryListResponse,
    summary="도전한 곡 히스토리 (status/sort/pagination)",
)
def list_song_history(
    db: DbSession,
    current_user: CurrentUser,
    status: HistoryStatusLiteral = Query("all"),
    sort: HistorySortLiteral = Query("recent"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> SongHistoryListResponse:
    rows, total = history_service.list_user_song_history(
        db, current_user, status=status, sort=sort, page=page, size=size
    )
    items = [
        SongHistoryItem(
            id=row["id"],
            title=row["title"],
            artist=row["artist"],
            youtube_video_id=row["youtube_video_id"],
            cover_image_url=row["cover_image_url"],
            recent_score=row["recent_score"],
        )
        for row in rows
    ]
    return SongHistoryListResponse(
        items=items,
        pagination=Pagination(
            page=page,
            size=size,
            total=total,
            has_next=page * size < total,
        ),
    )


@router.get(
    "/songs/{song_id}/feedbacks",
    response_model=FeedbackHistoryResponse,
    summary="해당 곡의 도전별 피드백 이력",
)
def list_feedback_history(
    song_id: int,
    db: DbSession,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> FeedbackHistoryResponse:
    if song_service.get_song(db, song_id) is None:
        raise not_found(f"Song {song_id} not found")

    rows, total = history_service.list_feedback_history(
        db, current_user, song_id, page=page, size=size
    )
    items = [
        FeedbackHistoryItem(
            challenge_id=row["challenge_id"],
            attempt_no=row["attempt_no"],
            scores=FeedbackScores(**row["scores"]),
            is_best_challenge=row["is_best_challenge"],
        )
        for row in rows
    ]
    return FeedbackHistoryResponse(
        items=items,
        pagination=Pagination(
            page=page,
            size=size,
            total=total,
            has_next=page * size < total,
        ),
    )


@router.get(
    "/songs/{song_id}/scores",
    response_model=ScoreSeriesResponse,
    summary="해당 곡의 점수 추이 (그래프용 시계열)",
)
def get_score_series(
    song_id: int,
    db: DbSession,
    current_user: CurrentUser,
    limit: int = Query(20, ge=1, le=100),
) -> ScoreSeriesResponse:
    if song_service.get_song(db, song_id) is None:
        raise not_found(f"Song {song_id} not found")

    rows = history_service.get_score_series(
        db, current_user, song_id, limit=limit
    )
    return ScoreSeriesResponse(
        song_id=song_id,
        items=[ScorePoint(**row) for row in rows],
    )
