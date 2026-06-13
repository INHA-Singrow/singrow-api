import argparse
import csv
import json
import logging
import time

import librosa
import numpy as np

from process_vocal_masked_v5 import extract_vocal_features


MAX_DURATION_SEC = 440
MIN_NOTE_SEC = 0.05
MERGE_GAP_SEC = 0.12
PITCH_SPLIT_SEMITONE = 1.05
MAX_MATCH_TIME_DIFF_SEC = 1.80
SOFT_MATCH_TIME_DIFF_SEC = 0.75
HARD_MATCH_TIME_DIFF_SEC = 1.20
GUIDE_SKIP_COST = 1.10
USER_SKIP_COST = 0.95
ABSORB_TIME_SEC = 0.45
ABSORB_CHROMA_SEMITONE = 1.25
SUSTAIN_ABSORB_TIME_SEC = 0.70
SUSTAIN_ABSORB_OVERLAP_SEC = 0.08
SUSTAIN_ABSORB_CHROMA = 1.50
SHORT_NOTE_SEC = 0.16
ISOLATED_SHORT_NOTE_SEC = 0.12
SHORT_NOTE_MERGE_GAP_SEC = 0.22
SHORT_NOTE_MERGE_CHROMA = 1.75
PITCH_STABLE_TRIM_RATIO = 0.15
PITCH_STABLE_TRIM_MAX_SEC = 0.08
PITCH_STABLE_MIN_SEC = 0.18
ONSET_SEARCH_BACK_SEC = 0.12
ONSET_SEARCH_FORWARD_SEC = 0.08
ONSET_MIN_SCORE = 0.55
PHRASE_GAP_SEC = 2.20
MIN_PHRASE_NOTES_FOR_CENTERING = 4
MIN_PHRASE_SPAN_SEC = 3.00
CONTEXT_RADIUS = 2
CONTEXT_COST_WEIGHT = 0.36
LOW_CONTEXT_CORR = 0.25
GOOD_CONTEXT_CORR = 0.62
LOW_CONTEXT_LATE_PENALTY = 0.85
VERY_LATE_PENALTY = 1.20
SPIKE_OFFSET_MS = 500.0
HARD_SPIKE_OFFSET_MS = 800.0
SPIKE_LOW_CONTEXT = 0.35
SPIKE_HIGH_PITCH_ERROR = 2.5
MATCH_ERROR_WEIGHT = 0.15
SEGMENTATION_SPIKE_WEIGHT = 0.30
TIMING_EXPRESSION_WEIGHT = 0.60
SPIKE_SHORT_NOTE_SEC = 0.22
SPIKE_DURATION_DIFF_MS = 650.0
REPAIR_RADIUS = 4
REPAIR_MAX_INSERT_DELETE_INCREASE = 3
REPAIR_MIN_GAIN = 0.08
REPAIR_ANCHOR_TIMING_MS = 300.0
REPAIR_ANCHOR_CHROMA = 1.5
REPAIR_ANCHOR_CONTEXT = 0.45
REPAIR_ANCHOR_MAX_NOTES = 14
REPAIR_MAX_TIMING_LOSS_MS = 90.0
REPAIR_MAX_OVER500_INCREASE = 0
REPAIR_MIN_PITCH_GAIN_FOR_TIMING_LOSS = 0.25
CONTOUR_MIN_MOVE_SEMITONE = 0.65
CONTOUR_WEIGHT = 0.10
ORNAMENT_NOTE_SEC = 0.30
ORNAMENT_TIME_SEC = 0.55
ORNAMENT_CHROMA = 2.00
ORNAMENT_NEAR_CONTEXT_SEC = 0.28
SOFT_STRUCTURE_WEIGHT = 0.25
ORNAMENT_STRUCTURE_WEIGHT = 0.12
RHYTHM_ONSET_WEIGHT = 0.55
RHYTHM_INTERVAL_WEIGHT = 0.25
RHYTHM_DURATION_WEIGHT = 0.10
RHYTHM_RECOVERY_WEIGHT = 0.10
RHYTHM_LTR_WEIGHT = 0.10
RHYTHM_ONSET_WEIGHT_WITH_LTR = RHYTHM_ONSET_WEIGHT - RHYTHM_LTR_WEIGHT
INTERVAL_FREE_MS = 100.0
INTERVAL_MIN_VALID_RATIO = 0.25
INTERVAL_MIN_CONTEXT = 0.35
INTERVAL_SPIKE_WEIGHT = 0.25
LTR_LAG = 0.18
LTR_MIN_REF_INTERVAL_SEC = 0.08
RECOVERY_BAD_MS = 380.0
RECOVERY_GOOD_MS = 160.0
LOW_RMS_DROP_DB = 4.0
VERY_LOW_RMS_DROP_DB = 7.0
LOW_CONF_TH = 0.45
HIGH_NOTE_PERCENTILE = 75.0
BREATH_LATE_POSITION = 0.55
BREATH_SHORT_DURATION_MS = -250.0
PITCH_BREAK_ERROR = 2.5
PITCH_BREAK_NEIGHBOR_ERROR = 1.35
PITCH_BREAK_LOCAL_DELTA = 1.35
PITCH_BREAK_MAX_TIMING_MS = 650.0
PITCH_BREAK_MIN_CONTEXT = 0.25
HIGH_NOTE_ERROR = 1.25
PITCH_STD_UNSTABLE = 0.85
VIBRATO_MIN_PITCH_STD = 1.35
VIBRATO_MAX_CHROMA_ERROR = 1.0
VIBRATO_MAX_DURATION_DIFF_MS = 650.0
WEAK_VOICE_RMS_DROP_DB = 6.0
RANGE_DROP_MIN_SEMITONE = 5.0
RANGE_DROP_STRONG_SEMITONE = 8.0
RANGE_DROP_MIN_NOTES = 4
RANGE_DROP_MIN_SPAN_SEC = 2.0
RANGE_DROP_BASELINE_FRACTION = 0.30
RANGE_DROP_AFTER_PROGRESS = 0.20
RANGE_DROP_MAX_GAP_NOTES = 2
RANGE_DROP_MIN_MEDIAN_SEMITONE = 7.0
RANGE_DROP_MIN_EVIDENCE_SCORE = 0.35
RANGE_DROP_MAX_PENALTY = 12.0
RANGE_DROP_PITCH_PENALTY_WEIGHT = 0.70
RANGE_DROP_SEGMENT_MERGE_GAP_SEC = 2.50
RANGE_DROP_SEGMENT_MIN_SEC = 1.50
RANGE_DROP_SEGMENT_MIN_NOTES = 3
HARMONIC_RATIO_DROP = 0.10
LOW_HARMONIC_RATIO = 0.55
ZCR_RISE = 0.025
CENTROID_DROP_HZ = 300.0
ROLLOFF_DROP_HZ = 650.0
BREATH_MIN_CONTEXT = 0.25
BREATH_MIN_RMS_DROP_DB = 4.0
PITCH_BREAK_PRIORITY_JUMP = 2.25
USER_REF_RMS_DROP_DB = 3.5
USER_REF_CONF_DROP = 0.20
USER_REF_PITCH_STD_EXCESS = 0.70
SELF_CHECK_CHROMA_EPS = 0.05
SELF_CHECK_TIMING_EPS_MS = 10.0
SELF_CHECK_DURATION_EPS_MS = 10.0
FEEDBACK_MIN_SCORE = 0.55
FEEDBACK_MIN_GAP_SEC = 1.25
KARAOKE_CONF_PERCENTILE = 18.0
KARAOKE_MIN_CONF_FLOOR = 0.12
KARAOKE_RMS_PERCENTILE = 8.0
KARAOKE_MIN_RUN_SEC = 0.08
KARAOKE_FILL_GAP_SEC = 0.06
KARAOKE_LOW_HARMONIC = 0.32
KARAOKE_HIGH_ZCR_RISE = 0.035
KARAOKE_BRIDGE_REF_RADIUS = 3
KARAOKE_BRIDGE_USER_SPAN = 5
KARAOKE_BRIDGE_TIME_SEC = 0.95
KARAOKE_BRIDGE_CHROMA = 2.60
KARAOKE_BRIDGE_MAX_REF_DUR = 0.90
KARAOKE_BRIDGE_OVERLAP_SEC = 0.04
PITCH_BREAK_MIN_SCORE = 0.60
HIGH_NOTE_MIN_SCORE = 0.60
BREATH_MIN_SCORE = 0.55
WEAK_VOICE_MIN_SCORE = 0.60
VIBRATO_MIN_SCORE = 0.60
ENDING_GUARD_MIN_SEC = 8.0
ENDING_GUARD_FRACTION = 0.03
ENDING_GUARD_MAX_EVENT_SEC = 1.8
ENDING_GUARD_MAX_PITCH_ERROR = 1.5
FEEDBACK_COLORS = {
    "breath_support": "orange",
    "high_note_control": "magenta",
    "pitch_break": "red",
    "weak_voice": "deepskyblue",
    "unstable_vibrato": "purple",
    "range_drop": "brown",
}

