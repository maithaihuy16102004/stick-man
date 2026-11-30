"""Generate a deterministic, original documentary music bed.

The bed is deliberately restrained and contains no sampled or downloaded
music.  Every generated file receives episode-local provenance.
"""
from __future__ import annotations

import hashlib
import json
import math
import wave
from pathlib import Path

import numpy as np


RATE = 48_000


def _write(path: Path, mono: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(mono))) if mono.size else 0.0
    if peak > .92:
        mono = mono * (.92 / peak)
    stereo = np.column_stack((mono, mono))
    with wave.open(str(path), "wb") as sink:
        sink.setnchannels(2)
        sink.setsampwidth(2)
        sink.setframerate(RATE)
        sink.writeframes(np.int16(np.clip(stereo, -1, 1) * 32767).tobytes())


def generate_documentary_bed(episode: Path, duration: float) -> dict:
    seed = int(hashlib.sha256(episode.name.encode("utf-8")).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    count = max(1, round(duration * RATE))
    audio = np.zeros(count, np.float32)
    chords = ((110.0, 146.83, 164.81), (98.0, 130.81, 164.81),
              (87.31, 116.54, 146.83), (98.0, 123.47, 164.81))
    bar = 4.0
    for index, start_sec in enumerate(np.arange(0.0, duration, bar)):
        start = round(start_sec * RATE)
        length = min(count - start, round(bar * RATE))
        t = np.arange(length, dtype=np.float32) / RATE
        chord = chords[index % len(chords)]
        phase = rng.uniform(0, math.tau, len(chord))
        pad = sum(np.sin(2 * np.pi * frequency * t + phase[n])
                  for n, frequency in enumerate(chord))
        fade = np.sin(np.pi * np.clip(t / bar, 0, 1)) ** 2
        audio[start:start + length] += .025 * pad * (.32 + .68 * fade)
        pulse = np.sin(2 * np.pi * (chord[0] / 2) * t) * np.exp(-3.8 * (t % 2.0))
        audio[start:start + length] += .012 * pulse
    texture = rng.normal(0, 1, count).astype(np.float32)
    texture = np.convolve(texture, np.ones(900, np.float32) / 900, mode="same")
    audio += .004 * texture
    fade_samples = min(count // 2, round(.8 * RATE))
    if fade_samples:
        audio[:fade_samples] *= np.linspace(0, 1, fade_samples)
        audio[-fade_samples:] *= np.linspace(1, 0, fade_samples)
    target = episode / "audio" / "bgm_documentary_original.wav"
    _write(target, audio)
    record = {
        "schema": "vebay.original-bgm.v1",
        "path": target.relative_to(episode).as_posix(),
        "generator": "engine.original_bgm.generate_documentary_bed",
        "license": "ORIGINAL",
        "seed": seed,
        "duration_seconds": duration,
        "sample_rate": RATE,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    }
    report = episode / "reports" / "bgm_provenance.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record
