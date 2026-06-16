import io

from app.analysis.result import AnalysisResult, MASTER_SCORE_THRESHOLD
from app.db.models.challenge import Challenge, ChallengeMode, ChallengeStatus
from app.db.models.user import User


def _fake_mp3(size: int = 4096) -> bytes:
    """libmagic이 audio/mpeg로 감지하도록 ID3v2 헤더 + MPEG frame sync."""
    id3 = b"ID3\x04\x00\x00\x00\x00\x00\x00"
    frame_sync = b"\xff\xfb\x90\x00"
    pad = b"\x00" * max(0, size - len(id3) - len(frame_sync))
    return id3 + frame_sync + pad


def _post_challenge(client, song_id, headers, *, mode=None, filename="test.mp3"):
    files = {"voice_file": (filename, io.BytesIO(_fake_mp3()), "audio/mpeg")}
    data = {"mode": mode} if mode is not None else None
    return client.post(
        f"/api/v1/songs/{song_id}/challenges",
        headers=headers,
        files=files,
        data=data,
    )


def _analysis_result(total_score: float) -> AnalysisResult:
    return AnalysisResult(
        pitch_score=total_score,
        rhythm_score=total_score,
        breath_score=total_score,
        total_score=total_score,
        summary="threshold test",
        pitch_text="pitch",
        rhythm_text="rhythm",
        breath_text="breath",
        chart_data=[
            {
                "t": 0.0,
                "pitch_diff": 0.0,
                "rhythm_diff": 0.0,
                "breath_energy": 1.0,
            }
        ],
    )


# ----- POST /songs/{song_id}/challenges -----


def test_create_challenge_requires_auth(client, seeded_songs):
    res = _post_challenge(client, seeded_songs[0].id, headers={})
    assert res.status_code == 401


def test_create_challenge_song_not_found(client, auth_headers):
    res = _post_challenge(client, 99999, headers=auth_headers)
    assert res.status_code == 404


def test_create_challenge_missing_file_returns_422(client, seeded_songs, auth_headers):
    res = client.post(
        f"/api/v1/songs/{seeded_songs[0].id}/challenges", headers=auth_headers
    )
    assert res.status_code == 422


def test_create_challenge_invalid_mode(client, seeded_songs, auth_headers):
    res = _post_challenge(
        client, seeded_songs[0].id, headers=auth_headers, mode="invalid"
    )
    assert res.status_code == 400


