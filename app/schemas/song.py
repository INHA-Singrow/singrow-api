from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

SONG_EXAMPLE = {
    "id": 1,
    "title": "노래 제목",
    "artist": "가수명",
    "youtube_video_id": "dQw4w9WgXcQ",
    "youtube_start_sec": 0,
    "youtube_end_sec": 30,
    "cover_image_url": "https://img.youtube.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
}

RECOMMEND_SONG_EXAMPLE = {
    "id": 1,
    "title": "노래 제목",
    "artist": "가수명",
    "cover_image_url": "https://img.youtube.com/vi/example/hqdefault.jpg",
    "rank": 1,
}

CONTINUE_PRACTICE_ITEM_EXAMPLE = {
    "id": 1,
    "title": "노래 제목",
    "artist": "가수명",
    "cover_image_url": "https://img.youtube.com/vi/example/hqdefault.jpg",
    "practice_date": "2026-06-03T02:54:00+09:00",
    "recent_score": 82,
}

SONG_SECTION_EXAMPLE = {
    "id": 1,
    "start_time_sec": 0.0,
    "end_time_sec": 30.0,
    "label": "verse",
}

PAGINATION_EXAMPLE = {
    "page": 1,
    "size": 20,
    "total": 301,
    "has_next": True,
}


class SongSectionPublic(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={"example": SONG_SECTION_EXAMPLE},
    )

    id: int
    start_time_sec: float
    end_time_sec: float
    label: str


class SongPublic(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={"example": SONG_EXAMPLE},
    )

    id: int
    title: str
    artist: str
    youtube_video_id: str | None = Field(
        None,
        description="YouTube iframe/player URL 구성에 사용할 영상 ID. 추출 실패 시 null.",
        examples=["dQw4w9WgXcQ"],
    )
    youtube_start_sec: int | None = Field(
        None,
        description="YouTube 재생 시작 초. URL에 t/start 파라미터가 없으면 null.",
        examples=[164],
    )
    youtube_end_sec: int | None = Field(
        None,
        description="YouTube 재생 종료 초. URL에 end/end_sec 파라미터가 없으면 null.",
        examples=[184],
    )
    cover_image_url: str | None = Field(
        None,
        description="노래 카드/상세 화면에 사용할 커버 이미지 URL. 값이 없으면 null.",
        examples=["https://img.youtube.com/vi/dQw4w9WgXcQ/hqdefault.jpg"],
    )


class SongDetailResponse(SongPublic):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                **SONG_EXAMPLE,
                "sections": [SONG_SECTION_EXAMPLE],
            }
        },
    )

    sections: list[SongSectionPublic] = Field(default_factory=list)


class Pagination(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": PAGINATION_EXAMPLE})

    page: int = Field(..., ge=1)
    size: int = Field(..., ge=1)
    total: int = Field(..., ge=0)
    has_next: bool


class SongListResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "items": [SONG_EXAMPLE],
                "pagination": PAGINATION_EXAMPLE,
            }
        }
    )

    items: list[SongPublic]
    pagination: Pagination


class SongRecommendationItem(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={"example": RECOMMEND_SONG_EXAMPLE},
    )

    id: int
    title: str
    artist: str
    cover_image_url: str | None = Field(
        None,
        description="추천 카드에 사용할 노래 썸네일 이미지 URL.",
        examples=["https://img.youtube.com/vi/example/hqdefault.jpg"],
    )
    rank: int = Field(..., ge=1, description="추천 순위. 1이 가장 앞에 표시되는 곡.")


class SongRecommendResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "items": [RECOMMEND_SONG_EXAMPLE],
            }
        }
    )

    items: list[SongRecommendationItem]


class ContinuePracticeItem(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={"example": CONTINUE_PRACTICE_ITEM_EXAMPLE},
    )

    id: int
    title: str
    artist: str
    cover_image_url: str | None = None
    practice_date: datetime | None = None
    recent_score: float | None = None


class LastPracticeResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "items": [CONTINUE_PRACTICE_ITEM_EXAMPLE],
            }
        }
    )

    items: list[ContinuePracticeItem]
