"""Acoustic 분석 vendor 어댑터.

`app/analysis/vendor/test_match_v27_server_json.py` 의 `final_match_engine(audio, ref, mode)`
를 한 줄 호출해서 dict 결과를 AnalysisResult 로 매핑한다.

핵심 처리:
- vendor 디렉토리를 sys.path 에 prepend (vendor 안 `from process_vocal_masked_v5 import ...`
  절대 import 가 동작하도록).
- vendor module-load 시점에 `logging.FileHandler("vocal_analysis.log", ...)` 가 cwd 에
  로그 파일을 만들려고 시도하는데, 컨테이너 `appuser` 권한에서 실패할 수 있다. 어댑터 import
  타이밍에 `logging.FileHandler` 를 임시로 NullHandler 대체로 monkey-patch 했다가 vendor
  import 직후 원복한다. vendor 본문은 무수정.
- 실제 무거운 import (librosa/torch/pesto) 는 vendor 안에 있으므로, 본 모듈은
  `analysis_engine_mode=local` 호출 시점까지 lazy 로 미룬다 (stub 기본 경로에 무영향).
"""

import logging
import sys
from pathlib import Path
from typing import Any

from app.analysis.result import AnalysisError, AnalysisResult


_VENDOR_DIR = Path(__file__).resolve().parent / "vendor"
_cached_engine: Any = None


def _patched_import_final_match_engine():
    """vendor sys.path 주입 + FileHandler monkey-patch 후 final_match_engine 을 import."""
    if str(_VENDOR_DIR) not in sys.path:
        sys.path.insert(0, str(_VENDOR_DIR))

    original_file_handler = logging.FileHandler

    class _NoopFileHandler(logging.NullHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__()

    logging.FileHandler = _NoopFileHandler  # type: ignore[assignment,misc]
    try:
        from test_match_v27_server_json import final_match_engine  # type: ignore
    finally:
        logging.FileHandler = original_file_handler  # type: ignore[assignment,misc]

    return final_match_engine


def _get_engine():
    global _cached_engine
    if _cached_engine is None:
        _cached_engine = _patched_import_final_match_engine()
    return _cached_engine


def _coerce_chart(charts: Any) -> list[dict[str, float]]:
    """server_json `charts.pitch` / `charts.rhythm` 를 평탄한 list[dict] 형태로 결합.

    기존 StubResult.chart_data 와 호환되도록 한다. server_json 이 빈 dict 를 주거나
    예기치 못한 모양이면 빈 리스트로 폴백 (DB 저장은 항상 가능해야 함).
    """
    if not isinstance(charts, dict):
        return []
    pitch_points = charts.get("pitch") if isinstance(charts.get("pitch"), list) else []
    rhythm_points = charts.get("rhythm") if isinstance(charts.get("rhythm"), list) else []
    out: list[dict[str, float]] = []
    for p in pitch_points:
        if isinstance(p, dict):
            out.append({"channel": "pitch", **{k: v for k, v in p.items() if isinstance(v, (int, float))}})
    for r in rhythm_points:
        if isinstance(r, dict):
            out.append({"channel": "rhythm", **{k: v for k, v in r.items() if isinstance(v, (int, float))}})
    return out


def _summarize_text(scores: dict[str, Any], feedback_counts: dict[str, Any] | None) -> tuple[str, str, str, str]:
    """server_json 에서 텍스트 4종 (summary/pitch/rhythm/breath) 을 산정.

    Gemini 피드백 모드면 challenge_service 가 이 값을 덮어쓰지만, 폴백 경로에 대비해 의미 있는
    기본 텍스트를 만든다.
    """
    pitch = scores.get("pitch")
    rhythm = scores.get("rhythm")
    total = scores.get("total")
    counts = feedback_counts or {}
    breath_hits = int(counts.get("breath_support", 0) or 0)
    weak_hits = int(counts.get("weak_voice", 0) or 0)
    summary = f"총점 {total} (음정 {pitch} / 박자 {rhythm}). 분석 완료."
    pitch_text = f"음정 점수 {pitch}점."
    rhythm_text = f"박자 점수 {rhythm}점."
    breath_text = f"호흡 이벤트 {breath_hits}건, 약한 발성 {weak_hits}건."
    return summary, pitch_text, rhythm_text, breath_text


def _breath_score_from_payload(payload: dict[str, Any]) -> float:
    """server_json 은 breath_score 컬럼을 직접 주지 않는다.

    Phase 1 합의: vocal.feedbackCounts.breath_support 카운트를 기준으로 100 → 감점.
    실제 도메인 검증 후 가중치 조정 가능. 본 PR 에서는 음수/100 초과 방지의 단순 환산.
    """
    metrics = payload.get("metrics") or {}
    vocal = metrics.get("vocal") or {}
    counts = vocal.get("feedbackCounts") or {}
    breath = int(counts.get("breath_support", 0) or 0)
    weak = int(counts.get("weak_voice", 0) or 0)
    penalty = breath * 4.0 + weak * 2.5
    return max(0.0, min(100.0, round(95.0 - penalty, 1)))


def _to_analysis_result(payload: dict[str, Any]) -> AnalysisResult:
    """server_json status="ok" 페이로드를 AnalysisResult 로 매핑."""
    scores = payload.get("scores") or {}
    pitch = float(scores.get("pitch") or 0.0)
    rhythm = float(scores.get("rhythm") or 0.0)
    total = float(scores.get("total") or 0.0)
    metrics = payload.get("metrics") or {}
    vocal = metrics.get("vocal") or {}
    feedback_counts = vocal.get("feedbackCounts") or {}
    breath = _breath_score_from_payload(payload)
    summary, pitch_text, rhythm_text, breath_text = _summarize_text(scores, feedback_counts)
    chart = _coerce_chart(payload.get("charts"))
    feedback_summary = payload.get("feedbackSummary") or {}
    return AnalysisResult(
        pitch_score=pitch,
        rhythm_score=rhythm,
        breath_score=breath,
        total_score=total,
        summary=summary,
        pitch_text=pitch_text,
        rhythm_text=rhythm_text,
        breath_text=breath_text,
        chart_data=chart,
        feedback_summary=feedback_summary,
        diagnostics={
            "input": payload.get("input"),
            "key": payload.get("key"),
            "summary": payload.get("summary"),
            "metrics": payload.get("metrics"),
            "events": payload.get("events"),
            "latencySec": payload.get("latencySec"),
            "version": payload.get("version"),
        },
    )


def run_analysis(
    *,
    audio_path: str,
    guide_npz_path: str,
    mode: str = "normal",
) -> AnalysisResult:
    """vendor `final_match_engine` 호출 후 AnalysisResult 반환.

    실패 경로 (audio_too_long / not_enough_notes / analysis_error) 는 AnalysisError 예외로
    승격. challenge_service 가 잡아서 Challenge.status=FAILED + fail_reason 으로 기록한다.
    """
    if mode not in ("normal", "karaoke", "demo"):
        mode = "normal"

    engine = _get_engine()
    payload = engine(audio_path, guide_npz_path, mode=mode)

    if not isinstance(payload, dict):
        raise AnalysisError(
            code="invalid_engine_response",
            message=f"final_match_engine returned non-dict ({type(payload).__name__})",
        )

    if payload.get("status") != "ok":
        err = payload.get("error") or {}
        raise AnalysisError(
            code=str(err.get("code") or "analysis_error"),
            message=str(err.get("message") or "vendor returned status=error"),
            payload=payload,
        )

    return _to_analysis_result(payload)
