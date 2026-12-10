"""Generate deterministic, project-original editorial and map SFX.

The files are designed signals, not recordings of real weapons, alarms,
vehicles or human voices.  They are useful offline defaults and timing
proxies; production may replace them with separately cleared recordings.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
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


def _atmospheric_tail(seed: int = 112) -> np.ndarray:
    """Short restrained release bed for conclusions and L-cut tails."""
    duration = 2.1
    t = np.arange(round(duration * SR)) / SR
    rng = np.random.default_rng(seed)
    air = one_pole_lowpass(rng.standard_normal(len(t)), 2400)
    tone = (np.sin(2 * np.pi * 98 * t) + .38 * np.sin(2 * np.pi * 147 * t))
    envelope = np.exp(-1.55 * t) * np.minimum(1.0, t / .08)
    return _stereo(_normalise((tone * .34 + air * .16) * envelope, .46), -.08, .08)


def _ocean_ambience(seed: int = 113) -> np.ndarray:
    """Loop-friendly designed sea bed; not presented as a field recording."""
    duration = 4.0
    t = np.arange(round(duration * SR)) / SR
    rng = np.random.default_rng(seed)
    air = one_pole_lowpass(rng.standard_normal(len(t)), 1900)
    swell = .58 + .24 * np.sin(2 * np.pi * .19 * t) + .12 * np.sin(2 * np.pi * .37 * t + 1.2)
    wash = one_pole_lowpass(rng.standard_normal(len(t)), 5200) * np.maximum(0, np.sin(2 * np.pi * .31 * t + .4))
    envelope = np.minimum(1, t / .22) * np.minimum(1, (duration - t) / .28)
    return _stereo(_normalise((air * swell * .34 + wash * .09) * envelope, .42), -.18, .18)


def _wireless_telegraph(seed: int = 114) -> np.ndarray:
    """Original Morse-like rhythmic cue without encoding a real message."""
    duration = 1.65
    t = np.arange(round(duration * SR)) / SR
    gate = np.zeros_like(t)
    cursor = .06
    for index, units in enumerate((1, 1, 3, 1, 3, 1, 1)):
        length = units * .065
        gate[(t >= cursor) & (t < cursor + length)] = 1
        cursor += length + (.055 if index % 2 else .075)
    tone = np.sin(2 * np.pi * 710 * t) + .18 * np.sin(2 * np.pi * 1420 * t)
    texture = one_pole_lowpass(np.random.default_rng(seed).standard_normal(len(t)), 3600) * .07
    return _stereo(_normalise(fade_edges((tone + texture) * gate, .004, .02), .5), 0, 0)


def _naval_engine(seed: int = 115) -> np.ndarray:
    duration = 2.8
    t = np.arange(round(duration * SR)) / SR
    rng = np.random.default_rng(seed)
    motor = np.sin(2 * np.pi * 42 * t + .24 * np.sin(2 * np.pi * 3.3 * t))
    harmonic = .32 * np.sin(2 * np.pi * 84 * t)
    texture = one_pole_lowpass(rng.standard_normal(len(t)), 900) * .26
    envelope = np.minimum(1, t / .16) * np.minimum(1, (duration - t) / .22)
    return _stereo(_normalise((motor * .46 + harmonic + texture) * envelope, .52), -.1, .1)


def _ship_creak(seed: int = 116) -> np.ndarray:
    duration = 1.25
    t = np.arange(round(duration * SR)) / SR
    rng = np.random.default_rng(seed)
    bend = np.sin(2 * np.pi * (165 * t - 62 * t * t)) * np.exp(-2.4 * t)
    grain = one_pole_lowpass(rng.standard_normal(len(t)), 2100) * np.exp(-5.2 * t)
    pulse = np.minimum(1, t / .035)
    return _stereo(_normalise((bend * .52 + grain * .18) * pulse, .44), -.2, .1)


def _distant_battle(seed: int = 117) -> np.ndarray:
    """Restrained designed distant impacts, not a real battle recording."""
    duration = 3.2
    n = round(duration * SR)
    signal = np.zeros(n)
    for index, offset in enumerate((.28, 1.18, 2.34)):
        hit = thump(.72, 43 + index * 4, seed + index)
        start = round(offset * SR)
        end = min(n, start + len(hit))
        signal[start:end] += hit[:end - start] * (.42 - index * .06)
    air = one_pole_lowpass(np.random.default_rng(seed + 9).standard_normal(n), 750) * .08
    return _stereo(_normalise(signal + air, .48), -.16, .16)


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
    "atmospheric_tail": (_atmospheric_tail, "ambience_tail"),
    "ocean_ambience_designed": (_ocean_ambience, "maritime_ambience"),
    "wireless_telegraph_designed": (_wireless_telegraph, "communications"),
    "naval_engine_designed": (_naval_engine, "vehicle"),
    "ship_creak_designed": (_ship_creak, "maritime_detail"),
    "distant_battle_designed": (_distant_battle, "distant_impact"),
}


_SEMANTIC_ALIASES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("ocean", "sea_wave", "waves", "surf"), "ocean_ambience_designed"),
    (("wireless", "telegraph", "morse"), "wireless_telegraph_designed"),
    (("naval_engine", "ship_engine", "marine_engine"), "naval_engine_designed"),
    (("ship_creak", "hull_creak", "wood_creak"), "ship_creak_designed"),
    (("distant_naval", "distant_battle", "battle_ambience"), "distant_battle_designed"),
    (("atmos", "ambient", "tail", "resolve", "release"), "atmospheric_tail"),
    (("aircraft", "airplane", "plane", "propeller", "jet"), "aircraft_pass_designed"),
    (("tank", "tank_rumble"), "tank_rumble_designed"),
    (("explosion", "bomb", "blast"), "explosion_designed"),
    (("route", "boundary", "border", "line_draw", "map_draw"), "route_trace"),
    (("location", "marker", "pin", "ping"), "location_ping"),
    (("brake", "scratch", "record_stop", "decelerate"), "record_stop"),
    (("radio", "static", "alarm", "alert", "warning"), "alert_graphic"),
    (("riser", "build", "swell"), "riser_short"),
    (("whoosh", "swoosh", "whip", "swipe", "transition"), "whoosh_transition"),
    (("click", "tick", "counter", "ding", "bell", "unlock", "ui"), "pop_ui"),
    (("impact", "hit", "boom", "bass", "sub", "gate", "lock", "cargo_drop", "close"), "impact_low"),
    (("pop", "reveal"), "pop_ui"),
)


def resolve_scripted_cues(output: Path, cue_names: list[str] | set[str]) -> dict:
    """Materialize every authored semantic cue before the render preflight.

    Cue names remain stable in the timeline, while the manifest records which
    project-original designed signal implements each name.  Unknown semantics
    fail here, before frames are rendered, with an actionable dependency.
    """
    manifest = generate_kit(output)
    available = {item["id"]: item for item in manifest["items"]}
    resolutions = []
    unsupported = []
    for raw_name in sorted({str(name).strip() for name in cue_names if str(name).strip()}):
        safe_name = re.sub(r"[^A-Za-z0-9_]+", "_", raw_name).strip("_")
        if not safe_name:
            unsupported.append(raw_name)
            continue
        target = output / f"{safe_name}.wav"
        # Auto-media and user imports are staged before the director compiler.
        # Preserve those cleared, already-resolved files instead of guessing
        # again from their technical AUTO_SHOT_* names.
        if target.is_file() and target.stat().st_size > 44:
            resolutions.append({
                "cue": raw_name, "file": target.name, "resolved_to": "existing_episode_asset",
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "source": "pre-staged episode SFX",
            })
            continue
        catalog_sfx = (
            Path(__file__).resolve().parent.parent
            / "library"
            / "media_warehouse"
            / "files"
            / "sfx"
            / f"{safe_name}.wav"
        )
        if catalog_sfx.is_file() and catalog_sfx.stat().st_size > 44:
            shutil.copy2(catalog_sfx, target)
            resolutions.append({
                "cue": raw_name, "file": target.name, "resolved_to": safe_name,
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "source": "VEBAY media warehouse SFX",
            })
            continue
        if safe_name in available:
            source_id = safe_name
        else:
            normalized = safe_name.casefold()
            source_id = next((candidate for tokens, candidate in _SEMANTIC_ALIASES
                              if any(token in normalized for token in tokens)), "")
        if not source_id:
            unsupported.append(raw_name)
            continue
        source = output / f"{source_id}.wav"
        if source.resolve() != target.resolve():
            shutil.copy2(source, target)
        resolutions.append({
            "cue": raw_name, "file": target.name, "resolved_to": source_id,
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "source": "VEBAY original designed SFX",
            "recorded_real_world_event": False,
        })
    record = {
        "schema": "vebay.scripted-sfx-resolution.v1",
        "resolutions": resolutions,
        "unsupported": unsupported,
    }
    (output / "scripted_cues.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if unsupported:
        raise FileNotFoundError(
            "unsupported scripted SFX semantics: " + ", ".join(unsupported)
            + "; import a cleared WAV or use a supported semantic cue name"
        )
    return record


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

