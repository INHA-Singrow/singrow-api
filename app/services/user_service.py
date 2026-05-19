from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.challenge import Challenge, ChallengeStatus
from app.db.models.user import User


def _streak_from_descending_dates(dates_desc: list[date], today: date) -> int:
    """완료일(중복제거) 내림차순 + 오늘 → 연속 연습일수.

    - 가장 최근 완료일이 오늘 또는 어제여야 streak 시작
    - 그 이후로 하루씩 거슬러 올라가며 연속 길이 카운트
    """
    if not dates_desc:
        return 0
    most_recent = dates_desc[0]
    if most_recent != today and most_recent != today - timedelta(days=1):
        return 0
    streak = 1
    cursor = most_recent
    for d in dates_desc[1:]:
        if d == cursor:
            continue
        if d == cursor - timedelta(days=1):
            streak += 1
            cursor = d
        else:
            break
    return streak


def compute_user_stats(db: Session, user: User, *, today: date | None = None) -> dict:
    today = today or date.today()

    base_where = (
        Challenge.user_id == user.id,
        Challenge.status == ChallengeStatus.COMPLETED,
    )

    total_challenges = (
        db.scalar(select(func.count(Challenge.id)).where(*base_where)) or 0
    )

    best = db.scalar(select(func.max(Challenge.total_score)).where(*base_where))
    avg = db.scalar(select(func.avg(Challenge.total_score)).where(*base_where))
    avg_rounded = round(float(avg), 1) if avg is not None else None

    # mastered: user×song 기준으로 is_mastered=true가 한 번이라도 있는 곡 수
    mastered_songs_count = (
        db.scalar(
            select(func.count(func.distinct(Challenge.song_id))).where(
                Challenge.user_id == user.id,
                Challenge.is_mastered.is_(True),
            )
        )
        or 0
    )

    # 완료 도전 있는 distinct song 수
    completed_distinct_songs = (
        db.scalar(
            select(func.count(func.distinct(Challenge.song_id))).where(*base_where)
        )
        or 0
    )
    attempting_songs_count = max(
        0, int(completed_distinct_songs) - int(mastered_songs_count)
    )

    # streak — completed_at 의 날짜만 추출 (DISTINCT)
    completed_dates = list(
        db.scalars(
            select(Challenge.completed_at)
            .where(*base_where, Challenge.completed_at.is_not(None))
            .order_by(Challenge.completed_at.desc())
        )
    )
    # datetime → date, 중복 제거 (순서 유지)
    seen: set[date] = set()
    dates_desc: list[date] = []
    for dt in completed_dates:
        d = dt.date() if hasattr(dt, "date") else dt
        if d in seen:
            continue
        seen.add(d)
        dates_desc.append(d)

    streak = _streak_from_descending_dates(dates_desc, today)

    return {
        "total_challenges": int(total_challenges),
        # 음원 길이 트래킹 미구현 — Step 7 분석 엔진 통합 시 부가.
        "total_practice_time_sec": 0,
        "mastered_songs_count": int(mastered_songs_count),
        "attempting_songs_count": int(attempting_songs_count),
        "current_streak_days": streak,
        "best_total_score": float(best) if best is not None else None,
        "average_total_score": avg_rounded,
    }
