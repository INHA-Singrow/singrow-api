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
            "count": len(range_drop_rows),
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
        "When diagnosis is uncertain, say '~ë¡ ë³´ìëë¤' or '~ê°ë¥ì±ì´ ììµëë¤'. "
        "Avoid medical claims. Do not say the user is bad at singing.\n\n"
        "Important wording rules:\n"
        "- Do not use internal terms such as hard_missed, soft_missed, ornament_missed, matched, PBDG, chroma, RMS, confidence, or energy.\n"
        "- Use user-friendly words: ìì , ë°ì, í¸í¡, ê³ ì, ìë¦¬ì í, ëª©ìë¦¬ê° ì½í´ì§ êµ¬ê°, ëì¹ ì.\n"
        "- If pitch_error_stats_st.median >= 1.0, do not say pitch is stable.\n"
        "- If rhythm timing is better than pitch, say rhythm is relatively stable and pitch needs more attention.\n"
        "- For breath feedback, do not say 'ìëì§'. Say 'ëª©ìë¦¬ê° ì½í´ì§', 'ìë¦¬ì íì´ ë¹ ì§', or 'ëê¹ì§ ì ì§íë í'.\n"
        "- Keep each category feedback to 2 or 3 short Korean sentences.\n"
        "- The final overall feedback should be one short paragraph, 2 or 3 sentences.\n\n"
        "Internal term guide for interpretation only. Do not print these internal names in the final answer:\n"
        "- matched: a user note was paired with a reference note.\n"
        "- missed: a reference note was not paired with a user note. Explain as 'ëì¹ ì' or 'ê¸°ì¤ ìì ì¶©ë¶í ë°ë¼ê°ì§ ëª»í ë¶ë¶'.\n"
        "- extra: a user note had no reference pair. Explain as 'ì¶ê°ë¡ ë¤ì´ê° ì§§ì ì' or 'ìê³¡ë³´ë¤ ë ë¤ì´ê° ì'.\n"
        "- hard_missed: a main reference note was clearly missing. Explain as 'ëªíí ëì¹ ì£¼ì ì'.\n"
        "- soft_missed: a note was probably connected, merged, or weakly detected rather than fully omitted. Explain as 'ì°ê²°í´ì ë¶ë¥´ë©° ì¼ë¶ ìì´ ë ë¶ë¦¬ë ë¶ë¶'.\n"
        "- ornament_missed: a short decorative note was not detected. Explain as 'ì§§ì ê¾¸ë°ìì´ ìëµë ë¶ë¶'.\n"
        "- hard_extra: an extra note that is likely not in the guide. Explain as 'ìê³¡ë³´ë¤ ì¶ê°ë ì'.\n"
        "- soft_extra: an extra note that may come from connection, echo, or note splitting. Explain as 'ì´ì´ ë¶ë¥´ë ê³¼ì ìì ìê¸´ ì§§ì ì¶ê°ì'.\n"
        "- ornament_extra: an added short decorative note. Explain as 'ê¸°êµì²ë¼ ë¤ì´ê° ì§§ì ì'.\n"
        "- pitch_break: sudden pitch deviation. Explain as 'ìì´ ìê°ì ì¼ë¡ íë¤ë¦¬ê±°ë ë²ì´ë ë¶ë¶'.\n"
        "- range_drop: the user sang a later/high-demand part in a much lower register. Explain as 'ê³ ì êµ¬ê°ìì ìì­ì ë®ì¶° ë¶ë¥¸ ë¶ë¶'.\n"
        "- weak_voice: the voice became weak or sustain was shortened. Explain as 'ëª©ìë¦¬ì íì´ ì½í´ì§ê±°ë ëê¹ì§ ì ì§ëì§ ëª»í ë¶ë¶'.\n"
        "- high_note_control: high notes were unstable. Explain as 'ê³ ì ì ì§ê° ë¶ìì í ë¶ë¶'.\n"
        "- unstable_vibrato: pitch fluctuation was large. Explain as 'ìì  íë¤ë¦¼ì´ í° ë¶ë¶'.\n"
        "- chroma_error / pitch_error_st: pitch-class error in semitones, ignoring octave. Use only as 'ë°ì ë¨ì ìì  ì°¨ì´' if needed.\n"
        "- timing_error_ms: timing difference in milliseconds. Use as 'ì¡°ê¸ ë¹ ë¦/ë¦ì' rather than raw numbers unless useful.\n"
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


def call_gemini(prompt, model, api_key):
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ],
        "generationConfig": {
            "temperature": 0.35,
            "topP": 0.9,
            "maxOutputTokens": 1200,
            "responseMimeType": "application/json",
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
        text = result["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError) as exc:
        raise RuntimeError(f"Unexpected Gemini response: {json.dumps(result, ensure_ascii=False)[:1000]}") from exc

    return json.loads(text)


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
