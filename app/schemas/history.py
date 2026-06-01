from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.challenge import FeedbackScores
from app.schemas.song import Pagination

HistoryStatusLiteral = Literal["all", "attempting", "mastered"]
HistorySortLiteral = Literal["recent", "best"]


class SongHistoryItem(BaseModel):
    id: int
    title: str
    artist: str
    youtube_video_id: str | None = None
    cover_image_url: str | None = None
    recent_score: float | None = None


class SongHistoryListResponse(BaseModel):
    items: list[SongHistoryItem]
    pagination: Pagination


class FeedbackHistoryItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    challenge_id: int
    attempt_no: int
    scores: FeedbackScores
    is_best_challenge: bool = Field(alias="isBestChallenge")


class FeedbackHistoryResponse(BaseModel):
    items: list[FeedbackHistoryItem]
    pagination: Pagination


class ScorePoint(BaseModel):
    attempt_no: int
    total: float


class ScoreSeriesResponse(BaseModel):
    song_id: int
    items: list[ScorePoint]
