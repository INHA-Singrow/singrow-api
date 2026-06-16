import json
from datetime import datetime, timedelta, timezone

from app.db.models.challenge import Challenge, ChallengeMode, ChallengeStatus
from app.db.models.feedback import Feedback
from app.schemas.auth import GoogleUserInfo
from app.services.auth_service import upsert_google_user


def _make_completed_challenge(
    db,
    *,
    user_id: int,
    song_id: int,
    attempt_no: int,
    total: float,
    is_mastered: bool = False,
    completed_at: datetime | None = None,
    challenge_id: int | None = None,
) -> Challenge:
    ch = Challenge(
        id=challenge_id,
        user_id=user_id,
        song_id=song_id,
        attempt_no=attempt_no,
        status=ChallengeStatus.COMPLETED,
        mode=ChallengeMode.UPLOAD,
        pitch_score=total - 1.0,
        rhythm_score=total + 0.5,
        breath_score=total - 2.0,
        total_score=total,
        is_mastered=is_mastered,
        progress_percent=100,
        completed_at=completed_at or datetime.now(timezone.utc),
    )
    db.add(ch)
    db.flush()
    db.add(
        Feedback(
            challenge_id=ch.id,
            summary=f"{attempt_no}회차 요약",
            pitch_text="pitch",
            rhythm_text="rhythm",
            breath_text="breath",
            chart_data_json=json.dumps([{"t": 0.0, "pitch_diff": 0.0, "rhythm_diff": 0.0, "breath_energy": 0.5}]),
        )
    )
    return ch


# ----- GET /history/songs -----


def test_history_songs_requires_auth(client):
    res = client.get("/api/v1/history/songs")
    assert res.status_code == 401


def test_history_songs_empty(client, auth_headers):
    res = client.get("/api/v1/history/songs", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["items"] == []
    assert "pagination" not in body


def test_history_songs_lists_attempted_songs(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=85.0,
    )
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=seeded_songs[1].id,
        attempt_no=1, total=78.0,
    )
    db_session.commit()

    body = client.get("/api/v1/history/songs", headers=auth_headers).json()
    assert len(body["items"]) == 2
    song_ids = {item["id"] for item in body["items"]}
    assert song_ids == {seeded_songs[0].id, seeded_songs[1].id}


def test_history_songs_aggregates_by_song(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    target = seeded_songs[0]
    base_completed_at = datetime(2026, 6, 1, 1, 2, 3, tzinfo=timezone.utc)
    for i, score in enumerate([80.0, 95.0, 80.0], start=1):
        _make_completed_challenge(
            db_session, user_id=auth_user.id, song_id=target.id,
            attempt_no=i, total=score,
            completed_at=base_completed_at + timedelta(days=i),
        )
    db_session.commit()

    body = client.get("/api/v1/history/songs", headers=auth_headers).json()
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert item["id"] == target.id
    assert item["recent_score"] == 95.0
    assert item["best_score"] == 95.0
    practice_date = datetime.fromisoformat(item["practice_date"])
    assert practice_date == (
        base_completed_at + timedelta(days=3)
    ).astimezone(timezone(timedelta(hours=9)))
    assert "total_attempts" not in item


def test_history_songs_sort_best(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    a, b, c = seeded_songs[0], seeded_songs[1], seeded_songs[2]
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=a.id, attempt_no=1, total=70.0
    )
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=b.id, attempt_no=1, total=95.0
    )
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=c.id, attempt_no=1, total=85.0
    )
    db_session.commit()

    body = client.get(
        "/api/v1/history/songs?sort=best", headers=auth_headers
    ).json()
    order = [item["id"] for item in body["items"]]
    assert order == [b.id, c.id, a.id]


def test_history_songs_sort_recent(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    now = datetime.now(timezone.utc)
    a, b, c = seeded_songs[0], seeded_songs[1], seeded_songs[2]
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=a.id, attempt_no=1, total=70.0,
        completed_at=now - timedelta(days=3),
    )
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=b.id, attempt_no=1, total=80.0,
        completed_at=now - timedelta(days=1),
    )
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=c.id, attempt_no=1, total=75.0,
        completed_at=now - timedelta(days=2),
    )
    db_session.commit()

    body = client.get(
        "/api/v1/history/songs?sort=recent", headers=auth_headers
    ).json()
    order = [item["id"] for item in body["items"]]
    assert order[0] == b.id  # 가장 최근


def test_history_songs_filter_mastered(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=90.0, is_mastered=False,
    )
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=seeded_songs[1].id,
        attempt_no=1, total=89.9, is_mastered=True,
    )
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=seeded_songs[2].id,
        attempt_no=1, total=80.53, is_mastered=True,
    )
    db_session.commit()

    body = client.get(
        "/api/v1/history/songs?status=mastered", headers=auth_headers
    ).json()
    assert len(body["items"]) == 1
    assert body["items"][0]["id"] == seeded_songs[0].id
    assert "is_mastered" not in body["items"][0]


