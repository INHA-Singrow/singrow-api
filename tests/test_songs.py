import io
from datetime import datetime, timedelta, timezone

from app.db.models.challenge import Challenge, ChallengeMode, ChallengeStatus
from app.utils.youtube import extract_youtube_video_id


# ----- GET /songs (list + search + pagination) -----


def test_extract_youtube_video_id_handles_common_url_formats():
    assert (
        extract_youtube_video_id("https://youtu.be/AXx3pu6YQmQ?list=abc")
        == "AXx3pu6YQmQ"
    )
    assert (
        extract_youtube_video_id("https://www.youtube.com/watch?v=AXx3pu6YQmQ")
        == "AXx3pu6YQmQ"
    )
    assert (
        extract_youtube_video_id("https://www.youtube.com/embed/AXx3pu6YQmQ")
        == "AXx3pu6YQmQ"
    )
    assert extract_youtube_video_id("not-a-youtube-url") is None


def test_list_songs_empty(client):
    res = client.get("/api/v1/songs")
    assert res.status_code == 200
    body = res.json()
    assert body["items"] == []
    assert body["pagination"]["total"] == 0
    assert body["pagination"]["has_next"] is False


def test_list_songs_returns_all(client, seeded_songs):
    res = client.get("/api/v1/songs")
    assert res.status_code == 200
    body = res.json()
    assert body["pagination"]["total"] == len(seeded_songs)
    assert len(body["items"]) == len(seeded_songs)
    assert "cover_image_url" in body["items"][0]
    assert "youtube_video_id" in body["items"][0]
    assert "youtube_url" not in body["items"][0]
    titles = {item["title"] for item in body["items"]}
    assert {"Dynamite", "Spring Day", "LILAC", "Through the Night", "HYPE BOY"} <= titles


def test_search_by_artist(client, seeded_songs):
    res = client.get("/api/v1/songs", params={"q": "IU"})
    assert res.status_code == 200
    items = res.json()["items"]
    assert {item["title"] for item in items} == {"LILAC", "Through the Night"}


def test_search_by_title_partial(client, seeded_songs):
    res = client.get("/api/v1/songs", params={"q": "dyna"})
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) == 1
    assert items[0]["title"] == "Dynamite"


def test_search_no_match(client, seeded_songs):
    res = client.get("/api/v1/songs", params={"q": "잘못된검색어xyz"})
    assert res.status_code == 200
    body = res.json()
    assert body["items"] == []
    assert body["pagination"]["total"] == 0


def test_pagination_first_page_has_next(client, seeded_songs):
    res = client.get("/api/v1/songs", params={"page": 1, "size": 2})
    assert res.status_code == 200
    body = res.json()
    assert len(body["items"]) == 2
    assert body["pagination"] == {
        "page": 1,
        "size": 2,
        "total": 5,
        "has_next": True,
    }


def test_pagination_last_page_no_next(client, seeded_songs):
    res = client.get("/api/v1/songs", params={"page": 3, "size": 2})
    body = res.json()
    assert len(body["items"]) == 1
    assert body["pagination"]["has_next"] is False


def test_pagination_invalid_page(client):
    res = client.get("/api/v1/songs", params={"page": 0})
    assert res.status_code == 422


def test_pagination_size_too_large(client):
    res = client.get("/api/v1/songs", params={"size": 1000})
    assert res.status_code == 422


# ----- GET /songs/{songId} (detail) -----


def test_song_detail_with_sections(client, seeded_songs):
    target = next(s for s in seeded_songs if s.title == "Dynamite")
    res = client.get(f"/api/v1/songs/{target.id}")
    assert res.status_code == 200
    body = res.json()
    assert body["title"] == "Dynamite"
    assert body["artist"] == "BTS"
    assert "youtube_video_id" in body
    assert "youtube_url" not in body
    assert body["cover_image_url"] is None
    assert "duration_sec" not in body
    assert "genre" not in body
    assert len(body["sections"]) == 2
    assert body["sections"][0]["label"] == "Intro"


def test_song_detail_without_sections(client, seeded_songs):
    target = next(s for s in seeded_songs if s.title == "LILAC")
    res = client.get(f"/api/v1/songs/{target.id}")
    assert res.status_code == 200
    assert res.json()["sections"] == []


def test_song_detail_not_found(client, seeded_songs):
    res = client.get("/api/v1/songs/99999")
    assert res.status_code == 404


# ----- POST /songs/recommend (stub) -----


