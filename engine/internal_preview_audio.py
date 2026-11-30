"""Generate clearly-labelled original music and Foley for internal previews.

This module never synthesizes or labels tones as spoken narration.  Cue timing
comes from an episode JSON package and the generator is reusable across stories.
"""
from __future__ import annotations

import argparse
import json
import math
import wave
from pathlib import Path

import numpy as np

RATE = 48_000


def write_wav(path: Path, audio: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > .96:
        audio = audio * (.96 / peak)
    stereo = np.column_stack((audio, audio))
    with wave.open(str(path), "wb") as sink:
        sink.setnchannels(2); sink.setsampwidth(2); sink.setframerate(RATE)
        sink.writeframes((np.clip(stereo, -1, 1) * 32767).astype("<i2").tobytes())


def envelope(length: int, attack=.01, release=.08) -> np.ndarray:
    result = np.ones(length, np.float32)
    a, r = min(length, round(attack * RATE)), min(length, round(release * RATE))
    if a: result[:a] = np.linspace(0, 1, a)
    if r: result[-r:] *= np.linspace(1, 0, r)
    return result


def music(duration: float, rng: np.random.Generator) -> np.ndarray:
    n = round(duration * RATE); out = np.zeros(n, np.float32)
    notes = (196.0, 246.94, 293.66, 329.63, 293.66, 246.94, 220.0, 261.63)
    for index, start_sec in enumerate(np.arange(0, duration, .5)):
        start = round(start_sec * RATE); length = min(round(.42 * RATE), n - start)
        t = np.arange(length) / RATE; freq = notes[index % len(notes)]
        pluck = (np.sin(math.tau * freq * t) + .28 * np.sin(math.tau * freq * 2 * t)) * np.exp(-8.2 * t)
        out[start:start + length] += .075 * pluck
    t = np.arange(n) / RATE
    out += .018 * np.sin(math.tau * 98 * t) * (.65 + .35 * np.sin(math.tau * .5 * t))
    out += rng.normal(0, .0008, n)
    return out


def foley(event: str, duration: float, rng: np.random.Generator) -> np.ndarray:
    n = max(1, round(duration * RATE)); t = np.arange(n) / RATE
    noise = rng.normal(0, 1, n).astype(np.float32)
    if event == "FOOTSTEP_COBBLESTONE":
        return (.24 * np.sin(math.tau * 74 * t) * np.exp(-24 * t) + .055 * noise * np.exp(-38 * t))
    if event == "SUITCASE_ROLL":
        grit = noise - np.concatenate(([0], noise[:-1]))
        pulse = .55 + .45 * np.sin(math.tau * (5.5 + 2.2 * t / max(.1, duration)) * t)
        return .028 * grit * pulse * envelope(n, .25, .35) + .025 * np.sin(math.tau * 42 * t) * envelope(n, .2, .3)
    if event == "WHEEL_ACCELERATION":
        phase = math.tau * (110 * t + 165 * t * t)
        return .045 * np.sin(phase) * envelope(n, .08, .18) + .022 * noise * envelope(n, .05, .2)
    if event == "WHOOSH_LIGHT":
        smooth = np.convolve(noise, np.ones(24) / 24, mode="same")
        return .16 * smooth * np.sin(np.pi * np.minimum(1, t / max(.01, duration))) ** 2
    if event == "CURB_IMPACT":
        return .42 * np.sin(math.tau * 62 * t) * np.exp(-18 * t) + .12 * noise * np.exp(-40 * t)
    if event == "FABRIC_RECOVERY":
        diff = noise - np.concatenate(([0], noise[:-1]))
        return .055 * diff * envelope(n, .03, .2)
    raise ValueError(f"unsupported internal-preview Foley event: {event}")


def produce(spec_path: Path, output: Path) -> dict:
    spec = json.loads(spec_path.read_text(encoding="utf-8")); duration = float(spec["duration_seconds"])
    rng = np.random.default_rng(int(spec.get("seed", 1))); n = round(duration * RATE)
    bgm = music(duration, rng) * float(spec.get("music", {}).get("gain", .5))
    sfx = np.zeros(n, np.float32); evidence = []
    for cue in spec.get("cues", []):
        seconds = float(cue.get("duration", .38)); sound = foley(cue["event"], seconds, rng) * float(cue.get("gain", 1))
        start = round(float(cue["time"]) * RATE); end = min(n, start + len(sound)); sfx[start:end] += sound[:end - start]
        evidence.append({"event": cue["event"], "time": cue["time"], "generator": "engine.internal_preview_audio.foley", "license": "original"})
    mix = bgm + sfx
    write_wav(output / "bgm.wav", bgm); write_wav(output / "sfx.wav", sfx); write_wav(output / "final_mix.wav", mix)
    report = {"status": "INTERNAL_PREVIEW", "duration_seconds": duration, "sample_rate": RATE,
              "music": {"generator": "engine.internal_preview_audio.music", "license": "original"},
              "sfx": evidence, "narration": spec.get("narration", {}), "commercial_release_allowed": False}
    (output / "audio_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--spec", type=Path, required=True); parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(); print(json.dumps(produce(args.spec.resolve(), args.output.resolve()), ensure_ascii=True, indent=2))
