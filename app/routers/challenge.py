import json
import logging

from fastapi import APIRouter, BackgroundTasks, File, Form, Path, Request, UploadFile
from fastapi.responses import FileResponse

from app.config import get_settings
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
    SingrowPoint,
)
from app.services import challenge_service, storage_service
from app.utils.file_validator import validate_audio_upload

CHART_DOWNSAMPLE_LIMIT = 500

logger = logging.getLogger(__name__)
song_challenges_router = APIRouter(prefix="/songs", tags=["challenges"])
challenges_router = APIRouter(prefix="/challenges", tags=["challenges"])


def _as_dict(value):
    return value if isinstance(value, dict) else {}


def _as_list(value):
    return value if isinstance(value, list) else []


def _safe_float(value, default=0.0):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _chart_rows(chart_raw) -> list[dict]:
    if isinstance(chart_raw, list):
        return [row for row in chart_raw if isinstance(row, dict)]
    if not isinstance(chart_raw, dict):
        return []

    for key in ("chart", "pitch", "rows", "data"):
        rows = chart_raw.get(key)
        if isinstance(rows, list):
            return [row for row in rows if isinstance(row, dict)]

    charts = chart_raw.get("charts")
    if isinstance(charts, dict):
        for key in ("pitch", "chart", "rows"):
            rows = charts.get(key)
            if isinstance(rows, list):
                return [row for row in rows if isinstance(row, dict)]
    return []


def _stored_sections(chart_raw) -> list[dict]:
    if not isinstance(chart_raw, dict):
        return []
    sections = chart_raw.get("_section_feedbacks") or chart_raw.get("section_feedbacks")
    return [item for item in _as_list(sections) if isinstance(item, dict)]


def _downsample(chart: list[dict], limit: int) -> list[dict]:
    if len(chart) <= limit:
        return chart
    stride = max(1, len(chart) // limit)
    return chart[::stride][:limit]


def _point_time(point: dict) -> float:
    return _safe_float(
        point.get("t")
        or point.get("time")
        or point.get("timeSec")
        or point.get("time_sec")
        or point.get("startSec")
        or point.get("start_time_sec"),
        0.0,
    )


def _chart_duration(chart: list[dict]) -> float:
    if not chart:
        return 0.0
    return round(max(_point_time(point) for point in chart), 1)


def _pick_pitch(point: dict, keys: tuple[str, ...]) -> float | None:
    for key in keys:
        value = point.get(key)
        if value is not None and value != "":
            return _safe_float(value, None)
    return None


def _pitch_graph_from_chart(chart: list[dict]) -> PitchGraph:
    duration = _chart_duration(chart)
    original = []
    user = []
    for point in chart:
        time = _point_time(point)
        original.append(
            PitchGraphPoint(
                time=time,
                pitch=_pick_pitch(
                    point,
                    (
                        "refPitch",
                        "ref_pitch",
                        "originalPitch",
                        "original_pitch",
                        "ref_midi",
                        "guide_pitch",
                    ),
                ),
            )
        )
        user.append(
            PitchGraphPoint(
                time=time,
                pitch=_pick_pitch(
                    point,
                    (
                        "userPitch",
                        "user_pitch",
                        "detectedPitch",
                        "detected_pitch",
                        "user_midi",
                        "pitch",
                    ),
                ),
            )
        )
    return PitchGraph(duration=duration, original=original, user=user)


def _section_message(feedback, category: str) -> str:
    if category == "pitch":
        return feedback.pitch_text or ""
    if category == "rhythm":
        return feedback.rhythm_text or ""
    return feedback.breath_text or ""


def _section_feedbacks(feedback, chart_raw, duration: float) -> list[SectionFeedback]:
    stored = _stored_sections(chart_raw)
    if stored:
        items = []
        for section in stored:
            category = section.get("category") or "pitch"
            message = section.get("message") or _section_message(feedback, category)
            items.append(
                SectionFeedback(
                    category=category,
                    start_time_sec=section.get("start_time_sec"),
                    end_time_sec=section.get("end_time_sec"),
                    message=message,
                )
            )
        return items

    end_time = duration if duration > 0 else None
    return [
        SectionFeedback(
            category="pitch",
            start_time_sec=None,
            end_time_sec=end_time,
            message=feedback.pitch_text,
        ),
        SectionFeedback(
            category="rhythm",
            start_time_sec=None,
            end_time_sec=end_time,
            message=feedback.rhythm_text,
        ),
        SectionFeedback(
            category="breath",
            start_time_sec=None,
            end_time_sec=end_time,
            message=feedback.breath_text,
        ),
    ]


def _audio_url(
    request: Request,
    challenge_id: int,
    audio_storage_key: str | None = None,
) -> str | None:
    if audio_storage_key:
        try:
            presigned = storage_service.generate_presigned_audio_url(audio_storage_key)
            if presigned:
                return presigned
        except Exception:
            logger.exception("Failed to generate presigned audio URL")

    settings = get_settings()
    base_url = getattr(settings, "public_base_url", None)
    if base_url:
        return f"{base_url.rstrip('/')}/api/v1/challenges/{challenge_id}/audio"

    return str(request.url_for("get_challenge_audio", challengeId=str(challenge_id)))


@challenges_router.get(
    "/{challengeId}/audio",
    name="get_challenge_audio",
    summary="챌린지 업로드 음성 파일 재생",
)
def get_challenge_audio(
    db: DbSession,
    current_user: CurrentUser,
    challenge_id: int = Path(..., alias="challengeId"),
):
    challenge = challenge_service.get_owned_challenge(
        db, challenge_id, current_user.id
    )
    if challenge is None:
        raise not_found(f"Challenge {challenge_id} not found")
    if not challenge.audio_storage_key:
        raise not_found("Audio file is not available")

    path = storage_service.local_path(challenge.audio_storage_key)
    if not path.exists():
        raise not_found("Audio file is not available")
    return FileResponse(path)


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
    ext, detected_mime = validate_audio_upload(voice_file, data)

    storage_key = storage_service.save_upload_bytes(
        data, ext=ext, prefix="challenges"
    )

    try:
        local_audio_path = storage_service.local_path(storage_key)
        storage_service.upload_to_s3(
            str(local_audio_path),
            storage_key,
            content_type=voice_file.content_type or detected_mime or "audio/wav",
        )
    except Exception:
        logger.exception("Failed to upload challenge audio to S3")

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
    request: Request,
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

    chart_raw = json.loads(challenge.feedback.chart_data_json or "[]")
    chart = _downsample(_chart_rows(chart_raw), CHART_DOWNSAMPLE_LIMIT)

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
            singrow_point=SingrowPoint(message=challenge.feedback.summary or ""),
            section_feedbacks=_section_feedbacks(
                challenge.feedback,
                chart_raw,
                _chart_duration(chart),
            ),
        ),
        pitch_graph=_pitch_graph_from_chart(chart),
        previous_comparison=prev_model,
        voice_file_url=_audio_url(
            request,
            challenge.id,
            challenge.audio_storage_key,
        ),
    )
