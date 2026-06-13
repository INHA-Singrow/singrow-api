import argparse
import csv
import json
import os
import statistics
import urllib.error
import urllib.request
from collections import Counter, defaultdict


DEFAULT_MODEL = "gemini-2.5-flash-lite"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"


def _to_float(value, default=None):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _round(value, digits=2):
    if value is None:
        return None
    return round(float(value), digits)


def _stats(values):
    values = [v for v in values if v is not None]
    if not values:
        return {"count": 0, "mean": None, "median": None, "p90": None, "max": None}
    ordered = sorted(values)
    p90_index = min(len(ordered) - 1, max(0, int(len(ordered) * 0.9) - 1))
    return {
        "count": len(values),
        "mean": _round(statistics.mean(values), 3),
        "median": _round(statistics.median(values), 3),
        "p90": _round(ordered[p90_index], 3),
        "max": _round(max(values), 3),
    }


def _bucket_time(sec, bucket_size=15):
    if sec is None:
        return "unknown"
    start = int(sec // bucket_size) * bucket_size
    return f"{start}-{start + bucket_size}s"


def _range_drop_segments_from_rows(range_drop_rows):
    if not range_drop_rows:
        return []

    rows = sorted(
        range_drop_rows,
        key=lambda row: _to_float(row.get("user_start_sec"), _to_float(row.get("ref_start_sec"), 0.0)) or 0.0,
    )
    segments = []
    current = []
    last_time = None
    for row in rows:
        t = _to_float(row.get("user_start_sec"), _to_float(row.get("ref_start_sec")))
        if t is None:
            continue
        if current and last_time is not None and t - last_time > 2.5:
            segments.append(current)
            current = []
        current.append(row)
        last_time = t
    if current:
        segments.append(current)

    summarized = []
    for segment in segments:
        times = [
            _to_float(row.get("user_start_sec"), _to_float(row.get("ref_start_sec")))
            for row in segment
        ]
        times = [time for time in times if time is not None]
        if not times:
            continue
        drops = [
            abs(_to_float(row.get("local_range_delta"), 0.0) or 0.0)
            for row in segment
        ]
        summarized.append(
            {
                "start_sec": _round(min(times), 2),
                "end_sec": _round(max(times), 2),
                "duration_sec": _round(max(times) - min(times), 2),
                "note_count": len(segment),
                "median_drop_st": _round(statistics.median(drops), 2) if drops else 0.0,
                "max_drop_st": _round(max(drops), 2) if drops else 0.0,
            }
        )
    return summarized


def summarize_csv(csv_path):
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    matched = [r for r in rows if r.get("op") == "match"]
    missed = [r for r in rows if r.get("op") == "delete"]
    extra = [r for r in rows if r.get("op") == "insert"]

    feedback_counts = Counter(r.get("feedback_type") for r in rows if r.get("feedback_type"))
    structure_counts = Counter(r.get("structure_type") for r in rows if r.get("structure_type"))
    missed_counts = Counter(r.get("structure_type") for r in missed if r.get("structure_type"))
    extra_counts = Counter(r.get("structure_type") for r in extra if r.get("structure_type"))

    chroma_errors = [_to_float(r.get("chroma_error")) for r in matched]
    timing_errors = [_to_float(r.get("score_weighted_timing_offset_ms")) for r in matched]
    abs_timing_errors = [abs(v) for v in timing_errors if v is not None]
    range_drop_rows = [
        r
        for r in matched
        if str(r.get("range_drop_flag", "")).strip() in {"1", "1.0", "True", "true"}
    ]
    range_drop_segments = _range_drop_segments_from_rows(range_drop_rows)
    feedback_range_drop_count = feedback_counts.get("range_drop", 0)

    event_buckets = defaultdict(Counter)
    severe_events = []
    for r in rows:
        event_type = r.get("feedback_type") or r.get("structure_type")
        if not event_type:
            continue
        time_sec = _to_float(r.get("feedback_time_sec"), _to_float(r.get("user_start_sec"), _to_float(r.get("ref_start_sec"))))
        event_buckets[_bucket_time(time_sec)][event_type] += 1
        severity = _to_float(r.get("feedback_severity"), 0.0) or _to_float(r.get("feedback_score"), 0.0) or 0.0
        severe_events.append(
            {
                "time_sec": _round(time_sec, 2),
                "type": event_type,
                "severity": _round(severity, 3),
                "pitch_error_st": _round(_to_float(r.get("chroma_error")), 3),
                "timing_ms": _round(_to_float(r.get("score_weighted_timing_offset_ms")), 1),
                "reason": r.get("feedback_reason", ""),
            }
        )

    severe_events = [
        event
        for event in severe_events
        if event["type"] not in {"matched"} and (event.get("severity") or 0.0) > 0.0
    ]
    severe_events = sorted(
        severe_events,
        key=lambda item: (
            -(item.get("severity") or 0.0),
            item.get("time_sec") if item.get("time_sec") is not None else 999999,
        ),
    )[:10]

    time_hotspots = []
    for bucket, counts in event_buckets.items():
        total = sum(counts.values())
        time_hotspots.append(
            {
                "time_range": bucket,
                "count": total,
                "top_types": counts.most_common(4),
            }
        )
    time_hotspots = sorted(time_hotspots, key=lambda item: -item["count"])[:8]

    return {
        "source_csv": os.path.basename(csv_path),
        "note_counts": {
            "rows": len(rows),
            "matched": len(matched),
            "missed": len(missed),
            "extra": len(extra),
        },
        "structure_counts": dict(structure_counts),
        "missed_counts": dict(missed_counts),
        "extra_counts": dict(extra_counts),
        "feedback_counts": dict(feedback_counts),
        "pitch_error_stats_st": _stats(chroma_errors),
        "timing_error_stats_ms": _stats(abs_timing_errors),
        "range_drop": {
            "count": feedback_range_drop_count,
            "matched_note_flag_count": len(range_drop_rows),
            "segment_count": len(range_drop_segments),
            "segments": range_drop_segments[:5],
            "max_local_drop_st": _round(
                max(
                    [
                        abs(_to_float(r.get("local_range_delta"), 0.0) or 0.0)
                        for r in range_drop_rows
                    ],
                    default=0.0,
                ),
                2,
            ),
            "times_sec": [
                _round(_to_float(r.get("user_start_sec"), _to_float(r.get("ref_start_sec"))), 2)
                for r in range_drop_rows[:12]
            ],
        },
        "time_hotspots": time_hotspots,
        "severe_events": severe_events,
    }


def build_prompt(summary, song_title=None):
    title_line = f"song_title: {song_title}\n" if song_title else ""
    return (
        "You are a Korean singing-coach feedback writer for a mobile singing analysis app. "
        "The scoring algorithm already calculated objective events. "
        "Do not invent new scores or new events. "
        "Write concise, kind, evidence-based Korean feedback. "
        "When diagnosis is uncertain, say '~로 보입니다' or '~가능성이 있습니다'. "
        "Avoid medical claims. Do not say the user is bad at singing.\n\n"
        "Important wording rules:\n"
        "- Do not use internal terms such as hard_missed, soft_missed, ornament_missed, matched, PBDG, chroma, RMS, confidence, or energy.\n"
        "- Use user-friendly words: 음정, 박자, 호흡, 고음, 소리의 힘, 목소리가 약해진 구간, 놓친 음.\n"
        "- If pitch_error_stats_st.median >= 1.0, do not say pitch is stable.\n"
        "- If rhythm timing is better than pitch, say rhythm is relatively stable and pitch needs more attention.\n"
        "- Do not mention milliseconds unless the timing problem is a major issue. Prefer '살짝 빠르거나 늦은 부분' or '박자는 비교적 안정적입니다'.\n"
        "- For breath feedback, do not say '에너지'. Say '목소리가 약해짐', '소리의 힘이 빠짐', or '끝까지 유지하는 힘'.\n"
        "- Keep each category feedback to 2 or 3 short Korean sentences.\n"
        "- The final overall feedback should be one short paragraph, 2 or 3 sentences.\n\n"
        "Internal term guide for interpretation only. Do not print these internal names in the final answer:\n"
        "- matched: a user note was paired with a reference note.\n"
        "- missed: a reference note was not paired with a user note. Explain as '놓친 음' or '기준 음을 충분히 따라가지 못한 부분'.\n"
        "- extra: a user note had no reference pair. Explain as '추가로 들어간 짧은 음' or '원곡보다 더 들어간 음'.\n"
        "- hard_missed: a main reference note was clearly missing. Explain as '명확히 놓친 주요 음'.\n"
        "- soft_missed: a note was probably connected, merged, or weakly detected rather than fully omitted. Explain as '연결해서 부르며 일부 음이 덜 분리된 부분'.\n"
        "- ornament_missed: a short decorative note was not detected. Explain as '짧은 꾸밈음이 생략된 부분'.\n"
        "- hard_extra: an extra note that is likely not in the guide. Explain as '원곡보다 추가된 음'.\n"
        "- soft_extra: an extra note that may come from connection, echo, or note splitting. Explain as '이어 부르는 과정에서 생긴 짧은 추가음'.\n"
        "- ornament_extra: an added short decorative note. Explain as '기교처럼 들어간 짧은 음'.\n"
        "- pitch_break: sudden pitch deviation. Explain as '음이 순간적으로 흔들리거나 벗어난 부분'.\n"
        "- range_drop: the user sang a later/high-demand part in a much lower register. Explain as '고음 구간에서 음역을 낮춰 부른 부분'.\n"
        "- weak_voice: the voice became weak or sustain was shortened. Explain as '목소리의 힘이 약해지거나 끝까지 유지되지 못한 부분'.\n"
        "- high_note_control: high notes were unstable. Explain as '고음 유지가 불안정한 부분'.\n"
        "- unstable_vibrato: pitch fluctuation was large. Explain as '음정 흔들림이 큰 부분'.\n"
        "- chroma_error / pitch_error_st: pitch-class error in semitones, ignoring octave. Use only as '반음 단위 음정 차이' if needed.\n"
        "- timing_error_ms: timing difference in milliseconds. Use as '조금 빠름/늦음' rather than raw numbers unless useful.\n"
        "- PBDG / contour: internal pitch distribution and melodic direction scores. Use only to infer whether pitch shape followed the guide.\n"
        "- RMS / harmonic_ratio / zero_crossing_rate / spectral features: voice quality clues. Do not name them; translate into voice strength or clarity.\n\n"
        f"{title_line}"
        "Analysis summary JSON:\n"
        f"{json.dumps(summary, ensure_ascii=False, indent=2)}\n\n"
        "Return JSON only with this shape:\n"
        "{\n"
        '  "pitchFeedback": "2-3 short Korean sentences about pitch only",\n'
        '  "rhythmFeedback": "2-3 short Korean sentences about rhythm only",\n'
        '  "breathFeedback": "2-3 short Korean sentences about breath/voice sustain only",\n'
        '  "overallFeedback": "2-3 short Korean sentences summarizing the result",\n'
        '  "caution": "one short sentence if recording quality may affect the result, otherwise empty string"\n'
        "}"
    )


def _format_mmss(sec):
    sec = _to_float(sec)
    if sec is None:
        return None
    sec = max(0, int(round(sec)))
    return f"{sec // 60}:{sec % 60:02d}"


def _score_level(score):
    score = _to_float(score, 0.0) or 0.0
    if score >= 90:
        return "excellent"
    if score >= 80:
        return "good"
    if score >= 70:
        return "fair"
    if score >= 60:
        return "unstable"
    return "weak"


_EVENT_COACHING = {
    "pitch_break": {
        "plain_type": "sudden pitch slip or cracked note",
        "cause": "the singer may have pushed with the throat or increased pressure right before a demanding note",
        "action": "ask the singer to enter the first note of the problem phrase softly, then match the guide pitch before adding volume",
    },
    "high_note_control": {
        "plain_type": "unstable high-note control",
        "cause": "high notes need balanced airflow and vocal fold contact, not extra pushing",
        "action": "tell the singer to practice the high note at medium volume first and prepare calmly before the high phrase",
    },
    "range_drop": {
        "plain_type": "sang a demanding or high section in a much lower register",
        "cause": "the singer may have lowered the register to avoid range pressure in a later or high-demand phrase",
        "action": "suggest practicing only that phrase in a lower key first, then raising it step by step toward the guide key",
    },
    "weak_voice": {
        "plain_type": "voice became weak or the phrase was not sustained",
        "cause": "breath flow or vocal support may have dropped near the end of the phrase",
        "action": "ask the singer to hold the final vowel one second longer instead of cutting it off quickly",
    },
    "breath_support": {
        "plain_type": "breath preparation looked insufficient",
        "cause": "the singer may not have planned airflow before entering a long phrase",
        "action": "tell the singer to inhale quietly before the phrase and avoid spending too much air in the first half",
    },
    "unstable_vibrato": {
        "plain_type": "pitch fluctuation was too wide",
        "cause": "the center pitch may be unstable before vibrato is added",
        "action": "suggest holding the note straight for two seconds first, then adding vibrato after the pitch center is stable",
    },
    "rhythm_offset": {
        "plain_type": "timing entered early or late",
        "cause": "the singer may have entered before or after the accompaniment during a lyric or phrase transition",
        "action": "ask the singer to count one beat internally before entering that lyric",
    },
    "hard_missed": {
        "plain_type": "important guide note was missed",
        "cause": "a quick lyric or pitch transition may have caused the singer to skip a main note",
        "action": "suggest slowing down and looping the two notes before and after the missed note",
    },
    "soft_missed": {
        "plain_type": "note boundary was blurred or weakly detected",
        "cause": "the note was probably connected or merged rather than fully omitted",
        "action": "ask the singer to make each note onset slightly clearer while keeping the phrase connected",
    },
    "hard_extra": {
        "plain_type": "extra note not present in the guide",
        "cause": "an ornament or pitch shake may have become larger than the guide melody",
        "action": "tell the singer to sing the guide melody plainly first, then add a smaller ornament later",
    },
    "soft_extra": {
        "plain_type": "short extra note-like detection",
        "cause": "echo, connected singing, or note splitting may have created a short extra note",
        "action": "ask the singer to keep the lyric connected but settle each pitch in one clean motion",
    },
}


def _section_guidance(section, score):
    category = section.get("category")
    event_type = section.get("event_type")
    has_event = bool(section.get("has_event"))
    time_label = section.get("time_label") or _format_mmss(section.get("start_time_sec"))
    event = _EVENT_COACHING.get(event_type, {})
    level = _score_level(score)

    if category == "pitch":
        if level == "weak":
            stance = "Do not call pitch stable. Say the pitch gap is large and the melody center needs focused practice."
        elif level == "unstable":
            stance = "Say the melody is recognizable but pitch consistency is still unstable."
        elif level == "fair":
            stance = "Say the melody is mostly followed, but some notes need cleaner entry."
        else:
            stance = "Say pitch is generally stable unless an event exists."
    elif category == "rhythm":
        if level in {"weak", "unstable"}:
            stance = "Say timing needs attention; mention early or late entry if timing direction is available."
        else:
            stance = "Say rhythm is relatively stable, but mention the selected timing event if one exists."
    else:
        if has_event:
            stance = "Do not say breath or voice sustain is stable. Explain the detected voice or breath issue."
        else:
            stance = "If there is no breath event, say voice sustain was generally stable. Do not invent a breath problem."

    return {
        "category": category,
        "score_level": level,
        "has_event": has_event,
        "event_type": event_type,
        "time_label": time_label,
        "plain_event": event.get("plain_type"),
        "likely_cause": event.get("cause"),
        "practice_action": event.get("action"),
        "writing_stance": stance,
    }


def build_coaching_guidance(summary):
    scores = summary.get("scores") or summary.get("_scores") or {}
    section_feedbacks = (
        summary.get("section_feedbacks")
        or summary.get("_section_feedbacks")
        or summary.get("feedback", {}).get("section_feedbacks", [])
        or []
    )
    by_category = {
        item.get("category"): item
        for item in section_feedbacks
        if isinstance(item, dict) and item.get("category")
    }

    guidance = []
    for category in ("pitch", "rhythm", "breath"):
        section = by_category.get(category, {"category": category, "has_event": False})
        score_key = "overall" if category == "breath" else category
        guidance.append(_section_guidance(section, scores.get(score_key, scores.get("total", 0))))

    severe_events = summary.get("severe_events") or []
    top_events = []
    for event in severe_events[:5]:
        if not isinstance(event, dict):
            continue
        event_type = event.get("type") or event.get("event_type")
        guide = _EVENT_COACHING.get(event_type, {})
        top_events.append(
            {
                "time_label": _format_mmss(event.get("time_sec")),
                "event_type": event_type,
                "plain_event": guide.get("plain_type"),
                "practice_action": guide.get("action"),
            }
        )

    return {
        "principles": [
            "Pitch feedback must respect the numeric pitch score. If pitch is below 60, never describe it as stable.",
            "Breath score is copied from the overall score. Never mention it as a separate score; use detected breath or voice events only, otherwise keep it neutral.",
            "When pitch and breath sections include overlap_role, treat them as one related issue: pitch is the result, breath or voice preparation is the likely cause. Do not repeat the same diagnosis in both sections.",
            "Give one concrete practice action, not vague advice like practice more.",
            "Mention time only when an event time is provided.",
        ],
        "section_guidance": guidance,
        "top_events_for_singrow_point": top_events,
    }


def build_prompt(summary, song_title=None):
    title_line = f"song_title: {song_title}\n" if song_title else ""
    prompt_summary = dict(summary) if isinstance(summary, dict) else {"summary": summary}
    prompt_summary["coaching_guidance"] = build_coaching_guidance(prompt_summary)

    return (
        "You are a Korean singing-coach feedback writer for a mobile singing analysis app called Singrow. "
        "The analysis engine already selected scores, event types, and representative event times. "
        "Your job is to turn that evidence into useful Korean coaching feedback. "
        "Do not invent new scores, new events, or new times. Do not say the user is bad at singing.\n\n"
        "Output rules:\n"
        "- Return JSON only. No markdown and no extra keys.\n"
        "- Write all messages in natural Korean for a general user, not an audio engineer.\n"
        "- coaching_guidance is written in English to avoid encoding problems. Translate or paraphrase it into natural Korean; do not copy English phrases.\n"
        "- Never use internal terms: hard_missed, soft_missed, PBDG, chroma, RMS, confidence, energy, semitone, offsetMs.\n"
        "- Avoid vague advice such as '꾸준히 연습해보세요' unless it is attached to a concrete action.\n"
        "- If pitch score is below 60, do not say pitch is stable, accurate, or well-followed.\n"
        "- Breath score is only a UI display value copied from overall score. Never mention breath score as a separate score or independent evaluation.\n"
        "- If a breath or voice event exists, mention the event type in user-friendly words and give a specific practice action.\n"
        "- If section_feedbacks include overlap_role or overlap_note, treat overlapping pitch and breath events as one related issue. Use pitch feedback for the audible result, and breath feedback for the likely preparation/support cause. Do not repeat the same sentence in both sections.\n"
        "- singrow_point must be exactly 3 Korean sentences in one JSON string. Do not put literal line breaks inside singrow_point. Use spaces between sentences.\n"
        "- singrow_point must not repeat the same details already written in pitch, rhythm, or breath section feedback. Use it to state the main priority and next practice focus.\n"
        "- Each section feedback should be 1 or 2 short Korean sentences.\n"
        "- Preserve category, score, has_event, event_type, start_time_sec, end_time_sec exactly from the provided section_feedbacks when possible.\n"
        "- Scores and event times are already rounded integers. Keep them as integers in JSON fields only.\n"
        "- Text messages must not include numeric time ranges, seconds, timestamps, score numbers, or labels like 1:23, 12s, 12 seconds, 12초, or 12~18. The app displays section times separately.\n"
        "- In text, refer to a section naturally, for example 해당 구간, 이 부분, 고음 진입부, or phrase entry, without printing numbers.\n\n"
        "Practical coaching examples to imitate in Korean:\n"
        "- If breath support or weak voice is detected, explain that breath flow or support may have dropped, then suggest quiet inhalation before the phrase, slower air release, or holding the final vowel slightly longer.\n"
        "- If a high-note control or pitch break event is detected, suggest practicing the phrase at medium volume first, reducing throat and jaw tension, and matching the guide pitch before adding volume.\n"
        "- If rhythm_offset is detected, suggest counting one beat internally before the lyric entry or looping the transition around that lyric.\n"
        "- If a missed note is detected, suggest slowing down and looping the two notes before and after the missed note.\n"
        "- If the issue is broad/systemic with no reliable time range, explain the overall tendency without inventing a fake timestamp.\n\n"
        "Use coaching_guidance first. It contains the user-friendly event meaning, likely cause, and practice action.\n\n"
        f"{title_line}"
        "Analysis summary JSON:\n"
        f"{json.dumps(prompt_summary, ensure_ascii=False, indent=2)}\n\n"
        "Return JSON only with exactly this shape:\n"
        "{\n"
        '  "singrow_point": "Exactly 3 Korean sentences in one string, no literal line breaks",\n'
        '  "section_feedbacks": [\n'
        '    {\n'
        '      "category": "pitch",\n'
        '      "score": 0,\n'
        '      "has_event": false,\n'
        '      "event_type": null,\n'
        '      "start_time_sec": null,\n'
        '      "end_time_sec": null,\n'
        '      "message": "Korean pitch feedback message"\n'
        '    },\n'
        '    {\n'
        '      "category": "rhythm",\n'
        '      "score": 0,\n'
        '      "has_event": false,\n'
        '      "event_type": null,\n'
        '      "start_time_sec": null,\n'
        '      "end_time_sec": null,\n'
        '      "message": "Korean rhythm feedback message"\n'
        '    },\n'
        '    {\n'
        '      "category": "breath",\n'
        '      "score": 0,\n'
        '      "has_event": false,\n'
        '      "event_type": null,\n'
        '      "start_time_sec": null,\n'
        '      "end_time_sec": null,\n'
        '      "message": "Korean breath or voice-sustain feedback message"\n'
        '    }\n'
        '  ],\n'
        '  "caution": ""\n'
        "}"
    )


def _strip_numeric_time_mentions(value):
    if not isinstance(value, str):
        return value
    import re

    text = value
    patterns = [
        r"\b\d{1,2}:\d{2}(?:\s*[~\-–]\s*\d{1,2}:\d{2})?\b",
        r"\b\d+(?:\.\d+)?\s*(?:초|s|sec|secs|second|seconds)\b",
        r"\b\d+(?:\.\d+)?\s*[~\-–]\s*\d+(?:\.\d+)?\s*(?:초|s|sec|secs|second|seconds)?\b",
        r"\b\d+(?:\.\d+)?\s*(?:점|points?)\b",
    ]
    for pattern in patterns:
        text = re.sub(pattern, "해당 구간", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip()
    text = text.replace("해당 구간 해당 구간", "해당 구간")
    return text


def _sanitize_feedback_texts(feedback):
    if not isinstance(feedback, dict):
        return feedback
    cleaned = dict(feedback)
    for key in ("singrow_point", "overallFeedback", "pitchFeedback", "rhythmFeedback", "breathFeedback", "caution"):
        if key in cleaned:
            cleaned[key] = _strip_numeric_time_mentions(cleaned[key])
    sections = cleaned.get("section_feedbacks")
    if isinstance(sections, list):
        cleaned_sections = []
        for section in sections:
            if isinstance(section, dict):
                item = dict(section)
                if "message" in item:
                    item["message"] = _strip_numeric_time_mentions(item["message"])
                cleaned_sections.append(item)
            else:
                cleaned_sections.append(section)
        cleaned["section_feedbacks"] = cleaned_sections
    return cleaned

def call_gemini(prompt, model, api_key):
    response_schema = {
        "type": "object",
        "properties": {
            "singrow_point": {"type": "string"},
            "section_feedbacks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "category": {"type": "string"},
                        "score": {"type": "number"},
                        "has_event": {"type": "boolean"},
                        "event_type": {"type": "string"},
                        "start_time_sec": {"type": "number"},
                        "end_time_sec": {"type": "number"},
                        "time_label": {"type": "string"},
                        "message": {"type": "string"},
                    },
                    "required": ["category", "score", "has_event", "message"],
                },
            },
            "caution": {"type": "string"},
        },
        "required": ["singrow_point", "section_feedbacks"],
    }

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ],
        "generationConfig": {
            "temperature": 0.15,
            "topP": 0.8,
            "maxOutputTokens": 700,
            "responseMimeType": "application/json",
            "responseSchema": response_schema,
        },
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        GEMINI_ENDPOINT.format(model=model, api_key=api_key),
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Gemini API error {exc.code}: {detail}") from exc

    try:
        candidate = result["candidates"][0]
        text = candidate["content"]["parts"][0]["text"]
    except (KeyError, IndexError) as exc:
        raise RuntimeError(f"Unexpected Gemini response: {json.dumps(result, ensure_ascii=False)[:1000]}") from exc

    try:
        return _sanitize_feedback_texts(json.loads(text))
    except json.JSONDecodeError as exc:
        finish_reason = candidate.get("finishReason") if isinstance(candidate, dict) else None
        raise RuntimeError(
            f"Gemini returned invalid JSON (finishReason={finish_reason}, chars={len(text)}): {text[:500]}"
        ) from exc
