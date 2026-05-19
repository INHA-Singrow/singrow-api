from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.models.challenge import Challenge
from app.db.models.song import Song
from app.db.models.user import User


def search_songs(
    db: Session,
    *,
    q: str | None,
    page: int,
    size: int,
) -> tuple[list[Song], int]:
    stmt = select(Song)
    count_stmt = select(func.count(Song.id))

    if q:
        like = f"%{q}%"
        cond = or_(Song.title.ilike(like), Song.artist.ilike(like))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(Song.id).offset((page - 1) * size).limit(size)
        )
    )
    return items, total


def get_song(db: Session, song_id: int) -> Song | None:
    return db.scalar(
        select(Song)
        .options(selectinload(Song.sections))
        .where(Song.id == song_id)
    )


def recommend_stub(db: Session, *, limit: int = 5) -> list[Song]:
    return list(db.scalars(select(Song).order_by(Song.id).limit(limit)))


def get_last_practice_song(db: Session, user: User) -> tuple[Song | None, int | None]:
    if not user.last_challenge_id:
        return None, None
    challenge = db.get(Challenge, user.last_challenge_id)
    if challenge is None:
        return None, None
    return challenge.song, challenge.id
