"""Synthesize reference-grade SFX WAV library and sync cues to edit-plan events."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import uuid
import wave
from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal


SAMPLE_RATE = 48000
SFX_SYNTH_VERSION = 8
ROOT = Path(__file__).resolve().parents[1]


def _bandpass(audio: np.ndarray, low_hz: float, high_hz: float) -> np.ndarray:
    nyq = SAMPLE_RATE * 0.5
    low = max(20.0, min(low_hz, nyq - 200.0)) / nyq
    high = max(low + 0.01, min(high_hz / nyq, 0.96))
    sos = signal.butter(4, [low, high], btype="bandpass", output="sos")
    return signal.sosfilt(sos, audio)


def _lowpass(audio: np.ndarray, cutoff_hz: float) -> np.ndarray:
    nyq = SAMPLE_RATE * 0.5
    sos = signal.butter(4, min(cutoff_hz / nyq, 0.96), btype="lowpass", output="sos")
    return signal.sosfilt(sos, audio)


def _highpass(audio: np.ndarray, cutoff_hz: float) -> np.ndarray:
    nyq = SAMPLE_RATE * 0.5
    sos = signal.butter(3, max(20.0 / nyq, min(cutoff_hz / nyq, 0.9)), btype="highpass", output="sos")
    return signal.sosfilt(sos, audio)


def _normalize_peak(audio: np.ndarray, peak: float = 0.88) -> np.ndarray:
    max_val = float(np.max(np.abs(audio))) if audio.size else 0.0
    if max_val <= 1e-9:
        return audio
    return audio / max_val * peak


def _stereo(mono: np.ndarray, pan_start: float = 0.0, pan_end: float = 0.0) -> np.ndarray:
    x = np.asarray(mono, dtype=np.float64)
    pans = np.linspace(pan_start, pan_end, len(x))
    theta = (np.clip(pans, -1.0, 1.0) + 1.0) * (math.pi / 4.0)
    return np.stack([x * np.cos(theta), x * np.sin(theta)], axis=0) * math.sqrt(2.0)


def _write_wav16(path: Path, stereo: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(stereo, -1.0, 1.0)
    interleaved = np.empty((clipped.shape[1] * 2,), dtype=np.int16)
    interleaved[0::2] = np.round(clipped[0] * 32767.0).astype(np.int16)
    interleaved[1::2] = np.round(clipped[1] * 32767.0).astype(np.int16)
    tmp = path.with_name(f".{path.stem}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with wave.open(str(tmp), "wb") as handle:
            handle.setnchannels(2)
            handle.setsampwidth(2)
            handle.setframerate(SAMPLE_RATE)
            handle.writeframes(interleaved.tobytes())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _notch_voice_pocket(audio: np.ndarray, center_hz: float = 2400.0, q: float = 1.6) -> np.ndarray:
    """Attenuate the 2.0–3.2 kHz Vietnamese speech presence pocket in broadband beds/whooshes."""
    nyq = SAMPLE_RATE * 0.5
    b, a = signal.iirnotch(min(center_hz / nyq, 0.92), Q=q)
    return signal.lfilter(b, a, audio)


def _synth_whoosh(seed: int = 201) -> np.ndarray:
    duration = 0.42
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(len(t))
    air = _notch_voice_pocket(_bandpass(noise, 220.0, 4600.0))
    warmth = _lowpass(noise, 460.0) * 0.50
    env = (np.sin(math.pi * np.clip(t / duration, 0.0, 1.0)) ** 1.35) * np.exp(-1.05 * t)
    sweep = np.sin(2.0 * math.pi * (105.0 * t + 590.0 * t * t)) * 0.28
    base = _normalize_peak((air * 0.70 + warmth + sweep) * env, 0.88)
    st = _stereo(base, -0.75, 0.75)
    # Subtle 7ms L/R Haas decorrelation on upper air without phase cancellation on low end.
    shift = round(0.007 * SAMPLE_RATE)
    st[1, shift:] = 0.72 * st[1, shift:] + 0.28 * _highpass(base[:-shift], 450.0)
    return st


def _synth_pop(seed: int = 202) -> np.ndarray:
    duration = 0.14
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    freq = 920.0 * np.exp(-t / 0.024) + 220.0
    phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
    body = np.tanh((np.sin(phase) + 0.30 * np.sin(phase * 1.5)) * 1.2) * np.exp(-t / 0.028)
    rng = np.random.default_rng(seed)
    click = _highpass(rng.standard_normal(len(t)), 2800.0) * np.exp(-t / 0.0085) * 0.45
    attack = np.minimum(1.0, t / 0.0018)
    return _stereo(_normalize_peak((body + click) * attack, 0.89), -0.10, 0.10)


def _synth_tick(seed: int = 203) -> np.ndarray:
    duration = 0.075
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    tone = (np.sin(2.0 * math.pi * 1650.0 * t) * 0.65
            + np.sin(2.0 * math.pi * 3900.0 * t) * 0.48) * np.exp(-t / 0.010)
    rng = np.random.default_rng(seed)
    snap = _highpass(rng.standard_normal(len(t)), 3600.0) * np.exp(-t / 0.005) * 0.36
    attack = np.minimum(1.0, t / 0.001)
    return _stereo(_normalize_peak((tone + snap) * attack, 0.86), -0.14, 0.14)


def _synth_bass_drop(seed: int = 204) -> np.ndarray:
    duration = 0.65
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    freq = 132.0 * np.exp(-t / 0.12) + 38.0
    phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
    sub = np.tanh((np.sin(phase) + 0.28 * np.sin(phase * 2.0) * np.exp(-t / 0.10)) * 1.35) * np.exp(-t / 0.28)
    rng = np.random.default_rng(seed)
    punch = _notch_voice_pocket(_bandpass(rng.standard_normal(len(t)), 750.0, 4200.0)) * np.exp(-t / 0.015) * 0.54
    attack = np.minimum(1.0, t / 0.002)
    base = _normalize_peak((sub * 0.95 + punch) * attack, 0.92)
    st = _stereo(base, 0.0, 0.0)
    # Keep sub-bass mono-centered; apply subtle 6ms Haas stereo width to upper punch (>280 Hz)
    upper = _highpass(base, 280.0)
    shift = round(0.006 * SAMPLE_RATE)
    st[1, shift:] = st[1, shift:] + 0.30 * upper[:-shift] - 0.15 * upper[shift:]
    st[0, shift:] = st[0, shift:] - 0.15 * upper[:-shift] + 0.15 * upper[shift:]
    return st


def _synth_riser(seed: int = 205) -> np.ndarray:
    duration = 0.92
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    air = _notch_voice_pocket(_bandpass(rng.standard_normal(len(t)), 340.0, 6800.0))
    phase = 2.0 * math.pi * (120.0 * t + 560.0 * (t ** 2) / duration)
    shimmer = np.sin(phase * 2.0) * 0.22
    swell = (0.14 + 0.86 * (t / duration) ** 1.7) * np.minimum(1.0, (duration - t) / 0.03)
    return _stereo(_normalize_peak((air * 0.56 + np.sin(phase) * 0.44 + shimmer) * swell, 0.86), -0.35, 0.35)


def _synth_hit(seed: int = 206) -> np.ndarray:
    duration = 0.32
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    freq = 160.0 * np.exp(-t / 0.055) + 46.0
    thump = np.tanh(np.sin(2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE) * 1.35) * np.exp(-t / 0.115)
    rng = np.random.default_rng(seed)
    snap = _notch_voice_pocket(_bandpass(rng.standard_normal(len(t)), 1200.0, 6200.0)) * np.exp(-t / 0.024) * 0.62
    attack = np.minimum(1.0, t / 0.0015)
    base = _normalize_peak((thump + snap) * attack, 0.90)
    st = _stereo(base, -0.18, 0.18)
    upper = _highpass(base, 320.0)
    shift = round(0.005 * SAMPLE_RATE)
    st[1, shift:] = st[1, shift:] + 0.28 * upper[:-shift]
    return st


def _synth_route_trace(seed: int = 207) -> np.ndarray:
    duration = 0.48
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    phase = 2.0 * math.pi * (320.0 * t + 600.0 * t * t)
    tone = np.sin(phase) * (np.sin(math.pi * np.clip(t / duration, 0.0, 1.0)) ** 1.2)
    rng = np.random.default_rng(seed)
    texture = _notch_voice_pocket(_bandpass(rng.standard_normal(len(t)), 1100.0, 4800.0)) * np.exp(-t / 0.14) * 0.34
    return _stereo(_normalize_peak(tone * 0.72 + texture, 0.86), -0.40, 0.40)


def _synth_location_ping(seed: int = 208) -> np.ndarray:
    duration = 0.28
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    bell = (np.sin(2.0 * math.pi * 880.0 * t) * 0.75
            + np.sin(2.0 * math.pi * 1760.0 * t) * 0.35) * np.exp(-t / 0.07)
    rng = np.random.default_rng(seed)
    transient = _highpass(rng.standard_normal(len(t)), 2800.0) * np.exp(-t / 0.008) * 0.30
    attack = np.minimum(1.0, t / 0.0015)
    return _stereo(_normalize_peak((bell + transient) * attack, 0.88), 0.0, 0.0)


def _synth_water_flow(seed: int = 209) -> np.ndarray:
    duration = 2.4
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    wash = _bandpass(rng.standard_normal(len(t)), 240.0, 2800.0)
    bubble = _bandpass(rng.standard_normal(len(t)), 650.0, 1900.0) * (0.5 + 0.5 * np.sin(2.0 * math.pi * 3.8 * t))
    env = np.minimum(1.0, t / 0.18) * np.minimum(1.0, (duration - t) / 0.25)
    carved = _notch_voice_pocket((wash * 0.65 + bubble * 0.35), center_hz=2450.0, q=1.5)
    return _stereo(_normalize_peak(carved * env, 0.72), -0.22, 0.22)


def _synth_gate_mech(seed: int = 210) -> np.ndarray:
    duration = 0.75
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    rumble = np.sin(2.0 * math.pi * (88.0 * t - 26.0 * t * t)) * np.exp(-t / 0.28)
    clank = _bandpass(rng.standard_normal(len(t)), 420.0, 2600.0) * np.exp(-t / 0.06) * 0.75
    latch = _highpass(rng.standard_normal(len(t)), 1900.0) * np.exp(-((t - 0.52) ** 2) / 0.0005) * 0.65
    return _stereo(_normalize_peak((rumble * 0.7 + clank + latch) * np.minimum(1.0, t / 0.003), 0.86), -0.1, 0.1)


def _synth_train_pass(seed: int = 211) -> np.ndarray:
    duration = 1.65
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    whoosh = _bandpass(rng.standard_normal(len(t)), 280.0, 4400.0) * np.sin(math.pi * np.clip(t / duration, 0, 1)) ** 1.3
    rail_pulse = np.zeros_like(t)
    for beat in (0.28, 0.42, 0.78, 0.92, 1.24, 1.38):
        rail_pulse += np.exp(-((t - beat) ** 2) / 0.0003) * 0.45
    clack = _bandpass(rng.standard_normal(len(t)), 800.0, 3200.0) * rail_pulse
    carved = _notch_voice_pocket(whoosh * 0.65 + clack, center_hz=2450.0, q=1.5)
    return _stereo(_normalize_peak(carved, 0.78), -0.75, 0.75)


def _synth_ship_wake(seed: int = 212) -> np.ndarray:
    duration = 2.6
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    hull = np.sin(2.0 * math.pi * 56.0 * t) * 0.35 + np.sin(2.0 * math.pi * 112.0 * t) * 0.15
    surf = _bandpass(rng.standard_normal(len(t)), 180.0, 2200.0) * (0.65 + 0.35 * np.sin(2.0 * math.pi * 0.7 * t))
    env = np.minimum(1.0, t / 0.22) * np.minimum(1.0, (duration - t) / 0.28)
    carved = _notch_voice_pocket((hull * 0.45 + surf * 0.6) * env, center_hz=2450.0, q=1.5)
    return _stereo(_normalize_peak(carved, 0.68), -0.2, 0.2)


def _synth_aircraft_hum(seed: int = 213) -> np.ndarray:
    duration = 2.4
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    turbine = np.sin(2.0 * math.pi * 138.0 * t) * 0.32 + np.sin(2.0 * math.pi * 276.0 * t) * 0.18
    airflow = _bandpass(rng.standard_normal(len(t)), 350.0, 3800.0) * 0.62
    env = np.minimum(1.0, t / 0.25) * np.minimum(1.0, (duration - t) / 0.3)
    carved = _notch_voice_pocket((turbine + airflow) * env, center_hz=2450.0, q=1.5)
    return _stereo(_normalize_peak(carved, 0.66), -0.45, 0.45)


def _synth_wind_sweep(seed: int = 214) -> np.ndarray:
    duration = 2.2
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    gust = _bandpass(rng.standard_normal(len(t)), 260.0, 2400.0)
    mod = 0.45 + 0.55 * np.sin(math.pi * np.clip(t / duration, 0, 1))
    env = np.minimum(1.0, t / 0.2) * np.minimum(1.0, (duration - t) / 0.25)
    carved = _notch_voice_pocket(gust * mod * env, center_hz=2450.0, q=1.5)
    return _stereo(_normalize_peak(carved, 0.64), -0.5, 0.5)


def _synth_comic_pop(seed: int = 215) -> np.ndarray:
    duration = 0.22
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    freq = 440.0 + 780.0 * (1.0 - np.exp(-t / 0.04))
    boing = np.sin(2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE) * np.exp(-t / 0.065)
    rng = np.random.default_rng(seed)
    snap = _highpass(rng.standard_normal(len(t)), 2600.0) * np.exp(-t / 0.012) * 0.35
    return _stereo(_normalize_peak((boing + snap) * np.minimum(1.0, t / 0.0015), 0.88), -0.05, 0.05)


def _synth_soft_pop(seed: int = 216) -> np.ndarray:
    duration = 0.16
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    freq = 390.0 + 310.0 * (1.0 - np.exp(-t / 0.022))
    phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
    tone = (np.sin(phase) * 0.85 + np.sin(phase * 2.0) * 0.20) * np.exp(-t / 0.036)
    rng = np.random.default_rng(seed)
    puff = _notch_voice_pocket(_bandpass(rng.standard_normal(len(t)), 550.0, 2200.0)) * np.exp(-t / 0.010) * 0.16
    attack = np.minimum(1.0, t / 0.0025)
    return _stereo(_normalize_peak((tone + puff) * attack, 0.82), -0.08, 0.08)


def _synth_marimba_accent(seed: int = 217) -> np.ndarray:
    duration = 0.38
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    n1 = (np.sin(2.0 * math.pi * 523.25 * t) * 0.80 + np.sin(2.0 * math.pi * 2093.0 * t) * 0.16 * np.exp(-t / 0.020)) * np.exp(-t / 0.11)
    t2 = np.maximum(0.0, t - 0.068)
    g2 = (t >= 0.068).astype(np.float64)
    n2 = g2 * (np.sin(2.0 * math.pi * 659.25 * t2) * 0.78 + np.sin(2.0 * math.pi * 2637.0 * t2) * 0.14 * np.exp(-t2 / 0.020)) * np.exp(-t2 / 0.13)
    mallet = _notch_voice_pocket(_bandpass(rng.standard_normal(len(t)), 1100.0, 3400.0)) * (
        np.exp(-t / 0.006) * 0.20 + g2 * np.exp(-t2 / 0.006) * 0.18
    )
    env = np.minimum(1.0, t / 0.002) * np.minimum(1.0, (duration - t) / 0.025)
    return _stereo(_normalize_peak((n1 + n2 + mallet) * env, 0.84), -0.14, 0.14)


def _synth_water_plop(seed: int = 218) -> np.ndarray:
    duration = 0.24
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    freq = 420.0 + 920.0 * (1.0 - np.exp(-t / 0.024))
    phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
    droplet = (np.sin(phase) * 0.88 + np.sin(phase * 1.98) * 0.16) * np.exp(-t / 0.052)
    rng = np.random.default_rng(seed)
    ripple = _notch_voice_pocket(_bandpass(rng.standard_normal(len(t)), 480.0, 1700.0)) * np.exp(-t / 0.045) * 0.20
    attack = np.minimum(1.0, t / 0.002)
    return _stereo(_normalize_peak((droplet + ripple) * attack, 0.84), -0.10, 0.10)


def _synth_tiny_chime(seed: int = 219) -> np.ndarray:
    duration = 0.34
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    c1 = (np.sin(2.0 * math.pi * 783.99 * t) * 0.72 + np.sin(2.0 * math.pi * 1567.98 * t) * 0.24) * np.exp(-t / 0.105)
    t2 = np.maximum(0.0, t - 0.045)
    g2 = (t >= 0.045).astype(np.float64)
    c2 = g2 * (np.sin(2.0 * math.pi * 1174.66 * t2) * 0.65 + np.sin(2.0 * math.pi * 2349.32 * t2) * 0.18) * np.exp(-t2 / 0.125)
    sparkle = _highpass(rng.standard_normal(len(t)), 3200.0) * np.exp(-t / 0.007) * 0.14
    env = np.minimum(1.0, t / 0.0018) * np.minimum(1.0, (duration - t) / 0.03)
    return _stereo(_normalize_peak((c1 + c2 + sparkle) * env, 0.82), -0.16, 0.16)


def _synth_soft_swoosh(seed: int = 220) -> np.ndarray:
    duration = 0.32
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    breeze = _notch_voice_pocket(_bandpass(rng.standard_normal(len(t)), 320.0, 3400.0))
    phase = 2.0 * math.pi * (261.63 * t + 130.0 * t * t)
    chord = (np.sin(phase) * 0.26 + np.sin(phase * 1.5) * 0.16)
    env = np.sin(math.pi * np.clip(t / duration, 0.0, 1.0)) ** 1.45
    return _stereo(_normalize_peak((breeze * 0.66 + chord) * env, 0.78), -0.36, 0.36)


def _synth_cloth_anticipation(seed: int = 221) -> np.ndarray:
    duration = 0.18
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    rustle = _notch_voice_pocket(_bandpass(rng.standard_normal(len(t)), 520.0, 3200.0))
    env = (np.sin(math.pi * np.clip(t / duration, 0.0, 1.0)) ** 1.6) * (0.3 + 0.7 * (t / duration))
    return _stereo(_normalize_peak(rustle * env, 0.70), -0.25, 0.25)


def _synth_wood_pop(seed: int = 222) -> np.ndarray:
    duration = 0.12
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    freq = 640.0 * np.exp(-t / 0.025) + 290.0
    phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
    wood = (np.sin(phase) * 0.85 + np.sin(phase * 2.1) * 0.20) * np.exp(-t / 0.032)
    attack = np.minimum(1.0, t / 0.0018)
    return _stereo(_normalize_peak(wood * attack, 0.84), -0.10, 0.10)


def _synth_metal_latch(seed: int = 223) -> np.ndarray:
    duration = 0.20
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    clink = (
        np.sin(2.0 * math.pi * 1120.0 * t) * 0.60
        + np.sin(2.0 * math.pi * 2380.0 * t) * 0.35
        + _bandpass(rng.standard_normal(len(t)), 1400.0, 4600.0) * 0.28
    ) * np.exp(-t / 0.042)
    attack = np.minimum(1.0, t / 0.0012)
    return _stereo(_normalize_peak(clink * attack, 0.84), 0.14, -0.14)


def _synth_scissors_snip(seed: int = 224) -> np.ndarray:
    duration = 0.16
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    blade = _highpass(rng.standard_normal(len(t)), 2400.0) * np.exp(-t / 0.022)
    ring = (np.sin(2.0 * math.pi * 1950.0 * t) * 0.55 + np.sin(2.0 * math.pi * 3420.0 * t) * 0.30) * np.exp(-t / 0.038)
    attack = np.minimum(1.0, t / 0.001)
    return _stereo(_normalize_peak((blade * 0.58 + ring * 0.62) * attack, 0.84), -0.18, 0.18)


def _synth_comic_boing_soft(seed: int = 225) -> np.ndarray:
    duration = 0.28
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    freq = 280.0 + 190.0 * np.sin(2.0 * math.pi * 9.5 * t) * np.exp(-t / 0.14)
    phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
    spring_wave = (np.sin(phase) * 0.85 + np.sin(phase * 1.5) * 0.18) * np.exp(-t / 0.095)
    attack = np.minimum(1.0, t / 0.003)
    return _stereo(_normalize_peak(spring_wave * attack, 0.82), -0.12, 0.12)


def _synth_breath_swell(seed: int = 226) -> np.ndarray:
    duration = 0.26
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    air = _notch_voice_pocket(_bandpass(rng.standard_normal(len(t)), 280.0, 1900.0))
    tone = np.sin(2.0 * math.pi * (330.0 + 110.0 * (t / duration)) * t) * 0.22
    env = np.sin(math.pi * np.clip(t / duration, 0.0, 1.0)) ** 1.4
    return _stereo(_normalize_peak((air * 0.65 + tone) * env, 0.72), -0.22, 0.22)


def _synth_sub_boom(seed: int = 227) -> np.ndarray:
    duration = 0.56
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    freq = 32.0 + 42.0 * np.exp(-t / 0.075)
    phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
    body = np.tanh(np.sin(phase) * 1.45) * np.exp(-t / 0.22)
    click = _bandpass(rng.standard_normal(len(t)), 70.0, 320.0) * np.exp(-t / 0.045) * 0.28
    attack = np.minimum(1.0, t / 0.005)
    sig = _highpass((body + click) * attack, 24.0)
    return _stereo(_normalize_peak(sig, 0.86), 0.0, 0.0)


def _synth_ui_tick(seed: int = 228) -> np.ndarray:
    duration = 0.065
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    freq = 1860.0 * np.exp(-t / 0.008) + 920.0
    phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
    tick = (
        np.sin(phase) * 0.72
        + np.sin(phase * 2.02) * 0.28
        + _bandpass(rng.standard_normal(len(t)), 1400.0, 4800.0) * 0.16
    ) * np.exp(-t / 0.015)
    attack = np.minimum(1.0, t / 0.0012)
    return _stereo(_normalize_peak(tick * attack, 0.78), 0.12, -0.12)


def _synth_ping(seed: int = 229) -> np.ndarray:
    duration = 0.28
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    core = np.sin(2.0 * math.pi * 1180.0 * t) * 0.74 + np.sin(2.0 * math.pi * 2360.0 * t) * 0.26
    env = np.minimum(1.0, t / 0.004) * np.exp(-t / 0.085)
    return _stereo(_normalize_peak(core * env, 0.78), -0.14, 0.14)


def _synth_sub_hit(seed: int = 230) -> np.ndarray:
    duration = 0.42
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    rng = np.random.default_rng(seed)
    freq = 44.0 + 68.0 * np.exp(-t / 0.048)
    phase = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
    thump = np.tanh(np.sin(phase) * 1.55) * np.exp(-t / 0.16)
    crack = _bandpass(rng.standard_normal(len(t)), 280.0, 1650.0) * np.exp(-t / 0.028) * 0.34
    sig = _highpass((thump + crack) * np.minimum(1.0, t / 0.003), 26.0)
    return _stereo(_normalize_peak(sig, 0.88), 0.0, 0.0)


def _synth_radar_ping(seed: int = 231) -> np.ndarray:
    duration = 0.36
    t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
    p1 = (np.sin(2.0 * math.pi * 1320.0 * t) * 0.72 + np.sin(2.0 * math.pi * 2640.0 * t) * 0.20) * np.exp(-t / 0.095)
    echo_t = np.maximum(0.0, t - 0.11)
    echo_g = (t >= 0.11).astype(np.float64)
    p2 = echo_g * np.sin(2.0 * math.pi * 1320.0 * echo_t) * np.exp(-echo_t / 0.095) * 0.32
    env = np.minimum(1.0, t / 0.003)
    return _stereo(_normalize_peak((p1 + p2) * env, 0.80), -0.18, 0.18)


SFX_GENERATORS = {
    "whoosh": (_synth_whoosh, "transition"),
    "pop": (_synth_pop, "foreground_accent"),
    "tick": (_synth_tick, "foreground_accent"),
    "bass_drop": (_synth_bass_drop, "foreground_accent"),
    "riser": (_synth_riser, "transition"),
    "hit": (_synth_hit, "foreground_accent"),
    "route_trace": (_synth_route_trace, "foreground_accent"),
    "location_ping": (_synth_location_ping, "foreground_accent"),
    "water_flow": (_synth_water_flow, "ambience"),
    "gate_mech": (_synth_gate_mech, "foreground_accent"),
    "train_pass": (_synth_train_pass, "movement_bed"),
    "ship_wake": (_synth_ship_wake, "ambience"),
    "aircraft_hum": (_synth_aircraft_hum, "ambience"),
    "wind_sweep": (_synth_wind_sweep, "ambience"),
    "comic_pop": (_synth_comic_pop, "foreground_accent"),
    "soft_pop": (_synth_soft_pop, "foreground_accent"),
    "marimba_accent": (_synth_marimba_accent, "foreground_accent"),
    "water_plop": (_synth_water_plop, "foreground_accent"),
    "tiny_chime": (_synth_tiny_chime, "foreground_accent"),
    "soft_swoosh": (_synth_soft_swoosh, "transition"),
    "cloth_anticipation": (_synth_cloth_anticipation, "transition"),
    "wood_pop": (_synth_wood_pop, "foreground_accent"),
    "metal_latch": (_synth_metal_latch, "foreground_accent"),
    "scissors_snip": (_synth_scissors_snip, "foreground_accent"),
    "comic_boing_soft": (_synth_comic_boing_soft, "foreground_accent"),
    "breath_swell": (_synth_breath_swell, "transition"),
    "sub_boom": (_synth_sub_boom, "foreground_accent"),
    "ui_tick": (_synth_ui_tick, "foreground_accent"),
    "ping": (_synth_ping, "foreground_accent"),
    "sub_hit": (_synth_sub_hit, "foreground_accent"),
    "radar_ping": (_synth_radar_ping, "foreground_accent"),
}


def ensure_sfx_library(root: Path | None = None) -> dict[str, Any]:
    """Generate deterministic 48 kHz SFX WAVs in assets/sfx/ if missing or stale."""
    base = (root or ROOT) / "assets" / "sfx"
    base.mkdir(parents=True, exist_ok=True)
    manifest_path = base / "manifest.json"
    existing_ver = 0
    existing_manifest: dict[str, Any] | None = None
    if manifest_path.is_file():
        try:
            existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            existing_ver = int(existing_manifest.get("version", 0))
        except Exception:
            existing_manifest = None
            existing_ver = 0
    if existing_ver == SFX_SYNTH_VERSION and isinstance(existing_manifest, dict):
        items_now = existing_manifest.get("items") or []
        ids_now = [str(it.get("id") or "") for it in items_now if isinstance(it, dict)]
        if (
            len(ids_now) == len(SFX_GENERATORS)
            and set(ids_now) == set(SFX_GENERATORS.keys())
            and all("duration_seconds" in it for it in items_now)
            and all((base / f"{cue}.wav").is_file() and (base / f"{cue}.wav").stat().st_size > 44 for cue in SFX_GENERATORS)
        ):
            return existing_manifest
    force_refresh = existing_ver < SFX_SYNTH_VERSION
    items = []
    for cue, (generator, role) in SFX_GENERATORS.items():
        path = base / f"{cue}.wav"
        if force_refresh or not path.is_file() or path.stat().st_size <= 44:
            _write_wav16(path, generator())
        dur_sec = 0.0
        try:
            with wave.open(str(path), "rb") as wsrc:
                dur_sec = round(wsrc.getnframes() / max(1, wsrc.getframerate()), 3)
        except (wave.Error, OSError):
            dur_sec = 0.0
        items.append({
            "id": cue,
            "file": path.name,
            "role": role,
            "sample_rate": SAMPLE_RATE,
            "duration_seconds": dur_sec,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        })
    manifest = {
        "schema": "vebay.sfx-library.v1",
        "version": SFX_SYNTH_VERSION,
        "sample_rate": SAMPLE_RATE,
        "items": items,
    }
    tmp_m = manifest_path.with_name(f".{manifest_path.stem}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp_m.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_m, manifest_path)
    finally:
        tmp_m.unlink(missing_ok=True)
    return manifest


SFX_EVENT_PRIORITY: dict[str, int] = {
    "hook_open": 100,
    "pre_climax_riser": 95,
    "data_reveal": 85,
    "route_reveal": 80,
    "comparison_reveal": 78,
    "evidence_reveal": 75,
    "meme_reveal": 74,
    "photo_reveal": 70,
    "transition": 65,
    "caption_emphasis": 40,
    "marker_reveal": 35,
    "progress_change": 10,
}

DEFAULT_SILENT_EVENTS: frozenset[str] = frozenset({
    "progress_change",
    "marker_reveal",
})


_SFX_CUE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$")
_SFX_CUE_SYNONYMS: dict[str, str] = {
    "speed_whoosh": "whoosh",
    "speed_ramp_whoosh": "whoosh",
    "globe_arc_whoosh": "whoosh",
    "orbital_whoosh": "whoosh",
    "whoosh_globe": "whoosh",
    "whip_pan": "whoosh",
    "whip_whoosh": "whoosh",
    "wipe_whoosh": "soft_swoosh",
    "wipe_swoosh": "soft_swoosh",
    "heavy_lock": "gate_mech",
    "digital_lock": "gate_mech",
    "warm_hum": "breath_swell",
    "engine_hum": "aircraft_hum",
    "helicopter_rotor": "aircraft_hum",
    "jet_flyby": "wind_sweep",
    "jet_afterburner": "whoosh",
    "tank_tread": "gate_mech",
    "missile_launch": "sub_boom",
    "thunder_low": "sub_hit",
    "radar_sweep": "radar_ping",
    "sonar_ping": "radar_ping",
    "beacon_ping": "radar_ping",
    "digital_ping": "ping",
    "pop_pin": "pop",
    "building_pop": "wood_pop",
    "draw_line_neon": "route_trace",
    "camera_shutter": "tick",
    "data_tick": "ui_tick",
    "chime_gold": "tiny_chime",
    "cinematic_riser": "riser",
    "clean_hit": "hit",
}


def _safe_cue_slug(cue: Any) -> str:
    """Validate an SFX cue as a safe single filename stem with no path traversal."""
    text = str(cue or "").strip()
    if not text or ".." in text or "/" in text or "\\" in text or not _SFX_CUE_RE.fullmatch(text):
        raise ValueError(f"invalid SFX cue: {cue!r}")
    return text


def materialize_episode_sfx(folder: Path, cues: set[str] | list[str],
                            root: Path | None = None) -> list[str]:
    """Copy synthetic WAV cues or transcode warehouse SFX into episode audio/sfx/."""
    ensure_sfx_library(root)
    base_root = root or ROOT
    library_dir = base_root / "assets" / "sfx"
    original_dir = base_root / "library" / "audio" / "original_sfx"
    target_dir = folder / "audio" / "sfx"
    target_dir.mkdir(parents=True, exist_ok=True)
    lib_root = library_dir.resolve()
    orig_root = original_dir.resolve()
    tgt_root = target_dir.resolve()
    copied: list[str] = []
    for raw_cue in sorted({str(item).strip() for item in cues if str(item).strip()}):
        cue = _safe_cue_slug(raw_cue)
        resolved_cue = _SFX_CUE_SYNONYMS.get(cue.lower(), cue)
        src = (library_dir / f"{resolved_cue}.wav").resolve()
        orig_src = (original_dir / f"{resolved_cue}.wav").resolve()
        dst = (target_dir / f"{cue}.wav").resolve()
        if not src.is_relative_to(lib_root) or not orig_src.is_relative_to(orig_root) or not dst.is_relative_to(tgt_root):
            raise ValueError(f"SFX cue escaped target directory: {raw_cue!r}")
        if src.is_file():
            shutil.copy2(src, dst)
            copied.append(cue)
        elif orig_src.is_file():
            shutil.copy2(orig_src, dst)
            copied.append(cue)
        elif cue.startswith(("wh_", "meme_", "sfx_")):
            from .visual_asset_matcher import resolve_warehouse_sfx_to_episode
            staged = resolve_warehouse_sfx_to_episode(cue, folder, root=base_root)
            if staged is not None and staged.is_file():
                copied.append(cue)
            elif not dst.is_file():
                raise FileNotFoundError(f"missing SFX asset for cue: {cue}")
        elif not dst.is_file():
            try:
                from .original_sfx_kit import resolve_scripted_cues
                resolve_scripted_cues(target_dir, [cue])
            except FileNotFoundError:
                pass
            if dst.is_file():
                copied.append(cue)
            else:
                raise FileNotFoundError(f"missing SFX asset for cue: {cue}")
    return copied


_ORIGINAL_SFX_KIT_IDS: frozenset[str] = frozenset({
    "whoosh_transition",
    "riser_short",
    "impact_low",
    "pop_ui",
    "record_stop",
    "alert_graphic",
    "aircraft_pass_designed",
    "tank_rumble_designed",
    "explosion_designed",
})


def plan_event_sfx(plan: dict[str, Any], preset: dict[str, Any]) -> list[dict[str, Any]]:
    """Assign prioritized, anti-spam synchronized SFX cues to edit-plan events."""
    sfx_cfg = dict(preset.get("sfx") or {})
    event_map = dict(sfx_cfg.get("event_map") or {})
    shots = list(plan.get("shots") or [])
    if not shots:
        return []

    min_fg_gap = max(0.25, float(sfx_cfg.get("min_sfx_gap_seconds", 1.85)))
    boundary_gap = max(0.25, float(sfx_cfg.get("boundary_gap_seconds", 0.85)))
    max_fg_per_shot = max(0, int(
        sfx_cfg.get("max_foreground_sfx_per_shot", sfx_cfg.get("max_sfx_per_shot", 2))
    ))
    default_total = max(12, min(22, len(shots) * 2 + 2))
    max_total_sfx = max(2, int(sfx_cfg.get("max_total_sfx", default_total)))
    transition_step = max(1, int(sfx_cfg.get("transition_every_n_shots", 1)))

    silent_raw = sfx_cfg.get("silent_event_types", sfx_cfg.get("suppress_event_types"))
    silent_events = (
        set(DEFAULT_SILENT_EVENTS)
        if silent_raw is None
        else {str(item).strip() for item in silent_raw if str(item).strip()}
    )

    boundary_cues: list[dict[str, Any]] = []
    fg_candidates: list[dict[str, Any]] = []
    preserve_authored = bool(plan.get("preserve_authored_sfx")) or any(
        str(c or "").strip() in _ORIGINAL_SFX_KIT_IDS
        for sh in shots
        for c in (sh.get("sfx") or [])
    )
    authored_covered_shots: set[str] = set()
    if preserve_authored:
        for index, shot in enumerate(shots):
            shot_id = str(shot.get("id") or f"SHOT_{index + 1:02d}")
            start_sec = float(shot.get("start_seconds", 0.0))
            raw_cues = [
                str(c).strip()
                for c in (shot.get("sfx") or [])
                if str(c).strip() and str(c).strip().lower() != "none"
            ]
            chosen = next((c for c in raw_cues if c in _ORIGINAL_SFX_KIT_IDS), raw_cues[0] if raw_cues else "")
            if chosen:
                ev_t = "hook_open" if index == 0 else ("narrative_accent" if index < len(shots) - 1 else "conclusion_accent")
                boundary_cues.append({
                    "shot_id": shot_id,
                    "cue": chosen,
                    "at_seconds": round(start_sec + 0.10, 3),
                    "event_type": ev_t,
                    "role": "transition" if "whoosh" in chosen else "emotion",
                    "gain_db": -4.5 if index == 0 else -5.5,
                    "_priority": 100,
                    "_protected": True,
                })
                authored_covered_shots.add(shot_id)

    for index, shot in enumerate(shots):
        shot_id = str(shot.get("id") or f"SHOT_{index + 1:02d}")
        if shot_id in authored_covered_shots:
            continue
        start_sec = float(shot.get("start_seconds", 0.0))
        open_key = "hook_open" if index == 0 else "transition"
        if index == 0 or (index % transition_step == 0):
            open_cue = str(event_map.get(open_key, "whoosh"))
            boundary_cues.append({
                "shot_id": shot_id,
                "cue": open_cue,
                "at_seconds": round(start_sec + 0.02, 3),
                "event_type": open_key,
                "role": "transition" if open_cue in {"whoosh", "riser"} else "foreground_accent",
                "gain_db": -4.0 if index == 0 else -7.5,
                "_priority": SFX_EVENT_PRIORITY.get(open_key, 65),
                "_protected": index == 0,
            })

        for event in shot.get("events") or []:
            source = str(event.get("source") or "")
            if source.endswith(":exit"):
                continue
            event_type = str(event.get("type") or "")
            if event_type in silent_events:
                continue
            at_sec = float(event.get("at_seconds", start_sec))
            cue = str(event_map.get(event_type, "pop"))
            fg_candidates.append({
                "shot_id": shot_id,
                "cue": cue,
                "at_seconds": round(at_sec, 3),
                "event_type": event_type,
                "role": "transition" if cue in {"whoosh", "riser"} else "foreground_accent",
                "gain_db": -5.5,
                "_voice": str(shot.get("voice") or ""),
                "_popup": str(shot.get("popup") or ""),
                "_priority": SFX_EVENT_PRIORITY.get(event_type, 50),
                "_protected": False,
            })

    # Prioritize meaningful data/route/evidence/meme moments with anti-spam spacing.
    fg_candidates.sort(key=lambda item: (-int(item["_priority"]), float(item["at_seconds"])))
    selected_fg: list[dict[str, Any]] = []
    shot_counts: dict[str, int] = {}
    boundary_times = [float(item["at_seconds"]) for item in boundary_cues]

    for cand in fg_candidates:
        if max_fg_per_shot <= 0:
            break
        sid = str(cand["shot_id"])
        if shot_counts.get(sid, 0) >= max_fg_per_shot:
            continue
        at_sec = float(cand["at_seconds"])
        if any(abs(at_sec - bt) < boundary_gap for bt in boundary_times):
            continue
        if any(abs(at_sec - float(prev["at_seconds"])) < min_fg_gap for prev in selected_fg):
            continue
        selected_fg.append(cand)
        shot_counts[sid] = shot_counts.get(sid, 0) + 1

    # Optionally swap up to max_meme_sfx_per_episode top foreground hits for curated warehouse SFX.
    enable_meme_sfx = bool(sfx_cfg.get("enable_meme_sfx", sfx_cfg.get("allow_warehouse_sfx", False)))
    max_meme_sfx = max(0, int(sfx_cfg.get("max_meme_sfx_per_episode", 2)))
    if enable_meme_sfx and max_meme_sfx > 0 and selected_fg:
        try:
            from .visual_asset_matcher import pick_warehouse_sfx_item
            used_wh: set[str] = set()
            swapped = 0
            eligible = [
                item for item in selected_fg
                if str(item["event_type"]) in {"meme_reveal", "data_reveal", "evidence_reveal", "comparison_reveal"}
            ]
            eligible.sort(
                key=lambda item: (
                    0 if item["event_type"] == "meme_reveal" else 1,
                    -int(item["_priority"]),
                    float(item["at_seconds"]),
                )
            )
            for item in eligible:
                if swapped >= max_meme_sfx:
                    break
                wh_item = pick_warehouse_sfx_item(
                    str(item["event_type"]),
                    voice=str(item.get("_voice") or ""),
                    popup=str(item.get("_popup") or ""),
                    used_ids=used_wh,
                    non_vocal_only=True,
                )
                if wh_item is None:
                    continue
                wh_id = str(wh_item["id"])
                used_wh.add(wh_id)
                item["cue"] = f"wh_{wh_id}"
                item["warehouse_id"] = wh_id
                item["gain_db"] = -6.5
                swapped += 1
        except Exception:
            pass

    planned: list[dict[str, Any]] = [*boundary_cues, *selected_fg]

    if bool(sfx_cfg.get("pre_climax_riser", True)):
        final_shot = shots[-1]
        final_sid = str(final_shot.get("id") or f"SHOT_{len(shots):02d}")
        s_start = float(final_shot.get("start_seconds", 0.0))
        s_end = float(final_shot.get("end_seconds", s_start))
        if final_sid not in authored_covered_shots and s_end - s_start >= 2.2:
            riser_at = round(max(s_start + 0.4, s_end - 1.15), 3)
            # Clear nearby non-protected cues so the finale riser breathes cleanly.
            planned = [
                item for item in planned
                if item.get("_protected") or abs(riser_at - float(item["at_seconds"])) >= 0.65
            ]
            if not any(abs(riser_at - float(item["at_seconds"])) < 0.14 for item in planned):
                planned.append({
                    "shot_id": str(final_shot.get("id") or f"SHOT_{len(shots):02d}"),
                    "cue": "riser",
                    "at_seconds": riser_at,
                    "event_type": "pre_climax_riser",
                    "role": "transition",
                    "gain_db": -6.0,
                    "_priority": SFX_EVENT_PRIORITY["pre_climax_riser"],
                    "_protected": True,
                })

    while len(planned) > max_total_sfx:
        removable = [item for item in planned if not item.get("_protected")]
        if not removable:
            break
        worst = min(removable, key=lambda item: (int(item["_priority"]), -float(item["at_seconds"])))
        planned.remove(worst)

    planned.sort(key=lambda item: float(item["at_seconds"]))
    prev_fg_cue: str | None = None
    cleaned: list[dict[str, Any]] = []
    for item in planned:
        row = {k: v for k, v in item.items() if not k.startswith("_")}
        if row.get("event_type") not in {"hook_open", "transition", "pre_climax_riser"} and not item.get("_protected"):
            cue_now = str(row.get("cue") or "")
            if cue_now == "pop" and prev_fg_cue == "pop":
                row["cue"] = "soft_pop"
                cue_now = "soft_pop"
            prev_fg_cue = cue_now
        cleaned.append(row)
    return cleaned


if __name__ == "__main__":
    print(json.dumps(ensure_sfx_library(), ensure_ascii=False, indent=2))
