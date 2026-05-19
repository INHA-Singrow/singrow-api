from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.challenge import FeedbackScores
from app.schemas.song import Pagination, SongPublic

HistoryStatusLiteral = Literal["all", "attempting", "mastered"]
HistorySortLiteral = Literal["recent", "best"]


class SongHistoryItem(BaseModel):
    song_id: int
    song: SongPublic
    best_score: float | None = None
    last_attempt_at: datetime | None = None
    total_attempts: int
    is_mastered: bool


class SongHistoryListResponse(BaseModel):
    items: list[SongHistoryItem]
    pagination: Pagination


class FeedbackHistoryItem(BaseModel):
    challenge_id: int
    attempt_no: int
    completed_at: datetime | None = None
    scores: FeedbackScores
    summary: str


class FeedbackHistoryResponse(BaseModel):
    items: list[FeedbackHistoryItem]
    pagination: Pagination


class ScorePoint(BaseModel):
    attempt_no: int
    completed_at: datetime | None = None
    pitch: float
    rhythm: float
    breath: float
    total: float


class ScoreSeriesResponse(BaseModel):
    song_id: int
    items: list[ScorePoint]
