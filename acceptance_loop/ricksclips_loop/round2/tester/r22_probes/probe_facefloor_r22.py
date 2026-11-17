"""R22 probe: face-size floor. Loop 02 #22 (lead Bé Tí) + Loop 01
#9/#11/#12 reaction framings, R21 vs R22.

Head discs: face-fill (247,243,232) diff-sum < 40, components
>= 2000px (reaction shots may hold smaller discs). Diameter =
bbox height (discs are round; height avoids hair/hat width
noise). Half-cut check: disc bbox touching a frame edge
(x==0/x==1919/y==0/y==1079) with the disc centre inside the
frame = head clipped by the crop. Fully-out check: a staged
character with no disc at all.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R21": {"L01": "req_92bfac980854", "L02": "req_7fb12d9d28be"},
        "R22": {"L01": "req_51209f418a59", "L02": "req_d9fba13153f5"}}
OUT = Path(__file__).resolve().parent / "facefloor_r22.json"
FACE = np.array([247, 243, 232])

SHOTS = {"L02": {22: 117, 23: 65, 25: 73, 20: 93, 13: 89},
         "L01": {9: 101, 11: 129, 12: 76, 2: 89}}


def frame_files(job, shot):
    d = BASE / job / "frames" / f"shot_{shot:03d}"
    return sorted(d.glob("f*.png"))


def frame(job, shot, f):
    p = BASE / job / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def discs(a, min_area=2000):
    m = np.abs(a - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(m)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) >= min_area:
            out.append({"area": int(len(xs)), "cx": round(float(xs.mean()), 1),
                        "cy": round(float(ys.mean()), 1),
                        "diam_h": int(ys.max() - ys.min()),
                        "diam_w": int(xs.max() - xs.min()),
                        "bbox": [int(xs.min()), int(xs.max()),
                                 int(ys.min()), int(ys.max())],
                        "edge_touch": bool(xs.min() == 0 or xs.max() == 1919
                                           or ys.min() == 0 or ys.max() == 1079)})
    return sorted(out, key=lambda d: d["cx"])


def main():
    res = {}
    for rnd in ("R21", "R22"):
        for loop, shots in SHOTS.items():
            for shot, n in shots.items():
                nfiles = len(frame_files(JOBS[rnd][loop], shot))
                n = min(n, nfiles)
                series = {}
                for f in sorted({0, n // 3, n // 2, (2 * n) // 3, n - 1}):
                    a = frame(JOBS[rnd][loop], shot, f)
                    series[f] = discs(a)
                res[f"{rnd}_{loop}_s{shot}"] = series
                for f, ds in series.items():
                    print(rnd, loop, "shot", shot, "f%02d" % f,
                          [(d["cx"], d["cy"], d["diam_h"], d["edge_touch"])
                           for d in ds])
    # #22 lead diameter track, every 6th frame, both rounds
    for rnd in ("R21", "R22"):
        nfiles = len(frame_files(JOBS[rnd]["L02"], 22))
        track = []
        for f in range(0, nfiles, 6):
            a = frame(JOBS[rnd]["L02"], 22, f)
            ds = discs(a)
            track.append({"f": f, "discs": ds})
        res[f"{rnd}_L02_s22_track"] = track
    # Save half-size mid-frame stills of #22 + L01 #9/#11 for viewing
    for rnd in ("R21", "R22"):
        for loop, shot, f in (("L02", 22, 58), ("L01", 9, 50),
                              ("L01", 11, 64), ("L02", 23, 32)):
            p = BASE / JOBS[rnd][loop] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
            im = Image.open(p)
            im.resize((960, 540)).save(
                Path(__file__).resolve().parent /
                f"ff_{loop.lower()}_s{shot}_f{f}_{rnd.lower()}.png")
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
