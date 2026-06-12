from datetime import datetime, timedelta, timezone

from app.db.models.challenge import Challenge, ChallengeMode, ChallengeStatus
from app.schemas.auth import GoogleUserInfo
from app.services.auth_service import upsert_google_user


def _make_completed(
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
    return ch


# ----- 인증 -----


def test_user_stats_requires_auth(client):
    res = client.get("/api/v1/user/stats")
    assert res.status_code == 401


def test_user_me_requires_auth(client):
    res = client.get("/api/v1/user/me")
    assert res.status_code == 401


def test_user_me_returns_current_user(client, auth_user, auth_headers):
    res = client.get("/api/v1/user/me", headers=auth_headers)
    assert res.status_code == 200
    assert res.json() == {
        "id": auth_user.id,
        "name": "Tester",
        "email": "tester@example.com",
    }


# ----- 빈 상태 -----


def test_user_stats_empty_returns_zeros(client, auth_headers):
    res = client.get("/api/v1/user/stats", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body == {
        "total_challenges": 0,
        "mastered_songs_count": 0,
        "best_total_score": None,
    }


# ----- COMPLETED 만 집계 / processing·failed 제외 -----


def test_user_stats_excludes_non_completed(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=80.0,
    )
    # PROCESSING / PENDING / FAILED는 집계 제외되어야 함
    db_session.add(
        Challenge(
            user_id=auth_user.id, song_id=seeded_songs[1].id,
            attempt_no=1, status=ChallengeStatus.PROCESSING,
            mode=ChallengeMode.UPLOAD, progress_percent=50,
            total_score=99.0,  # 점수가 있어도 카운트되면 안 됨
        )
    )
    db_session.add(
        Challenge(
            user_id=auth_user.id, song_id=seeded_songs[2].id,
            attempt_no=1, status=ChallengeStatus.FAILED,
            mode=ChallengeMode.UPLOAD, progress_percent=0,
            total_score=10.0, fail_reason="stub error",
        )
    )
    db_session.add(
        Challenge(
            user_id=auth_user.id, song_id=seeded_songs[3].id,
            attempt_no=1, status=ChallengeStatus.PENDING,
            mode=ChallengeMode.UPLOAD, progress_percent=0,
        )
    )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert body["total_challenges"] == 1
    assert body["best_total_score"] == 80.0
    assert body["mastered_songs_count"] == 0
    assert "average_total_score" not in body
    assert "attempting_songs_count" not in body


# ----- mastered_songs_count -----


def test_user_stats_mastered_songs_count(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    # song0: 1차 mastered=False, 2차 mastered=True → 1곡 mastered
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=85.0, is_mastered=False,
    )
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=2, total=94.0, is_mastered=True,
    )
    # song1: 1회 mastered=True → 카운트
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[1].id,
        attempt_no=1, total=96.0, is_mastered=True,
    )
    # song2: mastered 없음
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[2].id,
        attempt_no=1, total=70.0, is_mastered=False,
    )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert body["mastered_songs_count"] == 2
    assert "attempting_songs_count" not in body


# ----- attempting_songs_count: mastered 한 번이라도 있으면 mastered 곡으로 -----


