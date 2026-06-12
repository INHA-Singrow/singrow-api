from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel, ConfigDict
from starlette.middleware.sessions import SessionMiddleware

from app.config import get_settings
from app.routers import auth as auth_router
from app.routers import challenge as challenge_router
from app.routers import history as history_router
from app.routers import song as song_router
from app.routers import user as user_router
from app.schemas.challenge import FEEDBACK_RESPONSE_EXAMPLE
from app.schemas.history import (
    FEEDBACK_HISTORY_ITEM_EXAMPLE,
    SCORE_SERIES_EXAMPLE,
    SONG_HISTORY_ITEM_EXAMPLE,
)
from app.schemas.song import (
    CONTINUE_PRACTICE_ITEM_EXAMPLE,
    RECOMMEND_SONG_EXAMPLE,
    SONG_EXAMPLE,
    PAGINATION_EXAMPLE,
)

settings = get_settings()


class HealthResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "ok",
            }
        }
    )

    status: str


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.jwt_secret_key,
    same_site="lax",
    https_only=settings.app_env == "production",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router, prefix="/api/v1")
app.include_router(song_router.router, prefix="/api/v1")
app.include_router(challenge_router.song_challenges_router, prefix="/api/v1")
app.include_router(challenge_router.challenges_router, prefix="/api/v1")
app.include_router(history_router.router, prefix="/api/v1")
app.include_router(user_router.router, prefix="/api/v1")


@app.get(
    "/api/v1/health",
    tags=["meta"],
    response_model=HealthResponse,
    summary="서버 상태 확인",
)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


SONG_LIST_EXAMPLE = {
    "items": [SONG_EXAMPLE],
    "pagination": PAGINATION_EXAMPLE,
}

SONG_DETAIL_EXAMPLE = SONG_EXAMPLE

RECOMMEND_RESPONSE_EXAMPLE = {
    "items": [RECOMMEND_SONG_EXAMPLE],
}

LAST_PRACTICE_EXAMPLE = {
    "items": [CONTINUE_PRACTICE_ITEM_EXAMPLE],
}

CHALLENGE_CREATE_EXAMPLE = {
    "challenge_id": 123,
    "status": "PENDING",
    "attempt_no": 1,
}

CHALLENGE_STATUS_EXAMPLE = {
    "challenge_id": 123,
    "status": "PROCESSING",
    "progress_percent": 60,
    "step_message": "음성 분석 중입니다.",
    "fail_reason": None,
}

HISTORY_SONGS_EXAMPLE = {
    "items": [SONG_HISTORY_ITEM_EXAMPLE],
}

FEEDBACK_HISTORY_EXAMPLE = {
    "items": [FEEDBACK_HISTORY_ITEM_EXAMPLE],
}

LOGOUT_EXAMPLE = {
    "status": "logged_out",
    "user_id": "1",
}

USER_ME_EXAMPLE = {
    "id": 1,
    "name": "손하은",
    "email": "son@example.com",
}

HEALTH_EXAMPLE = {"status": "ok"}

OAUTH_LOGIN_REDIRECT_EXAMPLE = (
    "302 Redirect\nLocation: https://accounts.google.com/..."
)

OAUTH_CALLBACK_REDIRECT_EXAMPLE = (
    "302 Redirect\n"
    "Location: {FRONTEND_REDIRECT_URL}"
    "#token=ACCESS_TOKEN&token_type=bearer&expires_in=3600"
)