def test_create_challenge_rejects_text_file(client, seeded_songs, auth_headers):
    res = client.post(
        f"/api/v1/songs/{seeded_songs[0].id}/challenges",
        headers=auth_headers,
        files={"voice_file": ("note.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert res.status_code == 400


def test_create_challenge_returns_attempt_one(
    client, seeded_songs, auth_headers
):
    res = _post_challenge(client, seeded_songs[0].id, headers=auth_headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["attempt_no"] == 1
    assert body["status"] in {"PENDING", "PROCESSING", "COMPLETED"}
    assert isinstance(body["challenge_id"], int)


def test_create_challenge_completes_via_background(
    client, seeded_songs, auth_headers, db_session
):
    res = _post_challenge(client, seeded_songs[0].id, headers=auth_headers)
    challenge_id = res.json()["challenge_id"]
    db_session.expire_all()
    stored = db_session.get(Challenge, challenge_id)
    assert stored is not None
    assert stored.status == ChallengeStatus.COMPLETED
    assert stored.audio_storage_key is not None  # history playback용으로 유지
    assert stored.pitch_score is not None
    assert stored.total_score is not None


def test_create_challenge_marks_mastered_at_90_or_higher(
    client, seeded_songs, auth_headers, db_session, monkeypatch
):
    monkeypatch.setattr(
        "app.services.challenge_service.analysis_engine.run",
        lambda **_: _analysis_result(MASTER_SCORE_THRESHOLD),
    )

    res = _post_challenge(client, seeded_songs[0].id, headers=auth_headers)
    challenge_id = res.json()["challenge_id"]

    db_session.expire_all()
    stored = db_session.get(Challenge, challenge_id)
    assert stored is not None
    assert stored.total_score == MASTER_SCORE_THRESHOLD
    assert stored.is_mastered is True


def test_create_challenge_does_not_mark_mastered_below_90(
    client, seeded_songs, auth_headers, db_session, monkeypatch
):
    monkeypatch.setattr(
        "app.services.challenge_service.analysis_engine.run",
        lambda **_: _analysis_result(MASTER_SCORE_THRESHOLD - 0.1),
    )

    res = _post_challenge(client, seeded_songs[0].id, headers=auth_headers)
    challenge_id = res.json()["challenge_id"]

    db_session.expire_all()
    stored = db_session.get(Challenge, challenge_id)
    assert stored is not None
    assert stored.total_score == MASTER_SCORE_THRESHOLD - 0.1
    assert stored.is_mastered is False


def test_create_challenge_increments_attempt_no(client, seeded_songs, auth_headers):
    song = seeded_songs[0]
    first = _post_challenge(client, song.id, headers=auth_headers).json()
    second = _post_challenge(client, song.id, headers=auth_headers).json()
    third = _post_challenge(client, song.id, headers=auth_headers).json()
    assert (first["attempt_no"], second["attempt_no"], third["attempt_no"]) == (
        1,
        2,
        3,
    )


def test_create_challenge_updates_last_challenge_id(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    song = seeded_songs[1]
    res = _post_challenge(client, song.id, headers=auth_headers)
    cid = res.json()["challenge_id"]
    db_session.expire_all()
    user = db_session.get(User, auth_user.id)
    assert user.last_challenge_id == cid
    assert user.last_practice_date is not None


def test_create_challenge_mode_recording(client, seeded_songs, auth_headers):
    res = _post_challenge(
        client, seeded_songs[0].id, headers=auth_headers, mode="recording"
    )
    assert res.status_code == 200, res.text


# ----- GET /challenges/{id}/status -----


def test_status_requires_auth(client):
    res = client.get("/api/v1/challenges/1/status")
    assert res.status_code == 401


def test_status_not_found(client, auth_headers):
    res = client.get("/api/v1/challenges/9999/status", headers=auth_headers)
    assert res.status_code == 404


def test_status_other_user_returns_404(
    client, seeded_songs, auth_headers, db_session
):
    other = User(google_sub="other|x", email="other@x.com", nickname="other")
    db_session.add(other)
    db_session.flush()
    ch = Challenge(
        user_id=other.id,
        song_id=seeded_songs[0].id,
        attempt_no=1,
        status=ChallengeStatus.COMPLETED,
        mode=ChallengeMode.UPLOAD,
        progress_percent=100,
    )
    db_session.add(ch)
    db_session.commit()

    res = client.get(f"/api/v1/challenges/{ch.id}/status", headers=auth_headers)
    assert res.status_code == 404


def test_status_after_completion(client, seeded_songs, auth_headers):
    cid = _post_challenge(client, seeded_songs[0].id, headers=auth_headers).json()[
        "challenge_id"
    ]
    body = client.get(
        f"/api/v1/challenges/{cid}/status", headers=auth_headers
    ).json()
    assert body["status"] == "COMPLETED"
    assert body["progress_percent"] == 100
    assert body["fail_reason"] is None


# ----- GET /challenges/{id}/feedback -----


def test_feedback_requires_auth(client):
    res = client.get("/api/v1/challenges/1/feedback")
    assert res.status_code == 401


def test_feedback_returns_scores_and_chart(client, seeded_songs, auth_headers):
    cid = _post_challenge(client, seeded_songs[0].id, headers=auth_headers).json()[
        "challenge_id"
    ]
    res = client.get(f"/api/v1/challenges/{cid}/feedback", headers=auth_headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["challenge_id"] == cid
    assert body["attempt_no"] == 1
    assert body["is_mastered"] is False
    assert "total" not in body["scores"]
    for k in ("overall", "pitch", "rhythm", "breath"):
        assert body["scores"][k] > 0
    assert body["feedback"]["singrow_point"]
    section_feedbacks = body["feedback"]["section_feedbacks"]
    assert {item["category"] for item in section_feedbacks} == {
        "pitch",
        "rhythm",
        "breath",
    }
    assert len(body["pitch_graph"]["original"]) > 0
    point = body["pitch_graph"]["original"][0]
    assert set(point.keys()) == {"time", "pitch"}


def test_feedback_no_previous_comparison_on_first_attempt(
    client, seeded_songs, auth_headers
):
    cid = _post_challenge(client, seeded_songs[0].id, headers=auth_headers).json()[
        "challenge_id"
    ]
    body = client.get(
        f"/api/v1/challenges/{cid}/feedback", headers=auth_headers
    ).json()
    assert body["previous_comparison"] is None


def test_feedback_previous_comparison_on_second_attempt(
    client, seeded_songs, auth_headers
):
    song = seeded_songs[0]
    first = _post_challenge(client, song.id, headers=auth_headers).json()
    second = _post_challenge(client, song.id, headers=auth_headers).json()
    body = client.get(
        f"/api/v1/challenges/{second['challenge_id']}/feedback",
        headers=auth_headers,
    ).json()
    pc = body["previous_comparison"]
    assert pc is not None
    assert first["challenge_id"]
    assert set(pc.keys()) == {"overall", "categories"}
    assert pc["overall"]["label"] == "종합 점수"
    assert {item["key"] for item in pc["categories"]} == {
        "pitch",
        "rhythm",
        "breath",
    }


def test_feedback_not_completed_returns_409(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    ch = Challenge(
        user_id=auth_user.id,
        song_id=seeded_songs[0].id,
        attempt_no=1,
        status=ChallengeStatus.PROCESSING,
        mode=ChallengeMode.UPLOAD,
        progress_percent=50,
    )
    db_session.add(ch)
    db_session.commit()
    res = client.get(f"/api/v1/challenges/{ch.id}/feedback", headers=auth_headers)
    assert res.status_code == 409


def test_feedback_not_found(client, auth_headers):
    res = client.get("/api/v1/challenges/9999/feedback", headers=auth_headers)
    assert res.status_code == 404


# ----- OpenAPI -----


def test_openapi_lists_challenge_routes(client):
    spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    assert "/api/v1/songs/{songId}/challenges" in paths
    assert "/api/v1/challenges/{challengeId}/status" in paths
    assert "/api/v1/challenges/{challengeId}/feedback" in paths
    schemas = spec["components"]["schemas"]
    score_props = schemas["FeedbackScores"]["properties"]
    assert {"overall", "pitch", "rhythm", "breath"} <= score_props.keys()
    assert "total" not in score_props
    section_props = schemas["SectionFeedback"]["properties"]
    assert "category" in section_props
    feedback_props = schemas["FeedbackResponse"]["properties"]
    assert "is_mastered" in feedback_props
