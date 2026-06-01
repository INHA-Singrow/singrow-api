from pydantic import BaseModel, ConfigDict, Field

SONG_EXAMPLE = {
    "id": 1,
    "title": "노래 제목",
    "artist": "가수명",
    "youtube_video_id": "AXx3pu6YQmQ",
    "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
}

PAGINATION_EXAMPLE = {
    "page": 1,
    "size": 20,
    "total": 301,
    "has_next": True,
}


class SongSectionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
        examples=["AXx3pu6YQmQ"],
    )
    cover_image_url: str | None = Field(
        None,
        description="노래 카드/상세 화면에 사용할 커버 이미지 URL. 값이 없으면 null.",
        examples=["https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg"],
    )


class SongDetailResponse(SongPublic):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={"example": SONG_EXAMPLE},
    )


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
        json_schema_extra={
            "example": {
                "song": SONG_EXAMPLE,
                "score": 0.82,
                "reason": "업로드한 음성과 곡의 음역/난이도 특성이 유사하여 추천되었습니다.",
                "match_reason": "voice_stub_match",
                "pitch_range_match": "unknown",
                "difficulty_match": "legacy",
                "analysis_status": "stub",
            }
        }
    )

    song: SongPublic
    score: float = Field(..., ge=0, le=1, description="추천 매칭 점수. 현재 stub 값.")
    reason: str = Field(..., description="프론트에 표시할 추천 이유.")
    match_reason: str = Field(..., description="추천 근거를 식별하는 내부 코드.")
    pitch_range_match: str = Field(..., description="음역대 매칭 상태.")
    difficulty_match: str = Field(..., description="난이도 매칭 상태.")
    analysis_status: str = Field(..., description="추천 분석 상태. 실제 분석 미연결 시 stub.")


class SongRecommendResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "items": [
                    {
                        "song": SONG_EXAMPLE,
                        "score": 0.82,
                        "reason": "업로드한 음성과 곡의 음역/난이도 특성이 유사하여 추천되었습니다.",
                        "match_reason": "voice_stub_match",
                        "pitch_range_match": "unknown",
                        "difficulty_match": "legacy",
                        "analysis_status": "stub",
                    }
                ],
                "method": "stub",
            }
        }
    )

    items: list[SongRecommendationItem]
    method: str = Field(..., description="추천 알고리즘 식별자. 현재는 stub.")


class LastPracticeResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "song": SONG_EXAMPLE,
                "last_challenge_id": 10,
            }
        }
    )

    song: SongPublic | None = None
    last_challenge_id: int | None = None
