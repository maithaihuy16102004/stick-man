"""Generate deterministic, project-original editorial and map SFX.

The files are designed signals, not recordings of real weapons, alarms,
vehicles or human voices.  They are useful offline defaults and timing
proxies; production may replace them with separately cleared recordings.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from ai_clip_studio.synth_sfx import SR, fade_edges, noise_burst, one_pole_lowpass, thump, write_wav16


def _normalise(signal: np.ndarray, peak: float = .82) -> np.ndarray:
    value = float(np.max(np.abs(signal))) if signal.size else 0.0
    return signal if value <= 1e-9 else signal / value * peak


def _stereo(signal: np.ndarray, pan_start: float = 0, pan_end: float = 0) -> np.ndarray:
    mono = np.asarray(signal, dtype=float)
    pans = np.linspace(pan_start, pan_end, len(mono))
    angle = (np.clip(pans, -1, 1) + 1) * math.pi / 4
    return np.stack([mono * np.cos(angle), mono * np.sin(angle)]) * math.sqrt(2)


def _whoosh(seed: int = 101) -> np.ndarray:
    duration = .52
    t = np.arange(round(duration * SR)) / SR
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(len(t))
    low = one_pole_lowpass(noise, 5400)
    envelope = np.sin(np.pi * np.clip(t / duration, 0, 1)) ** 1.6
    glide = np.sin(2 * np.pi * (180 * t + 620 * t * t)) * .2
    return _stereo(_normalise((low * .75 + glide) * envelope), -.75, .75)


def _riser(seed: int = 102) -> np.ndarray:
    duration = 2.2
    t = np.arange(round(duration * SR)) / SR
    rng = np.random.default_rng(seed)
    noise = one_pole_lowpass(rng.standard_normal(len(t)), 7200)
    phase = 2 * np.pi * (90 * t + 420 * t * t / duration)
    envelope = np.clip(t / duration, 0, 1) ** 2
    return _stereo(_normalise((noise * .46 + np.sin(phase) * .35) * envelope), -.2, .2)


def _impact(seed: int = 103) -> np.ndarray:
    low = thump(.7, 62, seed)
    body = noise_burst(.7, seed + 1, decay_tau=.18, cutoff_hz=2600, attack=.001)
    return _stereo(_normalise(low * 1.25 + body * .7), 0, 0)


def _pop(seed: int = 104) -> np.ndarray:
    n = round(.18 * SR)
    t = np.arange(n) / SR
    phase = 2 * np.pi * (620 * t - 1100 * t * t)
    signal = np.sin(phase) * np.exp(-t / .035) + noise_burst(.18, seed, .018, 7000) * .22
    return _stereo(_normalise(signal, .72), -.08, .08)


def _record_stop(seed: int = 105) -> np.ndarray:
    duration = .62
    t = np.arange(round(duration * SR)) / SR
    frequency = 1100 * (1 - np.clip(t / duration, 0, 1)) ** 2 + 70
    phase = 2 * np.pi * np.cumsum(frequency) / SR
    scratch = np.random.default_rng(seed).standard_normal(len(t)) * np.exp(-t / .16) * .28
    return _stereo(_normalise((np.sin(phase) * .72 + scratch) * np.exp(-t / .5)), .1, -.1)


def _alert(seed: int = 106) -> np.ndarray:
    duration = 1.4
    t = np.arange(round(duration * SR)) / SR
    pulse = (np.sin(2 * np.pi * 2.1 * t) > -.1).astype(float)
    tone = (np.sin(2 * np.pi * 740 * t) + .42 * np.sin(2 * np.pi * 930 * t)) * pulse
    return _stereo(_normalise(fade_edges(tone, .015, .08), .62), 0, 0)


def _route_trace(seed: int = 110) -> np.ndarray:
    """Restrained geographic line draw: tonal motion, not a generic whoosh."""
    duration = .72
    t = np.arange(round(duration * SR)) / SR
    phase = 2 * np.pi * (280 * t + 460 * t * t)
    body = np.sin(phase) * np.sin(np.pi * t / duration) ** 1.7
    texture = one_pole_lowpass(np.random.default_rng(seed).standard_normal(len(t)), 3200)
    return _stereo(_normalise(body * .55 + texture * .12, .52), -.32, .32)


def _location_ping(seed: int = 111) -> np.ndarray:
    duration = .34
    t = np.arange(round(duration * SR)) / SR
    signal = (np.sin(2 * np.pi * 740 * t) + .32 * np.sin(2 * np.pi * 1110 * t))
    signal *= np.exp(-t / .085)
    return _stereo(_normalise(signal, .56), 0, 0)


def _vehicle(kind: str, seed: int) -> np.ndarray:
    duration = 1.8
    t = np.arange(round(duration * SR)) / SR
    rng = np.random.default_rng(seed)
    noise = one_pole_lowpass(rng.standard_normal(len(t)), 1800 if kind == "tank" else 4200)
    base = 46 if kind == "tank" else 115
    engine = np.sin(2 * np.pi * base * t + .28 * np.sin(2 * np.pi * 5.2 * t))
    envelope = np.sin(np.pi * np.clip(t / duration, 0, 1)) ** .55
    return _stereo(_normalise((engine * .42 + noise * .38) * envelope, .64), -.85, .85)


def _designed_explosion(seed: int = 109) -> np.ndarray:
    duration = 1.25
    n = round(duration * SR)
    low = np.pad(thump(.7, 48, seed), (0, n - round(.7 * SR)))
    debris = noise_burst(duration, seed + 1, decay_tau=.34, cutoff_hz=3800, attack=.001)
    return _stereo(_normalise(low * 1.4 + debris * .78, .78), 0, 0)


GENERATORS = {
    "whoosh_transition": (_whoosh, "transition"),
    "riser_short": (_riser, "emotion"),
    "impact_low": (_impact, "emotion"),
    "pop_ui": (_pop, "interaction"),
    "record_stop": (_record_stop, "comedy"),
    "alert_graphic": (_alert, "warning"),
    "route_trace": (_route_trace, "geographic_motion"),
    "location_ping": (_location_ping, "geographic_marker"),
    "aircraft_pass_designed": (lambda: _vehicle("aircraft", 107), "vehicle"),
    "tank_rumble_designed": (lambda: _vehicle("tank", 108), "vehicle"),
    "explosion_designed": (_designed_explosion, "impact"),
}


def generate_kit(output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    items = []
    for identifier, (generator, role) in GENERATORS.items():
        path = output / f"{identifier}.wav"
        signal = generator()
        write_wav16(path, signal)
        items.append({
            "id": identifier,
            "path": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "role": role,
            "source": "deterministic procedural synthesis",
            "recorded_real_world_event": False,
            "production_note": "Offline default/timing-safe designed SFX; replace when a sourced recording is required.",
        })
    manifest = {
        "schema": "vebay.original-sfx-kit.v1",
        "sample_rate": SR,
        "third_party_audio": False,
        "voice_content": False,
        "items": items,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
    return manifest


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(generate_kit(args.output), ensure_ascii=False, indent=2))

