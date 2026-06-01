import io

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
    assert body["duration_sec"] == 199
    assert len(body["sections"]) == 2
    labels = [sec["label"] for sec in body["sections"]]
    assert "Intro" in labels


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
    assert body["method"] == "stub"
    assert 0 < len(body["items"]) <= 5
    first = body["items"][0]
    assert {
        "song",
        "score",
        "reason",
        "match_reason",
        "pitch_range_match",
        "difficulty_match",
        "analysis_status",
    } <= first.keys()
    assert "cover_image_url" in first["song"]
    assert "youtube_video_id" in first["song"]
    assert "youtube_url" not in first["song"]
    assert first["analysis_status"] == "stub"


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


def test_last_practice_requires_auth(client):
    res = client.get("/api/v1/songs/last-practice")
    assert res.status_code == 401


def test_last_practice_none_when_user_has_no_challenge(client, auth_user, auth_headers):
    res = client.get("/api/v1/songs/last-practice", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body == {"song": None, "last_challenge_id": None}


def test_last_practice_returns_song_when_user_has_challenge(
    client, db_session, seeded_songs, auth_user, auth_headers
):
    song = seeded_songs[0]
    challenge = Challenge(
        user_id=auth_user.id,
        song_id=song.id,
        attempt_no=1,
        status=ChallengeStatus.COMPLETED,
        mode=ChallengeMode.UPLOAD,
        is_mastered=False,
        progress_percent=100,
    )
    db_session.add(challenge)
    db_session.flush()
    auth_user.last_challenge_id = challenge.id
    db_session.commit()

    res = client.get("/api/v1/songs/last-practice", headers=auth_headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["last_challenge_id"] == challenge.id
    assert body["song"]["id"] == song.id
    assert body["song"]["title"] == song.title
    assert "cover_image_url" in body["song"]
    assert "youtube_video_id" in body["song"]
    assert "youtube_url" not in body["song"]


# ----- OpenAPI -----


def test_openapi_lists_song_routes(client):
    spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    assert "/api/v1/songs" in paths
    assert "/api/v1/songs/{song_id}" in paths
    assert "/api/v1/songs/recommend" in paths
    assert "/api/v1/songs/last-practice" in paths
    schemas = spec["components"]["schemas"]
    song_props = schemas["SongPublic"]["properties"]
    assert "cover_image_url" in song_props
    assert "youtube_video_id" in song_props
    assert "youtube_url" not in song_props
    recommendation_props = schemas["SongRecommendationItem"]["properties"]
    assert {"song", "score", "reason", "match_reason", "analysis_status"} <= recommendation_props.keys()
    recommend_body = schemas[
        "Body_recommend_api_v1_songs_recommend_post"
    ]["properties"]
    assert "voice_file" in recommend_body
