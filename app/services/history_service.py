from typing import Literal

from sqlalchemy import case, desc, func, select
from sqlalchemy.orm import Session

from app.db.models.challenge import Challenge, ChallengeStatus
from app.db.models.feedback import Feedback
from app.db.models.song import Song
from app.db.models.user import User


def _history_subquery(user_id: int):
    return (
        select(
            Challenge.song_id.label("sid"),
            func.max(Challenge.total_score).label("best"),
            func.max(Challenge.completed_at).label("last_at"),
            func.count(Challenge.id).label("total"),
            func.max(
                case((Challenge.is_mastered.is_(True), 1), else_=0)
            ).label("mflag"),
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
        status_cond = subq.c.mflag == 0
    elif status == "mastered":
        status_cond = subq.c.mflag == 1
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
        subq.c.total,
        subq.c.mflag,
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
            "youtube_video_id": song.youtube_video_id,
            "cover_image_url": song.cover_image_url,
            "recent_score": db.scalar(
                select(Challenge.total_score)
                .where(
                    Challenge.user_id == user.id,
                    Challenge.song_id == song.id,
                    Challenge.status == ChallengeStatus.COMPLETED,
                    Challenge.total_score.is_not(None),
                )
                .order_by(desc(Challenge.completed_at), desc(Challenge.id))
                .limit(1)
            ),
        }
        for (song, _best, _last_at, _total_attempts, _mflag) in rows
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
    base_where = [
        Challenge.user_id == user.id,
        Challenge.song_id == song_id,
        Challenge.status == ChallengeStatus.COMPLETED,
    ]
    total = (
        db.scalar(select(func.count(Challenge.id)).where(*base_where)) or 0
    )
    best_total_score = (
        db.scalar(select(func.max(Challenge.total_score)).where(*base_where))
        or 0.0
    )

    rows = db.execute(
        select(Challenge, Feedback)
        .join(Feedback, Feedback.challenge_id == Challenge.id)
        .where(*base_where)
        .order_by(desc(Challenge.attempt_no))
        .offset((page - 1) * size)
        .limit(size)
    ).all()

    items = [
        {
            "challenge_id": ch.id,
            "attempt_no": ch.attempt_no,
            "scores": {
                "overall": ch.total_score or 0.0,
                "pitch": ch.pitch_score or 0.0,
                "rhythm": ch.rhythm_score or 0.0,
                "breath": ch.breath_score or 0.0,
            },
            "is_best_challenge": (ch.total_score or 0.0) == best_total_score,
        }
        for (ch, fb) in rows
    ]
    return items, int(total)


def get_score_series(
    db: Session,
    user: User,
    song_id: int,
    *,
    limit: int,
) -> list[dict]:
    rows = list(
        db.scalars(
            select(Challenge)
            .where(
                Challenge.user_id == user.id,
                Challenge.song_id == song_id,
                Challenge.status == ChallengeStatus.COMPLETED,
                Challenge.total_score.is_not(None),
            )
            .order_by(Challenge.attempt_no)
            .limit(limit)
        )
    )
    return [
        {
            "attempt_no": ch.attempt_no,
            "total": ch.total_score or 0.0,
        }
        for ch in rows
    ]
