from pydantic import BaseModel, ConfigDict, EmailStr, Field


class GoogleUserInfo(BaseModel):
    sub: str
    email: EmailStr
    name: str | None = None
    picture: str | None = None
    email_verified: bool | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="seconds until expiry")


class LogoutResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "logged_out",
                "user_id": "1",
            }
        }
    )

    status: str
    user_id: str
