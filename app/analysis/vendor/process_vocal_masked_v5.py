import argparse
import os
import random
import shutil
import subprocess
import time

import librosa
import numpy as np
import pesto
import torch
from scipy.signal import savgol_filter


SR = 16000
CHUNK_SEC = 30
FRAME_HZ = 100
CONF_TH = 0.35
MIN_FALLBACK_CONF = 0.12
MIN_VOCAL_RUN_SEC = 0.15
MAX_GAP_FILL_SEC = 0.10
SPECTRAL_FRAME_LENGTH = 2048
SPECTRAL_HOP_LENGTH = 512


def _to_numpy(value):
    if hasattr(value, "detach"):
        return value.detach().cpu().numpy()
    if hasattr(value, "cpu"):
        return value.cpu().numpy()
    return np.asarray(value)


def _hz_to_midi(pitch_hz):
    with np.errstate(divide="ignore", invalid="ignore"):
        return 12 * np.log2(np.where(pitch_hz > 0, pitch_hz, np.nan) / 440.0) + 69


def _remove_short_true_runs(mask, min_len):
    mask = mask.copy()
    idx = np.where(mask)[0]
    if len(idx) == 0:
        return mask

    splits = np.where(np.diff(idx) > 1)[0] + 1
    for run in np.split(idx, splits):
        if len(run) < min_len:
            mask[run] = False
    return mask


def _fill_short_false_gaps(mask, max_len):
    mask = mask.copy()
    invalid = np.where(~mask)[0]
    if len(invalid) == 0:
        return mask

    splits = np.where(np.diff(invalid) > 1)[0] + 1
    for gap in np.split(invalid, splits):
        if len(gap) == 0 or len(gap) > max_len:
            continue
        left_ok = gap[0] > 0 and mask[gap[0] - 1]
        right_ok = gap[-1] < len(mask) - 1 and mask[gap[-1] + 1]
        if left_ok and right_ok:
            mask[gap] = True
    return mask


def _smooth_valid_runs(values, valid_mask, window_length=11, polyorder=3):
    out = values.copy()
    idx = np.where(valid_mask & np.isfinite(out))[0]
    if len(idx) < window_length:
        return out

    splits = np.where(np.diff(idx) > 1)[0] + 1
    for run in np.split(idx, splits):
        if len(run) <= polyorder:
            continue

        wl = min(window_length, len(run))
        if wl % 2 == 0:
            wl -= 1
        if wl <= polyorder:
            continue

        out[run] = savgol_filter(out[run], window_length=wl, polyorder=polyorder)

    return out


def _interp_on_times(source_times, source_values, target_times, fill_value=0.0):
    if len(source_times) == 0:
        return np.full_like(target_times, fill_value, dtype=float)
    return np.interp(target_times, source_times, source_values, left=fill_value, right=fill_value)


def _pesto_times_to_seconds(times):
    times = np.asarray(times, dtype=float).reshape(-1)
    if len(times) > 1 and float(np.nanmedian(np.diff(times))) > 1.0:
        return times / 1000.0
    return times


def _keep_strictly_increasing_times(times):
    if len(times) <= 1:
        return np.ones(len(times), dtype=bool)
    return np.r_[True, np.diff(times) > 0]


def _make_vocal_mask(pitch_series, pitch_confidence, rms_series):
    finite_pitch = np.isfinite(pitch_series) & (pitch_series >= 36) & (pitch_series <= 88)

    if np.nanmax(rms_series) > 0:
        rms_norm = rms_series / np.nanmax(rms_series)
    else:
        rms_norm = np.zeros_like(rms_series)

    positive_rms = rms_norm[rms_norm > 0]
    if len(positive_rms):
        rms_floor = float(np.nanpercentile(positive_rms, 10))
    else:
        rms_floor = 0.0
    energy_mask = rms_norm >= rms_floor

    strict_mask = finite_pitch & (pitch_confidence >= CONF_TH)

    if np.mean(strict_mask) > 0:
        selected = strict_mask
        conf_used = CONF_TH
        mode = "strict_conf_only"
    else:
        active_conf = pitch_confidence[finite_pitch]
        if len(active_conf) == 0:
            selected = finite_pitch & (pitch_confidence >= MIN_FALLBACK_CONF)
            conf_used = MIN_FALLBACK_CONF
            mode = "fallback_no_finite_pitch"
        else:
            adaptive_conf = max(MIN_FALLBACK_CONF, float(np.nanpercentile(active_conf, 35)))
            selected = finite_pitch & (pitch_confidence >= adaptive_conf)
            conf_used = adaptive_conf
            mode = "adaptive_conf_only"

    min_run = max(1, int(round(MIN_VOCAL_RUN_SEC * FRAME_HZ)))
    max_gap = max(1, int(round(MAX_GAP_FILL_SEC * FRAME_HZ)))
    selected = _remove_short_true_runs(selected, min_run)
    selected = _fill_short_false_gaps(selected, max_gap)

    diagnostics = {
        "mode": mode,
        "conf_used": conf_used,
        "rms_floor": rms_floor,
        "finite_pitch_ratio": float(np.mean(finite_pitch) * 100),
        "energy_ratio": float(np.mean(energy_mask) * 100),
        "conf_p50": float(np.nanpercentile(pitch_confidence, 50)),
        "conf_p75": float(np.nanpercentile(pitch_confidence, 75)),
        "conf_p90": float(np.nanpercentile(pitch_confidence, 90)),
    }
    return selected, diagnostics


