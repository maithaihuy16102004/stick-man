"""Audio v4: real Vietnamese TTS (reused v3 narration) + real SFX files.

Narration: ~/workspace/acceptance_loop/v3/narration/line1-5.wav — the same
real TTS used in v3 (voice avocado_v2:MAI_03, speed 1.00x), durations
measured by ffprobe: 3.552 / 3.768 / 3.600 / 3.792 / 3.792 s.
Timeline is fitted to the voice (21.404 s); nothing is truncated or sped up.

SFX — REAL catalog files (verified with ffprobe, decoded before use):
  meme_065 taco_bell_bong.mp3 (1.91 s)   door bell, hotel entry 4.85 s
  money_soundfx.mp3 (3.06 s)            money handoff 6.30 s
  whoosh_sfx.mp3 (0.98 s)               train arrives 9.00 s
  whoosh_wind.mp3 (0.65 s)              train departs 12.30 s
  meme_001 vine_boom_sound.mp3 (1.25 s) twist sting 13.00 s
  meme_014 sad_violin_the_meme_one.mp3 (4.55 s) twist embarrassment 13.60 s
  anime_wow.mp3 (4.18 s, gain 0.3)      payoff surprise 17.60 s
SYNTHESISED (disclosed — no matching file exists in the catalog):
  footsteps (short noise taps synced to the walk cycle),
  paper rustle (0.3 s noise at the handoff), train chug pulses (SH03),
  quiet room tone. Music: assets/bgm/documentary_thoughtful.mp3, ducked
  to -14 dB under narration.

Stems exported separately: narration, foley, memes, ambience, music,
master_mix. All 48 kHz mono WAV, master exactly TOTAL seconds.
"""
import math
import random
import struct
import subprocess
import wave
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
NARR = Path("/home/hatch/workspace/acceptance_loop/v3/narration")
MEMES = Path("/home/hatch/workspace/video-upstream/assets/memes")
BGM = Path("/home/hatch/workspace/video-upstream/assets/bgm/documentary_thoughtful.mp3")
OUT = BASE / "out"
SR = 48000
TOTAL = 21.404
LINE_OFFSET = 0.3
SHOTS = [(0.0, 4.752), (4.752, 4.168), (8.92, 4.0), (12.92, 4.192), (17.112, 4.292)]


def decode_to_wav(src: Path, dst: Path) -> float:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src),
                    "-ar", str(SR), "-ac", "1", str(dst)], check=True)
    with wave.open(str(dst), "rb") as wf:
        return wf.getnframes() / wf.getframerate()


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        assert wf.getframerate() == SR and wf.getnchannels() == 1
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0


def write_wav(path: Path, samples: np.ndarray):
    s = np.clip(samples, -0.999, 0.999)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(struct.pack(f"<{len(s)}h", *(s * 32767).astype(np.int16)))


def add(dst: np.ndarray, src: np.ndarray, t0: float, gain: float = 1.0):
    i0 = int(t0 * SR)
    n = min(len(src), len(dst) - i0)
    if n <= 0:
        return
    dst[i0:i0 + n] += src[:n] * gain


