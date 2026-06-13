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


def _is_demo_song(song: Song | None) -> bool:
    if song is None:
        return False
    title = (song.title or "").casefold()
    genre = (song.genre or "").casefold()
    return "demo" in title or "demo" in genre


def get_owned_challenge(db: Session, challenge_id: int, user_id: int) -> Challenge | None:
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


def _round_time(value):
    if value is None:
        return None
    return int(round(_safe_float(value, 0.0)))


def _time_label(value: float | None) -> str | None:
    if value is None:
        return None
    total_sec = max(0, int(round(value)))
    return f"{total_sec // 60}:{total_sec % 60:02d}"


def _event_category(event_type):
    event_type = str(event_type or "")
    if event_type in {"pitch_accuracy_issue", "broad_pitch_issue", "pitch_break", "broad_overall_issue"}:
        return "pitch"
    if event_type in {"rhythm_offset", "broad_rhythm_issue", "timing_issue"}:
        return "rhythm"
    if event_type in {
        "breath_support",
        "weak_voice",
        "high_note_control",
        "range_drop",
        "unstable_vibrato",
    }:
        return "breath"
    return None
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


def _pick_first_number(obj, keys, default=None):
    if not isinstance(obj, dict):
        return default
    for key in keys:
        if key in obj and obj[key] is not None and obj[key] != "":
            try:
                return float(obj[key])
            except (TypeError, ValueError):
                continue
    return default


def _pick_first_text(obj, keys, default=None):
    if not isinstance(obj, dict):
        return default
    for key in keys:
        value = obj.get(key)
        if value is not None and value != "":
            return str(value)
    return default


def _chart_time(row):
    return _pick_first_number(
        row,
        ("timeSec", "time_sec", "startSec", "start_time_sec", "time", "t"),
        None,
    )

def _chart_end_time(row):
    start = _chart_time(row)
    end = _pick_first_number(
        row,
        (
            "endSec",
            "end_time_sec",
            "endTimeSec",
            "ref_end_sec",
            "user_end_sec",
            "end",
        ),
        None,
    )
    if end is not None:
        return end
    duration = _pick_first_number(
        row,
        ("durationSec", "duration_sec", "noteDurationSec", "note_duration_sec"),
        None,
    )
    if start is not None and duration is not None and duration > 0:
        return start + duration
    return start


def _chart_pitch_error(row):
    return _pick_first_number(
        row,
        (
            "pitchErrorSemitone",
            "pitch_error_semitone",
            "pitchError",
            "pitch_error",
            "pitch_diff",
            "chroma_error",
        ),
        None,
    )


def _chart_timing_offset(row):
    return _pick_first_number(
        row,
        ("offsetMs", "timingOffsetMs", "timing_error_ms", "timing", "rawOffsetMs"),
        None,
    )


def _event_time(event):
    return _pick_first_number(
        event,
        ("startSec", "timeSec", "start_time_sec", "time_sec", "time", "t"),
        None,
    )


def _event_end_time(event):
    start = _event_time(event)
    end = _pick_first_number(
        event,
        (
            "endSec",
            "end_time_sec",
            "endTimeSec",
            "ref_end_sec",
            "user_end_sec",
            "end",
        ),
        None,
    )
    if end is not None:
        return end
    duration = _pick_first_number(
        event,
        ("durationSec", "duration_sec", "noteDurationSec", "note_duration_sec"),
        None,
    )
    if start is not None and duration is not None and duration > 0:
        return start + duration
    return start


def _event_type(event):
    return _pick_first_text(
        event,
        ("type", "event_type", "feedbackType", "feedback_type", "eventType"),
    )


def _event_severity(event):
    return _safe_float(
        event.get("severity")
        or event.get("score")
        or event.get("feedbackSeverity")
        or event.get("feedback_severity"),
        0.0,
    )


def _all_chart_rows(charts):
    rows = []
    if isinstance(charts, dict):
        for value in charts.values():
            rows.extend(_as_list(value))
    elif isinstance(charts, list):
        rows.extend(charts)
    return [row for row in rows if isinstance(row, dict)]


def _pitch_rows(charts):
    rows = _as_list(charts.get("pitch")) if isinstance(charts, dict) else []
    if not rows and isinstance(charts, dict):
        rows = _as_list(charts.get("chart")) or _as_list(charts.get("rows"))
    return [row for row in rows if isinstance(row, dict)]


def _rhythm_rows(charts):
    rows = _as_list(charts.get("rhythm")) if isinstance(charts, dict) else []
    if not rows and isinstance(charts, dict):
        rows = _as_list(charts.get("chart")) or _as_list(charts.get("rows"))
    return [row for row in rows if isinstance(row, dict)]


