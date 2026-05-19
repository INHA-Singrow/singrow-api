import logging
from urllib.parse import urlencode

from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from app.config import get_settings
from app.core.exceptions import service_unavailable, unauthorized
from app.core.security import create_access_token
from app.deps import CurrentUser, DbSession
from app.schemas.auth import GoogleUserInfo
from app.services.auth_service import build_oauth, upsert_google_user

logger = logging.getLogger(__name__)

router = APIRouter(tags=["auth"])

_oauth = None


def _get_oauth():
    global _oauth
    settings = get_settings()
    if not settings.google_client_id or not settings.google_client_secret:
        raise service_unavailable("Google OAuth is not configured")
    if _oauth is None:
        _oauth = build_oauth(settings)
    return _oauth


@router.get("/oauth2/authorization/google", summary="Google 로그인 시작")
async def login_google(request: Request):
    oauth = _get_oauth()
    settings = get_settings()
    return await oauth.google.authorize_redirect(request, settings.google_redirect_uri)


@router.get("/oauth2/callback/google", summary="Google OAuth 콜백")
async def callback_google(request: Request, db: DbSession):
    oauth = _get_oauth()
    settings = get_settings()
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as exc:
        logger.warning("OAuth callback failed: %s", exc)
        raise unauthorized(f"OAuth failed: {exc.error}")

    userinfo_raw = token.get("userinfo") or await oauth.google.userinfo(token=token)
    info = GoogleUserInfo(**dict(userinfo_raw))

    user = upsert_google_user(db, info)
    access_token = create_access_token(subject=user.id, extra_claims={"email": user.email})

    fragment = urlencode(
        {
            "token": access_token,
            "token_type": "bearer",
            "expires_in": settings.jwt_expire_minutes * 60,
        }
    )
    return RedirectResponse(f"{settings.frontend_redirect_url}#{fragment}", status_code=302)


@router.post("/auth/logout", summary="로그아웃 (클라이언트 토큰 폐기)")
def logout(current_user: CurrentUser) -> dict[str, str]:
    return {"status": "logged_out", "user_id": str(current_user.id)}
