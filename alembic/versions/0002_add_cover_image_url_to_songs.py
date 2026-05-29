"""add cover image url to songs

Revision ID: 0002
Revises: 0001
Create Date: 2026-05-29

"""
from typing import Sequence, Union
from urllib.parse import parse_qs, urlparse

from alembic import op
import sqlalchemy as sa


revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _youtube_video_id(url: str | None) -> str | None:
    if not url:
        return None
    try:
        parsed = urlparse(url)
    except ValueError:
        return None

    host = parsed.netloc.lower()
    path = parsed.path.strip("/")

    if "youtu.be" in host and path:
        return path.split("/")[0] or None

    if "youtube.com" in host:
        query_id = parse_qs(parsed.query).get("v", [None])[0]
        if query_id:
            return query_id
        parts = [part for part in path.split("/") if part]
        if len(parts) >= 2 and parts[0] in {"embed", "shorts", "live"}:
            return parts[1]

    return None


def _thumbnail_url(youtube_url: str | None) -> str | None:
    video_id = _youtube_video_id(youtube_url)
    if not video_id:
        return None
    return f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"


def upgrade() -> None:
    op.add_column(
        "songs",
        sa.Column("cover_image_url", sa.String(length=512), nullable=True),
    )

    bind = op.get_bind()
    rows = list(bind.execute(sa.text("SELECT id, youtube_url FROM songs")).mappings())
    for row in rows:
        cover_image_url = _thumbnail_url(row["youtube_url"])
        if cover_image_url:
            bind.execute(
                sa.text(
                    "UPDATE songs SET cover_image_url = :cover_image_url WHERE id = :song_id"
                ),
                {"cover_image_url": cover_image_url, "song_id": row["id"]},
            )


def downgrade() -> None:
    op.drop_column("songs", "cover_image_url")