def test_history_songs_filter_attempting(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=95.0, is_mastered=True,
    )
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=seeded_songs[1].id,
        attempt_no=1, total=80.0, is_mastered=False,
    )
    db_session.commit()

    body = client.get(
        "/api/v1/history/songs?status=attempting", headers=auth_headers
    ).json()
    assert len(body["items"]) == 1
    assert body["items"][0]["id"] == seeded_songs[1].id
    assert "is_mastered" not in body["items"][0]


def test_history_songs_other_user_isolated(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    other = upsert_google_user(
        db_session, GoogleUserInfo(sub="other|y", email="other@y.com", name="Other")
    )
    _make_completed_challenge(
        db_session, user_id=other.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=90.0,
    )
    db_session.commit()

    body = client.get("/api/v1/history/songs", headers=auth_headers).json()
    assert body["items"] == []
    assert "pagination" not in body


def test_history_songs_pagination(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    for i, song in enumerate(seeded_songs, start=1):
        _make_completed_challenge(
            db_session, user_id=auth_user.id, song_id=song.id,
            attempt_no=1, total=70.0 + i,
        )
    db_session.commit()

    body = client.get(
        "/api/v1/history/songs?page=1&size=2", headers=auth_headers
    ).json()
    assert len(body["items"]) == 2
    assert "pagination" not in body


def test_history_songs_invalid_page(client, auth_headers):
    res = client.get("/api/v1/history/songs?page=0", headers=auth_headers)
    assert res.status_code == 422


# ----- GET /history/songs/{id}/feedbacks -----


def test_feedback_history_requires_auth(client, seeded_songs):
    res = client.get(f"/api/v1/history/songs/{seeded_songs[0].id}/feedbacks")
    assert res.status_code == 401


def test_feedback_history_song_not_found(client, auth_headers):
    res = client.get(
        "/api/v1/history/songs/99999/feedbacks", headers=auth_headers
    )
    assert res.status_code == 404


def test_feedback_history_empty(client, seeded_songs, auth_headers):
    res = client.get(
        f"/api/v1/history/songs/{seeded_songs[0].id}/feedbacks",
        headers=auth_headers,
    )
    assert res.status_code == 200
    assert res.json()["items"] == []


def test_feedback_history_returns_global_attempt_numbers_ascending(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    song = seeded_songs[0]
    base_completed_at = datetime(2026, 6, 1, 12, 34, 56, tzinfo=timezone.utc)
    for i in range(1, 4):
        _make_completed_challenge(
            db_session, user_id=auth_user.id, song_id=song.id,
            attempt_no=i, total=70.0 + i * 5,
            completed_at=base_completed_at + timedelta(days=i),
        )
    db_session.commit()

    body = client.get(
        f"/api/v1/history/songs/{song.id}/feedbacks", headers=auth_headers
    ).json()
    attempt_nos = [item["attempt_no"] for item in body["items"]]
    assert attempt_nos == [1, 2, 3]
    practice_date = body["items"][2]["practice_date"]
    assert isinstance(practice_date, str)
    parsed_practice_date = datetime.fromisoformat(
        practice_date.replace("Z", "+00:00")
    )
    assert parsed_practice_date == (
        base_completed_at + timedelta(days=3)
    ).astimezone(timezone(timedelta(hours=9)))
    assert parsed_practice_date.utcoffset() == timedelta(hours=9)
    assert body["items"][2]["scores"]["total"] == 85.0
    assert "overall" not in body["items"][0]["scores"]
    assert body["items"][2]["isBestChallenge"] is True
    assert "summary" not in body["items"][0]
    assert "completed_at" not in body["items"][0]


def test_feedback_history_attempt_numbers_match_scores_for_sparse_challenge_ids(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    song = seeded_songs[0]
    base_completed_at = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)
    for idx, challenge_id in enumerate([128, 130, 135], start=1):
        _make_completed_challenge(
            db_session,
            user_id=auth_user.id,
            song_id=song.id,
            attempt_no=100 + idx,
            total=60.0 + idx * 10,
            completed_at=base_completed_at + timedelta(days=idx),
            challenge_id=challenge_id,
        )
    db_session.commit()

    feedback_body = client.get(
        f"/api/v1/history/songs/{song.id}/feedbacks",
        headers=auth_headers,
    ).json()
    score_body = client.get(
        f"/api/v1/history/songs/{song.id}/scores",
        headers=auth_headers,
    ).json()

    assert [item["challenge_id"] for item in feedback_body["items"]] == [
        128,
        130,
        135,
    ]
    assert [item["attempt_no"] for item in feedback_body["items"]] == [1, 2, 3]
    assert [
        (item["attempt_no"], item["practice_date"], item["scores"]["total"])
        for item in feedback_body["items"]
    ] == [
        (item["attempt_no"], item["practice_date"], item["total"])
        for item in score_body["items"]
    ]

    page_body = client.get(
        f"/api/v1/history/songs/{song.id}/feedbacks?page=2&size=1",
        headers=auth_headers,
    ).json()
    assert [item["attempt_no"] for item in page_body["items"]] == [2]


def test_feedback_history_excludes_processing(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    song = seeded_songs[0]
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=song.id,
        attempt_no=1, total=80.0,
    )
    db_session.add(
        Challenge(
            user_id=auth_user.id,
            song_id=song.id,
            attempt_no=2,
            status=ChallengeStatus.PROCESSING,
            mode=ChallengeMode.UPLOAD,
            progress_percent=50,
        )
    )
    db_session.commit()

    body = client.get(
        f"/api/v1/history/songs/{song.id}/feedbacks", headers=auth_headers
    ).json()
    assert len(body["items"]) == 1
    assert body["items"][0]["attempt_no"] == 1


def test_feedback_history_other_user_isolated(
    client, seeded_songs, auth_headers, db_session
):
    other = upsert_google_user(
        db_session, GoogleUserInfo(sub="other|z", email="other@z.com", name="Other")
    )
    _make_completed_challenge(
        db_session, user_id=other.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=90.0,
    )
    db_session.commit()

    body = client.get(
        f"/api/v1/history/songs/{seeded_songs[0].id}/feedbacks",
        headers=auth_headers,
    ).json()
    assert body["items"] == []


# ----- GET /history/songs/{id}/scores -----


def test_score_series_requires_auth(client, seeded_songs):
    res = client.get(f"/api/v1/history/songs/{seeded_songs[0].id}/scores")
    assert res.status_code == 401


def test_score_series_song_not_found(client, auth_headers):
    res = client.get("/api/v1/history/songs/99999/scores", headers=auth_headers)
    assert res.status_code == 404


def test_score_series_empty(client, seeded_songs, auth_headers):
    res = client.get(
        f"/api/v1/history/songs/{seeded_songs[0].id}/scores",
        headers=auth_headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["items"] == []


def test_score_series_attempt_ascending(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    song = seeded_songs[0]
    base_completed_at = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)
    for idx, db_attempt_no in enumerate([15, 1, 13], start=1):
        _make_completed_challenge(
            db_session, user_id=auth_user.id, song_id=song.id,
            attempt_no=db_attempt_no,
            total=60.0 + idx * 10,
            completed_at=base_completed_at + timedelta(days=idx),
        )
    db_session.commit()

    body = client.get(
        f"/api/v1/history/songs/{song.id}/scores", headers=auth_headers
    ).json()
    attempts = [point["attempt_no"] for point in body["items"]]
    totals = [point["total"] for point in body["items"]]
    practice_dates = [
        datetime.fromisoformat(point["practice_date"].replace("Z", "+00:00"))
        for point in body["items"]
    ]
    assert attempts == [1, 2, 3]
    assert totals == [70.0, 80.0, 90.0]
    assert practice_dates == sorted(practice_dates)
    assert practice_dates[0] == (
        base_completed_at + timedelta(days=1)
    ).astimezone(timezone(timedelta(hours=9)))
    assert all(d.utcoffset() == timedelta(hours=9) for d in practice_dates)


def test_score_series_limit(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    song = seeded_songs[0]
    for i in range(1, 6):
        _make_completed_challenge(
            db_session, user_id=auth_user.id, song_id=song.id,
            attempt_no=i, total=70.0 + i,
        )
    db_session.commit()

    body = client.get(
        f"/api/v1/history/songs/{song.id}/scores?limit=3",
        headers=auth_headers,
    ).json()
    assert len(body["items"]) == 3


# ----- OpenAPI -----


def test_openapi_lists_history_routes(client):
    spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    assert "/api/v1/history/songs" in paths
    assert "/api/v1/history/songs/{songId}/feedbacks" in paths
    assert "/api/v1/history/songs/{songId}/scores" in paths
    history_song_params = paths["/api/v1/history/songs"]["get"]["parameters"]
    status_param = next(p for p in history_song_params if p["name"] == "status")
    assert "90.0" in status_param["description"]
    song_history_props = spec["components"]["schemas"]["SongHistoryItem"][
        "properties"
    ]
    assert "practice_date" in song_history_props
    assert "best_score" in song_history_props
    feedback_props = spec["components"]["schemas"]["FeedbackHistoryItem"][
        "properties"
    ]
    assert "practice_date" in feedback_props
    score_props = spec["components"]["schemas"]["ScorePoint"]["properties"]
    assert "practice_date" in score_props
