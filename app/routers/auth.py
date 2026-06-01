import logging
from urllib.parse import urlencode

from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, Query, Request
from fastapi.responses import RedirectResponse

from app.config import get_settings
from app.core.exceptions import service_unavailable, unauthorized
from app.core.security import create_access_token
from app.deps import CurrentUser, DbSession
from app.schemas.auth import GoogleUserInfo, LogoutResponse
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


@router.get(
    "/oauth2/authorization/google",
    summary="구글 소셜 로그인",
    status_code=302,
    response_class=RedirectResponse,
    responses={
        302: {
            "description": "Google OAuth 로그인 화면으로 redirect",
            "content": {
                "text/plain": {
                    "example": (
                        "302 Redirect\n"
                        "Location: https://accounts.google.com/..."
                    )
                }
            },
        },
        503: {
            "description": "OAuth 설정 없음",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Google OAuth is not configured"
                    }
                }
            },
        },
    },
)
async def login_google(request: Request):
    oauth = _get_oauth()
    settings = get_settings()
    return await oauth.google.authorize_redirect(request, settings.google_redirect_uri)


@router.get("/oauth2/callback/google", summary="구글 OAuth 콜백")
async def callback_google(
    request: Request,
    db: DbSession,
    code: str = Query(..., description="Google OAuth 인증 후 전달되는 authorization code"),
    state: str = Query(..., description="OAuth 요청 검증용 state 값"),
):
    _ = (code, state)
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


@router.post(
    "/auth/logout",
    response_model=LogoutResponse,
    summary="로그아웃",
)
def logout(current_user: CurrentUser) -> LogoutResponse:
    return LogoutResponse(status="logged_out", user_id=str(current_user.id))
