import json

from fastapi import APIRouter, BackgroundTasks, File, Form, Path, UploadFile

from app.core.exceptions import bad_request, conflict, not_found
from app.db.models.challenge import ChallengeMode, ChallengeStatus
from app.deps import CurrentUser, DbSession
from app.schemas.challenge import (
    ChallengeCreateResponse,
    ChallengeStatusResponse,
    FeedbackResponse,
    FeedbackScores,
    FeedbackResultTexts,
    PitchGraph,
    PitchGraphPoint,
    PreviousComparison,
    SectionFeedback,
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


def _chart_duration(chart: list[dict]) -> float:
    if not chart:
        return 0.0
    return round(max(float(point.get("t") or 0.0) for point in chart), 1)


def _pitch_graph_from_chart(chart: list[dict]) -> PitchGraph:
    duration = _chart_duration(chart)
    time_points = [
        PitchGraphPoint(time=float(point.get("t") or 0.0), pitch=None)
        for point in chart
    ]
    return PitchGraph(duration=duration, original=time_points, user=time_points)


def _section_feedbacks(feedback, duration: float) -> list[SectionFeedback]:
    end_time = duration if duration > 0 else 0.0
    return [
        SectionFeedback(
            category="pitch",
            start_time_sec=0.0,
            end_time_sec=end_time,
            message=feedback.pitch_text,
        ),
        SectionFeedback(
            category="rhythm",
            start_time_sec=0.0,
            end_time_sec=end_time,
            message=feedback.rhythm_text,
        ),
        SectionFeedback(
            category="breath",
            start_time_sec=0.0,
            end_time_sec=end_time,
            message=feedback.breath_text,
        ),
    ]


@song_challenges_router.post(
    "/{songId}/challenges",
    response_model=ChallengeCreateResponse,
    summary="챌린지 생성 - 음성파일 업로드 분석 요청",
)
async def create_challenge(
    db: DbSession,
    current_user: CurrentUser,
    background: BackgroundTasks,
    song_id: int = Path(..., alias="songId"),
    voice_file: UploadFile = File(...),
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
    "/{challengeId}/status",
    response_model=ChallengeStatusResponse,
    summary="챌린지 분석 진행 상태 조회 (로딩 단계 메시지)",
)
def get_status(
    db: DbSession,
    current_user: CurrentUser,
    challenge_id: int = Path(..., alias="challengeId"),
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
    "/{challengeId}/feedback",
    response_model=FeedbackResponse,
    summary="챌린지 피드백 결과 조회 (점수 + 텍스트 피드백)",
)
def get_feedback(
    db: DbSession,
    current_user: CurrentUser,
    challenge_id: int = Path(..., alias="challengeId"),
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
        scores=FeedbackScores(
            overall=challenge.total_score or 0.0,
            pitch=challenge.pitch_score or 0.0,
            rhythm=challenge.rhythm_score or 0.0,
            breath=challenge.breath_score or 0.0,
        ),
        feedback=FeedbackResultTexts(
            singrow_point=challenge.feedback.summary,
            section_feedbacks=_section_feedbacks(
                challenge.feedback, _chart_duration(chart)
            ),
        ),
        pitch_graph=_pitch_graph_from_chart(chart),
        previous_comparison=prev_model,
    )
