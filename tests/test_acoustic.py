"""Step 7-2: Acoustic 분석 엔진(local_engine + engine 라우터) 단위 테스트.

vendor `final_match_engine` 자체를 monkeypatch 로 mock 한다. librosa / torch /
실제 .npz 자산 없이도 통과하도록 설계. 실제 통합 회귀 테스트는 자산 수령 후
별도 PR(7-2g) 에서 추가.
"""

import logging
import sys
import types

import pytest

from app.analysis import engine as analysis_engine
from app.analysis import local_engine, stub
from app.analysis.result import AnalysisError, AnalysisResult
from app.config import get_settings
from app.db.models.challenge import ChallengeStatus
from app.db.models.feedback import Feedback


# ----- server_json 페이로드 픽스처 -----


def _ok_payload() -> dict:
    """vendor final_match_engine 정상 응답 모양 (server_json status="ok")."""
    return {
        "version": "v27-server-json",
        "status": "ok",
        "input": {"audio": "x.wav", "ref": "y.npz", "mode": "normal"},
        "scores": {"pitch": 84.5, "rhythm": 78.2, "total": 81.0},
        "key": {"offset": 0, "name": "C"},
        "summary": {"notes": 42},
        "metrics": {
            "vocal": {
                "feedbackCounts": {
                    "breath_support": 2,
                    "weak_voice": 1,
                    "off_pitch": 3,
                }
            }
        },
        "charts": {
            "pitch": [
                {"t": 0.0, "diff_st": 0.2},
                {"t": 0.5, "diff_st": -0.4},
            ],
            "rhythm": [
                {"t": 0.0, "diff_ms": 12.0},
            ],
        },
        "events": [{"type": "breath_support", "t": 1.2}],
        "feedbackSummary": {
            "note_counts": {"rows": 42, "matched": 38, "missed": 3, "extra": 1},
            "structure_counts": {},
            "missed_counts": {},
            "extra_counts": {},
            "feedback_counts": {"breath_support": 2, "weak_voice": 1},
            "pitch_error_stats_st": {"count": 42, "mean": 0.1, "median": 0.0, "p90": 0.8, "max": 1.5},
            "timing_error_stats_ms": {"count": 42, "mean": 5.0, "median": 0.0, "p90": 20.0, "max": 45.0},
            "range_drop": {"count": 0, "max_local_drop_st": None, "times_sec": []},
            "time_hotspots": [],
            "severe_events": [],
        },
        "latencySec": 4.2,
    }


def _error_payload(code: str, message: str) -> dict:
    return {
        "version": "v27-server-json",
        "status": "error",
        "error": {"code": code, "message": message},
    }


# ----- 1. server_json (정상) → AnalysisResult 매핑 -----


def test_local_engine_maps_ok_payload_to_analysis_result(monkeypatch, tmp_path):
    """정상 페이로드의 모든 필드가 AnalysisResult 에 올바르게 매핑되는지 확인."""
    audio_file = tmp_path / "a.wav"
    audio_file.write_bytes(b"\x00")
    guide_file = tmp_path / "g.npz"
    guide_file.write_bytes(b"\x00")

    captured_args = {}

    def fake_engine(audio, ref, mode="normal"):
        captured_args["audio"] = audio
        captured_args["ref"] = ref
        captured_args["mode"] = mode
        return _ok_payload()

    monkeypatch.setattr(local_engine, "_get_engine", lambda: fake_engine)

    result = local_engine.run_analysis(
        audio_path=str(audio_file),
        guide_npz_path=str(guide_file),
        mode="normal",
    )

    assert isinstance(result, AnalysisResult)
    assert result.pitch_score == 84.5
    assert result.rhythm_score == 78.2
    assert result.total_score == 81.0
    # breath_score: 95 - 2*4.0 - 1*2.5 = 84.5
    assert result.breath_score == 84.5
    # 텍스트는 비어있지 않아야 함 (Gemini fallback 대비)
    assert result.summary and result.pitch_text and result.rhythm_text and result.breath_text
    # chart: pitch 2 + rhythm 1 = 3 points, channel 필드 부착
    assert len(result.chart_data) == 3
    assert {p["channel"] for p in result.chart_data} == {"pitch", "rhythm"}
    # feedback_summary: 그대로 전달
    assert result.feedback_summary["note_counts"]["rows"] == 42
    # diagnostics: events / latency 보존
    assert result.diagnostics["latencySec"] == 4.2
    assert result.diagnostics["events"] == [{"type": "breath_support", "t": 1.2}]
    # vendor 호출 인자 검증
    assert captured_args == {"audio": str(audio_file), "ref": str(guide_file), "mode": "normal"}