def _feature_times(values, sr, hop_length=SPECTRAL_HOP_LENGTH):
    return librosa.frames_to_time(np.arange(len(values)), sr=sr, hop_length=hop_length)


def _rms_feature(y, frame_length=SPECTRAL_FRAME_LENGTH, hop_length=SPECTRAL_HOP_LENGTH):
    return librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)[0]


def _extract_voice_quality_features(y, y_harmonic, y_percussive, sr, pitch_times):
    rms = _rms_feature(y_harmonic)
    rms_times = _feature_times(rms, sr)
    rms_series = _interp_on_times(rms_times, rms, pitch_times)

    onset_raw = librosa.onset.onset_strength(y=y_harmonic, sr=sr, hop_length=SPECTRAL_HOP_LENGTH)
    onset_times = _feature_times(onset_raw, sr)
    onset_series = _interp_on_times(onset_times, onset_raw, pitch_times)

    centroid = librosa.feature.spectral_centroid(
        y=y,
        sr=sr,
        n_fft=SPECTRAL_FRAME_LENGTH,
        hop_length=SPECTRAL_HOP_LENGTH,
    )[0]
    centroid_series = _interp_on_times(_feature_times(centroid, sr), centroid, pitch_times)

    rolloff = librosa.feature.spectral_rolloff(
        y=y,
        sr=sr,
        n_fft=SPECTRAL_FRAME_LENGTH,
        hop_length=SPECTRAL_HOP_LENGTH,
        roll_percent=0.85,
    )[0]
    rolloff_series = _interp_on_times(_feature_times(rolloff, sr), rolloff, pitch_times)

    zcr = librosa.feature.zero_crossing_rate(
        y,
        frame_length=SPECTRAL_FRAME_LENGTH,
        hop_length=SPECTRAL_HOP_LENGTH,
    )[0]
    zcr_series = _interp_on_times(_feature_times(zcr, sr), zcr, pitch_times)

    harmonic_rms = _rms_feature(y_harmonic)
    percussive_rms = _rms_feature(y_percussive)
    min_len = min(len(harmonic_rms), len(percussive_rms))
    harmonic_ratio = np.zeros(min_len, dtype=float)
    if min_len:
        harmonic_rms = harmonic_rms[:min_len]
        percussive_rms = percussive_rms[:min_len]
        harmonic_ratio = harmonic_rms / np.maximum(harmonic_rms + percussive_rms, 1e-8)
    harmonic_ratio_series = _interp_on_times(_feature_times(harmonic_ratio, sr), harmonic_ratio, pitch_times)

    return {
        "rms_series": rms_series,
        "onset_series": onset_series,
        "spectral_centroid_series": centroid_series,
        "spectral_rolloff_series": rolloff_series,
        "zero_crossing_rate_series": zcr_series,
        "harmonic_ratio_series": harmonic_ratio_series,
    }


def extract_vocal_features(audio_path):
    y, sr = librosa.load(audio_path, sr=SR, mono=True)
    if len(y) == 0:
        raise ValueError("Empty audio file.")

    y_harmonic, y_percussive = librosa.effects.hpss(y)
    chunk_samples = CHUNK_SEC * sr
    all_times = []
    all_pitch_hz = []
    all_conf = []

    for start in range(0, len(y_harmonic), chunk_samples):
        chunk = y_harmonic[start : start + chunk_samples]
        if len(chunk) < sr:
            continue

        tensor = torch.from_numpy(chunk).float()
        times, pitches, confidence, _ = pesto.predict(tensor, sr)
        chunk_times = _pesto_times_to_seconds(_to_numpy(times))
        all_times.append(chunk_times + (start / sr))
        all_pitch_hz.append(_to_numpy(pitches).reshape(-1))
        all_conf.append(_to_numpy(confidence).reshape(-1))

    if not all_pitch_hz:
        raise ValueError("No chunk was long enough for pitch analysis.")

    pitch_times = np.concatenate(all_times)
    pitch_hz = np.concatenate(all_pitch_hz)
    pitch_confidence = np.concatenate(all_conf)

    keep = _keep_strictly_increasing_times(pitch_times)
    pitch_times = pitch_times[keep]
    pitch_hz = pitch_hz[keep]
    pitch_confidence = pitch_confidence[keep]

    pitch_series = _hz_to_midi(pitch_hz)

    quality_features = _extract_voice_quality_features(y, y_harmonic, y_percussive, sr, pitch_times)
    rms_series = quality_features["rms_series"]

    valid_mask, diagnostics = _make_vocal_mask(pitch_series, pitch_confidence, rms_series)
    pitch_series[~valid_mask] = np.nan
    pitch_series = _smooth_valid_runs(pitch_series, valid_mask)

    return {
        "pitch_series": pitch_series,
        "pitch_times": pitch_times,
        "pitch_confidence": pitch_confidence,
        "valid_mask": valid_mask.astype(np.uint8),
        **quality_features,
        "sample_rate": np.array(sr),
        "frame_hz": np.array(FRAME_HZ),
        "feature_schema_version": np.array("v6_voice_quality"),
        "mask_mode": np.array(diagnostics["mode"]),
        "mask_conf_used": np.array(diagnostics["conf_used"]),
        "mask_rms_floor": np.array(diagnostics["rms_floor"]),
        "finite_pitch_ratio": np.array(diagnostics["finite_pitch_ratio"]),
        "energy_ratio": np.array(diagnostics["energy_ratio"]),
        "conf_p50": np.array(diagnostics["conf_p50"]),
        "conf_p75": np.array(diagnostics["conf_p75"]),
        "conf_p90": np.array(diagnostics["conf_p90"]),
    }