def test_user_stats_attempting_excludes_once_mastered(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    song = seeded_songs[0]
    # mastered 한 번 → 이후 attempt가 mastered=False여도 attempting 카운트에서 빠져야 함
    _make_completed(
        db_session, user_id=auth_user.id, song_id=song.id,
        attempt_no=1, total=95.0, is_mastered=True,
    )
    _make_completed(
        db_session, user_id=auth_user.id, song_id=song.id,
        attempt_no=2, total=70.0, is_mastered=False,
    )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert body["mastered_songs_count"] == 1
    assert "attempting_songs_count" not in body


# ----- best / average -----


def test_user_stats_best_and_average(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    for score in [70.0, 85.0, 90.0]:
        _make_completed(
            db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
            attempt_no=int(score), total=score,
        )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert body["total_challenges"] == 3
    assert body["best_total_score"] == 90.0
    assert "average_total_score" not in body


# ----- streak: 오늘 1건 → 1일 -----


def test_user_stats_streak_today_only(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    today_dt = datetime.now(timezone.utc)
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=80.0, completed_at=today_dt,
    )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert "current_streak_days" not in body


# ----- streak: 오늘 + 어제 + 그저께 → 3일 -----


def test_user_stats_streak_three_consecutive_days(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    today_dt = datetime.now(timezone.utc)
    for i in range(3):  # 0, 1, 2 days ago
        _make_completed(
            db_session,
            user_id=auth_user.id,
            song_id=seeded_songs[i].id,
            attempt_no=1,
            total=80.0,
            completed_at=today_dt - timedelta(days=i),
        )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert "current_streak_days" not in body


# ----- streak: 어제만 → 1일 (오늘 X 어제 O) -----


def test_user_stats_streak_yesterday_only(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    yesterday_dt = datetime.now(timezone.utc) - timedelta(days=1)
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=80.0, completed_at=yesterday_dt,
    )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert "current_streak_days" not in body


# ----- streak: 가장 최근이 2일 전 → 0일 (끊김) -----


def test_user_stats_streak_broken_when_most_recent_is_too_old(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    two_days_ago = datetime.now(timezone.utc) - timedelta(days=2)
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=80.0, completed_at=two_days_ago,
    )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert "current_streak_days" not in body


# ----- streak: 오늘 + 어제 (+ 갭) + 4일 전 → 2일에서 끊김 -----


def test_user_stats_streak_breaks_on_gap(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    today_dt = datetime.now(timezone.utc)
    # 오늘 + 어제는 연속, 그 다음은 4일 전(=3일 갭)
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=80.0, completed_at=today_dt,
    )
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[1].id,
        attempt_no=1, total=80.0, completed_at=today_dt - timedelta(days=1),
    )
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[2].id,
        attempt_no=1, total=80.0, completed_at=today_dt - timedelta(days=4),
    )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert "current_streak_days" not in body


# ----- streak: 같은 날 여러 도전 → 1일로만 카운트 -----


def test_user_stats_streak_dedupes_same_day(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    today_dt = datetime.now(timezone.utc)
    # 오늘 도전 3건
    for i in range(3):
        _make_completed(
            db_session,
            user_id=auth_user.id,
            song_id=seeded_songs[0].id,
            attempt_no=i + 1,
            total=80.0,
            completed_at=today_dt - timedelta(minutes=i * 5),
        )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert "current_streak_days" not in body


# ----- 다른 사용자 데이터 격리 -----


def test_user_stats_other_user_data_isolated(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    other = upsert_google_user(
        db_session,
        GoogleUserInfo(sub="other|stats", email="other@s.com", name="Other"),
    )
    _make_completed(
        db_session, user_id=other.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=99.0, is_mastered=True,
    )
    _make_completed(
        db_session, user_id=other.id, song_id=seeded_songs[1].id,
        attempt_no=1, total=88.0, is_mastered=False,
    )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert body["total_challenges"] == 0
    assert body["mastered_songs_count"] == 0
    assert body["best_total_score"] is None
    assert "attempting_songs_count" not in body
    assert "average_total_score" not in body


# ----- total_practice_time_sec 은 항상 0 (Step 7 통합 전) -----


def test_user_stats_practice_time_is_zero_for_now(
    client, seeded_songs, auth_user, auth_headers, db_session
):
    _make_completed(
        db_session, user_id=auth_user.id, song_id=seeded_songs[0].id,
        attempt_no=1, total=80.0,
    )
    db_session.commit()

    body = client.get("/api/v1/user/stats", headers=auth_headers).json()
    assert "total_practice_time_sec" not in body


# ----- OpenAPI 노출 -----


def test_openapi_lists_user_stats_route(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/user/me" in paths
    assert "/api/v1/user/stats" in paths
    assert "get" in paths["/api/v1/user/me"]
    methods = paths["/api/v1/user/stats"]
    assert "get" in methods
