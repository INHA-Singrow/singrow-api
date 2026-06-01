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


class FeedbackResultScores(BaseModel):
    overall: float
    pitch: float
    rhythm: float
    breath: float


SectionFeedbackCategoryLiteral = Literal["pitch", "rhythm", "breath"]


class SectionFeedback(BaseModel):
    category: SectionFeedbackCategoryLiteral
    start_time_sec: float
    end_time_sec: float
    message: str


class FeedbackResultTexts(BaseModel):
    singrow_point: str
    section_feedbacks: list[SectionFeedback]


class PitchGraphPoint(BaseModel):
    time: float
    pitch: float | None = None


class PitchGraph(BaseModel):
    duration: float
    original: list[PitchGraphPoint]
    user: list[PitchGraphPoint]


class PreviousOverallComparison(BaseModel):
    label: str
    previous: float
    current: float
    diff: float


class PreviousCategoryComparison(PreviousOverallComparison):
    key: SectionFeedbackCategoryLiteral


class PreviousComparison(BaseModel):
    overall: PreviousOverallComparison
    categories: list[PreviousCategoryComparison]


class FeedbackResponse(BaseModel):
    challenge_id: int
    song_id: int
    attempt_no: int
    is_mastered: bool
    scores: FeedbackResultScores
    feedback: FeedbackResultTexts
    pitch_graph: PitchGraph
    previous_comparison: PreviousComparison | None = None