DEMO_CLOSE_PITCH_ERROR = 2.0
DEMO_NEAR_PITCH_ERROR = 3.0
DEMO_MAE_PENALTY_PER_SEMITONE = 6.0
DEMO_CONTEXT_BONUS_MAX = 10.0
DEMO_CONTEXT_BONUS_MIN_PITCH = 60.0
DEMO_CONTEXT_BONUS_MAX_PITCH = 88.0
DEMO_CONTEXT_BONUS_MAX_ERROR = 3.5
DEMO_CONTEXT_BONUS_MIN_MATCH_RATIO = 0.55


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("vocal_analysis.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)


def _repair_times(times):
    times = np.asarray(times, dtype=float)
    if len(times) <= 1:
        return times
    if np.nanmedian(np.diff(times)) > 1.0:
        times = times / 1000.0
    if np.any(np.diff(times) <= 0):
        positive = np.diff(times)[np.diff(times) > 0]
        step = np.nanmedian(positive) if len(positive) else 0.01
        if not np.isfinite(step) or step <= 0:
            step = 0.01
        times = np.arange(len(times), dtype=float) * step
    return times


def _chroma_distance(a, b):
    diff = np.abs(a - b) % 12
    return np.minimum(diff, 12 - diff)


def _load_ref_features(ref_npz_path):
    data = np.load(ref_npz_path, allow_pickle=True)
    features = {key: data[key] for key in data.files}
    if "valid_mask" not in features:
        features["valid_mask"] = np.isfinite(features["pitch_series"]).astype(np.uint8)
    features["pitch_times"] = _repair_times(features["pitch_times"])
    return features


def _copy_features(features):
    copied = {}
    for key, value in features.items():
        copied[key] = np.array(value, copy=True) if isinstance(value, np.ndarray) else value
    return copied


def _remove_short_true_runs(mask, min_len):
    mask = np.asarray(mask, dtype=bool).copy()
    if min_len <= 1 or len(mask) == 0:
        return mask
    idx = np.flatnonzero(mask)
    if len(idx) == 0:
        return mask
    start = idx[0]
    prev = idx[0]
    for cur in idx[1:]:
        if cur != prev + 1:
            if prev - start + 1 < min_len:
                mask[start : prev + 1] = False
            start = cur
        prev = cur
    if prev - start + 1 < min_len:
        mask[start : prev + 1] = False
    return mask


def _fill_short_false_gaps(mask, max_gap):
    mask = np.asarray(mask, dtype=bool).copy()
    if max_gap <= 0 or len(mask) == 0:
        return mask
    false_idx = np.flatnonzero(~mask)
    if len(false_idx) == 0:
        return mask
    start = false_idx[0]
    prev = false_idx[0]
    for cur in false_idx[1:]:
        if cur != prev + 1:
            left_ok = start > 0 and mask[start - 1]
            right_ok = prev + 1 < len(mask) and mask[prev + 1]
            if left_ok and right_ok and prev - start + 1 <= max_gap:
                mask[start : prev + 1] = True
            start = cur
        prev = cur
    left_ok = start > 0 and mask[start - 1]
    right_ok = prev + 1 < len(mask) and mask[prev + 1]
    if left_ok and right_ok and prev - start + 1 <= max_gap:
        mask[start : prev + 1] = True
    return mask


def _apply_karaoke_feature_cleanup(features):
    cleaned = _copy_features(features)
    pitch = np.asarray(cleaned.get("pitch_series", []), dtype=float)
    if len(pitch) == 0:
        cleaned["karaoke_cleanup"] = {
            "enabled": True,
            "removed_frame_ratio_pct": 0.0,
            "conf_floor": None,
            "rms_floor_db": None,
        }
        return cleaned

    times = _repair_times(cleaned.get("pitch_times", np.arange(len(pitch)) / 100.0))
    valid = np.asarray(cleaned.get("valid_mask", np.isfinite(pitch)), dtype=bool) & np.isfinite(pitch)
    original_valid = valid.copy()

    confidence = np.asarray(cleaned.get("pitch_confidence", np.full(len(pitch), np.nan)), dtype=float)
    if len(confidence) == len(pitch):
        active_conf = confidence[valid & np.isfinite(confidence)]
        if len(active_conf):
            conf_floor = max(KARAOKE_MIN_CONF_FLOOR, float(np.nanpercentile(active_conf, KARAOKE_CONF_PERCENTILE)))
            valid &= ~np.isfinite(confidence) | (confidence >= conf_floor)
        else:
            conf_floor = None
    else:
        conf_floor = None

    rms = np.asarray(cleaned.get("rms_series", np.full(len(pitch), np.nan)), dtype=float)
    if len(rms) == len(pitch):
        rms_db = 20.0 * np.log10(np.maximum(rms, 1e-8))
        active_rms = rms_db[valid & np.isfinite(rms_db)]
        if len(active_rms):
            rms_floor_db = float(np.nanpercentile(active_rms, KARAOKE_RMS_PERCENTILE))
            valid &= ~np.isfinite(rms_db) | (rms_db >= rms_floor_db)
        else:
            rms_floor_db = None
    else:
        rms_floor_db = None

    harmonic = np.asarray(cleaned.get("harmonic_ratio_series", []), dtype=float)
    zcr = np.asarray(cleaned.get("zero_crossing_rate_series", []), dtype=float)
    if len(harmonic) == len(pitch) and len(zcr) == len(pitch):
        active_zcr = zcr[valid & np.isfinite(zcr)]
        zcr_floor = float(np.nanmedian(active_zcr) + KARAOKE_HIGH_ZCR_RISE) if len(active_zcr) else np.inf
        bleed_noise = np.isfinite(harmonic) & np.isfinite(zcr) & (harmonic <= KARAOKE_LOW_HARMONIC) & (zcr >= zcr_floor)
        valid &= ~bleed_noise

    diffs = np.diff(times) if len(times) > 1 else np.asarray([], dtype=float)
    finite_diffs = diffs[np.isfinite(diffs) & (diffs > 0)]
    frame_sec = float(np.nanmedian(finite_diffs)) if len(finite_diffs) else 0.01
    min_run = max(1, int(round(KARAOKE_MIN_RUN_SEC / max(frame_sec, 1e-3))))
    max_gap = max(0, int(round(KARAOKE_FILL_GAP_SEC / max(frame_sec, 1e-3))))
    valid = _fill_short_false_gaps(valid, max_gap)
    valid = _remove_short_true_runs(valid, min_run)

    cleaned["valid_mask"] = valid.astype(np.uint8)
    cleaned["pitch_series"] = pitch.copy()
    cleaned["pitch_series"][~valid] = np.nan
    removed = np.mean(original_valid & ~valid) * 100.0 if len(valid) else 0.0
    cleaned["karaoke_cleanup"] = {
        "enabled": True,
        "removed_frame_ratio_pct": float(removed),
        "conf_floor": conf_floor,
        "rms_floor_db": rms_floor_db,
        "min_run_frames": int(min_run),
        "fill_gap_frames": int(max_gap),
    }
    return cleaned


def _merge_two_notes(left, right):
    total_frames = max(left["frames"] + right["frames"], 1)
    total_duration = max((right["start"] + right["duration"]) - left["start"], 0.0)
    pitch_start = min(float(left.get("pitch_start", left["start"])), float(right.get("pitch_start", right["start"])))
    pitch_end = max(
        float(left.get("pitch_start", left["start"])) + float(left.get("pitch_duration", left["duration"])),
        float(right.get("pitch_start", right["start"])) + float(right.get("pitch_duration", right["duration"])),
    )
    pitch_duration = max(pitch_end - pitch_start, 0.0)
    left_weight = max(left["frames"], 1)
    right_weight = max(right["frames"], 1)
    pitch = (left["pitch"] * left_weight + right["pitch"] * right_weight) / total_frames
    rms = (left.get("rms", 0.0) * left_weight + right.get("rms", 0.0) * right_weight) / total_frames
    confidence = (
        left.get("confidence", 0.0) * left_weight + right.get("confidence", 0.0) * right_weight
    ) / total_frames
    spectral_centroid = (
        left.get("spectral_centroid", 0.0) * left_weight + right.get("spectral_centroid", 0.0) * right_weight
    ) / total_frames
    spectral_rolloff = (
        left.get("spectral_rolloff", 0.0) * left_weight + right.get("spectral_rolloff", 0.0) * right_weight
    ) / total_frames
    zero_crossing_rate = (
        left.get("zero_crossing_rate", 0.0) * left_weight + right.get("zero_crossing_rate", 0.0) * right_weight
    ) / total_frames
    harmonic_ratio = (
        left.get("harmonic_ratio", 0.75) * left_weight + right.get("harmonic_ratio", 0.75) * right_weight
    ) / total_frames
    pitch_std = max(float(left.get("pitch_std", 0.0)), float(right.get("pitch_std", 0.0)))
    return {
        "start": left["start"],
        "pitch_start": pitch_start,
        "onset_shift_ms": float((left["start"] - pitch_start) * 1000.0),
        "duration": total_duration,
        "pitch_duration": pitch_duration,
        "pitch": float(pitch),
        "frames": int(total_frames),
        "weight": float(np.clip(pitch_duration / 0.45, 0.25, 1.5)),
        "rms": float(rms),
        "rms_db": float(20.0 * np.log10(max(rms, 1e-8))),
        "confidence": float(confidence),
        "pitch_std": pitch_std,
        "spectral_centroid": float(spectral_centroid),
        "spectral_rolloff": float(spectral_rolloff),
        "zero_crossing_rate": float(zero_crossing_rate),
        "harmonic_ratio": float(harmonic_ratio),
    }


def _refine_notes(notes):
    if len(notes) <= 1:
        return notes

    refined = list(notes)
    changed = True
    while changed:
        changed = False
        out = []
        i = 0
        while i < len(refined):
            note = refined[i]
            note_duration = float(note.get("pitch_duration", note["duration"]))
            if note_duration >= SHORT_NOTE_SEC:
                out.append(note)
                i += 1
                continue

            prev_note = out[-1] if out else None
            next_note = refined[i + 1] if i + 1 < len(refined) else None
            prev_gap = note["start"] - (prev_note["start"] + prev_note["duration"]) if prev_note else np.inf
            next_gap = next_note["start"] - (note["start"] + note["duration"]) if next_note else np.inf
            prev_dist = _chroma_distance(note["pitch"], prev_note["pitch"]) if prev_note else np.inf
            next_dist = _chroma_distance(note["pitch"], next_note["pitch"]) if next_note else np.inf

            merge_prev = prev_gap <= SHORT_NOTE_MERGE_GAP_SEC and prev_dist <= SHORT_NOTE_MERGE_CHROMA
            merge_next = next_gap <= SHORT_NOTE_MERGE_GAP_SEC and next_dist <= SHORT_NOTE_MERGE_CHROMA

            if merge_prev and (not merge_next or prev_dist <= next_dist):
                out[-1] = _merge_two_notes(prev_note, note)
                changed = True
                i += 1
            elif merge_next:
                out.append(_merge_two_notes(note, next_note))
                changed = True
                i += 2
            elif note_duration >= ISOLATED_SHORT_NOTE_SEC:
                out.append(note)
                i += 1
            else:
                changed = True
                i += 1

        refined = out

    return refined


def _weighted_median(values, weights):
    values = np.asarray(values, dtype=float)
    weights = np.asarray(weights, dtype=float)
    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    if not np.any(valid):
        return float(np.nanmedian(values)) if len(values) else 0.0

    values = values[valid]
    weights = weights[valid]
    order = np.argsort(values)
    values = values[order]
    weights = weights[order]
    cutoff = float(np.sum(weights)) * 0.5
    return float(values[np.searchsorted(np.cumsum(weights), cutoff, side="left")])


def _robust_unit(values):
    values = np.asarray(values, dtype=float)
    if len(values) == 0 or not np.any(np.isfinite(values)):
        return np.zeros_like(values, dtype=float)
    finite = values[np.isfinite(values)]
    lo = float(np.nanpercentile(finite, 10))
    hi = float(np.nanpercentile(finite, 95))
    scale = max(hi - lo, 1e-8)
    return np.nan_to_num(np.clip((values - lo) / scale, 0.0, 1.0), nan=0.0, posinf=1.0, neginf=0.0)


def _correct_note_start(times, run, onset_series, rms_series):
    original_start = float(times[run[0]])
    return original_start


def _correct_note_start_experimental(times, run, onset_series, rms_series):
    original_start = float(times[run[0]])
    original_end = float(times[run[-1]])
    duration = max(0.0, original_end - original_start)
    if len(onset_series) != len(times) and len(rms_series) != len(times):
        return original_start

    forward = min(ONSET_SEARCH_FORWARD_SEC, max(duration * 0.45, 0.02))
    window = np.where(
        (times >= original_start - ONSET_SEARCH_BACK_SEC)
        & (times <= original_start + forward)
    )[0]
    if len(window) < 2:
        return original_start

    score = np.zeros(len(window), dtype=float)
    if len(onset_series) == len(times):
        score += _robust_unit(np.asarray(onset_series, dtype=float)[window])
    if len(rms_series) == len(times):
        rms = np.asarray(rms_series, dtype=float)
        rms_delta = np.diff(rms, prepend=rms[0])
        score += 0.45 * _robust_unit(np.maximum(0.0, rms_delta[window]))

    best_pos = int(np.argmax(score))
    best_score = float(score[best_pos])
    if best_score < ONSET_MIN_SCORE:
        return original_start

    strong = np.where(score >= best_score * 0.88)[0]
    best_pos = int(strong[0]) if len(strong) else best_pos
    corrected = float(times[window[best_pos]])
    return float(np.clip(corrected, original_start - ONSET_SEARCH_BACK_SEC, original_start + forward))


def _representative_pitch(times, run, pitch, confidence):
    run_times = np.asarray(times[run], dtype=float)
    values = np.asarray(pitch[run], dtype=float)
    conf_values = np.asarray(confidence[run], dtype=float) if len(confidence) == len(pitch) else np.ones_like(values)
    if len(values):
        return float(np.nanmedian(values)), float(np.nanstd(values))
    return 0.0, 0.0


def _representative_pitch_experimental(times, run, pitch, confidence):
    run_times = np.asarray(times[run], dtype=float)
    values = np.asarray(pitch[run], dtype=float)
    conf_values = np.asarray(confidence[run], dtype=float) if len(confidence) == len(pitch) else np.ones_like(values)
    if len(values) <= 2:
        return float(np.nanmedian(values)), float(np.nanstd(values)) if len(values) else 0.0

    start = float(run_times[0])
    end = float(run_times[-1])
    duration = max(0.0, end - start)
    trim = min(duration * PITCH_STABLE_TRIM_RATIO, PITCH_STABLE_TRIM_MAX_SEC) if duration >= PITCH_STABLE_MIN_SEC else 0.0
    stable = (run_times >= start + trim) & (run_times <= end - trim) & np.isfinite(values)
    if np.sum(stable) < 3:
        stable = np.isfinite(values)

    stable_values = values[stable]
    stable_conf = conf_values[stable]
    if len(stable_values) == 0:
        return float(np.nanmedian(values)), float(np.nanstd(values)) if len(values) else 0.0

    floor = float(np.nanpercentile(stable_conf, 20)) if np.any(np.isfinite(stable_conf)) else 0.0
    weights = np.clip(stable_conf - floor + 0.05, 0.05, None)
    return _weighted_median(stable_values, weights), float(np.nanstd(stable_values))


def _series_run_median(features, key, run, default=0.0):
    values = np.asarray(features.get(key, []), dtype=float)
    if len(values) == 0:
        return float(default)
    if len(values) <= int(np.max(run)):
        return float(default)
    selected = values[run]
    if len(selected) == 0 or not np.any(np.isfinite(selected)):
        return float(default)
    return float(np.nanmedian(selected))


def _extract_notes(features):
    times = _repair_times(features["pitch_times"])
    pitch = np.asarray(features["pitch_series"], dtype=float)
    rms_series = np.asarray(features.get("rms_series", np.zeros_like(pitch)), dtype=float)
    onset_series = np.asarray(features.get("onset_series", np.zeros_like(pitch)), dtype=float)
    confidence = np.asarray(features.get("pitch_confidence", np.ones_like(pitch)), dtype=float)
    valid = features["valid_mask"].astype(bool) & np.isfinite(pitch)

    idx = np.where(valid)[0]
    if len(idx) == 0:
        return []

    runs = []
    current = [idx[0]]
    for prev, cur in zip(idx[:-1], idx[1:]):
        gap = times[cur] - times[prev]
        pitch_jump = abs(pitch[cur] - pitch[prev])
        if gap > MERGE_GAP_SEC or pitch_jump >= PITCH_SPLIT_SEMITONE:
            runs.append(current)
            current = [cur]
        else:
            current.append(cur)
    runs.append(current)

    notes = []
    for run in runs:
        run = np.asarray(run, dtype=int)
        pitch_start = float(times[run[0]])
        start = _correct_note_start(times, run, onset_series, rms_series)
        end = float(times[run[-1]])
        pitch_duration = max(0.0, end - pitch_start)
        duration = max(0.0, end - start)
        if pitch_duration < MIN_NOTE_SEC:
            continue

        values = pitch[run]
        rms_values = rms_series[run] if len(rms_series) == len(pitch) else np.zeros_like(values)
        conf_values = confidence[run] if len(confidence) == len(pitch) else np.ones_like(values)
        representative_pitch, pitch_std = _representative_pitch(times, run, pitch, confidence)
        rms = float(np.nanmedian(rms_values)) if len(rms_values) else 0.0
        conf = float(np.nanmedian(conf_values)) if len(conf_values) else 0.0
        spectral_centroid = _series_run_median(features, "spectral_centroid_series", run, 0.0)
        spectral_rolloff = _series_run_median(features, "spectral_rolloff_series", run, 0.0)
        zero_crossing_rate = _series_run_median(features, "zero_crossing_rate_series", run, 0.0)
        harmonic_ratio = _series_run_median(features, "harmonic_ratio_series", run, 0.75)
        notes.append(
            {
                "start": start,
                "pitch_start": pitch_start,
                "onset_shift_ms": float((start - pitch_start) * 1000.0),
                "duration": duration,
                "pitch_duration": pitch_duration,
                "pitch": representative_pitch,
                "frames": int(len(run)),
                "weight": float(np.clip(pitch_duration / 0.45, 0.25, 1.5)),
                "rms": rms,
                "rms_db": float(20.0 * np.log10(max(rms, 1e-8))),
                "confidence": conf,
                "pitch_std": pitch_std,
                "spectral_centroid": spectral_centroid,
                "spectral_rolloff": spectral_rolloff,
                "zero_crossing_rate": zero_crossing_rate,
                "harmonic_ratio": harmonic_ratio,
            }
        )
    return _refine_notes(notes)


def _notes_arrays(notes):
    return (
        np.asarray([n["start"] for n in notes], dtype=float),
        np.asarray([n["duration"] for n in notes], dtype=float),
        np.asarray([n["pitch"] for n in notes], dtype=float),
    )


def _note_weights(notes):
    return np.asarray([n.get("weight", 1.0) for n in notes], dtype=float)


def _note_attr(notes, key, default=0.0):
    return np.asarray([n.get(key, default) for n in notes], dtype=float)


def _estimate_key_shift(user_pitches, ref_pitches):
    if len(user_pitches) < 5:
        return 0

    best_shift = 0
    best_error = np.inf
    for shift in range(-24, 25):
        error = float(np.median(_chroma_distance(user_pitches + shift, ref_pitches)))
        if error < best_error:
            best_error = error
            best_shift = shift
    return best_shift


def _display_shift(shift):
    shift = int(shift)
    normalized = shift % 12
    if normalized > 6:
        normalized -= 12
    octave = int((shift - normalized) / 12)
    return normalized, octave


def _project_to_reference_register(user_pitch, ref_pitch):
    user_pitch = np.asarray(user_pitch, dtype=float)
    ref_pitch = np.asarray(ref_pitch, dtype=float)
    return user_pitch + np.round((ref_pitch - user_pitch) / 12.0) * 12.0


def _weighted_mean(values, weights=None):
    values = np.asarray(values, dtype=float)
    if weights is None:
        return float(np.mean(values)) if len(values) else 0.0
    weights = np.asarray(weights, dtype=float)
    total = float(np.sum(weights))
    if total <= 1e-9:
        return float(np.mean(values)) if len(values) else 0.0
    return float(np.sum(values * weights) / total)


def _weighted_ratio(mask, weights):
    mask = np.asarray(mask, dtype=bool)
    weights = np.asarray(weights, dtype=float)
    total = float(np.sum(weights))
    if total <= 1e-9:
        return float(np.mean(mask) * 100.0) if len(mask) else 0.0
    return float(np.sum(weights[mask]) / total * 100.0)


def _bdg_score(deviation, k1, k2, alpha=1.0):
    """Bounded Deviation Grade: full credit below k1, zero at/above k2."""
    deviation = np.asarray(deviation, dtype=float)
    score = np.ones_like(deviation, dtype=float)
    if k2 <= k1:
        return np.where(deviation <= k1, 100.0, 0.0)

    mid = (deviation > k1) & (deviation < k2)
    normalized = (deviation[mid] - k1) / (k2 - k1)
    score[mid] = 1.0 - np.power(normalized, alpha)
    score[deviation >= k2] = 0.0
    return np.clip(score * 100.0, 0.0, 100.0)


def _contour_score(user_pitches, ref_pitches, weights=None):
    user_pitches = np.asarray(user_pitches, dtype=float)
    ref_pitches = np.asarray(ref_pitches, dtype=float)
    if len(user_pitches) < 3:
        return 0.0

    user_delta = np.diff(user_pitches)
    ref_delta = np.diff(ref_pitches)
    active = (np.abs(user_delta) >= CONTOUR_MIN_MOVE_SEMITONE) | (np.abs(ref_delta) >= CONTOUR_MIN_MOVE_SEMITONE)
    if not np.any(active):
        return 100.0

    same_direction = np.sign(user_delta[active]) == np.sign(ref_delta[active])
    if weights is None or len(weights) != len(user_pitches):
        return float(np.mean(same_direction) * 100.0)

    pair_weights = (np.asarray(weights[:-1], dtype=float) + np.asarray(weights[1:], dtype=float)) * 0.5
    return _weighted_ratio(same_direction, pair_weights[active])


def _time_overlap_seconds(start_a, duration_a, start_b, duration_b):
    end_a = start_a + duration_a
    end_b = start_b + duration_b
    return max(0.0, min(end_a, end_b) - max(start_a, start_b))


def _has_karaoke_bridge(ri, matched_pairs):
    before = [(r, u) for u, r in matched_pairs if r < ri and ri - r <= KARAOKE_BRIDGE_REF_RADIUS]
    after = [(r, u) for u, r in matched_pairs if r > ri and r - ri <= KARAOKE_BRIDGE_REF_RADIUS]
    if not before or not after:
        return False
    prev_r, prev_u = max(before, key=lambda item: item[0])
    next_r, next_u = min(after, key=lambda item: item[0])
    if next_u <= prev_u:
        return False
    return (next_u - prev_u) <= KARAOKE_BRIDGE_USER_SPAN


def _piecewise_timing_score(abs_offsets_ms):
    """100 ms is treated as musically on-time; later errors decay gradually."""
    abs_offsets_ms = np.asarray(abs_offsets_ms, dtype=float)
    return _bdg_score(abs_offsets_ms, k1=100.0, k2=650.0, alpha=1.35)


def _interval_rhythm_score(user_starts, ref_starts, weights, valid_pairs=None, pair_weight_scale=None):
    user_starts = np.asarray(user_starts, dtype=float)
    ref_starts = np.asarray(ref_starts, dtype=float)
    weights = np.asarray(weights, dtype=float)
    if len(user_starts) < 2:
        return 100.0, np.asarray([], dtype=float), np.asarray([], dtype=bool)

    interval_errors = (np.diff(user_starts) - np.diff(ref_starts)) * 1000.0
    if valid_pairs is None:
        valid_pairs = np.ones(len(interval_errors), dtype=bool)
    else:
        valid_pairs = np.asarray(valid_pairs, dtype=bool)

    if pair_weight_scale is None:
        pair_weight_scale = np.ones(len(interval_errors), dtype=float)
    else:
        pair_weight_scale = np.asarray(pair_weight_scale, dtype=float)

    if not np.any(valid_pairs):
        return 100.0, interval_errors, valid_pairs

    interval_abs = np.maximum(0.0, np.abs(interval_errors) - INTERVAL_FREE_MS)
    interval_scores = _piecewise_timing_score(interval_abs)
    pair_weights = (weights[:-1] + weights[1:]) * 0.5 * pair_weight_scale
    return _weighted_mean(interval_scores[valid_pairs], pair_weights[valid_pairs]), interval_errors, valid_pairs


def _ltr_rhythm_score(user_starts, ref_starts, phrase_ids, weights, valid_pairs=None, pair_weight_scale=None):
    user_starts = np.asarray(user_starts, dtype=float)
    ref_starts = np.asarray(ref_starts, dtype=float)
    phrase_ids = np.asarray(phrase_ids, dtype=int)
    weights = np.asarray(weights, dtype=float)
    pair_count = max(len(user_starts) - 1, 0)
    ltr_errors = np.full(pair_count, np.nan, dtype=float)
    ltr_valid = np.zeros(pair_count, dtype=bool)

    if pair_count == 0:
        return 100.0, ltr_errors, ltr_valid

    if valid_pairs is None:
        valid_pairs = np.ones(pair_count, dtype=bool)
    else:
        valid_pairs = np.asarray(valid_pairs, dtype=bool)

    if pair_weight_scale is None:
        pair_weight_scale = np.ones(pair_count, dtype=float)
    else:
        pair_weight_scale = np.asarray(pair_weight_scale, dtype=float)

    user_intervals = np.diff(user_starts)
    ref_intervals = np.diff(ref_starts)

    for phrase_id in np.unique(phrase_ids):
        pair_indices = np.where(
            (phrase_ids[:-1] == phrase_id)
            & (phrase_ids[1:] == phrase_id)
            & valid_pairs
            & np.isfinite(user_intervals)
            & np.isfinite(ref_intervals)
            & (ref_intervals >= LTR_MIN_REF_INTERVAL_SEC)
            & (user_intervals > 0)
        )[0]
        if len(pair_indices) == 0:
            continue

        first = int(pair_indices[0])
        ltr_ratio = float(np.clip(user_intervals[first] / max(ref_intervals[first], 1e-6), 0.55, 1.80))
        ltr_errors[first] = 0.0
        ltr_valid[first] = True

        for idx in pair_indices[1:]:
            idx = int(idx)
            expected_interval = ref_intervals[idx] * ltr_ratio
            ltr_errors[idx] = (user_intervals[idx] - expected_interval) * 1000.0
            ltr_valid[idx] = True
            observed_ratio = float(np.clip(user_intervals[idx] / max(ref_intervals[idx], 1e-6), 0.55, 1.80))
            ltr_ratio = ltr_ratio * (1.0 - LTR_LAG) + observed_ratio * LTR_LAG

    if not np.any(ltr_valid):
        return 100.0, ltr_errors, ltr_valid

    pair_weights = (weights[:-1] + weights[1:]) * 0.5 * pair_weight_scale
    scores = _piecewise_timing_score(np.maximum(0.0, np.abs(ltr_errors[ltr_valid]) - INTERVAL_FREE_MS))
    return _weighted_mean(scores, pair_weights[ltr_valid]), ltr_errors, ltr_valid


def _recovery_score(abs_offsets_ms, phrase_ids, weights):
    abs_offsets_ms = np.asarray(abs_offsets_ms, dtype=float)
    phrase_ids = np.asarray(phrase_ids, dtype=int)
    weights = np.asarray(weights, dtype=float)
    if len(abs_offsets_ms) < 2:
        return 100.0

    recovery_scores = []
    recovery_weights = []
    for phrase_id in np.unique(phrase_ids):
        idx = np.where(phrase_ids == phrase_id)[0]
        if len(idx) < 3:
            continue
        phrase_offsets = abs_offsets_ms[idx]
        phrase_weights = weights[idx]
        first_bad = np.where(phrase_offsets > RECOVERY_BAD_MS)[0]
        if len(first_bad) == 0:
            recovery_scores.append(100.0)
            recovery_weights.append(float(np.sum(phrase_weights)))
            continue
        start = int(first_bad[0])
        later = phrase_offsets[start + 1 :]
        if len(later) == 0:
            score = 0.0
        else:
            recovered = np.any(later <= RECOVERY_GOOD_MS)
            if recovered:
                first_recovery = int(np.where(later <= RECOVERY_GOOD_MS)[0][0]) + 1
                score = max(55.0, 100.0 - first_recovery * 12.0)
            else:
                tail_score = _weighted_mean(
                    _piecewise_timing_score(later),
                    phrase_weights[start + 1 :],
                )
                score = min(55.0, tail_score)
        recovery_scores.append(score)
        recovery_weights.append(float(np.sum(phrase_weights)))

    if not recovery_scores:
        return 100.0
    return _weighted_mean(recovery_scores, recovery_weights)


def _phrase_center_offsets(raw_offsets_ms, user_starts, ref_starts):
    raw_offsets_ms = np.asarray(raw_offsets_ms, dtype=float)
    user_starts = np.asarray(user_starts, dtype=float)
    ref_starts = np.asarray(ref_starts, dtype=float)
    phrase_ids = np.zeros(len(raw_offsets_ms), dtype=int)

    if len(raw_offsets_ms) == 0:
        return raw_offsets_ms, phrase_ids, np.asarray([], dtype=float)

    groups = []
    group_start = 0
    for i in range(1, len(raw_offsets_ms)):
        ref_gap = ref_starts[i] - ref_starts[i - 1]
        user_gap = user_starts[i] - user_starts[i - 1]
        if ref_gap > PHRASE_GAP_SEC or user_gap > PHRASE_GAP_SEC:
            groups.append([group_start, i])
            group_start = i
    groups.append([group_start, len(raw_offsets_ms)])

    def group_too_small(group):
        start, end = group
        count = end - start
        span = max(ref_starts[end - 1] - ref_starts[start], user_starts[end - 1] - user_starts[start])
        return count < MIN_PHRASE_NOTES_FOR_CENTERING or span < MIN_PHRASE_SPAN_SEC

    changed = True
    while changed and len(groups) > 1:
        changed = False
        for idx, group in enumerate(groups):
            if not group_too_small(group):
                continue

            if idx == 0:
                groups[1][0] = group[0]
                groups.pop(0)
            elif idx == len(groups) - 1:
                groups[idx - 1][1] = group[1]
                groups.pop(idx)
            else:
                prev_gap = ref_starts[group[0]] - ref_starts[groups[idx - 1][1] - 1]
                next_gap = ref_starts[groups[idx + 1][0]] - ref_starts[group[1] - 1]
                if prev_gap <= next_gap:
                    groups[idx - 1][1] = group[1]
                    groups.pop(idx)
                else:
                    groups[idx + 1][0] = group[0]
                    groups.pop(idx)
            changed = True
            break

    for pid, (start, end) in enumerate(groups):
        phrase_ids[start:end] = pid

    centered = raw_offsets_ms.copy()
    phrase_medians = np.zeros(len(groups), dtype=float)
    global_median = float(np.median(raw_offsets_ms))

    for pid in range(len(groups)):
        mask = phrase_ids == pid
        if int(np.sum(mask)) >= MIN_PHRASE_NOTES_FOR_CENTERING:
            median = float(np.median(raw_offsets_ms[mask]))
        else:
            median = global_median
        phrase_medians[pid] = median
        centered[mask] = raw_offsets_ms[mask] - median

    return centered, phrase_ids, phrase_medians


def _safe_corr(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    valid = np.isfinite(a) & np.isfinite(b)
    a = a[valid]
    b = b[valid]
    if len(a) < 3:
        return 0.0

    a = a - np.mean(a)
    b = b - np.mean(b)
    a_std = float(np.std(a))
    b_std = float(np.std(b))
    if a_std < 1e-6 and b_std < 1e-6:
        return 1.0
    if a_std < 1e-6 or b_std < 1e-6:
        return 0.0

    return float(np.clip(np.mean((a / a_std) * (b / b_std)), -1.0, 1.0))


def _local_context_similarity(user_notes, ref_notes, user_index, ref_index):
    user_pitches = []
    ref_pitches = []
    user_starts = []
    ref_starts = []
    user_durations = []
    ref_durations = []

    for delta in range(-CONTEXT_RADIUS, CONTEXT_RADIUS + 1):
        ui = user_index + delta
        ri = ref_index + delta
        if ui < 0 or ri < 0 or ui >= len(user_notes) or ri >= len(ref_notes):
            continue
        user_pitches.append(user_notes[ui]["pitch"])
        ref_pitches.append(ref_notes[ri]["pitch"])
        user_starts.append(user_notes[ui]["start"])
        ref_starts.append(ref_notes[ri]["start"])
        user_durations.append(user_notes[ui]["duration"])
        ref_durations.append(ref_notes[ri]["duration"])

    if len(user_pitches) < 3:
        return 0.0

    pitch_corr = _safe_corr(user_pitches, ref_pitches)
    if len(user_starts) >= 4:
        user_intervals = np.diff(user_starts)
        ref_intervals = np.diff(ref_starts)
        interval_corr = _safe_corr(user_intervals, ref_intervals)
    else:
        interval_corr = 0.0

    duration_corr = _safe_corr(user_durations, ref_durations)
    corr = pitch_corr * 0.60 + interval_corr * 0.30 + duration_corr * 0.10
    return float(np.clip(corr, -1.0, 1.0))


def _context_cost(corr):
    return (1.0 - float(np.clip(corr, -1.0, 1.0))) * 0.5


def _match_cost(user_notes, ref_notes, user_index, ref_index, user_start0, ref_start0):
    user_note = user_notes[user_index]
    ref_note = ref_notes[ref_index]
    user_rel = user_note["start"] - user_start0
    ref_rel = ref_note["start"] - ref_start0
    time_diff = abs(user_rel - ref_rel)
    if time_diff > MAX_MATCH_TIME_DIFF_SEC:
        return np.inf

    time_cost = min(1.0, time_diff / MAX_MATCH_TIME_DIFF_SEC)
    dur_cost = min(1.0, abs(user_note["duration"] - ref_note["duration"]) / 0.8)
    # Very weak pitch hint only. Matching should primarily follow onset order/time.
    pitch_hint = min(1.0, _chroma_distance(user_note["pitch"], ref_note["pitch"]) / 6.0)
    context_corr = _local_context_similarity(user_notes, ref_notes, user_index, ref_index)
    context_cost = _context_cost(context_corr)
    base_weight = 1.0 - CONTEXT_COST_WEIGHT
    base_cost = time_cost * 0.75 + dur_cost * 0.15 + pitch_hint * 0.10
    cost = base_cost * base_weight + context_cost * CONTEXT_COST_WEIGHT

    if time_diff > SOFT_MATCH_TIME_DIFF_SEC and context_corr < GOOD_CONTEXT_CORR:
        lateness = (time_diff - SOFT_MATCH_TIME_DIFF_SEC) / max(
            HARD_MATCH_TIME_DIFF_SEC - SOFT_MATCH_TIME_DIFF_SEC,
            1e-6,
        )
        cost += np.clip(lateness, 0.0, 1.0) * LOW_CONTEXT_LATE_PENALTY

    if time_diff > HARD_MATCH_TIME_DIFF_SEC and context_corr < LOW_CONTEXT_CORR:
        cost += VERY_LATE_PENALTY

    return cost


def _align_sequence(user_notes, ref_notes, user_offset=0, ref_offset=0, forbidden_pairs=None):
    forbidden_pairs = forbidden_pairs or set()
    n = len(user_notes)
    m = len(ref_notes)
    user_start0 = user_notes[0]["start"]
    ref_start0 = ref_notes[0]["start"]

    dp = np.full((n + 1, m + 1), np.inf)
    back = np.empty((n + 1, m + 1), dtype=object)
    dp[0, 0] = 0.0

    for i in range(1, n + 1):
        dp[i, 0] = dp[i - 1, 0] + USER_SKIP_COST
        back[i, 0] = "insert"
    for j in range(1, m + 1):
        dp[0, j] = dp[0, j - 1] + GUIDE_SKIP_COST
        back[0, j] = "delete"

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            global_pair = (user_offset + i - 1, ref_offset + j - 1)
            if global_pair in forbidden_pairs:
                cost_match = np.inf
            else:
                cost_match = _match_cost(user_notes, ref_notes, i - 1, j - 1, user_start0, ref_start0)
            choices = [
                (dp[i - 1, j - 1] + cost_match, "match"),
                (dp[i - 1, j] + USER_SKIP_COST, "insert"),
                (dp[i, j - 1] + GUIDE_SKIP_COST, "delete"),
            ]
            best_cost, best_op = min(choices, key=lambda x: x[0])
            dp[i, j] = best_cost
            back[i, j] = best_op

    ops = []
    i, j = n, m
    while i > 0 or j > 0:
        op = back[i, j]
        if op == "match":
            ops.append(("match", user_offset + i - 1, ref_offset + j - 1))
            i -= 1
            j -= 1
        elif op == "insert":
            ops.append(("insert", user_offset + i - 1, None))
            i -= 1
        else:
            ops.append(("delete", None, ref_offset + j - 1))
            j -= 1

    ops.reverse()
    return ops


def _contiguous_true_runs(mask):
    mask = np.asarray(mask, dtype=bool)
    runs = []
    start = None
    for i, value in enumerate(mask):
        if value and start is None:
            start = i
        elif not value and start is not None:
            runs.append((start, i))
            start = None
    if start is not None:
        runs.append((start, len(mask)))
    return runs


def _fill_short_false_gaps(mask, max_gap):
    mask = np.asarray(mask, dtype=bool).copy()
    if max_gap <= 0 or len(mask) == 0:
        return mask

    runs = _contiguous_true_runs(mask)
    if len(runs) <= 1:
        return mask

    for (_, prev_end), (next_start, _) in zip(runs[:-1], runs[1:]):
        gap = next_start - prev_end
        if 0 < gap <= max_gap:
            mask[prev_end:next_start] = True
    return mask


def _range_drop_diagnostics(user_notes, ref_notes, u_idx, r_idx, pitch_errors, context_corrs):
    count = len(u_idx)
    if count == 0:
        return {
            "raw_pitch_height_delta": np.asarray([], dtype=float),
            "range_baseline_delta": np.asarray([], dtype=float),
            "local_range_delta": np.asarray([], dtype=float),
            "range_drop_flags": np.asarray([], dtype=np.uint8),
            "range_drop_score": np.asarray([], dtype=float),
            "range_drop_segments": [],
            "range_drop_penalty": 0.0,
            "range_drop_count": 0,
            "range_drop_start_time": np.nan,
            "range_drop_max_semitone": 0.0,
        }

    u_start, _, u_pitch = _notes_arrays(user_notes)
    r_start, _, r_pitch = _notes_arrays(ref_notes)
    raw_delta = u_pitch[u_idx] - r_pitch[r_idx]
    song_start = float(r_start[r_idx[0]])
    song_end = float(r_start[r_idx[-1]])
    song_span = max(song_end - song_start, 1e-6)
    progress = (r_start[r_idx] - song_start) / song_span
    pitch_errors = np.asarray(pitch_errors, dtype=float)
    context_corrs = np.asarray(context_corrs, dtype=float)
    reliable_for_baseline = (
        np.isfinite(raw_delta)
        & (context_corrs >= GOOD_CONTEXT_CORR)
        & (pitch_errors <= 2.0)
    )
    baseline_mask = reliable_for_baseline & (progress <= RANGE_DROP_BASELINE_FRACTION)
    if np.sum(baseline_mask) < RANGE_DROP_MIN_NOTES:
        baseline_mask = reliable_for_baseline
    if np.sum(baseline_mask) < RANGE_DROP_MIN_NOTES:
        baseline = float(np.nanmedian(raw_delta))
    else:
        baseline = float(np.nanmedian(raw_delta[baseline_mask]))

    baseline_delta = np.full(count, baseline, dtype=float)
    local_delta = raw_delta - baseline
    ref_high_threshold = float(np.nanpercentile(r_pitch[r_idx], HIGH_NOTE_PERCENTILE)) if count else np.inf
    high_demand = r_pitch[r_idx] >= ref_high_threshold
    drop_semitone = np.maximum(0.0, -local_delta)
    evidence_score = (
        np.clip(context_corrs, 0.0, 1.0) * 0.45
        + np.clip(1.0 - pitch_errors / 6.0, 0.0, 1.0) * 0.25
        + np.clip((drop_semitone - RANGE_DROP_MIN_SEMITONE) / 7.0, 0.0, 1.0) * 0.30
    )
    candidate = (
        np.isfinite(raw_delta)
        & (progress >= RANGE_DROP_AFTER_PROGRESS)
        & (local_delta <= -RANGE_DROP_MIN_SEMITONE)
        & (
            (context_corrs >= 0.15)
            | (pitch_errors <= 3.0)
            | (local_delta <= -RANGE_DROP_STRONG_SEMITONE)
        )
    )
    candidate = _fill_short_false_gaps(candidate, RANGE_DROP_MAX_GAP_NOTES)

    flags = np.zeros(count, dtype=bool)
    for start, end in _contiguous_true_runs(candidate):
        span_sec = float(r_start[r_idx[end - 1]] - r_start[r_idx[start]]) if end > start else 0.0
        nearby_start = max(0, start - 3)
        nearby_end = min(count, end + 3)
        after_or_inside_high = bool(np.any(high_demand[nearby_start:nearby_end]))
        run_drop = drop_semitone[start:end]
        run_median_drop = float(np.nanmedian(run_drop)) if len(run_drop) else 0.0
        run_evidence = float(np.nanmedian(evidence_score[start:end])) if len(run_drop) else 0.0
        if (
            (end - start) >= RANGE_DROP_MIN_NOTES
            and span_sec >= RANGE_DROP_MIN_SPAN_SEC
            and after_or_inside_high
            and run_median_drop >= RANGE_DROP_MIN_MEDIAN_SEMITONE
            and run_evidence >= RANGE_DROP_MIN_EVIDENCE_SCORE
        ):
            flags[start:end] = True

    drop_amount = np.maximum(0.0, -(local_delta + RANGE_DROP_MIN_SEMITONE))
    strong_amount = np.maximum(0.0, -(local_delta + RANGE_DROP_STRONG_SEMITONE))
    score = np.zeros(count, dtype=float)
    score[flags] = np.clip(0.55 + drop_amount[flags] * 0.07 + strong_amount[flags] * 0.03, 0.0, 1.0)
    segments = _range_drop_segments(user_notes, ref_notes, u_idx, r_idx, flags, local_delta, score)
    if np.any(flags):
        weights = _note_weights(ref_notes)[r_idx]
        ratio = _weighted_ratio(flags, weights)
        max_drop = float(np.nanmax(-local_delta[flags]))
        penalty = min(
            RANGE_DROP_MAX_PENALTY,
            (ratio / 100.0) * 12.0 + max(0.0, max_drop - RANGE_DROP_MIN_SEMITONE) * 0.8,
        )
        start_time = float(u_start[u_idx[np.where(flags)[0][0]]])
    else:
        penalty = 0.0
        max_drop = 0.0
        start_time = np.nan

    return {
        "raw_pitch_height_delta": raw_delta,
        "range_baseline_delta": baseline_delta,
        "local_range_delta": local_delta,
        "range_drop_flags": flags.astype(np.uint8),
        "range_drop_score": score,
        "range_drop_segments": segments,
        "range_drop_penalty": float(penalty),
        "range_drop_count": int(np.sum(flags)),
        "range_drop_start_time": start_time,
        "range_drop_max_semitone": float(max_drop),
    }


def _range_drop_segments(user_notes, ref_notes, u_idx, r_idx, flags, local_delta, score):
    flags = np.asarray(flags, dtype=bool)
    if len(flags) == 0 or not np.any(flags):
        return []

    u_start, u_dur, _ = _notes_arrays(user_notes)
    r_start, r_dur, _ = _notes_arrays(ref_notes)
    candidate_runs = _contiguous_true_runs(flags)
    merged = []
    for start, end in candidate_runs:
        if not merged:
            merged.append([start, end])
            continue
        prev = merged[-1]
        prev_end_ref = r_start[r_idx[prev[1] - 1]] + r_dur[r_idx[prev[1] - 1]]
        next_start_ref = r_start[r_idx[start]]
        if next_start_ref - prev_end_ref <= RANGE_DROP_SEGMENT_MERGE_GAP_SEC:
            prev[1] = end
        else:
            merged.append([start, end])

    segments = []
    for start, end in merged:
        note_count = end - start
        start_time = float(u_start[u_idx[start]])
        end_time = float(u_start[u_idx[end - 1]] + max(u_dur[u_idx[end - 1]], 0.0))
        ref_start_time = float(r_start[r_idx[start]])
        ref_end_time = float(r_start[r_idx[end - 1]] + max(r_dur[r_idx[end - 1]], 0.0))
        duration = max(0.0, end_time - start_time)
        if note_count < RANGE_DROP_SEGMENT_MIN_NOTES or duration < RANGE_DROP_SEGMENT_MIN_SEC:
            continue
        drops = np.maximum(0.0, -np.asarray(local_delta[start:end], dtype=float))
        scores = np.asarray(score[start:end], dtype=float)
        segments.append(
            {
                "start_sec": round(start_time, 2),
                "end_sec": round(end_time, 2),
                "duration_sec": round(duration, 2),
                "ref_start_sec": round(ref_start_time, 2),
                "ref_end_sec": round(ref_end_time, 2),
                "note_count": int(note_count),
                "median_drop_st": round(float(np.nanmedian(drops)), 2) if len(drops) else 0.0,
                "max_drop_st": round(float(np.nanmax(drops)), 2) if len(drops) else 0.0,
                "mean_score": round(float(np.nanmean(scores)), 3) if len(scores) else 0.0,
            }
        )
    return segments


def _score_alignment(user_notes, ref_notes, ops, mode="normal"):
    matched = [(ui, ri) for op, ui, ri in ops if op == "match"]
    inserts = [ui for op, ui, _ in ops if op == "insert"]
    deletes = [ri for op, _, ri in ops if op == "delete"]

    if not matched:
        return 0.0, 0.0, 0.0, 0, {}

    u_idx = np.asarray([ui for ui, _ in matched], dtype=int)
    r_idx = np.asarray([ri for _, ri in matched], dtype=int)

    u_start, u_dur, u_pitch = _notes_arrays(user_notes)
    r_start, r_dur, r_pitch = _notes_arrays(ref_notes)
    u_weight = _note_weights(user_notes)
    r_weight = _note_weights(ref_notes)

    key_shift = _estimate_key_shift(u_pitch[u_idx], r_pitch[r_idx])
    key_display, octave = _display_shift(key_shift)

    pitch_errors = _chroma_distance(u_pitch[u_idx] + key_shift, r_pitch[r_idx])
    context_corrs = np.asarray(
        [_local_context_similarity(user_notes, ref_notes, int(ui), int(ri)) for ui, ri in matched],
        dtype=float,
    )
    range_diag = _range_drop_diagnostics(user_notes, ref_notes, u_idx, r_idx, pitch_errors, context_corrs)

    user_start0 = user_notes[0]["start"]
    ref_start0 = ref_notes[0]["start"]
    raw_offsets = ((u_start[u_idx] - user_start0) - (r_start[r_idx] - ref_start0)) * 1000
    offsets, phrase_ids, phrase_medians = _phrase_center_offsets(raw_offsets, u_start[u_idx], r_start[r_idx])
    abs_offsets = np.abs(offsets)
    matched_weights = (u_weight[u_idx] + r_weight[r_idx]) * 0.5
    dur_errors = np.abs(u_dur[u_idx] - r_dur[r_idx]) * 1000

    spike_candidates = abs_offsets > SPIKE_OFFSET_MS
    short_note_spikes = spike_candidates & (
        (u_dur[u_idx] < SPIKE_SHORT_NOTE_SEC)
        | (r_dur[r_idx] < SPIKE_SHORT_NOTE_SEC)
        | (dur_errors > SPIKE_DURATION_DIFF_MS)
    )
    match_error_spikes = spike_candidates & (
        (context_corrs < SPIKE_LOW_CONTEXT)
        | ((abs_offsets > HARD_SPIKE_OFFSET_MS) & (pitch_errors > 2.0))
        | ((abs_offsets > HARD_SPIKE_OFFSET_MS) & (context_corrs < 0.65))
        | (pitch_errors > 3.0)
    )
    timing_expression_spikes = spike_candidates & ~match_error_spikes & ~short_note_spikes
    segmentation_spikes = spike_candidates & ~match_error_spikes & short_note_spikes

    spike_type = np.zeros(len(abs_offsets), dtype=np.uint8)
    spike_type[timing_expression_spikes] = 1
    spike_type[segmentation_spikes] = 2
    spike_type[match_error_spikes] = 3

    scoring_weights = matched_weights.copy()
    scoring_weights[timing_expression_spikes] *= TIMING_EXPRESSION_WEIGHT
    scoring_weights[segmentation_spikes] *= SEGMENTATION_SPIKE_WEIGHT
    scoring_weights[match_error_spikes] *= MATCH_ERROR_WEIGHT
    timing_weight_scale = scoring_weights / np.maximum(matched_weights, 1e-6)
    effective_timing_offsets = offsets * np.clip(timing_weight_scale, 0.0, 1.0)

    pitch_weights = matched_weights.copy()
    pitch_weights[segmentation_spikes] *= SEGMENTATION_SPIKE_WEIGHT
    pitch_weights[match_error_spikes] *= MATCH_ERROR_WEIGHT

    displayed_user_pitch = _project_to_reference_register(u_pitch[u_idx] + key_shift, r_pitch[r_idx])
    contour_score = _contour_score(displayed_user_pitch, r_pitch[r_idx], pitch_weights)
    demo_mode = mode == "demo"
    close_threshold = DEMO_CLOSE_PITCH_ERROR if demo_mode else 1.0
    near_threshold = DEMO_NEAR_PITCH_ERROR if demo_mode else 2.0
    mae_penalty = DEMO_MAE_PENALTY_PER_SEMITONE if demo_mode else 9.0
    close = _weighted_ratio(pitch_errors <= close_threshold, pitch_weights)
    near = _weighted_ratio(pitch_errors <= near_threshold, pitch_weights)
    mae_score = max(0.0, 100.0 - _weighted_mean(pitch_errors, pitch_weights) * mae_penalty)
    pitch_bdg = _weighted_mean(
        _bdg_score(
            pitch_errors,
            k1=0.35 + (1.0 if demo_mode else 0.0),
            k2=3.0 + (1.0 if demo_mode else 0.0),
            alpha=1.20,
        ),
        pitch_weights,
    )
    pitch_detail_score = pitch_bdg if demo_mode else mae_score
    pitch_score_raw = (
        close * (0.55 - CONTOUR_WEIGHT * 0.50)
        + near * (0.30 - CONTOUR_WEIGHT * 0.35)
        + pitch_detail_score * (0.15 - CONTOUR_WEIGHT * 0.15)
        + contour_score * CONTOUR_WEIGHT
    )

    timing_decay = _piecewise_timing_score(abs_offsets)
    raw_abs_offsets = np.abs(raw_offsets - np.median(raw_offsets))
    raw_timing_decay = _piecewise_timing_score(raw_abs_offsets)
    in_100 = np.mean(abs_offsets <= 100.0) * 100
    in_200 = np.mean(abs_offsets <= 200.0) * 100
    in_300 = np.mean(abs_offsets <= 300.0) * 100
    over_500 = np.mean(abs_offsets > 500.0) * 100
    very_late_matches = int(np.sum(abs_offsets > 800.0))
    low_context_late_matches = int(np.sum((abs_offsets > 500.0) & (context_corrs < LOW_CONTEXT_CORR)))
    timing_decay_score = _weighted_mean(timing_decay, scoring_weights)
    raw_timing_decay_score = _weighted_mean(raw_timing_decay, matched_weights)
    dur_in_350 = np.mean(dur_errors <= 350.0) * 100
    dur_decay = _piecewise_timing_score(np.maximum(0.0, dur_errors - 150.0))
    duration_score = _weighted_mean(dur_decay, scoring_weights)
    user_steps = np.diff(u_idx)
    ref_steps = np.diff(r_idx)
    same_phrase_pairs = phrase_ids[1:] == phrase_ids[:-1]
    adjacent_pairs = (user_steps == 1) & (ref_steps == 1)
    stable_context_pairs = ((context_corrs[1:] + context_corrs[:-1]) * 0.5) >= INTERVAL_MIN_CONTEXT
    not_match_error_pairs = ~(match_error_spikes[1:] | match_error_spikes[:-1])
    valid_interval_pairs = same_phrase_pairs & adjacent_pairs & stable_context_pairs & not_match_error_pairs
    interval_pair_scale = np.ones(max(len(u_idx) - 1, 0), dtype=float)
    interval_pair_scale[(spike_candidates[1:] | spike_candidates[:-1]) if len(spike_candidates) > 1 else []] = INTERVAL_SPIKE_WEIGHT
    interval_score, interval_errors, valid_interval_pairs = _interval_rhythm_score(
        u_start[u_idx],
        r_start[r_idx],
        scoring_weights,
        valid_interval_pairs,
        interval_pair_scale,
    )
    ltr_score, ltr_errors, ltr_valid_pairs = _ltr_rhythm_score(
        u_start[u_idx],
        r_start[r_idx],
        phrase_ids,
        scoring_weights,
        valid_interval_pairs,
        interval_pair_scale,
    )
    interval_valid_ratio = float(np.mean(valid_interval_pairs) * 100.0) if len(valid_interval_pairs) else 0.0
    interval_weight = RHYTHM_INTERVAL_WEIGHT if interval_valid_ratio >= INTERVAL_MIN_VALID_RATIO * 100.0 else 0.0
    ltr_weight = RHYTHM_LTR_WEIGHT if np.any(ltr_valid_pairs) else 0.0
    onset_weight = RHYTHM_ONSET_WEIGHT_WITH_LTR + (RHYTHM_INTERVAL_WEIGHT - interval_weight) + (RHYTHM_LTR_WEIGHT - ltr_weight)
    recovery_score = _recovery_score(abs_offsets, phrase_ids, scoring_weights)
    rhythm_score_raw = (
        timing_decay_score * onset_weight
        + interval_score * interval_weight
        + ltr_score * ltr_weight
        + duration_score * RHYTHM_DURATION_WEIGHT
        + recovery_score * RHYTHM_RECOVERY_WEIGHT
    )

    karaoke_mode = mode == "karaoke"
    matched_pairs = [(int(ui), int(ri)) for ui, ri in matched]

    absorbed_deletes = []
    ornament_deletes = []
    hard_deletes = []
    karaoke_bridge_soft_count = 0
    for ri in deletes:
        ref_note = ref_notes[ri]
        ref_rel = ref_note["start"] - ref_notes[0]["start"]
        absorbed = False
        ornament = ref_note["duration"] <= ORNAMENT_NOTE_SEC
        bridge_soft = False
        for ui in u_idx:
            user_note = user_notes[int(ui)]
            user_rel = user_note["start"] - user_notes[0]["start"]
            rel_gap = abs(user_rel - ref_rel)
            pitch_gap = _chroma_distance(user_note["pitch"] + key_shift, ref_note["pitch"])
            overlap = _time_overlap_seconds(
                user_rel,
                user_note["duration"],
                ref_rel,
                ref_note["duration"],
            )
            if rel_gap > SUSTAIN_ABSORB_TIME_SEC and overlap < SUSTAIN_ABSORB_OVERLAP_SEC:
                continue
            if rel_gap <= ABSORB_TIME_SEC and pitch_gap <= ABSORB_CHROMA_SEMITONE:
                absorbed = True
                break
            if overlap >= SUSTAIN_ABSORB_OVERLAP_SEC and pitch_gap <= SUSTAIN_ABSORB_CHROMA:
                absorbed = True
                break
            if (
                karaoke_mode
                and ref_note["duration"] <= KARAOKE_BRIDGE_MAX_REF_DUR
                and _has_karaoke_bridge(ri, matched_pairs)
                and (
                    (rel_gap <= KARAOKE_BRIDGE_TIME_SEC and pitch_gap <= KARAOKE_BRIDGE_CHROMA)
                    or overlap >= KARAOKE_BRIDGE_OVERLAP_SEC
                )
            ):
                bridge_soft = True
            if (
                rel_gap <= ORNAMENT_TIME_SEC
                and pitch_gap <= ORNAMENT_CHROMA
                and (
                    ref_note["duration"] <= ORNAMENT_NOTE_SEC
                    or user_note["duration"] <= ORNAMENT_NOTE_SEC
                    or overlap >= ORNAMENT_NEAR_CONTEXT_SEC
                )
            ):
                ornament = True
        if absorbed:
            absorbed_deletes.append(ri)
        elif bridge_soft:
            absorbed_deletes.append(ri)
            karaoke_bridge_soft_count += 1
        elif ornament:
            ornament_deletes.append(ri)
        else:
            hard_deletes.append(ri)

    absorbed_inserts = []
    ornament_inserts = []
    hard_inserts = []
    for ui in inserts:
        user_note = user_notes[ui]
        user_rel = user_note["start"] - user_notes[0]["start"]
        absorbed = False
        ornament = user_note["duration"] <= ORNAMENT_NOTE_SEC
        for ri in r_idx:
            ref_note = ref_notes[int(ri)]
            ref_rel = ref_note["start"] - ref_notes[0]["start"]
            rel_gap = abs(user_rel - ref_rel)
            pitch_gap = _chroma_distance(user_note["pitch"] + key_shift, ref_note["pitch"])
            overlap = _time_overlap_seconds(
                user_rel,
                user_note["duration"],
                ref_rel,
                ref_note["duration"],
            )
            if rel_gap > SUSTAIN_ABSORB_TIME_SEC and overlap < SUSTAIN_ABSORB_OVERLAP_SEC:
                continue
            if rel_gap <= ABSORB_TIME_SEC and pitch_gap <= ABSORB_CHROMA_SEMITONE:
                absorbed = True
                break
            if overlap >= SUSTAIN_ABSORB_OVERLAP_SEC and pitch_gap <= SUSTAIN_ABSORB_CHROMA:
                absorbed = True
                break
            if (
                rel_gap <= ORNAMENT_TIME_SEC
                and pitch_gap <= ORNAMENT_CHROMA
                and (
                    user_note["duration"] <= ORNAMENT_NOTE_SEC
                    or ref_note["duration"] <= ORNAMENT_NOTE_SEC
                    or overlap >= ORNAMENT_NEAR_CONTEXT_SEC
                )
            ):
                ornament = True
        if absorbed:
            absorbed_inserts.append(ui)
        elif ornament:
            ornament_inserts.append(ui)
        else:
            hard_inserts.append(ui)

    ref_weight_total = max(float(np.sum(r_weight)), 1e-6)
    user_weight_total = max(float(np.sum(u_weight)), 1e-6)
    hard_missed_weight = float(np.sum(r_weight[hard_deletes])) if hard_deletes else 0.0
    soft_missed_weight = float(np.sum(r_weight[absorbed_deletes]) * SOFT_STRUCTURE_WEIGHT) if absorbed_deletes else 0.0
    ornament_missed_weight = float(np.sum(r_weight[ornament_deletes]) * ORNAMENT_STRUCTURE_WEIGHT) if ornament_deletes else 0.0
    hard_extra_weight = float(np.sum(u_weight[hard_inserts])) if hard_inserts else 0.0
    soft_extra_weight = float(np.sum(u_weight[absorbed_inserts]) * SOFT_STRUCTURE_WEIGHT) if absorbed_inserts else 0.0
    ornament_extra_weight = float(np.sum(u_weight[ornament_inserts]) * ORNAMENT_STRUCTURE_WEIGHT) if ornament_inserts else 0.0

    missed_ratio = (hard_missed_weight + soft_missed_weight + ornament_missed_weight) / ref_weight_total
    extra_ratio = (hard_extra_weight + soft_extra_weight + ornament_extra_weight) / user_weight_total
    match_ratio = len(matched) / max(len(ref_notes), len(user_notes), 1)
    structure_penalty = min(25.0, missed_ratio * 18.0 + extra_ratio * 12.0)

    range_drop_penalty = float(range_diag.get("range_drop_penalty", 0.0))
    pitch_score = max(0.0, pitch_score_raw - structure_penalty * 0.25 - range_drop_penalty * RANGE_DROP_PITCH_PENALTY_WEIGHT)
    rhythm_score = max(0.0, rhythm_score_raw - structure_penalty * 0.45)
    raw_pitch_score = pitch_score
    context_corr_mean = float(np.mean(context_corrs)) if len(context_corrs) else 0.0
    pitch_error_mae = _weighted_mean(pitch_errors, pitch_weights)
    demo_context_bonus = 0.0
    if (
        demo_mode
        and DEMO_CONTEXT_BONUS_MIN_PITCH <= pitch_score < DEMO_CONTEXT_BONUS_MAX_PITCH
        and match_ratio >= DEMO_CONTEXT_BONUS_MIN_MATCH_RATIO
        and pitch_error_mae <= DEMO_CONTEXT_BONUS_MAX_ERROR
    ):
        contour_factor = np.clip((contour_score - 55.0) / 35.0, 0.0, 1.0)
        context_factor = np.clip((context_corr_mean - 0.15) / 0.55, 0.0, 1.0)
        error_factor = np.clip((DEMO_CONTEXT_BONUS_MAX_ERROR - pitch_error_mae) / 1.5, 0.0, 1.0)
        match_factor = np.clip((match_ratio - DEMO_CONTEXT_BONUS_MIN_MATCH_RATIO) / 0.35, 0.0, 1.0)
        demo_context_bonus = float(
            DEMO_CONTEXT_BONUS_MAX
            * contour_factor
            * context_factor
            * error_factor
            * match_factor
        )
        pitch_score = min(100.0, pitch_score + demo_context_bonus)
    total_score = pitch_score * 0.65 + rhythm_score * 0.35

    diagnostics = {
        "matched": len(matched),
        "missed": len(deletes),
        "extra": len(inserts),
        "hard_missed": len(hard_deletes),
        "soft_missed": len(absorbed_deletes),
        "ornament_missed": len(ornament_deletes),
        "hard_extra": len(hard_inserts),
        "soft_extra": len(absorbed_inserts),
        "ornament_extra": len(ornament_inserts),
        "karaoke_bridge_soft_count": karaoke_bridge_soft_count,
        "match_ratio": match_ratio * 100,
        "missed_ratio": missed_ratio * 100,
        "extra_ratio": extra_ratio * 100,
        "key_shift": key_shift,
        "key_display": key_display,
        "octave": octave,
        "pitch_errors": pitch_errors,
        "context_corrs": context_corrs,
        "context_corr_mean": context_corr_mean,
        "contour_score": contour_score,
        "pitch_bdg_score": pitch_bdg,
        "raw_timing_offsets": raw_offsets,
        "timing_offsets": offsets,
        "effective_timing_offsets": effective_timing_offsets,
        "timing_weight_scale": timing_weight_scale,
        "phrase_ids": phrase_ids,
        "phrase_medians": phrase_medians,
        "duration_errors": dur_errors,
        "in_100": in_100,
        "in_200": in_200,
        "in_300": in_300,
        "over_500": over_500,
        "very_late_matches": very_late_matches,
        "low_context_late_matches": low_context_late_matches,
        "spike_count": int(np.sum(spike_candidates)),
        "match_error_spike_count": int(np.sum(match_error_spikes)),
        "segmentation_spike_count": int(np.sum(segmentation_spikes)),
        "timing_expression_spike_count": int(np.sum(timing_expression_spikes)),
        "hard_spike_count": int(np.sum(match_error_spikes)),
        "soft_spike_count": int(np.sum(segmentation_spikes | timing_expression_spikes)),
        "spike_weight_ratio": float(np.sum(scoring_weights) / max(np.sum(matched_weights), 1e-6)),
        "spike_flags": spike_candidates.astype(np.uint8),
        "hard_spike_flags": match_error_spikes.astype(np.uint8),
        "spike_type": spike_type,
        "timing_decay_score": timing_decay_score,
        "raw_timing_decay_score": raw_timing_decay_score,
        "duration_score": duration_score,
        "dur_in_350": dur_in_350,
        "interval_score": interval_score,
        "ltr_score": ltr_score,
        "interval_errors": interval_errors,
        "ltr_errors": ltr_errors,
        "interval_valid_pairs": valid_interval_pairs.astype(np.uint8),
        "ltr_valid_pairs": ltr_valid_pairs.astype(np.uint8),
        "interval_valid_ratio": interval_valid_ratio,
        "interval_weight_used": interval_weight,
        "ltr_weight_used": ltr_weight,
        "onset_weight_used": onset_weight,
        "recovery_score": recovery_score,
        "timing_mae_ms": _weighted_mean(abs_offsets, scoring_weights),
        "raw_timing_mae_with_spikes_ms": _weighted_mean(abs_offsets, matched_weights),
        "raw_timing_mae_ms": _weighted_mean(raw_abs_offsets, matched_weights),
        "structure_penalty": structure_penalty,
        "range_drop_penalty": range_drop_penalty,
        "range_drop_count": int(range_diag.get("range_drop_count", 0)),
        "range_drop_segment_count": len(range_diag.get("range_drop_segments", [])),
        "range_drop_segments": range_diag.get("range_drop_segments", []),
        "range_drop_start_time": float(range_diag.get("range_drop_start_time", np.nan)),
        "range_drop_max_semitone": float(range_diag.get("range_drop_max_semitone", 0.0)),
        "raw_pitch_height_delta": range_diag.get("raw_pitch_height_delta", np.asarray([], dtype=float)),
        "range_baseline_delta": range_diag.get("range_baseline_delta", np.asarray([], dtype=float)),
        "local_range_delta": range_diag.get("local_range_delta", np.asarray([], dtype=float)),
        "range_drop_flags": range_diag.get("range_drop_flags", np.asarray([], dtype=np.uint8)),
        "range_drop_score": range_diag.get("range_drop_score", np.asarray([], dtype=float)),
        "raw_pitch_score": raw_pitch_score,
        "pitch_close_threshold": close_threshold,
        "pitch_near_threshold": near_threshold,
        "pitch_mae_penalty_per_semitone": mae_penalty,
        "pitch_detail_score": pitch_detail_score,
        "pitch_error_mae": pitch_error_mae,
        "demo_context_bonus": demo_context_bonus,
        "hard_missed_weight": hard_missed_weight,
        "soft_missed_weight": soft_missed_weight,
        "ornament_missed_weight": ornament_missed_weight,
        "hard_extra_weight": hard_extra_weight,
        "soft_extra_weight": soft_extra_weight,
        "ornament_extra_weight": ornament_extra_weight,
        "hard_missed_indices": np.asarray(hard_deletes, dtype=int),
        "soft_missed_indices": np.asarray(absorbed_deletes, dtype=int),
        "ornament_missed_indices": np.asarray(ornament_deletes, dtype=int),
        "hard_extra_indices": np.asarray(hard_inserts, dtype=int),
        "soft_extra_indices": np.asarray(absorbed_inserts, dtype=int),
        "ornament_extra_indices": np.asarray(ornament_inserts, dtype=int),
        "u_idx": u_idx,
        "r_idx": r_idx,
    }
    return round(pitch_score, 2), round(rhythm_score, 2), round(total_score, 2), key_shift, diagnostics


def _severity_from_score(score):
    if score >= 0.78:
        return "high"
    if score >= 0.45:
        return "medium"
    if score > 0.0:
        return "low"
    return ""


def _ending_guard_start_sec(starts, durations):
    starts = np.asarray(starts, dtype=float)
    durations = np.asarray(durations, dtype=float)
    if len(starts) == 0:
        return np.inf
    ends = starts + np.nan_to_num(durations, nan=0.0)
    total_end = float(np.nanmax(ends)) if len(ends) else 0.0
    guard_sec = max(ENDING_GUARD_MIN_SEC, total_end * ENDING_GUARD_FRACTION)
    return max(0.0, total_end - guard_sec)


def _is_protected_ending_voice_event(label, start, duration, pitch_error, range_drop_score, ending_start):
    if label not in ("breath_support", "weak_voice"):
        return False
    if not np.isfinite(start) or start < ending_start:
        return False
    duration = 0.0 if not np.isfinite(duration) else float(duration)
    pitch_error = 0.0 if not np.isfinite(pitch_error) else float(pitch_error)
    range_drop_score = 0.0 if not np.isfinite(range_drop_score) else float(range_drop_score)
    return (
        duration <= ENDING_GUARD_MAX_EVENT_SEC
        and pitch_error <= ENDING_GUARD_MAX_PITCH_ERROR
        and range_drop_score < FEEDBACK_MIN_SCORE
    )


def _classify_vocal_feedback(user_notes, ref_notes, diag):
    u_idx = np.asarray(diag.get("u_idx", []), dtype=int)
    r_idx = np.asarray(diag.get("r_idx", []), dtype=int)
    count = len(u_idx)
    if count == 0:
        return {
            "feedback_type": np.asarray([], dtype=object),
            "feedback_severity": np.asarray([], dtype=object),
            "feedback_reason": np.asarray([], dtype=object),
            "feedback_time_sec": np.asarray([], dtype=float),
            "feedback_start_sec": np.asarray([], dtype=float),
            "feedback_end_sec": np.asarray([], dtype=float),
            "rms_db": np.asarray([], dtype=float),
            "rms_delta_phrase_db": np.asarray([], dtype=float),
            "pitch_confidence": np.asarray([], dtype=float),
            "pitch_std": np.asarray([], dtype=float),
            "high_note_zone": np.asarray([], dtype=np.uint8),
            "neighbor_chroma_error": np.asarray([], dtype=float),
            "local_pitch_jump": np.asarray([], dtype=float),
            "ref_rms_delta_db": np.asarray([], dtype=float),
            "confidence_delta": np.asarray([], dtype=float),
            "pitch_std_delta": np.asarray([], dtype=float),
            "feedback_score": np.asarray([], dtype=float),
            "harmonic_ratio": np.asarray([], dtype=float),
            "harmonic_ratio_delta": np.asarray([], dtype=float),
            "zero_crossing_rate": np.asarray([], dtype=float),
            "zcr_delta": np.asarray([], dtype=float),
            "spectral_centroid": np.asarray([], dtype=float),
            "centroid_delta": np.asarray([], dtype=float),
            "spectral_rolloff": np.asarray([], dtype=float),
            "rolloff_delta": np.asarray([], dtype=float),
            "raw_pitch_height_delta": np.asarray([], dtype=float),
            "range_baseline_delta": np.asarray([], dtype=float),
            "local_range_delta": np.asarray([], dtype=float),
            "range_drop_flag": np.asarray([], dtype=np.uint8),
            "range_drop_score": np.asarray([], dtype=float),
        }

    u_start, u_dur, _ = _notes_arrays(user_notes)
    _, r_dur, r_pitch = _notes_arrays(ref_notes)
    ending_guard_start = _ending_guard_start_sec(u_start, u_dur)
    u_rms_db = _note_attr(user_notes, "rms_db", -160.0)[u_idx]
    r_rms_db = _note_attr(ref_notes, "rms_db", -160.0)[r_idx]
    u_conf = _note_attr(user_notes, "confidence", 0.0)[u_idx]
    r_conf = _note_attr(ref_notes, "confidence", 0.0)[r_idx]
    u_pitch_std = _note_attr(user_notes, "pitch_std", 0.0)[u_idx]
    r_pitch_std = _note_attr(ref_notes, "pitch_std", 0.0)[r_idx]
    u_harmonic = _note_attr(user_notes, "harmonic_ratio", 0.75)[u_idx]
    r_harmonic = _note_attr(ref_notes, "harmonic_ratio", 0.75)[r_idx]
    u_zcr = _note_attr(user_notes, "zero_crossing_rate", 0.0)[u_idx]
    r_zcr = _note_attr(ref_notes, "zero_crossing_rate", 0.0)[r_idx]
    u_centroid = _note_attr(user_notes, "spectral_centroid", 0.0)[u_idx]
    r_centroid = _note_attr(ref_notes, "spectral_centroid", 0.0)[r_idx]
    u_rolloff = _note_attr(user_notes, "spectral_rolloff", 0.0)[u_idx]
    r_rolloff = _note_attr(ref_notes, "spectral_rolloff", 0.0)[r_idx]
    pitch_errors = np.asarray(diag.get("pitch_errors", np.zeros(count)), dtype=float)
    duration_errors = np.asarray(diag.get("duration_errors", np.zeros(count)), dtype=float)
    phrase_ids = np.asarray(diag.get("phrase_ids", np.zeros(count)), dtype=int)
    timing_offsets = np.asarray(diag.get("timing_offsets", np.zeros(count)), dtype=float)
    context_corrs = np.asarray(diag.get("context_corrs", np.zeros(count)), dtype=float)
    hard_spike_flags = np.asarray(diag.get("hard_spike_flags", np.zeros(count)), dtype=np.uint8).astype(bool)
    timing_weight_scale = np.asarray(diag.get("timing_weight_scale", np.ones(count)), dtype=float)
    raw_pitch_height_delta = np.asarray(diag.get("raw_pitch_height_delta", np.full(count, np.nan)), dtype=float)
    range_baseline_delta = np.asarray(diag.get("range_baseline_delta", np.full(count, np.nan)), dtype=float)
    local_range_delta = np.asarray(diag.get("local_range_delta", np.zeros(count)), dtype=float)
    range_drop_flags = np.asarray(diag.get("range_drop_flags", np.zeros(count)), dtype=np.uint8).astype(bool)
    range_drop_scores = np.asarray(diag.get("range_drop_score", np.zeros(count)), dtype=float)

    ref_high_threshold = float(np.nanpercentile(r_pitch[r_idx], HIGH_NOTE_PERCENTILE)) if count else np.inf
    high_note = r_pitch[r_idx] >= ref_high_threshold

    phrase_pos = np.zeros(count, dtype=float)
    rms_delta = np.zeros(count, dtype=float)
    phrase_late_drop = np.zeros(count, dtype=float)
    for phrase_id in np.unique(phrase_ids):
        indices = np.where(phrase_ids == phrase_id)[0]
        if len(indices) == 0:
            continue
        starts = u_start[u_idx[indices]]
        span = max(float(np.max(starts) - np.min(starts)), 1e-6)
        phrase_pos[indices] = (starts - float(np.min(starts))) / span
        early = indices[phrase_pos[indices] <= 0.40]
        late = indices[phrase_pos[indices] >= BREATH_LATE_POSITION]
        phrase_median = float(np.nanmedian(u_rms_db[indices]))
        early_median = float(np.nanmedian(u_rms_db[early])) if len(early) else phrase_median
        late_median = float(np.nanmedian(u_rms_db[late])) if len(late) else phrase_median
        rms_delta[indices] = u_rms_db[indices] - early_median
        phrase_late_drop[indices] = early_median - late_median

    feedback_type = np.full(count, "", dtype=object)
    feedback_severity = np.full(count, "", dtype=object)
    feedback_reason = np.full(count, "", dtype=object)
    feedback_score = np.zeros(count, dtype=float)
    neighbor_errors = np.zeros(count, dtype=float)
    local_pitch_jumps = np.zeros(count, dtype=float)
    ref_rms_delta = u_rms_db - r_rms_db
    conf_delta = u_conf - r_conf
    pitch_std_delta = u_pitch_std - r_pitch_std
    harmonic_delta = u_harmonic - r_harmonic
    zcr_delta = u_zcr - r_zcr
    centroid_delta = u_centroid - r_centroid
    rolloff_delta = u_rolloff - r_rolloff

    for i in range(count):
        neighbor_start = max(0, i - 2)
        neighbor_end = min(count, i + 3)
        neighbor_values = np.concatenate([pitch_errors[neighbor_start:i], pitch_errors[i + 1 : neighbor_end]])
        neighbor_error = float(np.nanmedian(neighbor_values)) if len(neighbor_values) else 0.0
        local_pitch_jump = float(pitch_errors[i] - neighbor_error)
        neighbor_errors[i] = neighbor_error
        local_pitch_jumps[i] = local_pitch_jump
        low_conf = u_conf[i] < LOW_CONF_TH
        weaker_than_ref = ref_rms_delta[i] <= -USER_REF_RMS_DROP_DB
        conf_worse_than_ref = conf_delta[i] <= -USER_REF_CONF_DROP
        more_unstable_than_ref = pitch_std_delta[i] >= USER_REF_PITCH_STD_EXCESS
        harmonic_worse_than_ref = harmonic_delta[i] <= -HARMONIC_RATIO_DROP
        low_harmonic = u_harmonic[i] <= LOW_HARMONIC_RATIO
        noisy_than_ref = zcr_delta[i] >= ZCR_RISE
        darker_than_ref = (centroid_delta[i] <= -CENTROID_DROP_HZ) or (rolloff_delta[i] <= -ROLLOFF_DROP_HZ)
        voice_quality_drop = harmonic_worse_than_ref or low_harmonic or noisy_than_ref
        near_self_match = (
            pitch_errors[i] <= SELF_CHECK_CHROMA_EPS
            and abs(timing_offsets[i]) <= SELF_CHECK_TIMING_EPS_MS
            and abs(duration_errors[i]) <= SELF_CHECK_DURATION_EPS_MS
            and abs(ref_rms_delta[i]) <= 1.0
            and abs(pitch_std_delta[i]) <= 0.30
            and abs(harmonic_delta[i]) <= 0.04
            and abs(zcr_delta[i]) <= 0.01
        )
        if near_self_match:
            continue
        if hard_spike_flags[i] or timing_weight_scale[i] <= MATCH_ERROR_WEIGHT + 0.05:
            continue
        rms_drop = -rms_delta[i]
        breath_score = 0.0
        high_note_score = 0.0
        break_score = 0.0
        weak_score = 0.0
        vibrato_score = 0.0
        range_drop_score = float(range_drop_scores[i]) if range_drop_flags[i] else 0.0

        if (
            phrase_pos[i] >= BREATH_LATE_POSITION
            and phrase_late_drop[i] >= LOW_RMS_DROP_DB
            and context_corrs[i] >= BREATH_MIN_CONTEXT
            and (
                rms_drop >= BREATH_MIN_RMS_DROP_DB
                or weaker_than_ref
                or harmonic_worse_than_ref
            )
            and (
                weaker_than_ref
                or conf_worse_than_ref
                or duration_errors[i] <= BREATH_SHORT_DURATION_MS
                or voice_quality_drop
                or darker_than_ref
            )
        ):
            breath_score += 0.35
            if rms_drop >= LOW_RMS_DROP_DB and weaker_than_ref:
                breath_score += 0.25
            if voice_quality_drop:
                breath_score += 0.20
            if darker_than_ref:
                breath_score += 0.10
            if pitch_errors[i] >= 0.75:
                breath_score += 0.20
            if duration_errors[i] <= BREATH_SHORT_DURATION_MS:
                breath_score += 0.15
            if low_conf:
                breath_score += 0.15

        if high_note[i]:
            if pitch_errors[i] >= HIGH_NOTE_ERROR:
                high_note_score += 0.35
            if u_pitch_std[i] >= PITCH_STD_UNSTABLE and more_unstable_than_ref:
                high_note_score += 0.30
            if low_conf or conf_worse_than_ref:
                high_note_score += 0.20
            if voice_quality_drop and (low_conf or conf_worse_than_ref or u_pitch_std[i] >= PITCH_STD_UNSTABLE):
                high_note_score += 0.08
            if rms_drop < LOW_RMS_DROP_DB and (pitch_errors[i] >= HIGH_NOTE_ERROR or more_unstable_than_ref):
                high_note_score += 0.15

        if (
            pitch_errors[i] >= PITCH_BREAK_ERROR
            and neighbor_error <= PITCH_BREAK_NEIGHBOR_ERROR
            and local_pitch_jump >= PITCH_BREAK_LOCAL_DELTA
            and abs(timing_offsets[i]) <= PITCH_BREAK_MAX_TIMING_MS
            and context_corrs[i] >= PITCH_BREAK_MIN_CONTEXT
        ):
            break_score += 0.55
            if u_pitch_std[i] >= PITCH_STD_UNSTABLE and more_unstable_than_ref:
                break_score += 0.15
            if low_conf or conf_worse_than_ref:
                break_score += 0.10
            if voice_quality_drop and (low_conf or conf_worse_than_ref):
                break_score += 0.05
            if rms_drop >= VERY_LOW_RMS_DROP_DB and weaker_than_ref:
                break_score += 0.10
            if neighbor_error <= 0.8:
                break_score += 0.10

        if rms_drop >= WEAK_VOICE_RMS_DROP_DB and weaker_than_ref:
            weak_score += 0.40
            if u_conf[i] < 0.60 or conf_worse_than_ref:
                weak_score += 0.20
            if voice_quality_drop:
                weak_score += 0.25
            if darker_than_ref:
                weak_score += 0.15
            if duration_errors[i] <= BREATH_SHORT_DURATION_MS:
                weak_score += 0.20
            if pitch_errors[i] <= 1.5:
                weak_score += 0.10

        if (
            u_pitch_std[i] >= VIBRATO_MIN_PITCH_STD
            and pitch_errors[i] <= VIBRATO_MAX_CHROMA_ERROR
            and abs(duration_errors[i]) <= VIBRATO_MAX_DURATION_DIFF_MS
            and more_unstable_than_ref
        ):
            vibrato_score += 0.45
            if u_conf[i] < 0.70:
                vibrato_score += 0.20

        if (
            break_score >= PITCH_BREAK_MIN_SCORE
            and local_pitch_jump >= PITCH_BREAK_PRIORITY_JUMP
            and neighbor_error <= PITCH_BREAK_NEIGHBOR_ERROR
        ):
            high_note_score = min(high_note_score, break_score - 0.01)
        candidates = [
            ("pitch_break", break_score, "sudden pitch deviation or confidence drop"),
            ("breath_support", breath_score, "late-phrase energy drop with pitch/duration instability"),
            ("high_note_control", high_note_score, "high-note pitch control instability"),
            ("weak_voice", weak_score, "low vocal energy or shortened sustain"),
            ("unstable_vibrato", vibrato_score, "large pitch fluctuation with mostly correct pitch class"),
            ("range_drop", range_drop_score, "sustained lower register after high-demand section"),
        ]
        label, score, reason = max(candidates, key=lambda x: x[1])
        min_score = {
            "pitch_break": PITCH_BREAK_MIN_SCORE,
            "breath_support": BREATH_MIN_SCORE,
            "high_note_control": HIGH_NOTE_MIN_SCORE + 0.05,
            "weak_voice": WEAK_VOICE_MIN_SCORE,
            "unstable_vibrato": VIBRATO_MIN_SCORE,
            "range_drop": FEEDBACK_MIN_SCORE,
        }.get(label, FEEDBACK_MIN_SCORE)
        if score >= min_score:
            event_start = float(u_start[u_idx[i]])
            event_duration = float(u_dur[u_idx[i]])
            if _is_protected_ending_voice_event(
                label,
                event_start,
                event_duration,
                pitch_errors[i],
                range_drop_score,
                ending_guard_start,
            ):
                continue
            feedback_type[i] = label
            feedback_severity[i] = _severity_from_score(score)
            feedback_reason[i] = reason
            feedback_score[i] = score

    for label in FEEDBACK_COLORS:
        indices = np.where(feedback_type == label)[0]
        if len(indices) <= 1:
            continue
        order = sorted(indices, key=lambda idx: feedback_score[idx], reverse=True)
        kept = []
        for idx in order:
            event_time = float(u_start[u_idx[idx]])
            if any(abs(event_time - float(u_start[u_idx[prev]])) < FEEDBACK_MIN_GAP_SEC for prev in kept):
                feedback_type[idx] = ""
                feedback_severity[idx] = ""
                feedback_reason[idx] = ""
                feedback_score[idx] = 0.0
            else:
                kept.append(idx)

    return {
        "feedback_type": feedback_type,
        "feedback_severity": feedback_severity,
        "feedback_reason": feedback_reason,
        "feedback_time_sec": u_start[u_idx],
        "feedback_start_sec": u_start[u_idx],
        "feedback_end_sec": u_start[u_idx] + u_dur[u_idx],
        "rms_db": u_rms_db,
        "rms_delta_phrase_db": rms_delta,
        "pitch_confidence": u_conf,
        "pitch_std": u_pitch_std,
        "high_note_zone": high_note.astype(np.uint8),
        "neighbor_chroma_error": neighbor_errors,
        "local_pitch_jump": local_pitch_jumps,
        "ref_rms_delta_db": ref_rms_delta,
        "confidence_delta": conf_delta,
        "pitch_std_delta": pitch_std_delta,
        "feedback_score": feedback_score,
        "harmonic_ratio": u_harmonic,
        "harmonic_ratio_delta": harmonic_delta,
        "zero_crossing_rate": u_zcr,
        "zcr_delta": zcr_delta,
        "spectral_centroid": u_centroid,
        "centroid_delta": centroid_delta,
        "spectral_rolloff": u_rolloff,
        "rolloff_delta": rolloff_delta,
        "raw_pitch_height_delta": raw_pitch_height_delta,
        "range_baseline_delta": range_baseline_delta,
        "local_range_delta": local_range_delta,
        "range_drop_flag": range_drop_flags.astype(np.uint8),
        "range_drop_score": range_drop_scores,
    }


def _ops_local_quality(user_notes, ref_notes, ops_subset):
    matches = [(ui, ri) for op, ui, ri in ops_subset if op == "match"]
    inserts = [ui for op, ui, _ in ops_subset if op == "insert"]
    deletes = [ri for op, _, ri in ops_subset if op == "delete"]
    if not matches:
        return len(inserts) * USER_SKIP_COST + len(deletes) * GUIDE_SKIP_COST + 10.0

    u_start, u_dur, u_pitch = _notes_arrays(user_notes)
    r_start, r_dur, r_pitch = _notes_arrays(ref_notes)
    u_idx = np.asarray([ui for ui, _ in matches], dtype=int)
    r_idx = np.asarray([ri for _, ri in matches], dtype=int)

    offsets = ((u_start[u_idx] - u_start[u_idx[0]]) - (r_start[r_idx] - r_start[r_idx[0]])) * 1000.0
    offsets = offsets - np.median(offsets)
    timing_cost = np.mean(np.minimum(np.abs(offsets), 1000.0) / 1000.0)
    pitch_cost = np.mean(_chroma_distance(u_pitch[u_idx], r_pitch[r_idx]) / 6.0)
    dur_cost = np.mean(np.minimum(np.abs(u_dur[u_idx] - r_dur[r_idx]), 1.0))
    skip_cost = (len(inserts) * USER_SKIP_COST + len(deletes) * GUIDE_SKIP_COST) / max(len(ops_subset), 1)
    return float(timing_cost * 0.45 + pitch_cost * 0.30 + dur_cost * 0.10 + skip_cost * 0.15)


def _ops_local_metrics(user_notes, ref_notes, ops_subset):
    matches = [(ui, ri) for op, ui, ri in ops_subset if op == "match"]
    inserts = [ui for op, ui, _ in ops_subset if op == "insert"]
    deletes = [ri for op, _, ri in ops_subset if op == "delete"]
    if not matches:
        return {
            "timing_mae": 1000.0,
            "pitch_cost": 1.0,
            "over500": 0,
            "skips": len(inserts) + len(deletes),
        }

    u_start, u_dur, u_pitch = _notes_arrays(user_notes)
    r_start, r_dur, r_pitch = _notes_arrays(ref_notes)
    u_idx = np.asarray([ui for ui, _ in matches], dtype=int)
    r_idx = np.asarray([ri for _, ri in matches], dtype=int)
    offsets = ((u_start[u_idx] - u_start[u_idx[0]]) - (r_start[r_idx] - r_start[r_idx[0]])) * 1000.0
    offsets = offsets - np.median(offsets)
    pitch_cost = float(np.mean(_chroma_distance(u_pitch[u_idx], r_pitch[r_idx]) / 6.0))
    return {
        "timing_mae": float(np.mean(np.abs(offsets))),
        "pitch_cost": pitch_cost,
        "over500": int(np.sum(np.abs(offsets) > 500.0)),
        "skips": len(inserts) + len(deletes),
    }


def _ops_touch_range(op, u0, u1, r0, r1):
    _, ui, ri = op
    return (ui is not None and u0 <= ui <= u1) or (ri is not None and r0 <= ri <= r1)


def _is_stable_anchor(diag, match_pos):
    if int(diag["spike_type"][match_pos]) != 0:
        return False
    if abs(float(diag["timing_offsets"][match_pos])) > REPAIR_ANCHOR_TIMING_MS:
        return False
    if float(diag["pitch_errors"][match_pos]) > REPAIR_ANCHOR_CHROMA:
        return False
    if float(diag["context_corrs"][match_pos]) < REPAIR_ANCHOR_CONTEXT:
        return False
    return True


def _repair_window_from_anchors(suspect_pos, matched, diag, user_len, ref_len):
    suspect_ui, suspect_ri = matched[suspect_pos]
    prev_anchor = None
    next_anchor = None

    for pos in range(suspect_pos - 1, -1, -1):
        ui, ri = matched[pos]
        if ui < suspect_ui and ri < suspect_ri and _is_stable_anchor(diag, pos):
            prev_anchor = (ui, ri)
            break

    for pos in range(suspect_pos + 1, len(matched)):
        ui, ri = matched[pos]
        if ui > suspect_ui and ri > suspect_ri and _is_stable_anchor(diag, pos):
            next_anchor = (ui, ri)
            break

    if prev_anchor is not None and next_anchor is not None:
        u0, r0 = prev_anchor[0] + 1, prev_anchor[1] + 1
        u1, r1 = next_anchor[0] - 1, next_anchor[1] - 1
        if u0 <= suspect_ui <= u1 and r0 <= suspect_ri <= r1:
            if (u1 - u0 + 1) <= REPAIR_ANCHOR_MAX_NOTES and (r1 - r0 + 1) <= REPAIR_ANCHOR_MAX_NOTES:
                return [u0, u1, r0, r1, "anchor"]

    return [
        max(0, suspect_ui - REPAIR_RADIUS),
        min(user_len - 1, suspect_ui + REPAIR_RADIUS),
        max(0, suspect_ri - REPAIR_RADIUS),
        min(ref_len - 1, suspect_ri + REPAIR_RADIUS),
        "radius",
    ]


def _repair_match_error_spikes(user_notes, ref_notes, ops):
    _, _, _, _, diag = _score_alignment(user_notes, ref_notes, ops)
    if not diag or "spike_type" not in diag:
        return ops, {"repair_count": 0, "repair_attempts": 0, "anchor_repair_windows": 0, "radius_repair_windows": 0}

    matched = [(ui, ri) for op, ui, ri in ops if op == "match"]
    spike_type = diag["spike_type"]
    suspect_items = [
        (i, matched[i][0], matched[i][1])
        for i, typ in enumerate(spike_type)
        if int(typ) == 3
    ]
    if not suspect_items:
        return ops, {"repair_count": 0, "repair_attempts": 0, "anchor_repair_windows": 0, "radius_repair_windows": 0}

    ranges = []
    for pos, _, _ in suspect_items:
        ranges.append(_repair_window_from_anchors(pos, matched, diag, len(user_notes), len(ref_notes)))

    ranges.sort(key=lambda x: (x[0], x[2]))
    merged = []
    for cur in ranges:
        if not merged:
            merged.append(cur)
            continue
        prev = merged[-1]
        if cur[0] <= prev[1] + 1 or cur[2] <= prev[3] + 1:
            prev[1] = max(prev[1], cur[1])
            prev[3] = max(prev[3], cur[3])
            if prev[4] != cur[4]:
                prev[4] = "mixed"
        else:
            merged.append(cur)

    repaired_ops = list(ops)
    repair_count = 0
    attempts = 0
    anchor_windows = sum(1 for item in merged if item[4] in ("anchor", "mixed"))
    radius_windows = sum(1 for item in merged if item[4] in ("radius", "mixed"))
    suspect_pairs = {(ui, ri) for _, ui, ri in suspect_items}

    for u0, u1, r0, r1, _mode in reversed(merged):
        attempts += 1
        old_segment = [op for op in repaired_ops if _ops_touch_range(op, u0, u1, r0, r1)]
        old_inserts = sum(1 for op, _, _ in old_segment if op == "insert")
        old_deletes = sum(1 for op, _, _ in old_segment if op == "delete")

        forbidden = {(ui, ri) for ui, ri in suspect_pairs if u0 <= ui <= u1 and r0 <= ri <= r1}
        local_user = user_notes[u0 : u1 + 1]
        local_ref = ref_notes[r0 : r1 + 1]
        new_segment = _align_sequence(local_user, local_ref, u0, r0, forbidden)
        new_inserts = sum(1 for op, _, _ in new_segment if op == "insert")
        new_deletes = sum(1 for op, _, _ in new_segment if op == "delete")
        if (new_inserts + new_deletes) > (old_inserts + old_deletes + REPAIR_MAX_INSERT_DELETE_INCREASE):
            continue

        old_quality = _ops_local_quality(user_notes, ref_notes, old_segment)
        new_quality = _ops_local_quality(user_notes, ref_notes, new_segment)
        if new_quality > old_quality * (1.0 - REPAIR_MIN_GAIN):
            continue

        old_metrics = _ops_local_metrics(user_notes, ref_notes, old_segment)
        new_metrics = _ops_local_metrics(user_notes, ref_notes, new_segment)
        timing_loss = new_metrics["timing_mae"] - old_metrics["timing_mae"]
        pitch_gain = old_metrics["pitch_cost"] - new_metrics["pitch_cost"]
        over500_increase = new_metrics["over500"] - old_metrics["over500"]
        if over500_increase > REPAIR_MAX_OVER500_INCREASE:
            continue
        if timing_loss > REPAIR_MAX_TIMING_LOSS_MS and pitch_gain < REPAIR_MIN_PITCH_GAIN_FOR_TIMING_LOSS:
            continue

        rebuilt = []
        inserted = False
        for op in repaired_ops:
            if _ops_touch_range(op, u0, u1, r0, r1):
                if not inserted:
                    rebuilt.extend(new_segment)
                    inserted = True
                continue
            rebuilt.append(op)
        repaired_ops = rebuilt
        repair_count += 1

    return repaired_ops, {
        "repair_count": repair_count,
        "repair_attempts": attempts,
        "anchor_repair_windows": anchor_windows,
        "radius_repair_windows": radius_windows,
    }


def _write_debug_csv(user_notes, ref_notes, ops, diag, output_path):
    if not output_path:
        return

    u_start, u_dur, u_pitch = _notes_arrays(user_notes)
    r_start, r_dur, r_pitch = _notes_arrays(ref_notes)
    key_shift = diag.get("key_shift", 0)
    user_start0 = user_notes[0]["start"] if user_notes else 0.0
    ref_start0 = ref_notes[0]["start"] if ref_notes else 0.0
    match_offset_by_pair = {}
    match_centered_by_pair = {}
    match_effective_timing_by_pair = {}
    match_timing_weight_by_pair = {}
    match_phrase_by_pair = {}
    match_corr_by_pair = {}
    match_spike_by_pair = {}
    match_hard_spike_by_pair = {}
    match_spike_type_by_pair = {}
    match_interval_error_by_pair = {}
    match_interval_valid_by_pair = {}
    match_ltr_error_by_pair = {}
    match_ltr_valid_by_pair = {}
    match_onset_shift_by_pair = {}
    match_feedback_by_pair = {}
    missed_type_by_ref = {int(i): "hard_missed" for i in diag.get("hard_missed_indices", [])}
    missed_type_by_ref.update({int(i): "soft_missed" for i in diag.get("soft_missed_indices", [])})
    missed_type_by_ref.update({int(i): "ornament_missed" for i in diag.get("ornament_missed_indices", [])})
    extra_type_by_user = {int(i): "hard_extra" for i in diag.get("hard_extra_indices", [])}
    extra_type_by_user.update({int(i): "soft_extra" for i in diag.get("soft_extra_indices", [])})
    extra_type_by_user.update({int(i): "ornament_extra" for i in diag.get("ornament_extra_indices", [])})
    for n, (ui, ri) in enumerate(zip(diag.get("u_idx", []), diag.get("r_idx", []))):
        pair = (int(ui), int(ri))
        match_offset_by_pair[pair] = float(diag.get("raw_timing_offsets", [])[n])
        match_centered_by_pair[pair] = float(diag.get("timing_offsets", [])[n])
        match_effective_timing_by_pair[pair] = float(diag.get("effective_timing_offsets", [])[n])
        match_timing_weight_by_pair[pair] = float(diag.get("timing_weight_scale", [])[n])
        match_phrase_by_pair[pair] = int(diag.get("phrase_ids", [])[n])
        match_corr_by_pair[pair] = float(diag.get("context_corrs", [])[n])
        match_spike_by_pair[pair] = int(diag.get("spike_flags", [])[n])
        match_hard_spike_by_pair[pair] = int(diag.get("hard_spike_flags", [])[n])
        match_spike_type_by_pair[pair] = int(diag.get("spike_type", [])[n])
        if n > 0 and n - 1 < len(diag.get("interval_errors", [])):
            match_interval_error_by_pair[pair] = float(diag.get("interval_errors", [])[n - 1])
            match_interval_valid_by_pair[pair] = int(diag.get("interval_valid_pairs", [])[n - 1])
        if n > 0 and n - 1 < len(diag.get("ltr_errors", [])):
            match_ltr_error_by_pair[pair] = float(diag.get("ltr_errors", [])[n - 1])
            match_ltr_valid_by_pair[pair] = int(diag.get("ltr_valid_pairs", [])[n - 1])
        match_onset_shift_by_pair[pair] = float(user_notes[int(ui)].get("onset_shift_ms", 0.0))
        match_feedback_by_pair[pair] = {
            "feedback_type": diag.get("feedback_type", [""])[n],
            "feedback_severity": diag.get("feedback_severity", [""])[n],
            "feedback_reason": diag.get("feedback_reason", [""])[n],
            "feedback_score": diag.get("feedback_score", [0.0])[n],
            "feedback_time_sec": diag.get("feedback_time_sec", [np.nan])[n],
            "feedback_start_sec": diag.get("feedback_start_sec", [np.nan])[n],
            "feedback_end_sec": diag.get("feedback_end_sec", [np.nan])[n],
            "rms_db": diag.get("rms_db", [np.nan])[n],
            "rms_delta_phrase_db": diag.get("rms_delta_phrase_db", [np.nan])[n],
            "pitch_confidence": diag.get("pitch_confidence", [np.nan])[n],
            "pitch_std": diag.get("pitch_std", [np.nan])[n],
            "high_note_zone": diag.get("high_note_zone", [0])[n],
            "neighbor_chroma_error": diag.get("neighbor_chroma_error", [np.nan])[n],
            "local_pitch_jump": diag.get("local_pitch_jump", [np.nan])[n],
            "ref_rms_delta_db": diag.get("ref_rms_delta_db", [np.nan])[n],
            "confidence_delta": diag.get("confidence_delta", [np.nan])[n],
            "pitch_std_delta": diag.get("pitch_std_delta", [np.nan])[n],
            "harmonic_ratio": diag.get("harmonic_ratio", [np.nan])[n],
            "harmonic_ratio_delta": diag.get("harmonic_ratio_delta", [np.nan])[n],
            "zero_crossing_rate": diag.get("zero_crossing_rate", [np.nan])[n],
            "zcr_delta": diag.get("zcr_delta", [np.nan])[n],
            "spectral_centroid": diag.get("spectral_centroid", [np.nan])[n],
            "centroid_delta": diag.get("centroid_delta", [np.nan])[n],
            "spectral_rolloff": diag.get("spectral_rolloff", [np.nan])[n],
            "rolloff_delta": diag.get("rolloff_delta", [np.nan])[n],
            "raw_pitch_height_delta": diag.get("raw_pitch_height_delta", [np.nan])[n],
            "range_baseline_delta": diag.get("range_baseline_delta", [np.nan])[n],
            "local_range_delta": diag.get("local_range_delta", [np.nan])[n],
            "range_drop_flag": diag.get("range_drop_flag", [0])[n],
            "range_drop_score": diag.get("range_drop_score", [0.0])[n],
        }

    fields = [
        "op",
        "user_note_index",
        "ref_note_index",
        "user_start_sec",
        "ref_start_sec",
        "timing_offset_ms",
        "user_onset_shift_ms",
        "phrase_centered_timing_offset_ms",
        "score_weighted_timing_offset_ms",
        "timing_weight_scale",
        "interval_error_ms",
        "interval_valid",
        "ltr_interval_error_ms",
        "ltr_interval_valid",
        "phrase_id",
        "context_corr",
        "timing_spike",
        "hard_timing_spike",
        "spike_type",
        "structure_type",
        "user_duration_sec",
        "ref_duration_sec",
        "duration_diff_ms",
        "user_pitch",
        "user_pitch_shifted",
        "ref_pitch",
        "chroma_error",
        "feedback_type",
        "feedback_severity",
        "feedback_time_sec",
        "feedback_start_sec",
        "feedback_end_sec",
        "feedback_reason",
        "feedback_score",
        "user_rms_db",
        "rms_delta_phrase_db",
        "pitch_confidence",
        "pitch_std",
        "high_note_zone",
        "neighbor_chroma_error",
        "local_pitch_jump",
        "ref_rms_delta_db",
        "confidence_delta",
        "pitch_std_delta",
        "harmonic_ratio",
        "harmonic_ratio_delta",
        "zero_crossing_rate",
        "zcr_delta",
        "spectral_centroid",
        "centroid_delta",
        "spectral_rolloff",
        "rolloff_delta",
        "raw_pitch_height_delta",
        "range_baseline_delta",
        "local_range_delta",
        "range_drop_flag",
        "range_drop_score",
    ]

    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for op, ui, ri in ops:
            row = {
                "op": op,
                "user_note_index": ui,
                "ref_note_index": ri,
                "user_start_sec": "",
                "ref_start_sec": "",
                "timing_offset_ms": "",
                "user_onset_shift_ms": "",
                "phrase_centered_timing_offset_ms": "",
                "score_weighted_timing_offset_ms": "",
                "timing_weight_scale": "",
                "interval_error_ms": "",
                "interval_valid": "",
                "ltr_interval_error_ms": "",
                "ltr_interval_valid": "",
                "phrase_id": "",
                "context_corr": "",
                "timing_spike": "",
                "hard_timing_spike": "",
                "spike_type": "",
                "structure_type": "",
                "user_duration_sec": "",
                "ref_duration_sec": "",
                "duration_diff_ms": "",
                "user_pitch": "",
                "user_pitch_shifted": "",
                "ref_pitch": "",
                "chroma_error": "",
                "feedback_type": "",
                "feedback_severity": "",
                "feedback_time_sec": "",
                "feedback_start_sec": "",
                "feedback_end_sec": "",
                "feedback_reason": "",
                "feedback_score": "",
                "user_rms_db": "",
                "rms_delta_phrase_db": "",
                "pitch_confidence": "",
                "pitch_std": "",
                "high_note_zone": "",
                "neighbor_chroma_error": "",
                "local_pitch_jump": "",
                "ref_rms_delta_db": "",
                "confidence_delta": "",
                "pitch_std_delta": "",
                "harmonic_ratio": "",
                "harmonic_ratio_delta": "",
                "zero_crossing_rate": "",
                "zcr_delta": "",
                "spectral_centroid": "",
                "centroid_delta": "",
                "spectral_rolloff": "",
                "rolloff_delta": "",
            }

            if ui is not None:
                row["user_start_sec"] = round(float(u_start[ui]), 3)
                row["user_duration_sec"] = round(float(u_dur[ui]), 3)
                row["user_pitch"] = round(float(u_pitch[ui]), 3)
                row["user_pitch_shifted"] = round(float(u_pitch[ui] + key_shift), 3)
            if ri is not None:
                row["ref_start_sec"] = round(float(r_start[ri]), 3)
                row["ref_duration_sec"] = round(float(r_dur[ri]), 3)
                row["ref_pitch"] = round(float(r_pitch[ri]), 3)
            if ui is not None and ri is not None:
                pair = (int(ui), int(ri))
                row["timing_offset_ms"] = round(match_offset_by_pair.get(pair, 0.0), 1)
                row["user_onset_shift_ms"] = round(match_onset_shift_by_pair.get(pair, 0.0), 1)
                row["phrase_centered_timing_offset_ms"] = round(match_centered_by_pair.get(pair, 0.0), 1)
                row["score_weighted_timing_offset_ms"] = round(match_effective_timing_by_pair.get(pair, 0.0), 1)
                row["timing_weight_scale"] = round(match_timing_weight_by_pair.get(pair, 1.0), 3)
                row["interval_error_ms"] = round(match_interval_error_by_pair.get(pair, 0.0), 1)
                row["interval_valid"] = match_interval_valid_by_pair.get(pair, "")
                ltr_error = match_ltr_error_by_pair.get(pair, "")
                row["ltr_interval_error_ms"] = "" if ltr_error == "" or not np.isfinite(ltr_error) else round(ltr_error, 1)
                row["ltr_interval_valid"] = match_ltr_valid_by_pair.get(pair, "")
                row["phrase_id"] = match_phrase_by_pair.get(pair, "")
                row["context_corr"] = round(match_corr_by_pair.get(pair, 0.0), 3)
                row["timing_spike"] = match_spike_by_pair.get(pair, 0)
                row["hard_timing_spike"] = match_hard_spike_by_pair.get(pair, 0)
                row["spike_type"] = match_spike_type_by_pair.get(pair, 0)
                row["structure_type"] = "matched"
                row["duration_diff_ms"] = round(float((u_dur[ui] - r_dur[ri]) * 1000), 1)
                row["chroma_error"] = round(float(_chroma_distance(u_pitch[ui] + key_shift, r_pitch[ri])), 3)
                feedback = match_feedback_by_pair.get(pair, {})
                row["feedback_type"] = feedback.get("feedback_type", "")
                row["feedback_severity"] = feedback.get("feedback_severity", "")
                row["feedback_time_sec"] = round(float(feedback.get("feedback_time_sec", np.nan)), 3)
                row["feedback_start_sec"] = round(float(feedback.get("feedback_start_sec", np.nan)), 3)
                row["feedback_end_sec"] = round(float(feedback.get("feedback_end_sec", np.nan)), 3)
                row["feedback_reason"] = feedback.get("feedback_reason", "")
                row["feedback_score"] = round(float(feedback.get("feedback_score", 0.0)), 3)
                row["user_rms_db"] = round(float(feedback.get("rms_db", np.nan)), 2)
                row["rms_delta_phrase_db"] = round(float(feedback.get("rms_delta_phrase_db", np.nan)), 2)
                row["pitch_confidence"] = round(float(feedback.get("pitch_confidence", np.nan)), 3)
                row["pitch_std"] = round(float(feedback.get("pitch_std", np.nan)), 3)
                row["high_note_zone"] = int(feedback.get("high_note_zone", 0))
                row["neighbor_chroma_error"] = round(float(feedback.get("neighbor_chroma_error", np.nan)), 3)
                row["local_pitch_jump"] = round(float(feedback.get("local_pitch_jump", np.nan)), 3)
                row["ref_rms_delta_db"] = round(float(feedback.get("ref_rms_delta_db", np.nan)), 2)
                row["confidence_delta"] = round(float(feedback.get("confidence_delta", np.nan)), 3)
                row["pitch_std_delta"] = round(float(feedback.get("pitch_std_delta", np.nan)), 3)
                row["harmonic_ratio"] = round(float(feedback.get("harmonic_ratio", np.nan)), 3)
                row["harmonic_ratio_delta"] = round(float(feedback.get("harmonic_ratio_delta", np.nan)), 3)
                row["zero_crossing_rate"] = round(float(feedback.get("zero_crossing_rate", np.nan)), 4)
                row["zcr_delta"] = round(float(feedback.get("zcr_delta", np.nan)), 4)
                row["spectral_centroid"] = round(float(feedback.get("spectral_centroid", np.nan)), 1)
                row["centroid_delta"] = round(float(feedback.get("centroid_delta", np.nan)), 1)
                row["spectral_rolloff"] = round(float(feedback.get("spectral_rolloff", np.nan)), 1)
                row["rolloff_delta"] = round(float(feedback.get("rolloff_delta", np.nan)), 1)
                row["raw_pitch_height_delta"] = round(float(feedback.get("raw_pitch_height_delta", np.nan)), 3)
                row["range_baseline_delta"] = round(float(feedback.get("range_baseline_delta", np.nan)), 3)
                row["local_range_delta"] = round(float(feedback.get("local_range_delta", np.nan)), 3)
                row["range_drop_flag"] = int(feedback.get("range_drop_flag", 0))
                row["range_drop_score"] = round(float(feedback.get("range_drop_score", 0.0)), 3)
            elif ri is not None:
                row["structure_type"] = missed_type_by_ref.get(int(ri), "hard_missed")
            elif ui is not None:
                row["structure_type"] = extra_type_by_user.get(int(ui), "hard_extra")

            writer.writerow(row)


def _json_number(value, digits=3):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(value):
        return None
    return round(value, digits)


def _safe_float_array(values, length=0, default=0.0):
    arr = np.asarray(values if values is not None else [], dtype=object).reshape(-1)
    out = np.full(max(len(arr), length), default, dtype=float)
    for i, value in enumerate(arr):
        try:
            if isinstance(value, str) and value.strip() == "":
                out[i] = default
            else:
                out[i] = float(value)
        except (TypeError, ValueError):
            out[i] = default
    return out[:length] if length else out


def _json_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _json_clean(value):
    if isinstance(value, dict):
        return {str(k): _json_clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_clean(v) for v in value]
    if isinstance(value, np.ndarray):
        return [_json_clean(v) for v in value.tolist()]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return _json_number(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, float):
        return _json_number(value)
    return value


def _top_feedback_events(user_notes, ref_notes, diag, limit=12):
    feedback_types = np.asarray(diag.get("feedback_type", []), dtype=object)
    if len(feedback_types) == 0:
        return []

    u_idx = np.asarray(diag.get("u_idx", []), dtype=int)
    r_idx = np.asarray(diag.get("r_idx", []), dtype=int)
    u_start, u_dur, u_pitch = _notes_arrays(user_notes)
    r_start, r_dur, r_pitch = _notes_arrays(ref_notes)
    ending_guard_start = _ending_guard_start_sec(u_start, u_dur)
    count = min(len(feedback_types), len(u_idx), len(r_idx))
    pitch_errors = _safe_float_array(diag.get("pitch_errors"), length=count)
    timing = _safe_float_array(diag.get("effective_timing_offsets"), length=count)
    severity = _safe_float_array(diag.get("feedback_severity"), length=count)
    score = _safe_float_array(diag.get("feedback_score"), length=count)
    reason = np.asarray(diag.get("feedback_reason", [""] * len(u_idx)), dtype=object)

    rows = []
    for i, label in enumerate(feedback_types[:count]):
        if not label:
            continue
        ui = int(u_idx[i])
        ri = int(r_idx[i])
        start = float(u_start[ui])
        end = start + float(u_dur[ui])
        if _is_protected_ending_voice_event(
            str(label),
            start,
            float(u_dur[ui]),
            pitch_errors[i],
            0.0,
            ending_guard_start,
        ):
            continue
        rows.append(
            {
                "type": str(label),
                "timeSec": _json_number(start, 2),
                "startSec": _json_number(start, 2),
                "endSec": _json_number(end, 2),
                "severity": _json_number(severity[i], 3),
                "score": _json_number(score[i], 3),
                "reason": str(reason[i]) if i < len(reason) else "",
                "pitchErrorSemitone": _json_number(pitch_errors[i], 3),
                "timingOffsetMs": _json_number(timing[i], 1),
                "userPitch": _json_number(u_pitch[ui], 3),
                "refPitch": _json_number(r_pitch[ri], 3),
            }
        )

    rows.sort(key=lambda item: (-(item["severity"] or 0.0), item["timeSec"] or 0.0))
    return rows[:limit]


def _range_drop_segments_json(diag):
    segments = []
    for seg in diag.get("range_drop_segments", []) or []:
        segments.append(
            {
                "startSec": _json_number(seg.get("start_sec"), 2),
                "endSec": _json_number(seg.get("end_sec"), 2),
                "durationSec": _json_number(seg.get("duration_sec"), 2),
                "noteCount": _json_int(seg.get("note_count")),
                "medianDropSemitone": _json_number(seg.get("median_drop_semitone"), 2),
                "maxDropSemitone": _json_number(seg.get("max_drop_semitone"), 2),
            }
        )
    return segments


def _chart_points(user_notes, ref_notes, diag, key_shift, max_points=260):
    u_idx = np.asarray(diag.get("u_idx", []), dtype=int)
    r_idx = np.asarray(diag.get("r_idx", []), dtype=int)
    if len(u_idx) == 0:
        return {"pitch": [], "rhythm": []}

    u_start, _, u_pitch = _notes_arrays(user_notes)
    r_start, _, r_pitch = _notes_arrays(ref_notes)
    displayed_user_pitch = _project_to_reference_register(u_pitch[u_idx] + key_shift, r_pitch[r_idx])
    timing = np.asarray(diag.get("effective_timing_offsets", np.zeros(len(u_idx))), dtype=float)
    raw_timing = np.asarray(diag.get("timing_offsets", np.zeros(len(u_idx))), dtype=float)
    pitch_error = np.asarray(diag.get("pitch_errors", np.zeros(len(u_idx))), dtype=float)

    if len(u_idx) > max_points:
        keep = np.linspace(0, len(u_idx) - 1, max_points).astype(int)
    else:
        keep = np.arange(len(u_idx), dtype=int)

    pitch_points = []
    rhythm_points = []
    for n in keep:
        ui = int(u_idx[n])
        ri = int(r_idx[n])
        pitch_points.append(
            {
                "index": int(n),
                "timeSec": _json_number(u_start[ui], 2),
                "userPitch": _json_number(displayed_user_pitch[n], 3),
                "refPitch": _json_number(r_pitch[ri], 3),
                "pitchErrorSemitone": _json_number(pitch_error[n], 3),
            }
        )
        rhythm_points.append(
            {
                "index": int(n),
                "timeSec": _json_number(u_start[ui], 2),
                "offsetMs": _json_number(timing[n], 1),
                "rawOffsetMs": _json_number(raw_timing[n], 1),
            }
        )

    return {"pitch": pitch_points, "rhythm": rhythm_points}


def _feedback_counts(diag):
    feedback_types = np.asarray(diag.get("feedback_type", []), dtype=object)
    counts = {}
    for label in feedback_types:
        if label:
            counts[str(label)] = counts.get(str(label), 0) + 1
    return counts


def _build_server_payload(
    audio_path,
    ref_npz_path,
    user_notes,
    ref_notes,
    pitch_score,
    rhythm_score,
    total_score,
    key_shift,
    diag,
    latency,
):
    key_display, octave = _display_shift(key_shift)
    charts = _chart_points(user_notes, ref_notes, diag, key_shift)
    feedback_events = _top_feedback_events(user_notes, ref_notes, diag)
    feedback_counts = _feedback_counts(diag)

    return {
        "version": "v27-server-json",
        "status": "ok",
        "input": {
            "audioPath": audio_path,
            "refPath": ref_npz_path,
            "mode": diag.get("analysis_mode", "normal"),
        },
        "scores": {
            "total": _json_number(total_score, 2),
            "pitch": _json_number(pitch_score, 2),
            "rhythm": _json_number(rhythm_score, 2),
        },
        "key": {
            "appliedShiftSemitone": _json_int(key_shift),
            "displayShiftSemitone": _json_int(key_display),
            "octaveShift": _json_int(octave),
        },
        "summary": {
            "userNotes": len(user_notes),
            "refNotes": len(ref_notes),
            "matched": _json_int(diag.get("matched")),
            "missed": {
                "total": _json_int(diag.get("missed")),
                "hard": _json_int(diag.get("hard_missed")),
                "soft": _json_int(diag.get("soft_missed")),
                "ornament": _json_int(diag.get("ornament_missed")),
            },
            "extra": {
                "total": _json_int(diag.get("extra")),
                "hard": _json_int(diag.get("hard_extra")),
                "soft": _json_int(diag.get("soft_extra")),
                "ornament": _json_int(diag.get("ornament_extra")),
            },
            "phrases": len(diag.get("phrase_medians", [])),
            "repair": {
                "accepted": _json_int(diag.get("repair_count")),
                "attempts": _json_int(diag.get("repair_attempts")),
                "anchorWindows": _json_int(diag.get("anchor_repair_windows")),
                "radiusWindows": _json_int(diag.get("radius_repair_windows")),
            },
            "karaokeCleanup": _json_clean(diag.get("karaoke_cleanup", {})),
        },
        "metrics": {
            "pitch": {
                "contextCorrMean": _json_number(diag.get("context_corr_mean"), 3),
                "contourScore": _json_number(diag.get("contour_score"), 2),
                "pitchBdgScore": _json_number(diag.get("pitch_bdg_score"), 2),
                "in100": _json_number(diag.get("in_100"), 2),
                "in200": _json_number(diag.get("in_200"), 2),
                "in300": _json_number(diag.get("in_300"), 2),
            },
            "rhythm": {
                "timingDecayScore": _json_number(diag.get("timing_decay_score"), 2),
                "rawTimingDecayScore": _json_number(diag.get("raw_timing_decay_score"), 2),
                "intervalScore": _json_number(diag.get("interval_score"), 2),
                "durationScore": _json_number(diag.get("duration_score"), 2),
                "recoveryScore": _json_number(diag.get("recovery_score"), 2),
                "timingMaeMs": _json_number(diag.get("timing_mae_ms"), 1),
                "over500Ratio": _json_number(diag.get("over_500"), 2),
                "late800Count": _json_int(diag.get("very_late_matches")),
                "lowContextLateCount": _json_int(diag.get("low_context_late_matches")),
            },
            "vocal": {
                "feedbackCounts": feedback_counts,
                "rangeDropCount": _json_int(diag.get("range_drop_count")),
                "rangeDropSegmentCount": _json_int(diag.get("range_drop_segment_count")),
                "rangeDropPenalty": _json_number(diag.get("range_drop_penalty"), 2),
                "rangeDropMaxSemitone": _json_number(diag.get("range_drop_max_semitone"), 2),
            },
        },
        "charts": charts,
        "events": {
            "feedback": feedback_events,
            "rangeDropSegments": _range_drop_segments_json(diag),
        },
        "feedbackSummary": {
            "scores": {
                "total": _json_number(total_score, 2),
                "pitch": _json_number(pitch_score, 2),
                "rhythm": _json_number(rhythm_score, 2),
            },
            "counts": feedback_counts,
            "topEvents": feedback_events[:6],
            "rangeDropSegments": _range_drop_segments_json(diag),
            "notes": {
                "matched": _json_int(diag.get("matched")),
                "missed": _json_int(diag.get("missed")),
                "extra": _json_int(diag.get("extra")),
            },
            "rhythm": {
                "timingMaeMs": _json_number(diag.get("timing_mae_ms"), 1),
                "over500Ratio": _json_number(diag.get("over_500"), 2),
            },
        },
        "latencySec": _json_number(latency, 2),
    }


def final_match_engine(audio_path, ref_npz_path, mode="normal", user_npz_path=None):
    start_time = time.time()
    try:
        if user_npz_path:
            duration = 0.0
        else:
            duration = librosa.get_duration(path=audio_path)
            if duration > MAX_DURATION_SEC:
                return {
                    "version": "v27-server-json",
                    "status": "error",
                    "error": {
                        "code": "audio_too_long",
                        "message": f"File too long: {duration:.1f}s",
                        "durationSec": _json_number(duration, 2),
                        "maxDurationSec": MAX_DURATION_SEC,
                    },
                }

        user_features = _load_ref_features(user_npz_path) if user_npz_path else extract_vocal_features(audio_path)
        if mode == "karaoke":
            user_features = _apply_karaoke_feature_cleanup(user_features)
        ref_features = _load_ref_features(ref_npz_path)
        user_notes = _extract_notes(user_features)
        ref_notes = _extract_notes(ref_features)

        if len(user_notes) < 3 or len(ref_notes) < 3:
            return {
                "version": "v27-server-json",
                "status": "error",
                "error": {
                    "code": "not_enough_notes",
                    "message": f"Not enough notes: user={len(user_notes)} ref={len(ref_notes)}",
                    "userNotes": len(user_notes),
                    "refNotes": len(ref_notes),
                },
            }

        ops = _align_sequence(user_notes, ref_notes)
        ops, repair_diag = _repair_match_error_spikes(user_notes, ref_notes, ops)
        pitch_score, rhythm_score, total_score, key_shift, diag = _score_alignment(user_notes, ref_notes, ops, mode=mode)
        diag["analysis_mode"] = mode
        diag["karaoke_cleanup"] = user_features.get("karaoke_cleanup", {})
        diag.update(repair_diag)
        diag.update(_classify_vocal_feedback(user_notes, ref_notes, diag))
        latency = round(time.time() - start_time, 2)

        logging.info(
            "Match analysis done - total=%.2f pitch=%.2f rhythm=%.2f matched=%d missed=%d extra=%d mode=%s time=%.2fs",
            total_score,
            pitch_score,
            rhythm_score,
            diag.get("matched", 0),
            diag.get("missed", 0),
            diag.get("extra", 0),
            mode,
            latency,
        )

        return _build_server_payload(
            user_npz_path or audio_path,
            ref_npz_path,
            user_notes,
            ref_notes,
            pitch_score,
            rhythm_score,
            total_score,
            key_shift,
            diag,
            latency,
        )

    except Exception as exc:
        logging.error("Match Analysis Error: %s", exc, exc_info=True)
        return {
            "version": "v27-server-json",
            "status": "error",
            "error": {
                "code": "analysis_error",
                "message": str(exc),
            },
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio")
    parser.add_argument("--user-npz")
    parser.add_argument("--ref", required=True)
    parser.add_argument("--mode", choices=["normal", "karaoke", "demo"], default="normal")
    parser.add_argument("--output-json")
    args = parser.parse_args()
    if not args.audio and not args.user_npz:
        parser.error("one of --audio or --user-npz is required")

    result = final_match_engine(
        args.audio,
        args.ref,
        mode=args.mode,
        user_npz_path=args.user_npz,
    )
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output_json:
        with open(args.output_json, "w", encoding="utf-8") as f:
            f.write(text)
            f.write("\n")
    print(text)


if __name__ == "__main__":
    main()
