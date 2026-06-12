from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    nickname: str
    profile_image_url: str | None = None
    current_streak_days: int = 0
    last_practice_date: date | None = None
    last_challenge_id: int | None = None
    created_at: datetime


class CurrentUserResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "손하은",
                "email": "son@example.com",
            }
        }
    )

    id: int
    name: str
    email: EmailStr


class UserStatsResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total_challenges": 10,
                "mastered_songs_count": 2,
                "best_total_score": 92.5,
            }
        }
    )

    total_challenges: int
    mastered_songs_count: int
    best_total_score: float | None = None
