import json
import logging
from datetime import date, datetime, timezone

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.analysis import engine as analysis_engine
from app.analysis.result import AnalysisError, is_master_score
from app.config import get_settings
from app.db import session as _session_module
from app.db.models.challenge import Challenge, ChallengeMode, ChallengeStatus
from app.db.models.feedback import Feedback
from app.db.models.song import Song
from app.db.models.user import User
from app.services import gemini_feedback_service, storage_service

logger = logging.getLogger(__name__)


def get_song_or_none(db: Session, song_id: int) -> Song | None:
    return db.get(Song, song_id)


def get_owned_challenge(
    db: Session, challenge_id: int, user_id: int
) -> Challenge | None:
    challenge = db.get(Challenge, challenge_id)
    if challenge is None or challenge.user_id != user_id:
        return None
    return challenge


def next_attempt_no(db: Session, *, user_id: int, song_id: int) -> int:
    count = (
        db.scalar(
            select(func.count(Challenge.id)).where(
                Challenge.user_id == user_id,
                Challenge.song_id == song_id,
            )
        )
        or 0
    )
    return int(count) + 1


def create_pending_challenge(
    db: Session,
    *,
    user_id: int,
    song_id: int,
    mode: ChallengeMode,
    audio_storage_key: str,
) -> Challenge:
    attempt = next_attempt_no(db, user_id=user_id, song_id=song_id)
    challenge = Challenge(
        user_id=user_id,
        song_id=song_id,
        attempt_no=attempt,
        status=ChallengeStatus.PENDING,
        mode=mode,
        audio_storage_key=audio_storage_key,
        progress_percent=5,
        step_message="대기 중",
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)
    return challenge


def run_analysis_pipeline(challenge_id: int) -> None:
    """BackgroundTasks 진입점. 백그라운드에서 자체 DB 세션을 연다."""
    db = _session_module.SessionLocal()
    try:
        challenge = db.get(Challenge, challenge_id)
        if challenge is None:
            logger.warning("Challenge %s vanished before analysis", challenge_id)
            return

        challenge.status = ChallengeStatus.PROCESSING
        challenge.progress_percent = 40
        challenge.step_message = "음원 분석 중"
        db.commit()

        try:
            result = analysis_engine.run(
                song_id=challenge.song_id,
                attempt_no=challenge.attempt_no,
                mode=challenge.mode.value,
                audio_storage_key=challenge.audio_storage_key,
            )
        except AnalysisError as exc:
            logger.warning(
                "Analysis engine reported error for challenge=%s: %s",
                challenge.id,
                exc.code,
            )
            challenge.status = ChallengeStatus.FAILED
            challenge.fail_reason = f"{exc.code}: {exc.message}"[:500]
            challenge.progress_percent = 100
            challenge.step_message = "분석 실패"
            challenge.completed_at = datetime.now(timezone.utc)
            db.commit()
            return

        challenge.pitch_score = result.pitch_score
        challenge.rhythm_score = result.rhythm_score
        challenge.breath_score = result.breath_score
        challenge.total_score = result.total_score
        challenge.is_mastered = is_master_score(result.total_score)
        challenge.status = ChallengeStatus.COMPLETED
        challenge.progress_percent = 100
        challenge.step_message = "완료"
        challenge.completed_at = datetime.now(timezone.utc)

        # 기본은 stub 텍스트. feedback_engine_mode=gemini이고 호출이 성공하면 교체한다.
        fb_summary_text = result.summary
        fb_pitch_text = result.pitch_text
        fb_rhythm_text = result.rhythm_text
        fb_breath_text = result.breath_text

        settings = get_settings()
        if settings.feedback_engine_mode == "gemini":
            song = db.get(Song, challenge.song_id)
            song_title = song.title if song is not None else ""
            try:
                gemini_summary = gemini_feedback_service.build_feedback_summary_from_stub(
                    result
                )
                attached = gemini_feedback_service.generate_gemini_feedback(
                    song_title=song_title,
                    feedback_summary=gemini_summary,
                )
                gemini_fb = (attached or {}).get("feedback") or {}
                # Gemini 응답 키 → 우리 컬럼 매핑. 빈 문자열은 stub 유지.
                if gemini_fb.get("overallFeedback"):
                    fb_summary_text = gemini_fb["overallFeedback"]
                if gemini_fb.get("pitchFeedback"):
                    fb_pitch_text = gemini_fb["pitchFeedback"]
                if gemini_fb.get("rhythmFeedback"):
                    fb_rhythm_text = gemini_fb["rhythmFeedback"]
                if gemini_fb.get("breathFeedback"):
                    fb_breath_text = gemini_fb["breathFeedback"]
            except Exception:
                logger.warning(
                    "Gemini feedback failed for challenge=%s, falling back to stub",
                    challenge.id,
                    exc_info=True,
                )

        feedback = Feedback(
            challenge_id=challenge.id,
            summary=fb_summary_text,
            pitch_text=fb_pitch_text,
            rhythm_text=fb_rhythm_text,
            breath_text=fb_breath_text,
            chart_data_json=json.dumps(result.chart_data),
        )
        db.add(feedback)

        user = db.get(User, challenge.user_id)
        if user is not None:
            user.last_challenge_id = challenge.id
            user.last_practice_date = date.today()

        # 음원 파일은 분석 완료 즉시 파기 (요구사항).
        key_to_delete = challenge.audio_storage_key
        challenge.audio_storage_key = None
        db.commit()

        if key_to_delete:
            try:
                storage_service.delete(key_to_delete)
            except Exception:
                logger.exception("Failed to delete audio key=%s", key_to_delete)

    except Exception as exc:
        logger.exception("Analysis pipeline failed for challenge=%s", challenge_id)
        db.rollback()
        challenge = db.get(Challenge, challenge_id)
        if challenge is not None:
            challenge.status = ChallengeStatus.FAILED
            challenge.fail_reason = str(exc)[:500]
            challenge.progress_percent = 100
            db.commit()
    finally:
        db.close()


