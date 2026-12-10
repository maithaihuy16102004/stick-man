"""Generate a deterministic, original documentary music bed.

The bed is deliberately restrained and contains no sampled or downloaded
music.  Every generated file receives episode-local provenance.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import uuid
import wave
from pathlib import Path

import numpy as np


RATE = 48_000
BGM_GENERATOR_VERSION = 2


def _fast_moving_average(x: np.ndarray, window: int = 900) -> np.ndarray:
    """Compute an O(N) centered moving average matching fixed-window smoothing."""
    n = len(x)
    if n == 0 or window <= 1:
        return x.astype(np.float32, copy=False)
    half_left = (window - 1) // 2
    half_right = window // 2
    padded = np.pad(x.astype(np.float64), (half_left + 1, half_right), mode="constant")
    csum = np.cumsum(padded)
    return ((csum[window:] - csum[:-window]) / float(window)).astype(np.float32)


def _write(path: Path, samples: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.asarray(samples, dtype=np.float32)
    peak = float(np.max(np.abs(arr))) if arr.size else 0.0
    if peak > .92:
        arr = arr * (.92 / peak)
    if arr.ndim == 1:
        stereo = np.column_stack((arr, arr))
    elif arr.shape[0] == 2 and arr.shape[1] != 2:
        stereo = arr.T
    else:
        stereo = arr[:, :2]
    tmp = path.with_name(f".{path.stem}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with wave.open(str(tmp), "wb") as sink:
            sink.setnchannels(2)
            sink.setsampwidth(2)
            sink.setframerate(RATE)
            sink.writeframes(np.int16(np.clip(stereo, -1, 1) * 32767).tobytes())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def generate_documentary_bed(episode: Path, duration: float) -> dict:
    seed = int(hashlib.sha256(episode.name.encode("utf-8")).hexdigest()[:8], 16)
    target = episode / "audio" / "bgm_documentary_original.wav"
    report = episode / "reports" / "bgm_provenance.json"
    if target.is_file() and target.stat().st_size > 44 and report.is_file():
        try:
            prev = json.loads(report.read_text(encoding="utf-8"))
            if (
                prev.get("generator_version") == BGM_GENERATOR_VERSION
                and prev.get("seed") == seed
                and prev.get("sample_rate") == RATE
                and abs(float(prev.get("duration_seconds", -1.0)) - float(duration)) < 0.05
            ):
                return prev
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass

    rng = np.random.default_rng(seed)
    count = max(1, round(duration * RATE))
    audio = np.zeros((count, 2), np.float32)
    chords = ((110.0, 146.83, 164.81), (98.0, 130.81, 164.81),
              (87.31, 116.54, 146.83), (98.0, 123.47, 164.81))
    bar = 4.0
    for index, start_sec in enumerate(np.arange(0.0, duration, bar)):
        start = round(start_sec * RATE)
        length = min(count - start, round(bar * RATE))
        t = np.arange(length, dtype=np.float32) / RATE
        chord = chords[index % len(chords)]
        phase = rng.uniform(0, math.tau, len(chord))
        # Centered sub-bass pulse (<120 Hz mono-safe) + warm asymmetrically detuned stereo harmonic pads.
        root_sub = np.sin(2 * np.pi * (chord[0] * 0.5) * t) * np.exp(-3.4 * (t % 2.0))
        act_u = (start_sec + t) / max(1.0, float(duration))
        tick_env = np.where((act_u > 0.20) & (act_u < 0.85), np.exp(-9.0 * (t % 0.5)), 0.0)
        pulse_mid = np.sin(2 * np.pi * (chord[1] * 2.0) * t) * tick_env * 0.008
        # Gentle marimba overtone pulse below 1.6 kHz during exploration/mechanism acts (avoids 2-3.4 kHz voice pocket).
        marimba_env = np.where((act_u >= 0.18) & (act_u <= 0.86), np.exp(-12.5 * ((t + 0.25) % 0.5)), 0.0)
        marimba_pulse = (
            np.sin(2 * np.pi * (chord[2] * 4.0) * t) * 0.72
            + np.sin(2 * np.pi * (chord[2] * 6.0) * t) * 0.28
        ) * marimba_env * 0.0065
        fade = np.sin(np.pi * np.clip(t / bar, 0, 1)) ** 2
        pad_l = np.zeros(length, np.float32)
        pad_r = np.zeros(length, np.float32)
        for n, freq in enumerate(chord):
            harm_l = (
                np.sin(2 * np.pi * freq * t + phase[n])
                + 0.22 * np.sin(2 * np.pi * (freq * 2.0 - 0.28) * t + phase[n])
            )
            harm_r = (
                np.sin(2 * np.pi * (freq + 0.24) * t + phase[n] + 0.35)
                + 0.22 * np.sin(2 * np.pi * (freq * 2.0 + 0.28) * t + phase[n])
            )
            pan_w = 0.65 if n == 0 else (1.05 if n == 1 else 0.80)
            pad_l += harm_l * pan_w
            pad_r += harm_r * (2.0 * 0.85 - pan_w if n > 0 else pan_w)
        swell = .021 * (.34 + .66 * fade) * (1.0 + 0.22 * np.clip((act_u - 0.65) / 0.35, 0.0, 1.0))
        audio[start:start + length, 0] += swell * pad_l + .013 * root_sub + pulse_mid + marimba_pulse * 0.85
        audio[start:start + length, 1] += swell * pad_r + .013 * root_sub - pulse_mid * 0.7 + marimba_pulse * 1.15
    tex_l = _fast_moving_average(rng.normal(0, 1, count).astype(np.float32), 900)
    tex_r = _fast_moving_average(rng.normal(0, 1, count).astype(np.float32), 900)
    audio[:, 0] += .0035 * tex_l
    audio[:, 1] += .0035 * tex_r
    fade_samples = min(count // 2, round(.8 * RATE))
    if fade_samples:
        fade_in = np.linspace(0, 1, fade_samples, dtype=np.float32)[:, None]
        fade_out = np.linspace(1, 0, fade_samples, dtype=np.float32)[:, None]
        audio[:fade_samples] *= fade_in
        audio[-fade_samples:] *= fade_out
    _write(target, audio)
    record = {
        "schema": "vebay.original-bgm.v1",
        "path": target.relative_to(episode).as_posix(),
        "generator": "engine.original_bgm.generate_documentary_bed",
        "generator_version": BGM_GENERATOR_VERSION,
        "license": "ORIGINAL",
        "seed": seed,
        "duration_seconds": duration,
        "sample_rate": RATE,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    }
    report.parent.mkdir(parents=True, exist_ok=True)
    tmp_rep = report.with_name(f".{report.stem}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp_rep.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_rep, report)
    finally:
        tmp_rep.unlink(missing_ok=True)
    return record
