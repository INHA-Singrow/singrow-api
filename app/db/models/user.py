from datetime import date
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.challenge import Challenge


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    google_sub: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    nickname: Mapped[str] = mapped_column(String(64), nullable=False)
    profile_image_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    current_streak_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_practice_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_challenge_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("challenges.id", ondelete="SET NULL"), nullable=True
    )

    challenges: Mapped[list["Challenge"]] = relationship(
        "Challenge",
        back_populates="user",
        foreign_keys="Challenge.user_id",
        cascade="all, delete-orphan",
    )