def get_previous_completed_challenge(
    db: Session,
    *,
    user_id: int,
    song_id: int,
    before_attempt_no: int,
) -> Challenge | None:
    return db.scalar(
        select(Challenge)
        .where(
            Challenge.user_id == user_id,
            Challenge.song_id == song_id,
            Challenge.attempt_no < before_attempt_no,
            Challenge.status == ChallengeStatus.COMPLETED,
            Challenge.total_score.is_not(None),
        )
        .order_by(desc(Challenge.attempt_no))
        .limit(1)
    )


def compute_previous_comparison(
    db: Session, challenge: Challenge
) -> dict | None:
    if challenge.total_score is None:
        return None
    prev = get_previous_completed_challenge(
        db,
        user_id=challenge.user_id,
        song_id=challenge.song_id,
        before_attempt_no=challenge.attempt_no,
    )
    if prev is None:
        return None

    current_overall = round(challenge.total_score or 0.0, 1)
    previous_overall = round(prev.total_score or 0.0, 1)

    def category_item(
        key: str,
        label: str,
        current: float | None,
        previous: float | None,
    ) -> dict:
        current_value = round(current or 0.0, 1)
        previous_value = round(previous or 0.0, 1)
        return {
            "key": key,
            "label": label,
            "previous": previous_value,
            "current": current_value,
            "diff": round(current_value - previous_value, 1),
        }

    return {
        "overall": {
            "label": "종합 점수",
            "previous": previous_overall,
            "current": current_overall,
            "diff": round(current_overall - previous_overall, 1),
        },
        "categories": [
            category_item("pitch", "음정", challenge.pitch_score, prev.pitch_score),
            category_item("rhythm", "박자", challenge.rhythm_score, prev.rhythm_score),
            category_item("breath", "호흡", challenge.breath_score, prev.breath_score),
        ],
    }
