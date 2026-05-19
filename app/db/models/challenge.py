import enum
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.user import User
    from app.db.models.song import Song
    from app.db.models.feedback import Feedback


class ChallengeStatus(str, enum.Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ChallengeMode(str, enum.Enum):
    UPLOAD = "upload"
    RECORDING = "recording"


class Challenge(Base, TimestampMixin):
    __tablename__ = "challenges"
    __table_args__ = (
        Index("ix_challenges_user_song_created", "user_id", "song_id", "created_at"),
        Index("ix_challenges_user_status_created", "user_id", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    song_id: Mapped[int] = mapped_column(
        ForeignKey("songs.id", ondelete="CASCADE"), index=True, nullable=False
    )

    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[ChallengeStatus] = mapped_column(
        Enum(ChallengeStatus, name="challenge_status", create_constraint=True),
        default=ChallengeStatus.PENDING,
        nullable=False,
    )
    mode: Mapped[ChallengeMode] = mapped_column(
        Enum(ChallengeMode, name="challenge_mode", create_constraint=True),
        nullable=False,
    )

    audio_storage_key: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    pitch_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rhythm_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    breath_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_mastered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    step_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fail_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship(
        "User", back_populates="challenges", foreign_keys=[user_id]
    )
    song: Mapped["Song"] = relationship("Song", back_populates="challenges")
    feedback: Mapped[Optional["Feedback"]] = relationship(
        "Feedback", back_populates="challenge", uselist=False, cascade="all, delete-orphan"
    )
