from typing import Literal

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.db.models.challenge import Challenge, ChallengeStatus
from app.db.models.feedback import Feedback
from app.db.models.song import Song
from app.db.models.user import User
from app.utils.timezone import to_kst

MASTERED_SCORE_THRESHOLD = 90.0


def _practice_date_column():
    return func.coalesce(Challenge.completed_at, Challenge.created_at)


def _history_subquery(user_id: int):
    practice_date = _practice_date_column()
    return (
        select(
            Challenge.song_id.label("sid"),
            func.max(Challenge.total_score).label("best"),
            func.max(practice_date).label("last_at"),
        )
        .where(
            Challenge.user_id == user_id,
            Challenge.status == ChallengeStatus.COMPLETED,
        )
        .group_by(Challenge.song_id)
        .subquery()
    )


def list_user_song_history(
    db: Session,
    user: User,
    *,
    status: Literal["all", "attempting", "mastered"],
    sort: Literal["recent", "best"],
    page: int,
    size: int,
) -> tuple[list[dict], int]:
    subq = _history_subquery(user.id)

    if status == "attempting":
        status_cond = subq.c.best < MASTERED_SCORE_THRESHOLD
    elif status == "mastered":
        status_cond = subq.c.best >= MASTERED_SCORE_THRESHOLD
    else:
        status_cond = None

    count_stmt = select(func.count()).select_from(subq)
    if status_cond is not None:
        count_stmt = count_stmt.where(status_cond)
    total = db.scalar(count_stmt) or 0

    stmt = select(
        Song,
        subq.c.best,
        subq.c.last_at,
    ).join(subq, Song.id == subq.c.sid)
    if status_cond is not None:
        stmt = stmt.where(status_cond)

    if sort == "best":
        # tie-breaker로 최근 시도 시간을 함께
        stmt = stmt.order_by(desc(subq.c.best), desc(subq.c.last_at))
    else:
        stmt = stmt.order_by(desc(subq.c.last_at))

    stmt = stmt.offset((page - 1) * size).limit(size)
    rows = db.execute(stmt).all()

    items = [
        {
            "id": song.id,
            "title": song.title,
            "artist": song.artist,
            "cover_image_url": song.cover_image_url,
            "practice_date": to_kst(last_at),
            "recent_score": best,
            "best_score": best,
        }
        for (song, best, last_at) in rows
    ]
    return items, int(total)


def list_feedback_history(
    db: Session,
    user: User,
    song_id: int,
    *,
    page: int,
    size: int,
) -> tuple[list[dict], int]:
    practice_date = _practice_date_column()
    base_where = [
        Challenge.user_id == user.id,
        Challenge.song_id == song_id,
        Challenge.status == ChallengeStatus.COMPLETED,
        Challenge.total_score.is_not(None),
    ]
    ranked_challenges = (
        select(
            Challenge.id.label("challenge_id"),
            func.row_number()
            .over(order_by=(practice_date, Challenge.id))
            .label("display_attempt_no"),
        )
        .where(*base_where)
        .subquery()
    )
    total = db.scalar(
        select(func.count())
        .select_from(ranked_challenges)
        .join(Feedback, Feedback.challenge_id == ranked_challenges.c.challenge_id)
    ) or 0
    best_total_score = db.scalar(
        select(func.max(Challenge.total_score)).where(*base_where)
    )
    best_total_score = best_total_score or 0.0

    rows = db.execute(
        select(Challenge, Feedback, ranked_challenges.c.display_attempt_no)
        .join(ranked_challenges, ranked_challenges.c.challenge_id == Challenge.id)
        .join(Feedback, Feedback.challenge_id == Challenge.id)
        .order_by(ranked_challenges.c.display_attempt_no)
        .offset((page - 1) * size)
        .limit(size)
    ).all()

    items = [
        {
            "challenge_id": ch.id,
            "attempt_no": int(display_attempt_no),
            "practice_date": to_kst(ch.completed_at or ch.created_at),
            "scores": {
                "pitch": ch.pitch_score or 0.0,
                "rhythm": ch.rhythm_score or 0.0,
                "breath": ch.breath_score or 0.0,
                "total": ch.total_score or 0.0,
            },
            "is_best_challenge": (ch.total_score or 0.0) == best_total_score,
            "audio_storage_key": ch.audio_storage_key,
        }
        for (ch, fb, display_attempt_no) in rows
    ]
    return items, int(total)


def get_score_series(
    db: Session,
    user: User,
    song_id: int,
    *,
    limit: int,
) -> list[dict]:
    practice_date = _practice_date_column()
    rows = list(
        db.scalars(
            select(Challenge)
            .where(
                Challenge.user_id == user.id,
                Challenge.song_id == song_id,
                Challenge.status == ChallengeStatus.COMPLETED,
                Challenge.total_score.is_not(None),
            )
            .order_by(practice_date, Challenge.id)
            .limit(limit)
        )
    )
    return [
        {
            "attempt_no": idx,
            "practice_date": to_kst(ch.completed_at or ch.created_at),
            "total": ch.total_score or 0.0,
        }
        for idx, ch in enumerate(rows, start=1)
    ]

