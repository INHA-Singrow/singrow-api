from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.song import PAGINATION_EXAMPLE, Pagination

HistoryStatusLiteral = Literal["all", "attempting", "mastered"]
HistorySortLiteral = Literal["recent", "best"]

SONG_HISTORY_ITEM_EXAMPLE = {
    "id": 1,
    "title": "노래 제목",
    "artist": "가수명",
    "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
    "recent_score": 82,
}

FEEDBACK_HISTORY_ITEM_EXAMPLE = {
    "challenge_id": 123,
    "attempt_no": 1,
    "scores": {
        "pitch": 85,
        "rhythm": 77,
        "breath": 70,
        "total": 82,
    },
    "isBestChallenge": True,
}

SCORE_POINT_EXAMPLE = {
    "attempt_no": 1,
    "total": 82,
}


class SongHistoryItem(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": SONG_HISTORY_ITEM_EXAMPLE}
    )

    id: int
    title: str
    artist: str
    cover_image_url: str | None = None
    recent_score: float | None = None


class SongHistoryListResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "items": [SONG_HISTORY_ITEM_EXAMPLE],
                "pagination": PAGINATION_EXAMPLE,
            }
        }
    )

    items: list[SongHistoryItem]
    pagination: Pagination


class FeedbackHistoryScores(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "pitch": 85,
                "rhythm": 77,
                "breath": 70,
                "total": 82,
            }
        }
    )

    pitch: float
    rhythm: float
    breath: float
    total: float


class FeedbackHistoryItem(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={"example": FEEDBACK_HISTORY_ITEM_EXAMPLE},
    )

    challenge_id: int
    attempt_no: int
    scores: FeedbackHistoryScores
    is_best_challenge: bool = Field(alias="isBestChallenge")


class FeedbackHistoryResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "items": [FEEDBACK_HISTORY_ITEM_EXAMPLE],
                "pagination": PAGINATION_EXAMPLE,
            }
        }
    )

    items: list[FeedbackHistoryItem]
    pagination: Pagination


class ScorePoint(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": SCORE_POINT_EXAMPLE})

    attempt_no: int
    total: float


class ScoreSeriesResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "song_id": 1,
                "items": [
                    {"attempt_no": 1, "total": 72},
                    {"attempt_no": 2, "total": 82},
                ],
            }
        }
    )

    song_id: int
    items: list[ScorePoint]
