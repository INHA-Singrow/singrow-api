from fastapi import APIRouter, File, Path, Query, UploadFile

from app.core.exceptions import not_found
from app.deps import CurrentUser, DbSession
from app.schemas.song import (
    ContinuePracticeItem,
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


@router.get("", response_model=SongListResponse, summary="노래 목록 조회 / 키워드 검색")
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
    summary="이어 연습할 곡 목록 조회",
)
def last_practice(db: DbSession, current_user: CurrentUser) -> LastPracticeResponse:
    return LastPracticeResponse(
        items=[
            ContinuePracticeItem(**item)
            for item in song_service.list_continue_practice_songs(
                db, current_user, limit=5
            )
        ],
    )


@router.post(
    "/recommend",
    response_model=SongRecommendResponse,
    summary="목소리 기반 노래 5곡 추천 (음성파일 업로드)",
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
                id=song.id,
                title=song.title,
                artist=song.artist,
                cover_image_url=song.cover_image_url,
                rank=rank,
            )
            for rank, song in enumerate(items, start=1)
        ],
    )


@router.get("/{songId}", response_model=SongDetailResponse, summary="노래 상세 정보 조회")
def song_detail(
    db: DbSession,
    song_id: int = Path(..., alias="songId"),
) -> SongDetailResponse:
    song = song_service.get_song(db, song_id)
    if song is None:
        raise not_found(f"Song {song_id} not found")
    return SongDetailResponse.model_validate(song)
