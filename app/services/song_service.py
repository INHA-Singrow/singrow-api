from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.models.challenge import Challenge, ChallengeStatus
from app.db.models.song import Song
from app.db.models.user import User
from app.utils.timezone import to_kst

CONTINUE_PRACTICE_SCORE_THRESHOLD = 90.0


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


def list_continue_practice_songs(
    db: Session, user: User, *, limit: int = 5
) -> list[dict]:
    practice_date = func.coalesce(Challenge.completed_at, Challenge.created_at)
    latest_per_song = (
        select(
            Challenge.id.label("challenge_id"),
            func.row_number()
            .over(
                partition_by=Challenge.song_id,
                order_by=(desc(practice_date), desc(Challenge.id)),
            )
            .label("rn"),
        )
        .where(
            Challenge.user_id == user.id,
            Challenge.status == ChallengeStatus.COMPLETED,
            Challenge.total_score.is_not(None),
        )
        .subquery()
    )

    # Unlike /history/songs, continue-practice is based on each song's
    # latest score. Songs whose latest attempt is mastered no longer need
    # to appear here, even if an older attempt was below 90.
    rows = db.execute(
        select(Challenge, Song)
        .join(latest_per_song, latest_per_song.c.challenge_id == Challenge.id)
        .join(Song, Song.id == Challenge.song_id)
        .where(
            latest_per_song.c.rn == 1,
            Challenge.total_score < CONTINUE_PRACTICE_SCORE_THRESHOLD,
        )
        .order_by(desc(practice_date), desc(Challenge.id))
        .limit(limit)
    ).all()

    items: list[dict] = []
    for challenge, song in rows:
        items.append(
            {
                "id": song.id,
                "title": song.title,
                "artist": song.artist,
                "cover_image_url": song.cover_image_url,
                "practice_date": to_kst(
                    challenge.completed_at or challenge.created_at
                ),
                "recent_score": challenge.total_score,
            }
        )
    return items
