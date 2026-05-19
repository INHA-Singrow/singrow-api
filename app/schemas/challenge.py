from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ChallengeStatusLiteral = Literal["PENDING", "PROCESSING", "COMPLETED", "FAILED"]
ChallengeModeLiteral = Literal["upload", "recording"]


class ChallengeCreateResponse(BaseModel):
    challenge_id: int
    status: ChallengeStatusLiteral
    attempt_no: int


class ChallengeStatusResponse(BaseModel):
    challenge_id: int
    status: ChallengeStatusLiteral
    progress_percent: int = Field(..., ge=0, le=100)
    step_message: str | None = None
    fail_reason: str | None = None


class FeedbackScores(BaseModel):
    pitch: float
    rhythm: float
    breath: float
    total: float


class FeedbackTexts(BaseModel):
    summary: str
    pitch: str
    rhythm: str
    breath: str


class ChartPoint(BaseModel):
    t: float
    pitch_diff: float
    rhythm_diff: float
    breath_energy: float


class PreviousComparison(BaseModel):
    previous_challenge_id: int
    pitch_diff: float
    rhythm_diff: float
    breath_diff: float
    total_diff: float
    improved_areas: list[str]
    regressed_areas: list[str]


class FeedbackResponse(BaseModel):
    challenge_id: int
    song_id: int
    attempt_no: int
    is_mastered: bool
    completed_at: datetime | None = None
    scores: FeedbackScores
    feedback: FeedbackTexts
    chart_data: list[ChartPoint]
    previous_comparison: PreviousComparison | None = None