# ----- 2~3. server_json (error) → AnalysisError -----


def test_local_engine_raises_audio_too_long(monkeypatch, tmp_path):
    monkeypatch.setattr(local_engine, "_get_engine", lambda: (lambda *a, **k: _error_payload("audio_too_long", "사용자 음원이 10분을 초과")))

    with pytest.raises(AnalysisError) as exc_info:
        local_engine.run_analysis(
            audio_path=str(tmp_path / "x"),
            guide_npz_path=str(tmp_path / "y"),
            mode="normal",
        )
    assert exc_info.value.code == "audio_too_long"
    assert "10분" in exc_info.value.message


def test_local_engine_raises_not_enough_notes(monkeypatch, tmp_path):
    monkeypatch.setattr(local_engine, "_get_engine", lambda: (lambda *a, **k: _error_payload("not_enough_notes", "유효 노트가 부족")))

    with pytest.raises(AnalysisError) as exc_info:
        local_engine.run_analysis(
            audio_path=str(tmp_path / "x"),
            guide_npz_path=str(tmp_path / "y"),
            mode="normal",
        )
    assert exc_info.value.code == "not_enough_notes"


def test_local_engine_raises_on_non_dict_response(monkeypatch, tmp_path):
    """vendor 가 dict 가 아닌 값 반환 시 invalid_engine_response 로 승격."""
    monkeypatch.setattr(local_engine, "_get_engine", lambda: (lambda *a, **k: None))

    with pytest.raises(AnalysisError) as exc_info:
        local_engine.run_analysis(
            audio_path=str(tmp_path / "x"),
            guide_npz_path=str(tmp_path / "y"),
            mode="normal",
        )
    assert exc_info.value.code == "invalid_engine_response"


# ----- 4. FileHandler monkey-patch 동작 검증 -----


def test_patched_import_restores_filehandler(monkeypatch):
    """_patched_import_final_match_engine 호출 후 logging.FileHandler 는 원본으로 원복."""
    original = logging.FileHandler

    # vendor 모듈을 fake 로 미리 sys.modules 에 주입 — 실제 librosa/torch import 회피
    fake_vendor = types.ModuleType("test_match_v27_server_json")
    fake_vendor.final_match_engine = lambda *a, **k: _ok_payload()
    monkeypatch.setitem(sys.modules, "test_match_v27_server_json", fake_vendor)

    # _cached_engine 초기화 보장 (다른 테스트 영향 차단)
    monkeypatch.setattr(local_engine, "_cached_engine", None)

    engine_fn = local_engine._patched_import_final_match_engine()
    assert engine_fn is fake_vendor.final_match_engine
    # 원복 검증
    assert logging.FileHandler is original


def test_patched_import_restores_filehandler_on_exception(monkeypatch):
    """import 실패 시에도 FileHandler 는 반드시 원복되어야 함 (try/finally)."""
    original = logging.FileHandler

    # 의도적으로 ImportError 를 던지는 fake 등록 → 그러나 위 코드는 from ... import 인데,
    # sys.modules 의 모듈이 final_match_engine 속성을 갖지 않으면 ImportError 발생.
    fake_vendor = types.ModuleType("test_match_v27_server_json")
    # final_match_engine 속성을 의도적으로 누락
    monkeypatch.setitem(sys.modules, "test_match_v27_server_json", fake_vendor)
    monkeypatch.setattr(local_engine, "_cached_engine", None)

    with pytest.raises(ImportError):
        local_engine._patched_import_final_match_engine()
    # 예외 경로에서도 원복
    assert logging.FileHandler is original


# ----- 5. engine.run(mode=stub) 라우팅 -----


