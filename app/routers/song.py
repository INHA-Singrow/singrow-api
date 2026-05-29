from fastapi import APIRouter, File, Query, UploadFile

from app.core.exceptions import not_found
from app.deps import CurrentUser, DbSession
from app.schemas.song import (
    LastPracticeResponse,
    Pagination,
    SongDetailResponse,
    SongListResponse,
    SongPublic,
    SongRecommendationItem,
    SongRecommendResponse,
)
from app.services import song_service

router = APIRouter(prefix="/songs", tags=["songs"])


@router.get("", response_model=SongListResponse, summary="노래 목록 / 검색")
def list_songs(
    db: DbSession,
    q: str | None = Query(None, description="제목/아티스트 부분일치"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> SongListResponse:
    items, total = song_service.search_songs(db, q=q, page=page, size=size)
    return SongListResponse(
        items=[SongPublic.model_validate(s) for s in items],
        pagination=Pagination(
            page=page,
            size=size,
            total=total,
            has_next=page * size < total,
        ),
    )


@router.get(
    "/last-practice",
    response_model=LastPracticeResponse,
    summary="현재 사용자의 마지막 연습곡",
)
def last_practice(db: DbSession, current_user: CurrentUser) -> LastPracticeResponse:
    song, challenge_id = song_service.get_last_practice_song(db, current_user)
    return LastPracticeResponse(
        song=SongPublic.model_validate(song) if song else None,
        last_challenge_id=challenge_id,
    )


@router.post(
    "/recommend",
    response_model=SongRecommendResponse,
    summary="음성 기반 노래 추천 (현재 stub — 음원 분석 미연결)",
)
async def recommend(
    db: DbSession,
    voice_file: UploadFile = File(...),
) -> SongRecommendResponse:
    # 분석 엔진 미연결 — 파일을 일단 받기만 하고 폐기.
    # 분석 엔진 통합(Step 7) 후 MFCC fingerprint 매칭으로 교체.
    _ = await voice_file.read()
    await voice_file.close()

    items = song_service.recommend_stub(db, limit=5)
    return SongRecommendResponse(
        items=[
            SongRecommendationItem(
                song=SongPublic.model_validate(song),
                score=max(0.0, round(0.82 - (index * 0.03), 2)),
                reason="업로드한 음성과 곡의 음역/난이도 특성이 유사하여 추천되었습니다.",
                match_reason="voice_stub_match",
                pitch_range_match="unknown",
                difficulty_match=song.genre or "legacy",
                analysis_status="stub",
            )
            for index, song in enumerate(items)
        ],
        method="stub",
    )


@router.get("/{song_id}", response_model=SongDetailResponse, summary="노래 상세")
def song_detail(song_id: int, db: DbSession) -> SongDetailResponse:
    song = song_service.get_song(db, song_id)
    if song is None:
        raise not_found(f"Song {song_id} not found")
    return SongDetailResponse.model_validate(song)