def _build_runs(items, *, max_gap_sec=7.0, min_count=3, min_duration_sec=4.0):
    items = sorted(
        [item for item in items if item.get("time") is not None],
        key=lambda item: item["time"],
    )
    runs = []
    current = []
    for item in items:
        if not current or item["time"] - current[-1]["time"] <= max_gap_sec:
            current.append(item)
        else:
            runs.append(current)
            current = [item]
    if current:
        runs.append(current)

    valid = []
    for run in runs:
        start = run[0]["time"]
        end = run[-1]["time"]
        duration = end - start
        if len(run) >= min_count or duration >= min_duration_sec:
            valid.append(run)
    return valid


def _run_event(run, event_type):
    start = _round_time(run[0]["time"])
    end_source = run[-1].get("end") or run[-1].get("time")
    end = _round_time(end_source)
    severity = max(item.get("severity", 0.0) for item in run)
    if end is None or start is None or end <= start:
        return {
            "type": event_type,
            "severity": severity,
            "score": severity,
            "is_broad": True,
        }
    return {
        "type": event_type,
        "startSec": start,
        "endSec": end,
        "timeSec": start,
        "severity": severity,
        "score": severity,
        "count": len(run),
    }


def _best_pitch_run(charts, pitch_score):
    threshold = 1.2 if pitch_score < 75 else 1.6
    items = []
    for row in _pitch_rows(charts):
        t = _chart_time(row)
        err = _chart_pitch_error(row)
        if t is None or err is None:
            continue
        abs_err = abs(err)
        if abs_err >= threshold:
            items.append(
                {
                    "time": t,
                    "end": _chart_end_time(row),
                    "severity": min(1.0, max(0.35, abs_err / 3.0)),
                    "pitch_error": abs_err,
                }
            )

    runs = _build_runs(items, max_gap_sec=8.0, min_count=3, min_duration_sec=5.0)
    if not runs:
        return None
    best = max(runs, key=lambda run: (len(run), sum(item["severity"] for item in run)))
    event_type = "pitch_accuracy_issue" if pitch_score >= 60 else "broad_pitch_issue"
    return _run_event(best, event_type)


def _best_rhythm_run(charts, rhythm_score):
    threshold = 180.0 if rhythm_score < 80 else 220.0
    items = []
    for row in _rhythm_rows(charts):
        t = _chart_time(row)
        offset = _chart_timing_offset(row)
        if t is None or offset is None:
            continue
        abs_offset = abs(offset)
        if abs_offset >= threshold:
            items.append(
                {
                    "time": t,
                    "end": _chart_end_time(row),
                    "severity": min(1.0, max(0.35, abs_offset / 500.0)),
                    "timing_offset_ms": offset,
                }
            )

    runs = _build_runs(items, max_gap_sec=8.0, min_count=3, min_duration_sec=5.0)
    if not runs:
        return None
    best = max(runs, key=lambda run: (len(run), sum(item["severity"] for item in run)))
    return _run_event(best, "rhythm_offset")


def _best_breath_run(charts):
    breath_types = {
        "breath_support",
        "weak_voice",
        "high_note_control",
        "range_drop",
        "unstable_vibrato",
    }
    items_by_type = {}
    for row in _all_chart_rows(charts):
        event_type = _event_type(row)
        if event_type not in breath_types:
            continue
        t = _chart_time(row)
        if t is None:
            continue
        severity = _event_severity(row)
        items_by_type.setdefault(event_type, []).append(
            {
                "time": t,
                "end": _chart_end_time(row),
                "severity": max(0.35, severity),
            }
        )

    best_event = None
    best_key = (-1, -1.0)
    for event_type, items in items_by_type.items():
        runs = _build_runs(items, max_gap_sec=10.0, min_count=2, min_duration_sec=5.0)
        for run in runs:
            key = (len(run), sum(item["severity"] for item in run))
            if key > best_key:
                best_key = key
                best_event = _run_event(run, event_type)
    return best_event


def _best_single_event(raw_events, category):
    best = None
    best_severity = -1.0
    for event in raw_events:
        if not isinstance(event, dict):
            continue
        event_type = _event_type(event)
        if _event_category(event_type) != category:
            continue
        severity = _event_severity(event)
        if severity > best_severity:
            best = event
            best_severity = severity
    return best