def footstep_taps():
    """Synthesised footstep taps, synced to the walk cycle in SH01/SH03/SH05.
    Walk phase advances pi per step; contacts at phase 0 and pi. Step
    duration ~0.55 s while walking (SH01 0.3-3.4 s, SH02 walk-in 5.0-5.7 s,
    SH03 9.2-11.5 s, SH05 17.4-19.5 s)."""
    random.seed(11)
    sig = np.zeros(int(TOTAL * SR))
    for (t0, t1) in ((0.3, 3.4), (5.0, 5.7), (9.2, 11.5), (17.4, 19.5)):
        t = t0
        while t < t1:
            n = int(0.07 * SR)
            env = np.linspace(1, 0, n)
            tap = np.random.randn(n) * env * 0.25
            # low-pass-ish: smooth the noise
            tap = np.convolve(tap, np.ones(8) / 8, mode="same")
            add(sig, tap, t, 1.0)
            t += 0.55
    return sig


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = BASE / "audio_tmp"
    tmp.mkdir(exist_ok=True)
    n_total = int(TOTAL * SR)
    narration = np.zeros(n_total)
    foley = np.zeros(n_total)
    memes = np.zeros(n_total)
    ambience = np.zeros(n_total)
    music = np.zeros(n_total)

    # --- narration (real TTS, measured durations) ---
    for i, (start, _) in enumerate(SHOTS, 1):
        wav = NARR / f"line{i}.wav"
        data = read_wav(wav)
        dur = len(data) / SR
        print(f"line{i}: {dur:.3f}s", flush=True)
        add(narration, data, start + LINE_OFFSET, 0.9)

    # --- foley (synthesised, disclosed) ---
    foley += footstep_taps()
    random.seed(7)
    rustle = np.random.randn(int(0.3 * SR)) * np.linspace(1, 0, int(0.3 * SR)) * 0.12
    add(foley, rustle, 6.30, 1.0)
    # train chug pulses under SH03
    t = 9.3
    while t < 12.7:
        pulse = np.sin(2 * np.pi * 70 * np.arange(int(0.12 * SR)) / SR) \
            * np.linspace(1, 0, int(0.12 * SR)) * 0.15
        add(foley, pulse, t, 1.0)
        t += 0.4
    # quiet room tone
    ambience += 0.02 * np.sin(2 * np.pi * 110 * np.arange(n_total) / SR)

    # --- memes (REAL catalog files) ---
    real_sfx = [
        ("taco_bell_bong.mp3", 4.85, 0.6),
        ("money_soundfx.mp3", 6.30, 0.5),
        ("whoosh_sfx.mp3", 9.00, 0.7),
        ("whoosh_wind.mp3", 12.30, 0.7),
        ("vine_boom_sound.mp3", 13.00, 0.6),
        ("sad_violin_the_meme_one.mp3", 13.60, 0.35),
        ("anime_wow.mp3", 17.60, 0.5),
    ]
    for fname, t0, gain in real_sfx:
        src = MEMES / fname
        assert src.exists(), f"missing SFX file: {src}"
        dst = tmp / (Path(fname).stem + ".wav")
        dur = decode_to_wav(src, dst)
        print(f"SFX real: {fname} {dur:.2f}s @ {t0}s gain {gain}", flush=True)
        add(memes, read_wav(dst), t0, gain)

    # --- music (real BGM file, ducked -14 dB under narration) ---
    bgm_wav = tmp / "bgm.wav"
    decode_to_wav(BGM, bgm_wav)
    bgm = read_wav(bgm_wav)[:n_total]
    # The catalog BGM files are mastered very quietly (RMS ~0.002,
    # peak -40 dBFS) — normalise to an audible bed RMS 0.02 first,
    # otherwise the music is inaudible under the narration.
    bgm_rms = float(np.sqrt(np.mean(bgm ** 2))) if len(bgm) else 0.0
    if bgm_rms > 0:
        bgm = bgm * (0.02 / bgm_rms)
        print(f"BGM normalised: source RMS {bgm_rms:.4f} -> bed RMS 0.02",
              flush=True)
    # ducking envelope: 0.35x during narration windows, 1.0x in gaps
    env = np.ones(n_total)
    for i, (start, _) in enumerate(SHOTS, 1):
        with wave.open(str(NARR / f"line{i}.wav"), "rb") as wf:
            dur = wf.getnframes() / wf.getframerate()
        a = int((start + LINE_OFFSET) * SR)
        b = int((start + LINE_OFFSET + dur) * SR)
        env[a:b] = 0.35
    # smooth the ducking edges (0.15 s ramps)
    k = int(0.15 * SR)
    env = np.convolve(env, np.ones(k) / k, mode="same")
    music = bgm * env

    master = narration + foley + memes + ambience + music
    for name, stem in (("narration", narration), ("foley", foley),
                       ("memes", memes), ("ambience", ambience),
                       ("music", music), ("master_mix", master)):
        write_wav(OUT / f"eiffel_16x9_v4_{name}.wav", stem)
    with wave.open(str(OUT / "eiffel_16x9_v4_master_mix.wav"), "rb") as wf:
        measured = wf.getnframes() / wf.getframerate()
    assert abs(measured - TOTAL) < 0.01, f"master {measured}s != {TOTAL}s"
    print(f"master mix measured: {measured:.3f}s == timeline {TOTAL}s — OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