def save_vocal_features(audio_path, output_path, source_url=""):
    features = extract_vocal_features(audio_path)
    output_path = os.path.splitext(output_path)[0] + ".npz"

    np.savez_compressed(output_path, **features, source_url=np.array(source_url))

    valid_ratio = float(np.mean(features["valid_mask"]) * 100)
    print(f"saved: {output_path}")
    print(f"frames: {len(features['pitch_series'])}, valid vocal frames: {valid_ratio:.1f}%")
    print(
        "mask diagnostics: "
        f"mode={features['mask_mode']}, "
        f"conf_used={float(features['mask_conf_used']):.3f}, "
        f"conf_p50={float(features['conf_p50']):.3f}, "
        f"conf_p75={float(features['conf_p75']):.3f}, "
        f"conf_p90={float(features['conf_p90']):.3f}, "
        f"finite_pitch={float(features['finite_pitch_ratio']):.1f}%, "
        f"energy={float(features['energy_ratio']):.1f}%"
    )
    return output_path


def auto_pipeline(song_list_file):
    from spleeter.separator import Separator

    db_dir = "vocal_db"
    feature_dir = "vocal_features"
    temp_dir = "temp_download"

    for directory in [db_dir, feature_dir, temp_dir]:
        os.makedirs(directory, exist_ok=True)

    separator = Separator("spleeter:2stems")

    with open(song_list_file, "r", encoding="utf-8") as f:
        lines = f.readlines()

    for line in lines:
        if "|" not in line:
            continue

        song_title, url = [x.strip() for x in line.split("|", 1)]
        clean_url = url.split("&list=")[0].split("?list=")[0]
        final_vocal_path = os.path.join(db_dir, f"{song_title}_vocal.wav")
        feature_path = os.path.join(feature_dir, f"{song_title}.npz")
        audio_file = os.path.join(temp_dir, f"{song_title}.wav")

        if os.path.exists(final_vocal_path) and os.path.exists(feature_path):
            print(f"skip: {song_title}")
            continue

        print(f"processing: {song_title}")

        try:
            subprocess.run(
                [
                    "yt-dlp",
                    "-x",
                    "--audio-format",
                    "wav",
                    "--no-playlist",
                    "--extractor-args",
                    "youtube:player_client=android_vr,web",
                    "--force-overwrites",
                    "-o",
                    audio_file,
                    clean_url,
                ],
                check=True,
            )

            separator.separate_to_file(audio_file, temp_dir)
            spleeter_out = os.path.join(temp_dir, song_title, "vocals.wav")

            if os.path.exists(spleeter_out):
                os.replace(spleeter_out, final_vocal_path)
                save_vocal_features(final_vocal_path, feature_path, url)

            shutil.rmtree(os.path.join(temp_dir, song_title), ignore_errors=True)
            if os.path.exists(audio_file):
                os.remove(audio_file)
            time.sleep(random.uniform(2, 5))

        except Exception as exc:
            print(f"failed: {song_title} / {exc}")
            with open("error_log.txt", "a", encoding="utf-8") as err:
                err.write(f"{song_title}: {exc}\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio")
    parser.add_argument("--out")
    parser.add_argument("--songs")
    parser.add_argument("--source-url", default="")
    args = parser.parse_args()

    if args.audio:
        if not args.out:
            raise SystemExit("--out is required with --audio")
        save_vocal_features(args.audio, args.out, args.source_url)
        return

    if args.songs:
        auto_pipeline(args.songs)
        return

    raise SystemExit("Use --audio/--out for one file, or --songs for the pipeline.")


if __name__ == "__main__":
    main()
