from typing import TYPE_CHECKING, Optional

from sqlalchemy import Float, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.utils.youtube import (
    extract_youtube_end_sec,
    extract_youtube_start_sec,
    extract_youtube_video_id,
)

if TYPE_CHECKING:
    from app.db.models.challenge import Challenge


class Song(Base, TimestampMixin):
    __tablename__ = "songs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    artist: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    youtube_url: Mapped[str] = mapped_column(String(512), nullable=False)
    cover_image_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    duration_sec: Mapped[int] = mapped_column(Integer, nullable=False)

    guide_npz_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mfcc_fingerprint: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)

    genre: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    sections: Mapped[list["SongSection"]] = relationship(
        "SongSection", back_populates="song", cascade="all, delete-orphan"
    )
    challenges: Mapped[list["Challenge"]] = relationship("Challenge", back_populates="song")

    @property
    def youtube_video_id(self) -> str | None:
        return extract_youtube_video_id(self.youtube_url)

    @property
    def youtube_start_sec(self) -> int | None:
        return extract_youtube_start_sec(self.youtube_url)

    @property
    def youtube_end_sec(self) -> int | None:
        return extract_youtube_end_sec(self.youtube_url)


class SongSection(Base):
    __tablename__ = "song_sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    song_id: Mapped[int] = mapped_column(
        ForeignKey("songs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    start_time_sec: Mapped[float] = mapped_column(Float, nullable=False)
    end_time_sec: Mapped[float] = mapped_column(Float, nullable=False)
    label: Mapped[str] = mapped_column(Text, nullable=False)

    song: Mapped["Song"] = relationship("Song", back_populates="sections")
