from dataclasses import dataclass, field
from typing import Any


MASTER_SCORE_THRESHOLD = 90.0


def is_master_score(total_score: float | None) -> bool:
    return total_score is not None and total_score >= MASTER_SCORE_THRESHOLD


@dataclass
class AnalysisResult:
    pitch_score: float
    rhythm_score: float
    breath_score: float
    total_score: float
    summary: str
    pitch_text: str
    rhythm_text: str
    breath_text: str
    chart_data: list[dict[str, float]]
    feedback_summary: dict[str, Any] = field(default_factory=dict)
    diagnostics: dict[str, Any] = field(default_factory=dict)


class AnalysisError(Exception):
    def __init__(self, code: str, message: str, payload: dict[str, Any] | None = None) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.payload = payload or {}
