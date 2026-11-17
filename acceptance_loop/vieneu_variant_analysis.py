"""Objective expressiveness analysis of the 9 Thiện Minh emotion variants.
Measures what can be measured without ears: pitch variation, energy dynamics,
speech rate, pause structure, tail behavior (cue audibility), clipping.
Ranks variants by measured expressiveness; Mai's ears remain final."""
import json
from pathlib import Path

import numpy as np
import soundfile as sf

D = Path.home() / "workspace" / "acceptance_loop" / "vieneu_emotion_variants"
CHARS = {"L001": 65, "L002": 84, "L019": 147}


def f0_track(y, sr):
    """Median-filtered F0 via autocorrelation on 50ms windows, 25ms hop."""
    win = int(0.05 * sr)
    hop = int(0.025 * sr)
    f0s = []
    for start in range(0, len(y) - win, hop):
        seg = y[start:start + win].astype(np.float64)
        seg = seg - seg.mean()
        rms = np.sqrt(np.mean(seg ** 2))
        if rms < 0.02:
            continue
        corr = np.correlate(seg, seg, mode="full")[win - 1:]
        # F0 search 70-400 Hz
        lo, hi = int(sr / 400), int(sr / 70)
        if hi >= len(corr):
            continue
        peak = lo + int(np.argmax(corr[lo:hi]))
        if corr[peak] <= 0:
            continue
        f0s.append(sr / peak)
    return np.array(f0s)


def analyze(path):
    y, sr = sf.read(str(path))
    if y.ndim > 1:
        y = y[:, 0]
    dur = len(y) / sr
    rms = float(np.sqrt(np.mean(y ** 2)))
    peak = float(np.max(np.abs(y)))
    # energy dynamics: RMS per 100ms window
    w = int(0.1 * sr)
    wins = [y[i:i + w] for i in range(0, len(y) - w + 1, w)]
    er = np.array([np.sqrt(np.mean(s ** 2)) for s in wins])
    er_nz = er[er > 0.01]
    pause_frac = float(np.mean(er < 0.01))
    f0 = f0_track(y, sr)
    f0_med = float(np.median(f0)) if len(f0) else 0.0
    f0_iqr = float(np.percentile(f0, 75) - np.percentile(f0, 25)) if len(f0) else 0.0
    f0_p95 = float(np.percentile(f0, 95)) if len(f0) else 0.0
    f0_p05 = float(np.percentile(f0, 5)) if len(f0) else 0.0
    # tail energy (last 0.6s) vs body: cue audibility probe
    tail = y[int(max(0, len(y) - 0.6 * sr)):]
    tail_rms = float(np.sqrt(np.mean(tail ** 2))) if len(tail) else 0.0
    return {
        "dur": round(dur, 2), "rms": round(rms, 4), "peak": round(peak, 3),
        "energy_std": round(float(np.std(er_nz)), 4) if len(er_nz) else 0.0,
        "energy_cv": round(float(np.std(er_nz) / np.mean(er_nz)), 3) if len(er_nz) else 0.0,
        "pause_frac": round(pause_frac, 3),
        "f0_med": round(f0_med, 1), "f0_iqr": round(f0_iqr, 1),
        "f0_range": round(f0_p95 - f0_p05, 1),
        "tail_rms": round(tail_rms, 4),
    }


rows = {}
for wav in sorted(D.glob("*.wav")):
    name = wav.stem
    lid = name.split("_")[1]
    m = analyze(wav)
    m["chars_per_sec"] = round(CHARS[lid] / m["dur"], 1)
    rows[name] = m
    print(name, json.dumps(m, ensure_ascii=False), flush=True)

print("\n== per-line ranking by expressiveness (f0_iqr + energy_cv) ==", flush=True)
for lid in ("L001", "L002", "L019"):
    fam = {k: v for k, v in rows.items() if f"_{lid}_" in k}
    score = {k: v["f0_iqr"] / 10.0 + v["energy_cv"] for k, v in fam.items()}
    for k in sorted(score, key=score.get, reverse=True):
        print(f"{lid} {k}: score={score[k]:.2f} f0_iqr={fam[k]['f0_iqr']} energy_cv={fam[k]['energy_cv']} tail_rms={fam[k]['tail_rms']} pause={fam[k]['pause_frac']}", flush=True)