def test_recommend_stub_returns_up_to_5(client, seeded_songs):
    fake_audio = io.BytesIO(b"fake audio bytes")
    res = client.post(
        "/api/v1/songs/recommend",
        files={"voice_file": ("test.mp3", fake_audio, "audio/mpeg")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert "method" not in body
    assert 0 < len(body["items"]) <= 5
    first = body["items"][0]
    assert set(first.keys()) == {
        "id",
        "title",
        "artist",
        "cover_image_url",
        "rank",
    }
    assert first["rank"] == 1
    assert "youtube_video_id" not in first
    assert "youtube_url" not in first


def test_recommend_stub_empty_db(client):
    fake_audio = io.BytesIO(b"x")
    res = client.post(
        "/api/v1/songs/recommend",
        files={"voice_file": ("t.mp3", fake_audio, "audio/mpeg")},
    )
    assert res.status_code == 200
    assert res.json()["items"] == []


def test_recommend_missing_file_returns_422(client):
    res = client.post("/api/v1/songs/recommend")
    assert res.status_code == 422


# ----- GET /songs/last-practice (auth required) -----


def _add_completed_practice(
    db_session,
    *,
    user_id: int,
    song_id: int,
    attempt_no: int,
    total_score: float,
    completed_at: datetime,
) -> Challenge:
    challenge = Challenge(
        user_id=user_id,
        song_id=song_id,
        attempt_no=attempt_no,
        status=ChallengeStatus.COMPLETED,
        mode=ChallengeMode.UPLOAD,
        is_mastered=total_score >= 90.0,
        progress_percent=100,
        total_score=total_score,
        completed_at=completed_at,
    )
    db_session.add(challenge)
    db_session.flush()
    return challenge


def test_last_practice_requires_auth(client):
    res = client.get("/api/v1/songs/last-practice")
    assert res.status_code == 401


def test_last_practice_none_when_user_has_no_challenge(client, auth_user, auth_headers):
    res = client.get("/api/v1/songs/last-practice", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body == {"items": []}


def test_last_practice_returns_song_when_user_has_challenge(
    client, db_session, seeded_songs, auth_user, auth_headers
):
    song = seeded_songs[0]
    completed_at = datetime(2026, 6, 2, 17, 54, tzinfo=timezone.utc)
    challenge = _add_completed_practice(
        db_session,
        user_id=auth_user.id,
        song_id=song.id,
        attempt_no=1,
        total_score=88.0,
        completed_at=completed_at,
    )
    auth_user.last_challenge_id = challenge.id
    db_session.commit()

    res = client.get("/api/v1/songs/last-practice", headers=auth_headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["items"][0]["id"] == song.id
    assert body["items"][0]["title"] == song.title
    assert body["items"][0]["recent_score"] == 88.0
    practice_date = datetime.fromisoformat(body["items"][0]["practice_date"])
    assert practice_date == completed_at.astimezone(
        timezone(timedelta(hours=9))
    )
    assert "cover_image_url" in body["items"][0]
    assert "youtube_video_id" not in body["items"][0]
    assert "youtube_url" not in body["items"][0]


def test_last_practice_uses_latest_score_unlike_history_best_score(
    client, db_session, seeded_songs, auth_user, auth_headers
):
    base = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)
    include_song = seeded_songs[0]
    exclude_song = seeded_songs[1]

    _add_completed_practice(
        db_session,
        user_id=auth_user.id,
        song_id=include_song.id,
        attempt_no=1,
        total_score=95.0,
        completed_at=base,
    )
    _add_completed_practice(
        db_session,
        user_id=auth_user.id,
        song_id=include_song.id,
        attempt_no=2,
        total_score=80.0,
        completed_at=base + timedelta(days=1),
    )
    _add_completed_practice(
        db_session,
        user_id=auth_user.id,
        song_id=exclude_song.id,
        attempt_no=1,
        total_score=80.0,
        completed_at=base + timedelta(days=2),
    )
    _add_completed_practice(
        db_session,
        user_id=auth_user.id,
        song_id=exclude_song.id,
        attempt_no=2,
        total_score=92.0,
        completed_at=base + timedelta(days=3),
    )
    db_session.commit()

    body = client.get("/api/v1/songs/last-practice", headers=auth_headers).json()
    items_by_id = {item["id"]: item for item in body["items"]}

    assert include_song.id in items_by_id
    assert items_by_id[include_song.id]["recent_score"] == 80.0
    assert exclude_song.id not in items_by_id


# ----- OpenAPI -----


def test_openapi_lists_song_routes(client):
    spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    assert "/api/v1/songs" in paths
    assert "/api/v1/songs/{songId}" in paths
    assert "/api/v1/songs/recommend" in paths
    assert "/api/v1/songs/last-practice" in paths
    schemas = spec["components"]["schemas"]
    song_props = schemas["SongPublic"]["properties"]
    assert "cover_image_url" in song_props
    assert "youtube_video_id" in song_props
    assert "youtube_url" not in song_props
    recommendation_props = schemas["SongRecommendationItem"]["properties"]
    assert set(recommendation_props.keys()) == {
        "id",
        "title",
        "artist",
        "cover_image_url",
        "rank",
    }
    continue_practice_props = schemas["ContinuePracticeItem"]["properties"]
    assert "practice_date" in continue_practice_props
    recommend_body = schemas[
        "Body_recommend_api_v1_songs_recommend_post"
    ]["properties"]
    assert "voice_file" in recommend_body