def _normalize_event_for_section(event):
    if not isinstance(event, dict):
        return None
    if event.get("is_broad"):
        return {
            "event_type": _event_type(event),
            "start": None,
            "end": None,
            "time_label": None,
        }

    start = _event_time(event)
    end = _event_end_time(event)
    event_type = _event_type(event)

    # 0~0 with no real type usually means fallback/unspecified, not an actual section.
    if (start is None or start == 0.0) and (end is None or end == 0.0) and not event_type:
        return None

    # If the event has no valid range, do not show a fake 0:00 section.
    if start is None or end is None:
        return {
            "event_type": event_type,
            "start": None,
            "end": None,
            "time_label": None,
        }

    start = _round_time(start)
    end = _round_time(end)
    if end <= start:
        # A single point is not a section. Keep the event but hide the time label.
        return {
            "event_type": event_type,
            "start": None,
            "end": None,
            "time_label": None,
        }

    return {
        "event_type": event_type,
        "start": start,
        "end": end,
        "time_label": f"{_time_label(start)}~{_time_label(end)}",
    }


def build_section_feedback_candidates(analysis, scores):
    if not isinstance(analysis, dict):
        analysis = {}
    if not isinstance(scores, dict):
        scores = {}

    overall = _safe_float(scores.get("overall") or scores.get("total"), 0.0)
    pitch_score = _safe_float(scores.get("pitch"), 0.0)
    rhythm_score = _safe_float(scores.get("rhythm"), 0.0)
    breath_score = overall

    charts_obj = analysis.get("charts", {})
    if isinstance(charts_obj, dict):
        charts = charts_obj
    elif isinstance(charts_obj, list):
        charts = {"chart": charts_obj}
    else:
        charts = {}

    events_obj = analysis.get("events", {})
    if isinstance(events_obj, dict):
        raw_events = _as_list(events_obj.get("feedback"))
    else:
        raw_events = _as_list(events_obj)

    feedback_summary = analysis.get("feedbackSummary", {})
    if isinstance(feedback_summary, dict):
        summary_events = _as_list(feedback_summary.get("topEvents"))
    else:
        summary_events = _as_list(feedback_summary)

    feedback_events = _as_list(analysis.get("feedback_events"))
    raw_events = raw_events or summary_events or feedback_events or []

    selected = {
        "pitch": _best_pitch_run(charts, pitch_score),
        "rhythm": _best_rhythm_run(charts, rhythm_score),
        "breath": _best_breath_run(charts),
    }

    # If no continuous section exists, keep broad/systemic feedback without showing fake 0:00.
    if selected["pitch"] is None and pitch_score < 65:
        selected["pitch"] = {
            "type": "broad_pitch_issue",
            "is_broad": True,
            "severity": max(0.35, (65.0 - pitch_score) / 65.0),
        }
    if selected["rhythm"] is None and rhythm_score < 65:
        selected["rhythm"] = {
            "type": "broad_rhythm_issue",
            "is_broad": True,
            "severity": max(0.35, (65.0 - rhythm_score) / 65.0),
        }
    if selected["breath"] is None and breath_score < 65:
        selected["breath"] = {
            "type": "broad_breath_issue",
            "is_broad": True,
            "severity": max(0.35, (65.0 - breath_score) / 65.0),
        }
    if all(value is None for value in selected.values()) and overall < 65:
        selected["pitch"] = {
            "type": "broad_overall_issue",
            "is_broad": True,
            "severity": max(0.35, (65.0 - overall) / 65.0),
        }

    # Use raw event fallback only if it already carries a real non-zero range.
    for category in ("pitch", "rhythm", "breath"):
        if selected[category] is not None:
            continue
        event = _best_single_event(raw_events, category)
        normalized = _normalize_event_for_section(event)
        if normalized and normalized["start"] is not None and normalized["end"] is not None:
            selected[category] = event

    section_feedbacks = []
    for category, score in [
        ("pitch", pitch_score),
        ("rhythm", rhythm_score),
        ("breath", breath_score),
    ]:
        event = selected.get(category)
        normalized = _normalize_event_for_section(event)
        if event and normalized:
            section_feedbacks.append(
                {
                    "category": category,
                    "score": int(round(score)),
                    "has_event": True,
                    "event_type": normalized["event_type"],
                    "start_time_sec": normalized["start"],
                    "end_time_sec": normalized["end"],
                    "time_label": normalized["time_label"],
                    "message": "",
                }
            )
        else:
            section_feedbacks.append(
                {
                    "category": category,
                    "score": int(round(score)),
                    "has_event": False,
                    "event_type": None,
                    "start_time_sec": None,
                    "end_time_sec": None,
                    "time_label": None,
                    "message": "",
                }
            )

    return section_feedbacks


def _result_dict_attr(result, name):
    value = getattr(result, name, None)
    return value if isinstance(value, dict) else {}


