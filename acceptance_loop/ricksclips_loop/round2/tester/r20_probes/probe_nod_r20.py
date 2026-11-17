"""R19 probe: speech-locked nod (claim 3) + R15-D1 step hold.

Claim 3: the talk nod must STOP during the post-voice beat.
Mechanism: head_look moves the whole head disc laterally
(rig: head_x = neck + sin(lean+head_look)*0.6r; amp 0.08 ->
~+/-5px staging, ~+/-12px screen at reaction scale), while the
breathing bob moves it vertically. So the head-disc CENTRE-X
track isolates the nod from the bob: quantized steps during
the voice span, flat during the beat. The mouth/gaze move
features INSIDE the disc and shift the mask centroid by <1px
in x (mouth is centred; pupils are small).

Shot: R19 Loop 01 #11 (reaction SC04_SH02, speaker Be Nam,
dialogue, 130 frames, voice 5.04s -> beat = frames 121-129).
Control: R18 #13 (same directive shot, 124 frames, voice 4.8s
-> beat = frames 115-123), where the nod ran free through the
beat. Events end at local 1.6s (f38); the voice window starts
at f40. Be Nam = rightmost disc (orange hat).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
BASE = Path("/home/hatch/workspace/agent/jobs")
OUT = Path(__file__).resolve().parent


def discs(arr, min_area=2000):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(mask)
    if n == 0:
        return []
    sizes = np.bincount(lab.ravel())
    boxes = ndimage.find_objects(lab)
    out = []
    for i in range(1, n + 1):
        if sizes[i] < min_area:
            continue
        sl = boxes[i - 1]
        ys, xs = sl
        sub = lab[sl] == i
        yy, xx = np.where(sub)
        w, h = xs.stop - xs.start, ys.stop - ys.start
        if w < 50 or h < 50 or max(w, h) / max(min(w, h), 1) > 1.6:
            continue
        out.append({"cx": float(xx.mean() + xs.start),
                    "cy": float(yy.mean() + ys.start),
                    "r": float((w + h) / 4), "area": int(sizes[i])})
    return sorted(out, key=lambda d: d["cx"])


def track(job, shot):
    d = BASE / job / "frames" / f"shot_{shot:03d}"
    files = sorted(d.glob("f*.png"))
    rows = []
    for i, fp in enumerate(files):
        arr = np.asarray(Image.open(fp).convert("RGB")).astype(int)
        ds = discs(arr)
        # Be Nam: rightmost disc.
        b = ds[-1] if ds else None
        rows.append({"f": i, "n_discs": len(ds),
                     "cx": round(b["cx"], 1) if b else None,
                     "cy": round(b["cy"], 1) if b else None,
                     "r": round(b["r"], 1) if b else None})
    return rows


def window_stats(rows, lo, hi, key="cx"):
    vals = [r[key] for r in rows[lo:hi + 1] if r[key] is not None]
    vals = np.array(vals)
    steps = np.abs(np.diff(vals)) if len(vals) > 1 else np.array([0.0])
    return {"n": len(vals), "min": round(float(vals.min()), 1),
            "max": round(float(vals.max()), 1),
            "range": round(float(vals.max() - vals.min()), 1),
            "std": round(float(vals.std()), 2),
            "max_step": round(float(steps.max()), 1),
            "median_step": round(float(np.median(steps)), 1),
            "distinct": len(set(np.round(vals, 1))),
            "values": [round(float(v), 1) for v in vals]}


def main():
    res = {}
    cases = {"R20": ("req_c15fc20a2a07", 11, 121, 129),
             "R19": ("req_020fca22ae34", 11, 121, 129)}
    for tag, (job, shot, beat_lo, beat_hi) in cases.items():
        rows = track(job, shot)
        voice = window_stats(rows, 40, beat_lo - 6)
        beat = window_stats(rows, beat_lo, beat_hi)
        beat_cy = window_stats(rows, beat_lo, beat_hi, key="cy")
        voice_cy = window_stats(rows, 40, beat_lo - 6, key="cy")
        res[tag] = {"n_frames": len(rows), "shot": shot,
                    "voice_cx": voice, "beat_cx": beat,
                    "voice_cy": voice_cy, "beat_cy": beat_cy,
                    "rows": rows}
        print(f"{tag} #{shot}: voice cx range={voice['range']} std={voice['std']} "
              f"max_step={voice['max_step']} distinct={voice['distinct']}")
        print(f"    beat cx range={beat['range']} std={beat['std']} "
              f"max_step={beat['max_step']} distinct={beat['distinct']} "
              f"values={beat['values']}")
        print(f"    beat cy range={beat_cy['range']} (bob alive), "
              f"voice cy range={voice_cy['range']}")
    (OUT / "nod_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote nod_r20.json")


if __name__ == "__main__":
    main()
