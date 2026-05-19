"""연제환님 vendor gemini_feedback_lite 모듈을 백엔드 challenge 파이프라인에 붙이는 어댑터.

핵심 인터페이스: generate_gemini_feedback(...) → dict
- attach_feedback 결과(analysis + feedback) 그대로 반환
- 실패 시 RuntimeError를 던지므로 호출 측에서 fallback 처리한다.

acoustic 엔진(analysis_engine_mode=local) 합류 후에는 result.feedback_summary 가 server_json
페이로드 기준으로 풍부하게 채워져 들어오므로 그쪽을 우선해서 vendor 에 넘긴다.
"""

from typing import Any

from app.analysis.result import AnalysisResult
from app.analysis.stub import StubResult  # AnalysisResult 의 alias (back-compat)
from app.analysis.vendor import gemini_feedback_lite as gfl
from app.config import get_settings


_EMPTY_STATS = {"count": 0, "mean": None, "median": None, "p90": None, "max": None}


def build_feedback_summary_from_stub(result: AnalysisResult) -> dict[str, Any]:
    """분석 결과 → vendor 가 받는 summary 스키마.

    - result.feedback_summary 가 채워져 있음 (acoustic local 모드) → 그대로 사용
    - 비어 있음 (stub 모드) → 기존 stub 호환 폴백 dict 생성
    """
    if result.feedback_summary:
        return dict(result.feedback_summary)

    chart = result.chart_data or []
    return {
        "source_csv": "stub_inline",
        "note_counts": {
            "rows": len(chart),
            "matched": len(chart),
            "missed": 0,
            "extra": 0,
        },
        "structure_counts": {},
        "missed_counts": {},
        "extra_counts": {},
        "feedback_counts": {},
        "pitch_error_stats_st": dict(_EMPTY_STATS),
        "timing_error_stats_ms": dict(_EMPTY_STATS),
        "range_drop": {"count": 0, "max_local_drop_st": None, "times_sec": []},
        "time_hotspots": [],
        "severe_events": [],
        "_scores": {
            "pitch": result.pitch_score,
            "rhythm": result.rhythm_score,
            "breath": result.breath_score,
            "total": result.total_score,
        },
    }


def generate_gemini_feedback(
    *,
    song_title: str,
    feedback_summary: dict,
    analysis: dict | None = None,
    model: str | None = None,
) -> dict:
    """Gemini에 자연어 피드백을 요청하고 attach_feedback 결과를 반환.

    Raises:
        ValueError: feedback_summary 가 비었거나 GEMINI_API_KEY 미설정.
        RuntimeError: Gemini API 호출 실패 (vendor의 call_gemini 예외 wrap).
    """
    if not feedback_summary:
        raise ValueError("feedback_summary is required")

    settings = get_settings()
    api_key = settings.gemini_api_key
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not configured")

    chosen_model = model or settings.gemini_model or gfl.DEFAULT_MODEL

    prompt = gfl.build_prompt(feedback_summary, song_title or None)
    try:
        feedback = gfl.call_gemini(prompt, chosen_model, api_key)
    except Exception as exc:
        raise RuntimeError(f"Gemini call failed: {exc}") from exc

    return gfl.attach_feedback(analysis or {}, feedback)
