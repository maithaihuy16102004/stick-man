"""R22 probe: Loop 02 #0 turn (R21 vs R22) — head-disc track plus
front-view arm motion. R21: exactly one front frame (f48) with
fixed hanging arms. R22: arms project from the rig, so the arm
ink must MOVE across the turn window and differ from R21 at f48.

Arm measurement: ink mask (RGB sum < 200) in the band below the
head disc and above the knees, split into left/right of the
torso centre; report per-frame ink bbox + hand extremes. The
decisive evidence is the viewed f48 pair (still saved half-size)
plus the R21->R22 arm-band diff at f48.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R21": "req_7fb12d9d28be", "R22": "req_d9fba13153f5"}
OUT = Path(__file__).resolve().parent / "turn_r22.json"
FACE = np.array([247, 243, 232])


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def discs(a, min_area=3000):
    m = np.abs(a - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(m)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) >= min_area:
            out.append({"area": int(len(xs)), "cx": round(float(xs.mean()), 1),
                        "cy": round(float(ys.mean()), 1),
                        "bbox": [int(xs.min()), int(xs.max()),
                                 int(ys.min()), int(ys.max())]})
    return sorted(out, key=lambda d: -d["area"])


def main():
    res = {}
    for job in ("R21", "R22"):
        track = {}
        for f in list(range(40, 56)) + [60, 70, 80, 100]:
            a = frame(job, 0, f)
            ds = discs(a)
            d = ds[0] if ds else None
            rec = {"disc": d}
            if d:
                # Arm band: below head bottom, above y=900; ink mask.
                y0 = d["bbox"][3] + 5
                ink = (a[y0:900, :, :].sum(axis=2) < 200)
                ys, xs = np.where(ink)
                if len(xs):
                    rec["arm_ink_px"] = int(ink.sum())
                    rec["arm_x_range"] = [int(xs.min()), int(xs.max())]
                    rec["arm_y_max"] = int(ys.max() + y0)
                    # Hands: lowest ink clusters left/right of torso cx.
                    rec["torso_cx"] = d["cx"]
            track[f] = rec
        res[f"turn_{job}"] = track
        for f, r in track.items():
            print(job, "f%02d" % f, r)
    # R21->R22 diff at f48 in the arm band + whole frame
    a, b = frame("R21", 0, 48), frame("R22", 0, 48)
    d = np.any(a != b, axis=2)
    res["f48_diff_total"] = int(d.sum())
    ds = discs(b)
    if ds:
        y0 = ds[0]["bbox"][3] + 5
        res["f48_armband_diff"] = int(d[y0:900, :].sum())
    print("f48 diff total:", res["f48_diff_total"],
          "armband:", res.get("f48_armband_diff"))
    # Save half-size f48 pair for viewing
    for job in ("R21", "R22"):
        im = Image.open(BASE / JOBS[job] / "frames" / "shot_000" / "f0048.png")
        im.resize((960, 540)).save(
            Path(__file__).resolve().parent / f"turn_f48_{job.lower()}.png")
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