def attach_feedback(analysis_payload, feedback, debug_summary=None):
    if isinstance(analysis_payload, dict):
        result = dict(analysis_payload)
    else:
        result = {"analysis": analysis_payload}
    result["feedback"] = feedback
    if debug_summary is not None:
        result["_feedbackInputSummary"] = debug_summary
    return result


def build_basic_analysis_payload(summary, song_title=None):
    return {
        "songTitle": song_title or "",
        "noteCounts": summary["note_counts"],
        "detectedEvents": {
            "feedbackCounts": summary["feedback_counts"],
            "missedCounts": summary["missed_counts"],
            "extraCounts": summary["extra_counts"],
            "rangeDrop": summary["range_drop"],
        },
        "qualityStats": {
            "pitchErrorSemitone": summary["pitch_error_stats_st"],
            "timingErrorMs": summary["timing_error_stats_ms"],
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, help="analysis debug CSV from test_match")
    parser.add_argument("--output", required=True, help="output feedback JSON path")
    parser.add_argument("--song-title", default="")
    parser.add_argument("--analysis-json", default="", help="existing server analysis JSON to merge feedback into")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--api-key", default=os.environ.get("GEMINI_API_KEY", ""))
    parser.add_argument("--dry-run", action="store_true", help="write prompt payload without calling Gemini")
    parser.add_argument("--include-debug-summary", action="store_true")
    args = parser.parse_args()

    summary = summarize_csv(args.csv)
    prompt = build_prompt(summary, args.song_title or None)
    if args.analysis_json:
        with open(args.analysis_json, encoding="utf-8") as f:
            analysis_payload = json.load(f)
    else:
        analysis_payload = build_basic_analysis_payload(summary, args.song_title or None)

    if args.dry_run:
        output = attach_feedback(
            analysis_payload,
            {
                "pitchFeedback": "",
                "rhythmFeedback": "",
                "breathFeedback": "",
                "overallFeedback": "",
                "caution": "",
            },
            summary if args.include_debug_summary else None,
        )
        output["_geminiPrompt"] = prompt
    else:
        if not args.api_key:
            raise SystemExit("GEMINI_API_KEY is missing. Set it or pass --api-key.")
        feedback = call_gemini(prompt, args.model, args.api_key)
        output = attach_feedback(analysis_payload, feedback, summary if args.include_debug_summary else None)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"saved: {args.output}")


if __name__ == "__main__":
    main()







