from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

HistoryStatusLiteral = Literal["all", "attempting", "mastered"]
HistorySortLiteral = Literal["recent", "best"]

SONG_HISTORY_ITEM_EXAMPLE = {
    "id": 1,
    "title": "노래 제목",
    "artist": "가수명",
    "cover_image_url": "https://img.youtube.com/vi/example/hqdefault.jpg",
    "practice_date": "2026-06-03T02:54:00+09:00",
    "recent_score": 95,
    "best_score": 95,
}

FEEDBACK_HISTORY_ITEM_EXAMPLE = {
    "challenge_id": 123,
    "attempt_no": 1,
    "practice_date": "2026-06-01T21:34:56+09:00",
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
    "practice_date": "2026-06-01T21:34:56+09:00",
    "total": 80.0,
}

SCORE_SERIES_EXAMPLE = {
    "items": [
        {
            "attempt_no": 1,
            "practice_date": "2026-06-01T21:34:56+09:00",
            "total": 80.0,
        },
        {
            "attempt_no": 2,
            "practice_date": "2026-06-02T21:34:56+09:00",
            "total": 86.0,
        },
    ]
}


class SongHistoryItem(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": SONG_HISTORY_ITEM_EXAMPLE}
    )

    id: int
    title: str
    artist: str
    cover_image_url: str | None = None
    practice_date: datetime | None = None
    recent_score: float | None = None
    best_score: float | None = None


class SongHistoryListResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "items": [SONG_HISTORY_ITEM_EXAMPLE],
            }
        }
    )

    items: list[SongHistoryItem]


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
    practice_date: datetime
    scores: FeedbackHistoryScores
    is_best_challenge: bool = Field(alias="isBestChallenge")


class FeedbackHistoryResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "items": [FEEDBACK_HISTORY_ITEM_EXAMPLE],
            }
        }
    )

    items: list[FeedbackHistoryItem]


class ScorePoint(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": SCORE_POINT_EXAMPLE})

    attempt_no: int
    practice_date: datetime
    total: float


class ScoreSeriesResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": SCORE_SERIES_EXAMPLE}
    )

    items: list[ScorePoint]
