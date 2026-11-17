"""R19 probe: nod-gate rim-STRIP corroboration.

The full-crop rim-diff (probe_nod_rimdiff.py) is blink-confounded
in the beat window (a blink pair reads ~1.4M). This variant
measures ONLY the left/right rim strips of Be Nam's head disc
(x within 10px of cx+/-r, y within +/-0.6r): lateral head motion
sweeps these strips, while blinks, gaze and mouth never touch
them. Same shots/windows as probe_nod.py.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
BASE = Path("/home/hatch/workspace/agent/jobs")
OUT = Path(__file__).resolve().parent


def rightmost_disc(arr):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(mask)
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    boxes = ndimage.find_objects(lab)
    best = None
    for i in range(1, n + 1):
        if sizes[i] < 2000:
            continue
        sl = boxes[i - 1]
        ys, xs = sl
        sub = lab[sl] == i
        yy, xx = np.where(sub)
        w, h = xs.stop - xs.start, ys.stop - ys.start
        if w < 50 or h < 50 or max(w, h) / max(min(w, h), 1) > 1.6:
            continue
        c = {"cx": float(xx.mean() + xs.start),
             "cy": float(yy.mean() + ys.start),
             "r": float((w + h) / 4)}
        if best is None or c["cx"] > best["cx"]:
            best = c
    return best


def run(tag, job, shot, beat_lo, beat_hi):
    d = BASE / job / "frames" / f"shot_{shot:03d}"
    files = sorted(d.glob("f*.png"))
    f0 = np.asarray(Image.open(files[0]).convert("RGB")).astype(int)
    disc = rightmost_disc(f0)
    cx, cy, r = int(disc["cx"]), int(disc["cy"]), int(disc["r"])
    y0, y1 = int(cy - 0.6 * r), int(cy + 0.6 * r)
    strips = [(slice(y0, y1), slice(cx - r - 12, cx - r + 12)),
              (slice(y0, y1), slice(cx + r - 12, cx + r + 12))]
    series = []
    prev = None
    for fp in files:
        a = np.asarray(Image.open(fp).convert("RGB")).astype(int)
        if prev is not None:
            dd = np.abs(a - prev).sum(axis=2)
            series.append(int(sum(dd[s].sum() for s in strips)))
        prev = a
    s = np.array(series)
    voice, beat = s[40:beat_lo - 6], s[beat_lo:beat_hi]
    for name, w in (("voice", voice), ("beat", beat)):
        nz = w[w > 0]
        print(f"{tag} #{shot} {name}: n={len(w)} frozen={int((w == 0).sum())} "
              f"nz_med={int(np.median(nz)) if len(nz) else 0} "
              f"nz_max={int(nz.max()) if len(nz) else 0} max={int(w.max())}")
    print(f"    {tag} beat values: {[int(v) for v in beat]}")
    return {"shot": shot, "disc": disc,
            "voice": {"frozen": int((voice == 0).sum()), "n": len(voice),
                      "max": int(voice.max()),
                      "nz_med": int(np.median(voice[voice > 0]))},
            "beat": {"frozen": int((beat == 0).sum()), "n": len(beat),
                     "max": int(beat.max()),
                     "nz_med": int(np.median(beat[beat > 0]))
                     if (beat > 0).any() else 0,
                     "values": [int(v) for v in beat]},
            "series": [int(v) for v in s]}


def main():
    res = {"R20": run("R20", "req_c15fc20a2a07", 11, 121, 129),
           "R19": run("R19", "req_020fca22ae34", 11, 121, 129)}
    (OUT / "nod_rimstrip_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote nod_rimstrip_r20.json")


if __name__ == "__main__":
    main()
