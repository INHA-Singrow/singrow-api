"""Step 7-1: Gemini 피드백 모듈 통합 테스트.

call_gemini 는 항상 monkeypatch 로 가짜 응답을 주입한다. 실제 외부 API 호출은
어떤 케이스에서도 일어나지 않아야 한다.
"""

import json

import pytest

from app.analysis.stub import StubResult
from app.analysis.vendor import gemini_feedback_lite as gfl
from app.config import get_settings
from app.db.models.challenge import ChallengeStatus
from app.db.models.feedback import Feedback
from app.services import challenge_service, gemini_feedback_service


# ----- 서비스 단위 -----


def test_summary_builder_from_stub_has_required_keys():
    stub = StubResult(
        pitch_score=80.0,
        rhythm_score=82.0,
        breath_score=75.0,
        total_score=79.0,
        summary="s",
        pitch_text="p",
        rhythm_text="r",
        breath_text="b",
        chart_data=[{"t": 0.0, "pitch_diff": 0.0, "rhythm_diff": 0.0, "breath_energy": 0.5}],
    )
    summary = gemini_feedback_service.build_feedback_summary_from_stub(stub)
    assert "note_counts" in summary
    assert "pitch_error_stats_st" in summary
    assert "timing_error_stats_ms" in summary
    assert summary["_scores"] == {"pitch": 80.0, "rhythm": 82.0, "breath": 75.0, "total": 79.0}


