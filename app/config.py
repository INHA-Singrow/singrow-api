from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "production", "test"] = "development"
    app_port: int = 8000
    app_name: str = "VoiceRecom"

    database_url: str = "sqlite:///./voicerecom.db"

    jwt_secret_key: str = "change-me-in-env"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/v1/oauth2/callback/google"
    frontend_redirect_url: str = "http://localhost:8080/auth/callback"
    public_base_url: str = ""

    aws_region: str = "ap-northeast-2"
    s3_upload_bucket: str = "voicerecom-uploads-dev"
    s3_guides_bucket: str = "voicerecom-guides"
    voice_file_url_expires_sec: int = 7200

    cors_origins: str = "http://localhost:8080,http://localhost:3000"

    analysis_engine_mode: Literal["stub", "local", "celery"] = "stub"

    # Gemini 피드백 생성기 (acoustic 분석 결과의 점수만으로 자연어 피드백을 만드는 단계)
    # stub: vendor gemini_feedback_lite 호출 없이 stub 텍스트 사용
    # gemini: vendor.call_gemini로 실제 Gemini API 호출 (실패 시 stub fallback)
    feedback_engine_mode: Literal["stub", "gemini"] = "stub"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"

    storage_mode: Literal["local", "s3"] = "local"
    local_storage_dir: str = "./storage/local"

    # analysis_engine_mode=local 일 때 가이드 npz 를 찾을 베이스 디렉토리.
    # 매핑 규칙: f"{guide_npz_dir}/{song_id}.npz"  (Song.id 기준 단순 매핑)
    # Song.external_code/guide_npz_key 컬럼이 도입되면 그쪽으로 교체.
    guide_npz_dir: str = "./guides"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


