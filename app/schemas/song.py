from pydantic import BaseModel, ConfigDict, Field


class SongSectionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    start_time_sec: float
    end_time_sec: float
    label: str


class SongPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    artist: str
    youtube_url: str
    duration_sec: int
    genre: str | None = None


class SongDetailResponse(SongPublic):
    sections: list[SongSectionPublic] = []


class Pagination(BaseModel):
    page: int = Field(..., ge=1)
    size: int = Field(..., ge=1)
    total: int = Field(..., ge=0)
    has_next: bool


class SongListResponse(BaseModel):
    items: list[SongPublic]
    pagination: Pagination


class SongRecommendResponse(BaseModel):
    items: list[SongPublic]
    method: str = Field(..., description="추천 알고리즘 식별자. 현재는 stub.")


class LastPracticeResponse(BaseModel):
    song: SongPublic | None = None
    last_challenge_id: int | None = None
