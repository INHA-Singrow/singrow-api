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


class UserStatsResponse(BaseModel):
    total_challenges: int
    total_practice_time_sec: int
    mastered_songs_count: int
    attempting_songs_count: int
    current_streak_days: int
    best_total_score: float | None = None
    average_total_score: float | None = None