def test_generate_requires_feedback_summary(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")
    with pytest.raises(ValueError, match="feedback_summary"):
        gemini_feedback_service.generate_gemini_feedback(
            song_title="t", feedback_summary={}
        )


def test_generate_requires_api_key(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", "")
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        gemini_feedback_service.generate_gemini_feedback(
            song_title="t",
            feedback_summary={"note_counts": {"rows": 1}},
        )


def test_generate_returns_attached_feedback(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")
    monkeypatch.setattr(settings, "gemini_model", "")

    fake_response = {
        "pitchFeedback": "음정 안정적",
        "rhythmFeedback": "박자 양호",
        "breathFeedback": "호흡 짧음",
        "overallFeedback": "전반적으로 좋음",
        "caution": "",
    }
    captured = {}

    def fake_call(prompt, model, api_key):
        captured["prompt"] = prompt
        captured["model"] = model
        captured["api_key"] = api_key
        return fake_response

    monkeypatch.setattr(gfl, "call_gemini", fake_call)

    out = gemini_feedback_service.generate_gemini_feedback(
        song_title="Dynamite",
        feedback_summary={"note_counts": {"rows": 1}},
    )
    assert out["feedback"] == fake_response
    # 기본 모델 사용 (settings.gemini_model 빈 문자열일 때)
    assert captured["model"] == gfl.DEFAULT_MODEL
    assert captured["api_key"] == "fake-key"
    assert "Dynamite" in captured["prompt"]


def test_generate_wraps_vendor_failure(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")

    def boom(*_a, **_kw):
        raise RuntimeError("Gemini API error 500")

    monkeypatch.setattr(gfl, "call_gemini", boom)

    with pytest.raises(RuntimeError, match="Gemini call failed"):
        gemini_feedback_service.generate_gemini_feedback(
            song_title="t",
            feedback_summary={"note_counts": {"rows": 1}},
        )


def test_generate_uses_explicit_model_override(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")
    monkeypatch.setattr(settings, "gemini_model", "from-settings")

    captured = {}

    def fake_call(prompt, model, api_key):
        captured["model"] = model
        return {"pitchFeedback": "", "rhythmFeedback": "", "breathFeedback": "", "overallFeedback": "", "caution": ""}

    monkeypatch.setattr(gfl, "call_gemini", fake_call)

    gemini_feedback_service.generate_gemini_feedback(
        song_title="t",
        feedback_summary={"note_counts": {"rows": 1}},
        model="explicit-arg",
    )
    assert captured["model"] == "explicit-arg"


# ----- challenge pipeline 통합 -----


_FAKE_MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + b"\x00" * 256


def _post_challenge(client, song_id: int, auth_headers: dict) -> dict:
    files = {"voice_file": ("a.mp3", _FAKE_MP3, "audio/mpeg")}
    res = client.post(
        f"/api/v1/songs/{song_id}/challenges",
        files=files,
        data={"mode": "upload"},
        headers=auth_headers,
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_pipeline_stub_mode_does_not_call_gemini(
    client, seeded_songs, auth_user, auth_headers, monkeypatch, db_session
):
    settings = get_settings()
    monkeypatch.setattr(settings, "feedback_engine_mode", "stub")

    def must_not_call(*_a, **_kw):
        raise AssertionError("call_gemini must not be invoked in stub mode")

    monkeypatch.setattr(gfl, "call_gemini", must_not_call)

    created = _post_challenge(client, seeded_songs[0].id, auth_headers)
    # BG task 동기 실행 후 Feedback 한 건 생성됐는지 확인
    fb = db_session.query(Feedback).filter_by(challenge_id=created["challenge_id"]).one()
    # stub 텍스트 패턴
    assert "stub" in fb.pitch_text or "음정" in fb.pitch_text


def test_pipeline_gemini_mode_replaces_feedback_text(
    client, seeded_songs, auth_user, auth_headers, monkeypatch, db_session
):
    settings = get_settings()
    monkeypatch.setattr(settings, "feedback_engine_mode", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")

    fake_response = {
        "pitchFeedback": "GEMINI_PITCH",
        "rhythmFeedback": "GEMINI_RHYTHM",
        "breathFeedback": "GEMINI_BREATH",
        "overallFeedback": "GEMINI_OVERALL",
        "caution": "",
    }
    monkeypatch.setattr(gfl, "call_gemini", lambda p, m, k: fake_response)

    created = _post_challenge(client, seeded_songs[0].id, auth_headers)
    fb = db_session.query(Feedback).filter_by(challenge_id=created["challenge_id"]).one()
    assert fb.summary == "GEMINI_OVERALL"
    assert fb.pitch_text == "GEMINI_PITCH"
    assert fb.rhythm_text == "GEMINI_RHYTHM"
    assert fb.breath_text == "GEMINI_BREATH"

    # 점수/차트는 stub 분석 결과 그대로 유지되어야 함
    res = client.get(
        f"/api/v1/challenges/{created['challenge_id']}/feedback",
        headers=auth_headers,
    )
    body = res.json()
    assert body["scores"]["total"] is not None
    assert body["chart_data"]  # 비어있지 않음


def test_pipeline_gemini_failure_falls_back_to_stub(
    client, seeded_songs, auth_user, auth_headers, monkeypatch, db_session
):
    """Gemini 호출이 예외를 던져도 challenge 는 COMPLETED 되고 stub 텍스트가 저장된다."""
    settings = get_settings()
    monkeypatch.setattr(settings, "feedback_engine_mode", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")

    def boom(*_a, **_kw):
        raise RuntimeError("Gemini API error 500")

    monkeypatch.setattr(gfl, "call_gemini", boom)

    created = _post_challenge(client, seeded_songs[0].id, auth_headers)

    # status 가 COMPLETED 인지 확인 (FAILED 아니어야 함)
    status_res = client.get(
        f"/api/v1/challenges/{created['challenge_id']}/status",
        headers=auth_headers,
    )
    assert status_res.status_code == 200
    assert status_res.json()["status"] == ChallengeStatus.COMPLETED.value

    # stub 텍스트가 그대로 들어왔는지 확인 (GEMINI_* 같은 문자열 없음)
    fb = db_session.query(Feedback).filter_by(challenge_id=created["challenge_id"]).one()
    assert "GEMINI_" not in fb.pitch_text
    assert "GEMINI_" not in fb.summary


def test_pipeline_gemini_mode_without_api_key_falls_back(
    client, seeded_songs, auth_user, auth_headers, monkeypatch, db_session
):
    """feedback_engine_mode=gemini 인데 API 키 없으면 ValueError → fallback stub."""
    settings = get_settings()
    monkeypatch.setattr(settings, "feedback_engine_mode", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "")

    def must_not_call(*_a, **_kw):
        raise AssertionError("call_gemini must not be invoked when key is missing")

    monkeypatch.setattr(gfl, "call_gemini", must_not_call)

    created = _post_challenge(client, seeded_songs[0].id, auth_headers)
    status_res = client.get(
        f"/api/v1/challenges/{created['challenge_id']}/status",
        headers=auth_headers,
    )
    assert status_res.json()["status"] == ChallengeStatus.COMPLETED.value


def test_pipeline_gemini_partial_response_keeps_stub_for_missing_fields(
    client, seeded_songs, auth_user, auth_headers, monkeypatch, db_session
):
    """Gemini가 일부 필드를 빈 문자열로 주면 해당 필드는 stub 텍스트 유지."""
    settings = get_settings()
    monkeypatch.setattr(settings, "feedback_engine_mode", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")

    partial = {
        "pitchFeedback": "GEMINI_PITCH",
        "rhythmFeedback": "",  # 빈 문자열 → stub 유지
        "breathFeedback": "GEMINI_BREATH",
        "overallFeedback": "",  # 빈 문자열 → stub 유지
        "caution": "",
    }
    monkeypatch.setattr(gfl, "call_gemini", lambda p, m, k: partial)

    created = _post_challenge(client, seeded_songs[0].id, auth_headers)
    fb = db_session.query(Feedback).filter_by(challenge_id=created["challenge_id"]).one()
    assert fb.pitch_text == "GEMINI_PITCH"
    assert fb.breath_text == "GEMINI_BREATH"
    # 빈 문자열로 온 필드는 stub 텍스트 유지
    assert "stub" in fb.rhythm_text
    assert fb.summary  # stub summary 그대로


# ----- 외부 API 미노출 / 보안 -----


def test_no_public_feedback_endpoint_exposed(client):
    """별도 FastAPI 또는 /feedback/gemini 라우트가 외부에 노출되면 안 됨."""
    paths = client.get("/openapi.json").json()["paths"]
    assert "/feedback/gemini" not in paths
    assert "/api/v1/feedback/gemini" not in paths


def test_gemini_default_model_constant():
    """vendor DEFAULT_MODEL 이 우리가 기대하는 값과 일치 (회귀 방지)."""
    assert gfl.DEFAULT_MODEL == "gemini-2.5-flash-lite"
