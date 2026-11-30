"""Data-driven narration, score and Foley production for episode packages."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import wave
from pathlib import Path

import numpy as np
from vieneu import Vieneu

RATE = 48_000


def _write(path: Path, audio: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stereo = audio if audio.ndim == 2 else np.column_stack((audio, audio))
    peak = float(np.max(np.abs(stereo))) if stereo.size else 0.0
    if peak > .98:
        stereo = stereo * (.98 / peak)
    data = np.int16(np.clip(stereo, -1, 1) * 32767)
    with wave.open(str(path), "wb") as sink:
        sink.setnchannels(2)
        sink.setsampwidth(2)
        sink.setframerate(RATE)
        sink.writeframes(data.tobytes())


def _read(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as source:
        rate, channels = source.getframerate(), source.getnchannels()
        data = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype(np.float32) / 32768
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def _resample(audio: np.ndarray, source_rate: int, samples: int) -> np.ndarray:
    if not len(audio) or samples <= 0:
        return np.zeros(max(0, samples), np.float32)
    positions = np.linspace(0, len(audio) - 1, samples)
    return np.interp(positions, np.arange(len(audio)), audio).astype(np.float32)


def _fade(length: int, attack: float = .02, release: float = .08) -> np.ndarray:
    envelope = np.ones(length, np.float32)
    a, r = min(length, int(RATE * attack)), min(length, int(RATE * release))
    if a:
        envelope[:a] = np.linspace(0, 1, a)
    if r:
        envelope[-r:] *= np.linspace(1, 0, r)
    return envelope


def _score(duration: float, seed: int) -> np.ndarray:
    """Original restrained orchestral bed; deterministic from manifest seed."""
    rng = np.random.default_rng(seed)
    n = round(duration * RATE)
    out = np.zeros(n, np.float32)
    chords = ((146.83, 174.61, 220.0), (130.81, 164.81, 196.0),
              (116.54, 146.83, 174.61), (130.81, 164.81, 220.0))
    bar = 3.0
    for index, start_sec in enumerate(np.arange(0, duration, bar)):
        start = round(start_sec * RATE)
        length = min(n - start, round(bar * RATE))
        t = np.arange(length) / RATE
        chord = chords[index % len(chords)]
        pad = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, math.tau))
                  + .18 * np.sin(2 * np.pi * f * 2 * t) for f in chord)
        pad *= (.5 - .5 * np.cos(np.minimum(1, t / .8) * np.pi))
        pad *= np.minimum(1, (bar - t) / .8)
        out[start:start + length] += .018 * pad
        for beat in (0, 1.5):
            note_start = start + round(beat * RATE)
            note_len = min(n - note_start, round(.9 * RATE))
            if note_len <= 0:
                continue
            nt = np.arange(note_len) / RATE
            freq = chord[(index + int(beat)) % len(chord)] * 2
            piano = (np.sin(2 * np.pi * freq * nt) + .35 * np.sin(4 * np.pi * freq * nt)) * np.exp(-4.2 * nt)
            out[note_start:note_start + note_len] += .035 * piano
    texture = rng.normal(0, 1, n).astype(np.float32)
    texture = np.convolve(texture, np.ones(500) / 500, mode="same")
    out += .007 * texture
    out *= np.linspace(.65, 1, n)
    return out


def _foley(event: str, duration: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = max(1, round(duration * RATE))
    t = np.arange(n) / RATE
    noise = rng.normal(0, 1, n).astype(np.float32)
    if event == "FOOTSTEP_COBBLESTONE":
        body = np.sin(2 * np.pi * 78 * t) * np.exp(-22 * t)
        grit = noise * np.exp(-35 * t)
        return .23 * body + .08 * grit
    if event == "PAPER_POST_AND_RUSTLE":
        rustle = noise - np.concatenate(([0], noise[:-1]))
        return .08 * rustle * (np.sin(np.pi * np.minimum(1, t / duration)) ** 2)
    if event == "CROWD_MURMUR_SWELL":
        bands = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, math.tau)) for f in (96, 122, 151, 189, 237))
        return (.018 * bands + .02 * np.convolve(noise, np.ones(80) / 80, mode="same")) * np.minimum(1, t / 1.2)
    if event == "FABRIC_RUSTLE_AND_BREATH":
        rustle = noise - np.concatenate(([0], noise[:-1]))
        breath = np.convolve(noise, np.ones(120) / 120, mode="same")
        return .045 * rustle * np.exp(-3 * t) + .08 * breath * np.sin(np.pi * t / duration) ** 2
    if event == "PAPER_LEAFLET_FLUTTER":
        carrier = .5 + .5 * np.sin(2 * np.pi * 8 * t)
        return .055 * (noise - np.concatenate(([0], noise[:-1]))) * carrier * _fade(n, .03, .2)
    if event == "DISTANT_CHEER_BELL":
        bell = sum(weight * np.sin(2 * np.pi * 220 * ratio * t) for ratio, weight in ((1, 1), (2.01, .45), (3.93, .22)))
        cheer = np.convolve(noise, np.ones(90) / 90, mode="same")
        return .08 * bell * np.exp(-1.25 * t) + .045 * cheer * np.minimum(1, t / .5)
    raise ValueError(f"unsupported production Foley event: {event}")


def produce(folder: Path) -> dict:
    package = json.loads((folder / "motioncanvas_package.json").read_text(encoding="utf-8"))
    script = json.loads((folder / "script.json").read_text(encoding="utf-8"))
    duration = float(package["total_sequence_duration_seconds"])
    n = round(duration * RATE)
    voice_track = np.zeros(n, np.float32)
    tts = Vieneu(mode=script["voice"]["model"])
    voice_dir = folder / "audio" / "voice_parts"
    voice_dir.mkdir(parents=True, exist_ok=True)
    voice_evidence = []
    for index, line in enumerate(script["narration"], 1):
        raw_path = voice_dir / f"line_{index:02d}.wav"
        tts.save(tts.infer(text=line["text"], voice=script["voice"]["voice_id"]), str(raw_path))
        raw, rate = _read(raw_path)
        slot = float(line["end_sec"]) - float(line["start_sec"])
        source_duration = len(raw) / rate
        if source_duration > slot:
            raise RuntimeError(
                f"voice line {index} is {source_duration:.3f}s but its declared slot is {slot:.3f}s; "
                "extend the shot timeline instead of truncating or time-stretching speech"
            )
        target = round(len(raw) * RATE / rate)
        rendered = _resample(raw, rate, target) * _fade(target)
        start = round(float(line["start_sec"]) * RATE)
        voice_track[start:start + target] += rendered[:n - start]
        voice_evidence.append({"path": str(raw_path.relative_to(folder)), "text": line["text"], "start_sec": line["start_sec"],
                               "source_duration_sec": round(source_duration, 3), "placed_duration_sec": round(target / RATE, 3),
                               "time_stretch_ratio": 1.0})

    bgm = _score(duration, int(package.get("audio_seed", 1914)))
    sfx = np.zeros(n, np.float32)
    sfx_evidence = []
    for index, cue in enumerate(package.get("sfx_timeline", []), 1):
        event = cue["event"]
        cue_audio = _foley(event, 1.8 if "CROWD" not in event else 4.0, index * 1914)
        start = round(float(cue["time_sec"]) * RATE)
        end = min(n, start + len(cue_audio))
        sfx[start:end] += cue_audio[:end - start] * float(cue.get("volume", 1))
        sfx_evidence.append({"event": event, "time_sec": cue["time_sec"], "generator": "engine.audio_production._foley", "seed": index * 1914})

    duck = np.clip(np.abs(voice_track) * 8, 0, 1)
    duck = np.convolve(duck, np.ones(2400) / 2400, mode="same")
    mix = voice_track * .92 + bgm * (.7 - .42 * duck) + sfx * .9
    _write(folder / "audio" / "voice.wav", voice_track)
    _write(folder / "audio" / "bgm.wav", bgm)
    _write(folder / "audio" / "sfx.wav", sfx)
    _write(folder / "audio" / "final_mix.wav", mix)
    report = {"status": "PASS", "evidence": {"voice": voice_evidence, "sfx": sfx_evidence,
              "bgm": {"generator": "engine.audio_production._score", "seed": int(package.get("audio_seed", 1914)), "license": "original"}},
              "voice_provider": script["voice"]["provider"], "voice_model": script["voice"]["model"],
              "voice_id": script["voice"]["voice_id"], "sample_rate": RATE, "channels": 2,
              "duration_seconds": duration}
    reports = folder / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "audio_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", type=Path)
    args = parser.parse_args()
    print(json.dumps(produce(args.episode.resolve()), ensure_ascii=False, indent=2))
