import json

from fastapi import APIRouter, BackgroundTasks, File, Form, UploadFile

from app.core.exceptions import bad_request, conflict, not_found
from app.db.models.challenge import ChallengeMode, ChallengeStatus
from app.deps import CurrentUser, DbSession
from app.schemas.challenge import (
    ChallengeCreateResponse,
    ChallengeStatusResponse,
    ChartPoint,
    FeedbackResponse,
    FeedbackScores,
    FeedbackTexts,
    PreviousComparison,
)
from app.services import challenge_service, storage_service
from app.utils.file_validator import validate_audio_upload

CHART_DOWNSAMPLE_LIMIT = 500

song_challenges_router = APIRouter(prefix="/songs", tags=["challenges"])
challenges_router = APIRouter(prefix="/challenges", tags=["challenges"])


def _downsample(chart: list[dict], limit: int) -> list[dict]:
    if len(chart) <= limit:
        return chart
    stride = max(1, len(chart) // limit)
    return chart[::stride][:limit]


@song_challenges_router.post(
    "/{song_id}/challenges",
    response_model=ChallengeCreateResponse,
    summary="노래 도전 (음성 업로드 + stub 분석 시작)",
)
async def create_challenge(
    song_id: int,
    db: DbSession,
    current_user: CurrentUser,
    background: BackgroundTasks,
    voice_file: UploadFile = File(..., alias="voiceFile"),
    mode: str = Form("upload"),
) -> ChallengeCreateResponse:
    song = challenge_service.get_song_or_none(db, song_id)
    if song is None:
        raise not_found(f"Song {song_id} not found")

    try:
        challenge_mode = ChallengeMode(mode)
    except ValueError:
        raise bad_request(f"Unsupported mode: {mode}")

    data = await voice_file.read()
    await voice_file.close()
    ext, _ = validate_audio_upload(voice_file, data)

    storage_key = storage_service.save_upload_bytes(
        data, ext=ext, prefix="challenges"
    )

    challenge = challenge_service.create_pending_challenge(
        db,
        user_id=current_user.id,
        song_id=song.id,
        mode=challenge_mode,
        audio_storage_key=storage_key,
    )

    background.add_task(challenge_service.run_analysis_pipeline, challenge.id)

    return ChallengeCreateResponse(
        challenge_id=challenge.id,
        status=challenge.status.value,
        attempt_no=challenge.attempt_no,
    )


@challenges_router.get(
    "/{challenge_id}/status",
    response_model=ChallengeStatusResponse,
    summary="도전 진행 상태 (폴링)",
)
def get_status(
    challenge_id: int, db: DbSession, current_user: CurrentUser
) -> ChallengeStatusResponse:
    challenge = challenge_service.get_owned_challenge(
        db, challenge_id, current_user.id
    )
    if challenge is None:
        raise not_found(f"Challenge {challenge_id} not found")
    return ChallengeStatusResponse(
        challenge_id=challenge.id,
        status=challenge.status.value,
        progress_percent=challenge.progress_percent,
        step_message=challenge.step_message,
        fail_reason=challenge.fail_reason,
    )


@challenges_router.get(
    "/{challenge_id}/feedback",
    response_model=FeedbackResponse,
    summary="도전 결과 피드백",
)
def get_feedback(
    challenge_id: int, db: DbSession, current_user: CurrentUser
) -> FeedbackResponse:
    challenge = challenge_service.get_owned_challenge(
        db, challenge_id, current_user.id
    )
    if challenge is None:
        raise not_found(f"Challenge {challenge_id} not found")
    if challenge.status != ChallengeStatus.COMPLETED:
        raise conflict(
            f"Challenge {challenge_id} not completed (status={challenge.status.value})"
        )
    if challenge.feedback is None:
        raise not_found(f"Feedback for challenge {challenge_id} not generated")

    chart_raw = json.loads(challenge.feedback.chart_data_json)
    chart = _downsample(chart_raw, CHART_DOWNSAMPLE_LIMIT)

    prev = challenge_service.compute_previous_comparison(db, challenge)
    prev_model = PreviousComparison(**prev) if prev else None

    return FeedbackResponse(
        challenge_id=challenge.id,
        song_id=challenge.song_id,
        attempt_no=challenge.attempt_no,
        is_mastered=challenge.is_mastered,
        completed_at=challenge.completed_at,
        scores=FeedbackScores(
            pitch=challenge.pitch_score or 0.0,
            rhythm=challenge.rhythm_score or 0.0,
            breath=challenge.breath_score or 0.0,
            total=challenge.total_score or 0.0,
        ),
        feedback=FeedbackTexts(
            summary=challenge.feedback.summary,
            pitch=challenge.feedback.pitch_text,
            rhythm=challenge.feedback.rhythm_text,
            breath=challenge.feedback.breath_text,
        ),
        chart_data=[ChartPoint(**p) for p in chart],
        previous_comparison=prev_model,
    )