def _build_analysis_payload(result) -> dict:
    chart_data = getattr(result, "chart_data", None)
    payload = {}
    if isinstance(chart_data, dict):
        payload.update(chart_data)
    elif isinstance(chart_data, list):
        payload["chart"] = chart_data
        payload["charts"] = {"chart": chart_data, "pitch": chart_data}

    for attr in ("payload", "analysis_payload", "diagnostics"):
        payload.update(_result_dict_attr(result, attr))

    for attr in ("events", "metrics", "feedbackSummary", "feedback_summary"):
        value = getattr(result, attr, None)
        if value is not None:
            key = "feedbackSummary" if attr == "feedback_summary" else attr
            payload[key] = value
    return payload


def _chart_payload_for_storage(analysis_payload, section_feedbacks):
    if isinstance(analysis_payload, dict):
        payload = dict(analysis_payload)
    else:
        payload = {"chart": analysis_payload}
    payload["_section_feedbacks"] = section_feedbacks
    return payload


def _text_by_category(section_feedbacks, fallback):
    values = dict(fallback)
    for item in section_feedbacks or []:
        if not isinstance(item, dict):
            continue
        category = item.get("category")
        message = item.get("message")
        if category in values and message:
            values[category] = message
    return values


def _update_section_messages(section_feedbacks, texts):
    updated = []
    for item in section_feedbacks or []:
        if not isinstance(item, dict):
            continue
        section = dict(item)
        category = section.get("category")
        if not section.get("message") and category in texts:
            section["message"] = texts[category]
        updated.append(section)
    return updated


def _range_overlap(left, right):
    left_start = _round_time(left.get("start_time_sec"))
    left_end = _round_time(left.get("end_time_sec"))
    right_start = _round_time(right.get("start_time_sec"))
    right_end = _round_time(right.get("end_time_sec"))
    if None in (left_start, left_end, right_start, right_end):
        return 0, 0.0
    if left_end <= left_start or right_end <= right_start:
        return 0, 0.0

    overlap = max(0, min(left_end, right_end) - max(left_start, right_start))
    shorter = max(1, min(left_end - left_start, right_end - right_start))
    return overlap, overlap / shorter


def _with_overlap_guidance(compact):
    by_category = {
        item.get("category"): item
        for item in compact
        if isinstance(item, dict) and item.get("category")
    }
    pitch = by_category.get("pitch")
    breath = by_category.get("breath")
    if not pitch or not breath:
        return compact
    if not pitch.get("has_event") or not breath.get("has_event"):
        return compact

    overlap_sec, overlap_ratio = _range_overlap(pitch, breath)
    pitch_start = pitch.get("start_time_sec")
    breath_start = breath.get("start_time_sec")
    starts_close = (
        pitch_start is not None
        and breath_start is not None
        and abs(_safe_float(pitch_start) - _safe_float(breath_start)) <= 4
    )
    if overlap_ratio < 0.5 and not starts_close:
        return compact

    for item in compact:
        if item.get("category") == "pitch":
            item["overlap_role"] = "primary_result"
            item["related_category"] = "breath"
            item["overlap_note"] = (
                "Pitch and breath events overlap. Explain pitch as the audible result."
            )
        elif item.get("category") == "breath":
            item["overlap_role"] = "supporting_cause"
            item["related_category"] = "pitch"
            item["overlap_note"] = (
                "This overlaps the pitch issue. Explain breath or voice preparation as a likely cause, "
                "and do not repeat the same pitch-instability sentence."
            )
            item["overlap_seconds"] = overlap_sec
    return compact


def _compact_section_feedbacks(section_feedbacks):
    compact = []
    for item in section_feedbacks or []:
        if not isinstance(item, dict):
            continue
        compact.append(
            {
                "category": item.get("category"),
                "score": int(round(_safe_float(item.get("score"), 0.0))),
                "has_event": bool(item.get("has_event")),
                "event_type": item.get("event_type"),
                "start_time_sec": _round_time(item.get("start_time_sec")),
                "end_time_sec": _round_time(item.get("end_time_sec")),
                "time_label": item.get("time_label"),
                "message": item.get("message") or "",
            }
        )
    return _with_overlap_guidance(compact)


def _compact_feedback_summary(value):
    if not isinstance(value, dict):
        return {}
    compact = {}
    for key in ("counts", "feedback_counts", "rangeDropSegments", "topEvents"):
        item = value.get(key)
        if isinstance(item, list):
            compact[key] = item[:6]
        elif item is not None:
            compact[key] = item
    return compact

