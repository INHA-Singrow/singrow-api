from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.challenge import Challenge


class Feedback(Base, TimestampMixin):
    __tablename__ = "feedbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    challenge_id: Mapped[int] = mapped_column(
        ForeignKey("challenges.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    summary: Mapped[str] = mapped_column(Text, nullable=False)
    pitch_text: Mapped[str] = mapped_column(Text, nullable=False)
    rhythm_text: Mapped[str] = mapped_column(Text, nullable=False)
    breath_text: Mapped[str] = mapped_column(Text, nullable=False)

    chart_data_json: Mapped[str] = mapped_column(Text, nullable=False)

    challenge: Mapped["Challenge"] = relationship("Challenge", back_populates="feedback")