def custom_openapi() -> dict:
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        routes=app.routes,
    )
    feedback_schema = schema.get("components", {}).get("schemas", {}).get(
        "FeedbackResponse"
    )
    if feedback_schema is not None:
        feedback_schema["example"] = FEEDBACK_RESPONSE_EXAMPLE

    schemas = schema.get("components", {}).get("schemas", {})
    component_examples = {
        "SongListResponse": SONG_LIST_EXAMPLE,
        "SongDetailResponse": SONG_DETAIL_EXAMPLE,
        "SongRecommendResponse": RECOMMEND_RESPONSE_EXAMPLE,
        "LastPracticeResponse": LAST_PRACTICE_EXAMPLE,
        "ChallengeCreateResponse": CHALLENGE_CREATE_EXAMPLE,
        "ChallengeStatusResponse": CHALLENGE_STATUS_EXAMPLE,
        "SongHistoryListResponse": HISTORY_SONGS_EXAMPLE,
        "FeedbackHistoryResponse": FEEDBACK_HISTORY_EXAMPLE,
        "ScoreSeriesResponse": SCORE_SERIES_EXAMPLE,
        "HealthResponse": HEALTH_EXAMPLE,
    }
    for schema_name, example in component_examples.items():
        if schema_name in schemas:
            schemas[schema_name]["example"] = example

    def set_json_example(
        path: str,
        method: str,
        status_code: str,
        example: object,
    ) -> None:
        operation = schema.get("paths", {}).get(path, {}).get(method)
        if operation is None:
            return
        content = operation.setdefault("responses", {}).setdefault(
            status_code, {"description": "Successful Response"}
        ).setdefault("content", {}).setdefault("application/json", {})
        content["example"] = example

    def set_text_example(
        path: str,
        method: str,
        status_code: str,
        description: str,
        example: str,
    ) -> None:
        operation = schema.get("paths", {}).get(path, {}).get(method)
        if operation is None:
            return
        operation["responses"] = {
            status_code: {
                "description": description,
                "content": {"text/plain": {"example": example}},
            }
        }

    set_text_example(
        "/api/v1/oauth2/authorization/google",
        "get",
        "302",
        "Redirect to Google OAuth",
        OAUTH_LOGIN_REDIRECT_EXAMPLE,
    )
    set_text_example(
        "/api/v1/oauth2/callback/google",
        "get",
        "302",
        "Redirect to frontend with access token fragment",
        OAUTH_CALLBACK_REDIRECT_EXAMPLE,
    )
    set_json_example("/api/v1/auth/logout", "post", "200", LOGOUT_EXAMPLE)
    set_json_example("/api/v1/user/me", "get", "200", USER_ME_EXAMPLE)
    set_json_example("/api/v1/songs", "get", "200", SONG_LIST_EXAMPLE)
    set_json_example("/api/v1/songs/{songId}", "get", "200", SONG_DETAIL_EXAMPLE)
    set_json_example(
        "/api/v1/songs/recommend", "post", "200", RECOMMEND_RESPONSE_EXAMPLE
    )
    set_json_example(
        "/api/v1/songs/last-practice", "get", "200", LAST_PRACTICE_EXAMPLE
    )
    set_json_example(
        "/api/v1/songs/{songId}/challenges",
        "post",
        "200",
        CHALLENGE_CREATE_EXAMPLE,
    )
    set_json_example(
        "/api/v1/challenges/{challengeId}/status",
        "get",
        "200",
        CHALLENGE_STATUS_EXAMPLE,
    )
    set_json_example(
        "/api/v1/challenges/{challengeId}/feedback",
        "get",
        "200",
        FEEDBACK_RESPONSE_EXAMPLE,
    )
    set_json_example(
        "/api/v1/history/songs",
        "get",
        "200",
        HISTORY_SONGS_EXAMPLE,
    )
    set_json_example(
        "/api/v1/history/songs/{songId}/feedbacks",
        "get",
        "200",
        FEEDBACK_HISTORY_EXAMPLE,
    )
    set_json_example(
        "/api/v1/history/songs/{songId}/scores",
        "get",
        "200",
        SCORE_SERIES_EXAMPLE,
    )
    set_json_example("/api/v1/health", "get", "200", HEALTH_EXAMPLE)

    app.openapi_schema = schema
    return app.openapi_schema


app.openapi = custom_openapi