def test_engine_router_dispatches_to_stub(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "analysis_engine_mode", "stub")

    captured = {}

    def fake_stub_run(*, song_id, attempt_no, mode):
        captured["song_id"] = song_id
        captured["attempt_no"] = attempt_no
        captured["mode"] = mode
        return AnalysisResult(
            pitch_score=70.0, rhythm_score=72.0, breath_score=68.0, total_score=70.5,
            summary="stub", pitch_text="p", rhythm_text="r", breath_text="b",
            chart_data=[],
        )

    monkeypatch.setattr(stub, "run", fake_stub_run)

    result = analysis_engine.run(
        song_id=1, attempt_no=1, mode="upload", audio_storage_key="should-be-ignored"
    )
    assert isinstance(result, AnalysisResult)
    assert captured == {"song_id": 1, "attempt_no": 1, "mode": "upload"}


# ----- 6. engine.run(mode=local) 라우팅 -----


def test_engine_router_dispatches_to_local(monkeypatch, tmp_path):
    settings = get_settings()
    monkeypatch.setattr(settings, "analysis_engine_mode", "local")
    monkeypatch.setattr(settings, "local_storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "guide_npz_dir", str(tmp_path / "guides"))

    # 입력 파일 존재
    storage_root = tmp_path
    audio_key = "challenges/abc.wav"
    audio_full = storage_root / audio_key
    audio_full.parent.mkdir(parents=True, exist_ok=True)
    audio_full.write_bytes(b"\x00")

    captured = {}

    def fake_run_analysis(*, audio_path, guide_npz_path, mode):
        captured["audio_path"] = audio_path
        captured["guide_npz_path"] = guide_npz_path
        captured["mode"] = mode
        return AnalysisResult(
            pitch_score=80.0, rhythm_score=82.0, breath_score=78.0, total_score=80.5,
            summary="local", pitch_text="p", rhythm_text="r", breath_text="b",
            chart_data=[{"channel": "pitch", "t": 0.0}],
        )

    monkeypatch.setattr(local_engine, "run_analysis", fake_run_analysis)

    result = analysis_engine.run(
        song_id=42,
        attempt_no=1,
        mode="upload",
        audio_storage_key=audio_key,
    )
    assert isinstance(result, AnalysisResult)
    assert captured["audio_path"].endswith("challenges/abc.wav")
    # song_id 42 → guides/42.npz
    assert captured["guide_npz_path"].endswith("42.npz")
    assert captured["mode"] == "normal"  # local 호출은 항상 normal 로 정규화


def test_engine_router_local_without_audio_key_raises(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "analysis_engine_mode", "local")

    with pytest.raises(AnalysisError) as exc_info:
        analysis_engine.run(song_id=1, attempt_no=1, mode="upload", audio_storage_key=None)
    assert exc_info.value.code == "missing_audio"


def test_engine_router_celery_mode_not_implemented(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "analysis_engine_mode", "celery")
    with pytest.raises(RuntimeError, match="not implemented"):
        analysis_engine.run(song_id=1, attempt_no=1, mode="upload")


# ----- 7. challenge_service 통합 (engine.run → DB 저장) -----


_FAKE_MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + b"\x00" * 256


def test_challenge_pipeline_persists_local_engine_result(
    client, seeded_songs, auth_user, auth_headers, monkeypatch, db_session
):
    """analysis_engine_mode=local 일 때 challenge_service 가 local_engine 결과를 DB에 저장."""
    settings = get_settings()
    monkeypatch.setattr(settings, "analysis_engine_mode", "local")
    monkeypatch.setattr(settings, "feedback_engine_mode", "stub")  # Gemini 우회

    # local_engine.run_analysis 를 fake 로 대체 — vendor 호출 X
    def fake_run_analysis(*, audio_path, guide_npz_path, mode):
        return AnalysisResult(
            pitch_score=88.0,
            rhythm_score=85.0,
            breath_score=80.0,
            total_score=85.0,
            summary="ACOUSTIC_SUMMARY",
            pitch_text="ACOUSTIC_PITCH",
            rhythm_text="ACOUSTIC_RHYTHM",
            breath_text="ACOUSTIC_BREATH",
            chart_data=[
                {"channel": "pitch", "t": 0.0, "diff_st": 0.1},
                {"channel": "rhythm", "t": 0.0, "diff_ms": 5.0},
            ],
            feedback_summary={"note_counts": {"rows": 10}},
            diagnostics={"latencySec": 3.5},
        )

    monkeypatch.setattr(local_engine, "run_analysis", fake_run_analysis)

    # guide_npz_dir 도 tmp 로 (storage_service.local_path 가 resolve 할 때 존재 안 해도 OK)
    monkeypatch.setattr(settings, "guide_npz_dir", "/tmp/guides")

    files = {"voice_file": ("a.mp3", _FAKE_MP3, "audio/mpeg")}
    res = client.post(
        f"/api/v1/songs/{seeded_songs[0].id}/challenges",
        files=files,
        data={"mode": "upload"},
        headers=auth_headers,
    )
    assert res.status_code == 200, res.text
    challenge_id = res.json()["challenge_id"]

    fb = db_session.query(Feedback).filter_by(challenge_id=challenge_id).one()
    assert fb.summary == "ACOUSTIC_SUMMARY"
    assert fb.pitch_text == "ACOUSTIC_PITCH"
    assert fb.rhythm_text == "ACOUSTIC_RHYTHM"
    assert fb.breath_text == "ACOUSTIC_BREATH"


def test_challenge_pipeline_marks_failed_on_analysis_error(
    client, seeded_songs, auth_user, auth_headers, monkeypatch, db_session
):
    """AnalysisError 가 발생하면 Challenge.status=FAILED, fail_reason 에 코드 기록."""
    settings = get_settings()
    monkeypatch.setattr(settings, "analysis_engine_mode", "local")

    def fake_run_analysis(*, audio_path, guide_npz_path, mode):
        raise AnalysisError(code="audio_too_long", message="사용자 음원이 10분을 초과")

    monkeypatch.setattr(local_engine, "run_analysis", fake_run_analysis)
    monkeypatch.setattr(settings, "guide_npz_dir", "/tmp/guides")

    files = {"voice_file": ("a.mp3", _FAKE_MP3, "audio/mpeg")}
    res = client.post(
        f"/api/v1/songs/{seeded_songs[0].id}/challenges",
        files=files,
        data={"mode": "upload"},
        headers=auth_headers,
    )
    assert res.status_code == 200, res.text
    challenge_id = res.json()["challenge_id"]

    status_res = client.get(
        f"/api/v1/challenges/{challenge_id}/status",
        headers=auth_headers,
    )
    assert status_res.status_code == 200
    body = status_res.json()
    assert body["status"] == ChallengeStatus.FAILED.value
    assert "audio_too_long" in (body.get("fail_reason") or "")


# ----- 8. gemini_feedback_service: AnalysisResult.feedback_summary 우선 사용 -----


def test_gemini_summary_uses_acoustic_feedback_summary_when_present():
    """acoustic local 모드에서 채워진 feedback_summary 가 vendor 입력으로 그대로 전달."""
    from app.services import gemini_feedback_service

    acoustic_summary = {
        "note_counts": {"rows": 100, "matched": 90},
        "feedback_counts": {"breath_support": 4},
        "_scores": {"total": 85.0},
    }
    result = AnalysisResult(
        pitch_score=80.0, rhythm_score=82.0, breath_score=78.0, total_score=80.5,
        summary="s", pitch_text="p", rhythm_text="r", breath_text="b",
        chart_data=[],
        feedback_summary=acoustic_summary,
    )

    out = gemini_feedback_service.build_feedback_summary_from_stub(result)
    # acoustic summary 가 그대로 (dict 복사) 전달
    assert out == acoustic_summary
    assert out is not acoustic_summary  # 방어적 복사


def test_gemini_summary_falls_back_to_stub_when_feedback_summary_empty():
    """stub 모드 (feedback_summary 비어있음) → 기존 fallback dict 생성."""
    from app.services import gemini_feedback_service

    result = AnalysisResult(
        pitch_score=80.0, rhythm_score=82.0, breath_score=78.0, total_score=80.5,
        summary="s", pitch_text="p", rhythm_text="r", breath_text="b",
        chart_data=[{"t": 0.0, "pitch_diff": 0.0}],
        feedback_summary={},
    )
    out = gemini_feedback_service.build_feedback_summary_from_stub(result)
    assert "note_counts" in out
    assert out["_scores"]["total"] == 80.5