def run_analysis_pipeline(challenge_id: int) -> None:
    """BackgroundTasks entry point. Opens its own DB session."""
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

        song = db.get(Song, challenge.song_id)
        demo_mode = _is_demo_song(song)

        try:
            result = analysis_engine.run(
                song_id=challenge.song_id,
                attempt_no=challenge.attempt_no,
                mode=challenge.mode.value,
                audio_storage_key=challenge.audio_storage_key,
                demo_mode=demo_mode,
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

        total_score = _safe_float(getattr(result, "total_score", None), 0.0)
        pitch_score = _safe_float(getattr(result, "pitch_score", None), 0.0)
        rhythm_score = _safe_float(getattr(result, "rhythm_score", None), 0.0)
        breath_score = total_score

        challenge.pitch_score = pitch_score
        challenge.rhythm_score = rhythm_score
        challenge.breath_score = breath_score
        challenge.total_score = total_score
        challenge.is_mastered = is_master_score(total_score)
        challenge.status = ChallengeStatus.COMPLETED
        challenge.progress_percent = 100
        challenge.step_message = "완료"
        challenge.completed_at = datetime.now(timezone.utc)

        fb_summary_text = getattr(result, "summary", "") or ""
        fb_pitch_text = getattr(result, "pitch_text", "") or ""
        fb_rhythm_text = getattr(result, "rhythm_text", "") or ""
        fb_breath_text = getattr(result, "breath_text", "") or ""

        scores = {
            "overall": total_score,
            "total": total_score,
            "pitch": pitch_score,
            "rhythm": rhythm_score,
            "breath": breath_score,
        }
        analysis_payload = _build_analysis_payload(result)
        section_feedbacks = build_section_feedback_candidates(analysis_payload, scores)

        settings = get_settings()
        if settings.feedback_engine_mode == "gemini":
            song_title = song.title if song is not None else ""
            try:
                gemini_summary = gemini_feedback_service.build_feedback_summary_from_stub(result)
                if isinstance(gemini_summary, dict):
                    gemini_summary["scores"] = {
                        "overall": int(round(total_score)),
                        "total": int(round(total_score)),
                        "pitch": int(round(pitch_score)),
                        "rhythm": int(round(rhythm_score)),
                        "breath": int(round(total_score)),
                    }
                    gemini_summary["section_feedbacks"] = _compact_section_feedbacks(section_feedbacks)
                    gemini_summary["feedbackSummary"] = _compact_feedback_summary(
                        analysis_payload.get("feedbackSummary", {})
                    )
                attached = gemini_feedback_service.generate_gemini_feedback(
                    song_title=song_title,
                    feedback_summary=gemini_summary,
                )
                gemini_fb = (attached or {}).get("feedback") or {}

                if gemini_fb.get("singrow_point"):
                    fb_summary_text = gemini_fb["singrow_point"]
                elif gemini_fb.get("overallFeedback"):
                    fb_summary_text = gemini_fb["overallFeedback"]

                texts = _text_by_category(
                    gemini_fb.get("section_feedbacks"),
                    {
                        "pitch": fb_pitch_text,
                        "rhythm": fb_rhythm_text,
                        "breath": fb_breath_text,
                    },
                )
                if gemini_fb.get("pitchFeedback"):
                    texts["pitch"] = gemini_fb["pitchFeedback"]
                if gemini_fb.get("rhythmFeedback"):
                    texts["rhythm"] = gemini_fb["rhythmFeedback"]
                if gemini_fb.get("breathFeedback"):
                    texts["breath"] = gemini_fb["breathFeedback"]

                fb_pitch_text = texts["pitch"]
                fb_rhythm_text = texts["rhythm"]
                fb_breath_text = texts["breath"]
                section_feedbacks = _update_section_messages(section_feedbacks, texts)
            except Exception:
                logger.warning(
                    "Gemini feedback failed for challenge=%s, falling back to stub",
                    challenge.id,
                    exc_info=True,
                )

        chart_payload = _chart_payload_for_storage(analysis_payload, section_feedbacks)
        feedback = Feedback(
            challenge_id=challenge.id,
            summary=fb_summary_text,
            pitch_text=fb_pitch_text,
            rhythm_text=fb_rhythm_text,
            breath_text=fb_breath_text,
            chart_data_json=json.dumps(chart_payload, ensure_ascii=False),
        )
        db.add(feedback)

        user = db.get(User, challenge.user_id)
        if user is not None:
            user.last_challenge_id = challenge.id
            user.last_practice_date = date.today()

        # Keep audio_storage_key so S3/history playback can still resolve the file.
        db.commit()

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


def compute_previous_comparison(db: Session, challenge: Challenge) -> dict | None:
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







