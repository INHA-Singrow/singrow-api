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
) -> Challenge:
    ch = Challenge(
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
    assert body["pagination"]["total"] == 0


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
    assert body["pagination"]["total"] == 2
    assert len(body["items"]) == 2
    song_ids = {item["id"] for item in body["items"]}
    assert song_ids == {seeded_songs[0].id, seeded_songs[1].id}


def test_history_songs_aggregates_by_song(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    target = seeded_songs[0]
    for i, score in enumerate([70.0, 80.0, 90.0], start=1):
        _make_completed_challenge(
            db_session, user_id=auth_user.id, song_id=target.id,
            attempt_no=i, total=score,
        )
    db_session.commit()

    body = client.get("/api/v1/history/songs", headers=auth_headers).json()
    assert body["pagination"]["total"] == 1
    item = body["items"][0]
    assert item["id"] == target.id
    assert item["recent_score"] == 90.0
    assert "total_attempts" not in item
    assert "best_score" not in item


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
        attempt_no=1, total=95.0, is_mastered=True,
    )
    _make_completed_challenge(
        db_session, user_id=auth_user.id, song_id=seeded_songs[1].id,
        attempt_no=1, total=80.0, is_mastered=False,
    )
    db_session.commit()

    body = client.get(
        "/api/v1/history/songs?status=mastered", headers=auth_headers
    ).json()
    assert body["pagination"]["total"] == 1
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
    assert body["pagination"]["total"] == 1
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
    assert body["pagination"]["total"] == 0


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
    assert body["pagination"] == {
        "page": 1,
        "size": 2,
        "total": len(seeded_songs),
        "has_next": True,
    }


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


def test_feedback_history_returns_attempt_desc(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    song = seeded_songs[0]
    for i in range(1, 4):
        _make_completed_challenge(
            db_session, user_id=auth_user.id, song_id=song.id,
            attempt_no=i, total=70.0 + i * 5,
        )
    db_session.commit()

    body = client.get(
        f"/api/v1/history/songs/{song.id}/feedbacks", headers=auth_headers
    ).json()
    attempt_nos = [item["attempt_no"] for item in body["items"]]
    assert attempt_nos == [3, 2, 1]
    assert body["items"][0]["scores"]["total"] == 85.0
    assert "overall" not in body["items"][0]["scores"]
    assert body["items"][0]["isBestChallenge"] is True
    assert "summary" not in body["items"][0]
    assert "completed_at" not in body["items"][0]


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
    assert body["pagination"]["total"] == 1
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
    assert body["song_id"] == seeded_songs[0].id
    assert body["items"] == []


def test_score_series_attempt_ascending(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    song = seeded_songs[0]
    for i in range(1, 4):
        _make_completed_challenge(
            db_session, user_id=auth_user.id, song_id=song.id,
            attempt_no=i, total=60.0 + i * 10,
        )
    db_session.commit()

    body = client.get(
        f"/api/v1/history/songs/{song.id}/scores", headers=auth_headers
    ).json()
    attempts = [point["attempt_no"] for point in body["items"]]
    totals = [point["total"] for point in body["items"]]
    assert attempts == [1, 2, 3]
    assert totals == [70.0, 80.0, 90.0]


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
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/history/songs" in paths
    assert "/api/v1/history/songs/{songId}/feedbacks" in paths
    assert "/api/v1/history/songs/{songId}/scores" in paths
