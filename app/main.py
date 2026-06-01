from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict
from starlette.middleware.sessions import SessionMiddleware

from app.config import get_settings
from app.routers import auth as auth_router
from app.routers import challenge as challenge_router
from app.routers import history as history_router
from app.routers import song as song_router
from app.routers import user as user_router

settings = get_settings()


class HealthResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "app": "Singrow",
                "status": "ok",
                "env": "production",
            }
        }
    )

    app: str
    status: str
    env: str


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
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        env=settings.app_env,
    )
