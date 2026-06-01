from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.config import get_settings
from app.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
)
from app.db.models.user import User
from app.schemas.auth import GoogleUserInfo
from app.services.auth_service import upsert_google_user


# ----- core/security -----


def test_create_and_decode_token_roundtrip():
    token = create_access_token(subject=42, extra_claims={"email": "x@y.z"})
    payload = decode_access_token(token)
    assert payload["sub"] == "42"
    assert payload["email"] == "x@y.z"
    assert "exp" in payload and "iat" in payload


def test_decode_invalid_token_raises():
    with pytest.raises(TokenError):
        decode_access_token("not-a-jwt")


def test_decode_expired_token_raises():
    settings = get_settings()
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    token = jwt.encode(
        {"sub": "1", "exp": int(past.timestamp())},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(TokenError):
        decode_access_token(token)


def test_decode_token_wrong_secret_raises():
    bad = jwt.encode({"sub": "1"}, "wrong-secret", algorithm="HS256")
    with pytest.raises(TokenError):
        decode_access_token(bad)


# ----- services/auth_service.upsert_google_user -----


def test_upsert_creates_new_user(db_session):
    info = GoogleUserInfo(sub="g-1", email="new@example.com", name="New User", picture="http://p")
    user = upsert_google_user(db_session, info)
    assert user.id is not None
    assert user.google_sub == "g-1"
    assert user.email == "new@example.com"
    assert user.nickname == "New User"
    assert user.profile_image_url == "http://p"


def test_upsert_updates_existing_user_email_and_picture(db_session):
    db_session.add(User(google_sub="g-2", email="old@x.com", nickname="Old", profile_image_url=None))
    db_session.commit()

    info = GoogleUserInfo(sub="g-2", email="new@x.com", name="Old", picture="http://new")
    user = upsert_google_user(db_session, info)
    assert user.email == "new@x.com"
    assert user.profile_image_url == "http://new"


def test_upsert_falls_back_to_email_prefix_for_nickname(db_session):
    info = GoogleUserInfo(sub="g-3", email="dave@x.com", name=None, picture=None)
    user = upsert_google_user(db_session, info)
    assert user.nickname == "dave"


# ----- routers (HTTP) -----


def test_logout_requires_token(client):
    res = client.post("/api/v1/auth/logout")
    assert res.status_code == 401


def test_logout_with_invalid_token(client):
    res = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert res.status_code == 401


def test_logout_with_valid_token(client, db_session):
    user = upsert_google_user(
        db_session,
        GoogleUserInfo(sub="g-ok", email="ok@x.com", name="OK"),
    )
    token = create_access_token(subject=user.id, extra_claims={"email": user.email})
    res = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "logged_out"


def test_logout_rejects_token_for_unknown_user(client):
    # 토큰은 유효하지만 DB에 그 user.id가 없으면 401
    token = create_access_token(subject=999999)
    res = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 401


def test_login_endpoint_503_when_google_unconfigured(client, monkeypatch):
    # 기본 .env 에는 GOOGLE_CLIENT_ID 가 비어있음 → 503
    monkeypatch.setattr(get_settings(), "google_client_id", "")
    monkeypatch.setattr(get_settings(), "google_client_secret", "")
    # 모듈 캐시에 oauth가 잡혀있을 수 있으니 초기화
    from app.routers import auth as auth_module
    auth_module._oauth = None

    res = client.get("/api/v1/oauth2/authorization/google", follow_redirects=False)
    assert res.status_code == 503


def test_openapi_lists_auth_routes(client):
    spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    assert "/api/v1/oauth2/authorization/google" in paths
    assert "/api/v1/oauth2/callback/google" in paths
    assert "/api/v1/auth/logout" in paths
    login_responses = paths["/api/v1/oauth2/authorization/google"]["get"][
        "responses"
    ]
    assert "302" in login_responses
    assert "200" not in login_responses
    assert (
        login_responses["302"]["content"]["text/plain"]["example"]
        == "302 Redirect\nLocation: https://accounts.google.com/..."
    )
