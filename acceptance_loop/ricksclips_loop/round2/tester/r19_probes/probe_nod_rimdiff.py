"""R19 probe: nod-gate corroboration via head rim-diff.

Same shots as probe_nod.py (R19 #11 / R18 #13, Be Nam's head).
Crop 500x500 around the f0 disc centre; the mouth box (lower
disc) and the subtitle rows are masked out, so the diff series
measures head-rim motion only. The pose is quantized (all idle
sines run on the fixation grid), so most pairs are frozen and
the STEP SIZE at dwell boundaries discriminates: nod steps sweep
the rim laterally (~5px screen), sway/bob-only steps are <2px.
Compare nonzero-pair diffs in the voice window vs the beat.
A wall patch inside the crop must stay diff 0 (fixed camera).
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


def run(tag, job, shot, beat_lo):
    d = BASE / job / "frames" / f"shot_{shot:03d}"
    files = sorted(d.glob("f*.png"))
    f0 = np.asarray(Image.open(files[0]).convert("RGB")).astype(int)
    disc = rightmost_disc(f0)
    cx, cy, r = int(disc["cx"]), int(disc["cy"]), int(disc["r"])
    bx, by = max(0, cx - 250), max(0, cy - 250)
    # Mouth box in crop coords (lower disc), subtitle rows masked.
    mcx, mcy = cx - bx, cy - by
    mx0, mx1 = int(mcx - 0.55 * r), int(mcx + 0.55 * r)
    my0, my1 = int(mcy + 0.20 * r), int(mcy + 0.85 * r)
    # Wall patch: upper-left corner of the crop (verify static).
    wall = (slice(0, 80), slice(0, 120))
    series, wall_max = [], 0
    prev = None
    for fp in files:
        a = np.asarray(Image.open(fp).convert("RGB")).astype(int)
        a = a[by:by + 500, bx:bx + 500]
        if prev is not None:
            dd = np.abs(a - prev).sum(axis=2)
            wall_max = max(wall_max, int(dd[wall].max()))
            m = dd.copy()
            m[my0:my1, mx0:mx1] = 0
            m[430:500, :] = 0  # subtitle rows
            series.append(int(m.sum()))
        prev = a
    s = np.array(series)
    voice = s[40:beat_lo - 6]
    beat = s[beat_lo:beat_hi(tag)]
    nz_v = voice[voice > 0]
    nz_b = beat[beat > 0]
    res = {"shot": shot, "n_frames": len(files), "disc": disc,
           "box_origin": [bx, by], "wall_max": wall_max,
           "voice": {"n": len(voice), "frozen": int((voice == 0).sum()),
                     "nonzero_median": int(np.median(nz_v)) if len(nz_v) else 0,
                     "nonzero_max": int(nz_v.max()) if len(nz_v) else 0,
                     "max": int(voice.max())},
           "beat": {"n": len(beat), "frozen": int((beat == 0).sum()),
                    "nonzero_median": int(np.median(nz_b)) if len(nz_b) else 0,
                    "nonzero_max": int(nz_b.max()) if len(nz_b) else 0,
                    "max": int(beat.max()),
                    "values": [int(v) for v in beat]},
           "series": [int(v) for v in s]}
    print(f"{tag} #{shot}: wall_max={wall_max} voice: frozen "
          f"{res['voice']['frozen']}/{len(voice)} nz_med={res['voice']['nonzero_median']} "
          f"nz_max={res['voice']['nonzero_max']}")
    print(f"    beat: frozen {res['beat']['frozen']}/{len(beat)} "
          f"nz_med={res['beat']['nonzero_median']} nz_max={res['beat']['nonzero_max']} "
          f"values={res['beat']['values']}")
    return res


def beat_hi(tag):
    return {"R19": 129, "R18": 123}[tag]


def main():
    res = {"R19": run("R19", "req_020fca22ae34", 11, 121),
           "R18": run("R18", "req_013ab41d5b88", 13, 115)}
    (OUT / "nod_rimdiff.json").write_text(json.dumps(res, indent=1))
    print("wrote nod_rimdiff.json")


if __name__ == "__main__":
    main()
