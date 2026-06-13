from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ChallengeStatusLiteral = Literal["PENDING", "PROCESSING", "COMPLETED", "FAILED"]
ChallengeModeLiteral = Literal["upload", "recording"]


class ChallengeCreateResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "challenge_id": 123,
                "status": "PENDING",
                "attempt_no": 1,
            }
        }
    )

    challenge_id: int
    status: ChallengeStatusLiteral
    attempt_no: int


class ChallengeStatusResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "challenge_id": 123,
                "status": "PROCESSING",
                "progress_percent": 60,
                "step_message": "음성 분석 중입니다.",
                "fail_reason": None,
            }
        }
    )

    challenge_id: int
    status: ChallengeStatusLiteral
    progress_percent: int = Field(..., ge=0, le=100)
    step_message: str | None = None
    fail_reason: str | None = None


class FeedbackScores(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "overall": 82,
                "pitch": 85,
                "rhythm": 77,
                "breath": 70,
            }
        }
    )

    overall: float
    pitch: float
    rhythm: float
    breath: float


SectionFeedbackCategoryLiteral = Literal["pitch", "rhythm", "breath"]


class SectionFeedback(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "category": "pitch",
                "start_time_sec": 12.0,
                "end_time_sec": 18.0,
                "message": "고음 구간에서 음정이 조금 흔들립니다.",
            }
        }
    )

    category: SectionFeedbackCategoryLiteral
    start_time_sec: float | None = None
    end_time_sec: float | None = None
    event_type: str | None = None
    time_label: str | None = None
    message: str


class SingrowPoint(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": {"message": "전체적으로 안정적입니다."}}
    )

    message: str


class FeedbackResultTexts(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "singrow_point": {"message": "전체적으로 안정적입니다."},
                "section_feedbacks": [
                    {
                        "category": "pitch",
                        "start_time_sec": 12.0,
                        "end_time_sec": 18.0,
                        "message": "고음 구간에서 음정이 조금 흔들립니다.",
                    },
                    {
                        "category": "rhythm",
                        "start_time_sec": 24.0,
                        "end_time_sec": 30.0,
                        "message": "박자가 원곡보다 조금 빠릅니다.",
                    },
                    {
                        "category": "breath",
                        "start_time_sec": 40.0,
                        "end_time_sec": 46.0,
                        "message": "호흡 유지가 더 필요합니다.",
                    }
                ],
            }
        }
    )

    singrow_point: SingrowPoint
    section_feedbacks: list[SectionFeedback]


class PitchGraphPoint(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": {"time": 0.0, "pitch": 60.5}}
    )

    time: float
    pitch: float | None


class PitchGraph(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "duration": 155.2,
                "original": [
                    {"time": 0.0, "pitch": 60.5},
                    {"time": 0.1, "pitch": None},
                ],
                "user": [
                    {"time": 0.0, "pitch": 61.2},
                    {"time": 0.1, "pitch": 61.0},
                ],
            }
        }
    )

    duration: float
    original: list[PitchGraphPoint]
    user: list[PitchGraphPoint]


class PreviousOverallComparison(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "label": "종합 점수",
                "previous": 73,
                "current": 82,
                "diff": 9,
            }
        }
    )

    label: str
    previous: float
    current: float
    diff: float


class PreviousCategoryComparison(PreviousOverallComparison):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "key": "pitch",
                "label": "음정",
                "previous": 70,
                "current": 85,
                "diff": 15,
            }
        }
    )

    key: SectionFeedbackCategoryLiteral


class PreviousComparison(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "overall": {
                    "label": "종합 점수",
                    "previous": 73,
                    "current": 82,
                    "diff": 9,
                },
                "categories": [
                    {
                        "key": "pitch",
                        "label": "음정",
                        "previous": 70,
                        "current": 85,
                        "diff": 15,
                    },
                    {
                        "key": "rhythm",
                        "label": "박자",
                        "previous": 79,
                        "current": 77,
                        "diff": -2,
                    },
                    {
                        "key": "breath",
                        "label": "호흡",
                        "previous": 69,
                        "current": 70,
                        "diff": 1,
                    }
                ],
            }
        }
    )

    overall: PreviousOverallComparison
    categories: list[PreviousCategoryComparison]


FEEDBACK_RESPONSE_EXAMPLE = {
    "challenge_id": 123,
    "song_id": 1,
    "attempt_no": 2,
    "is_mastered": False,
    "scores": {
        "overall": 82,
        "pitch": 85,
        "rhythm": 77,
        "breath": 70,
    },
    "feedback": {
        "singrow_point": {"message": "전체적으로 안정적입니다."},
        "section_feedbacks": [
            {
                "category": "pitch",
                "start_time_sec": 12.0,
                "end_time_sec": 18.0,
                "message": "고음 구간에서 음정이 조금 흔들립니다.",
            },
            {
                "category": "rhythm",
                "start_time_sec": 24.0,
                "end_time_sec": 30.0,
                "message": "박자가 원곡보다 조금 빠릅니다.",
            },
            {
                "category": "breath",
                "start_time_sec": 40.0,
                "end_time_sec": 46.0,
                "message": "호흡 유지가 더 필요합니다.",
            },
        ],
    },
    "pitch_graph": {
        "duration": 155.2,
        "original": [
            {"time": 0.0, "pitch": 60.5},
            {"time": 0.1, "pitch": None},
        ],
        "user": [
            {"time": 0.0, "pitch": 61.2},
            {"time": 0.1, "pitch": 61.0},
        ],
    },
    "previous_comparison": {
        "overall": {
            "label": "종합 점수",
            "previous": 73,
            "current": 82,
            "diff": 9,
        },
        "categories": [
            {
                "key": "pitch",
                "label": "음정",
                "previous": 70,
                "current": 85,
                "diff": 15,
            },
            {
                "key": "rhythm",
                "label": "박자",
                "previous": 79,
                "current": 77,
                "diff": -2,
            },
            {
                "key": "breath",
                "label": "호흡",
                "previous": 69,
                "current": 70,
                "diff": 1,
            },
        ],
    },
}


class FeedbackResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": FEEDBACK_RESPONSE_EXAMPLE}
    )

    challenge_id: int
    song_id: int
    attempt_no: int
    is_mastered: bool
    scores: FeedbackScores
    feedback: FeedbackResultTexts
    pitch_graph: PitchGraph
    previous_comparison: PreviousComparison | None = None
    voice_file_url: str | None = None


