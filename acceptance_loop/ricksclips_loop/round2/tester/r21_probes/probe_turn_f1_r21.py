"""R21 probe: Loop 02 #0 turn disc track (R20 vs R21) + Loop 02 #18
brass-key track across the HAND_OVER/RECEIVE windows (R21).

Face mask: (247,243,232) diff-sum < 40, largest component >= 3000px.
Brass mask: (203,160,72) diff-sum < 60, components >= 40px.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

BASE = Path("/home/hatch/workspace/agent/jobs")
OUT = Path(__file__).resolve().parent / "turn_f1_r21.json"
FACE = np.array([247, 243, 232])
BRASS = np.array([203, 160, 72])


def disc(a):
    m = np.abs(a - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(m)
    best = None
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) >= 3000 and (best is None or len(xs) > best[0]):
            best = (len(xs), round(float(xs.mean()), 1),
                    round(float(ys.mean()), 1))
    return best


def main():
    res = {}
    for job, tag in (("req_9525d57a99ee", "R20"),
                     ("req_7fb12d9d28be", "R21")):
        track = {}
        for f in list(range(40, 56)) + [60, 70, 80]:
            a = np.asarray(Image.open(
                BASE / job / "frames" / "shot_000" / f"f{f:04d}.png"
                ).convert("RGB")).astype(int)
            track[f] = disc(a)
        res[f"turn_{tag}"] = track
        print(tag, "turn track:", track)
    # #18 brass + discs, R21 only (#18 byte-identical R20->R21).
    track = {}
    for f in (0, 6, 12, 18, 24, 30, 36, 42, 48, 60, 80):
        a = np.asarray(Image.open(
            BASE / "req_7fb12d9d28be" / "frames" / "shot_018"
            / f"f{f:04d}.png").convert("RGB")).astype(int)
        m = np.abs(a - BRASS).sum(axis=2) < 60
        lab, n = ndimage.label(m)
        comps = []
        for i in range(1, n + 1):
            ys, xs = np.where(lab == i)
            if len(xs) >= 40:
                comps.append((len(xs), round(float(xs.mean())),
                              round(float(ys.mean()))))
        comps.sort(reverse=True)
        fm = np.abs(a - FACE).sum(axis=2) < 40
        lab2, n2 = ndimage.label(fm)
        discs = []
        for i in range(1, n2 + 1):
            ys, xs = np.where(lab2 == i)
            if len(xs) >= 3000:
                discs.append((len(xs), round(float(xs.mean())),
                              round(float(ys.mean()))))
        track[f] = {"brass": comps[:4],
                    "discs": sorted(discs, key=lambda t: t[1])}
        print("f%02d" % f, track[f])
    res["f1_R21"] = track
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
