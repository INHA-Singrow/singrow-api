from app.analysis.result import AnalysisResult


StubResult = AnalysisResult


def run(*, song_id: int, attempt_no: int, mode: str) -> AnalysisResult:
    base = 75.0 + (song_id * 7 % 17) + min(max(0, attempt_no - 1), 5) * 3
    base = min(99.0, base)
    pitch = round(base - 1.5, 1)
    rhythm = round(base + 0.5, 1)
    breath = round(base - 3.0, 1)
    total = round(pitch * 0.45 + rhythm * 0.35 + breath * 0.20, 1)

    chart: list[dict[str, float]] = []
    for i in range(60):
        chart.append(
            {
                "t": float(i),
                "pitch_diff": round((i % 5) * 0.5, 2),
                "rhythm_diff": round((i % 4) * 0.3, 2),
                "breath_energy": round(0.5 + (i % 7) * 0.05, 2),
            }
        )

    return AnalysisResult(
        pitch_score=pitch,
        rhythm_score=rhythm,
        breath_score=breath,
        total_score=total,
        summary=f"노래 {song_id} {attempt_no}회차 분석 결과 (stub, mode={mode})",
        pitch_text=f"음정 평균 {pitch}점으로 안정적입니다 (stub).",
        rhythm_text=f"박자 정확도 {rhythm}점 (stub).",
        breath_text=f"호흡 점수 {breath}점 (stub).",
        chart_data=chart,
    )
