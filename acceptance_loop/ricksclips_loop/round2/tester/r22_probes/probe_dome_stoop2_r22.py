"""R22 probe (2nd pass): dome chord geometry + stoop head-vs-feet.

Dome: mask the shaded dome colour (59,85,90)+-20 in the dome
window; report the component bbox and the bottom-row width
ratio (flat chord => bottom row nearly max width; full ellipse
=> bottom row tapers).

Stoop: Bà Tư head-disc cx vs planted-feet midpoint x in Loop 02
#17 (same crop both rounds) and #20 (crop changed; within-frame
offset is crop-invariant). Feet = dark components in the ground
band of Bà Tư's column. An/Bé Tí discs are the control (must be
identical R21->R22 in #17).
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R21": "req_7fb12d9d28be", "R22": "req_d9fba13153f5"}
OUT = Path(__file__).resolve().parent / "dome_stoop2_r22.json"
FACE = np.array([247, 243, 232])


def frame(job, shot, f):
    d = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}"
    nfiles = len(list(d.glob("f*.png")))
    f = min(f, nfiles - 1)
    p = d / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def discs(a, min_area=2000):
    m = np.abs(a - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(m)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) >= min_area:
            out.append({"cx": round(float(xs.mean()), 1),
                        "cy": round(float(ys.mean()), 1),
                        "diam": int(ys.max() - ys.min())})
    return sorted(out, key=lambda d: d["cx"])


def dome(a):
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    m = (np.abs(r - 59) < 20) & (np.abs(g - 85) < 20) & (np.abs(b - 90) < 20)
    m[:150, :] = False; m[450:, :] = False
    m[:, :900] = False; m[:, 1500:] = False
    lab, n = ndimage.label(m)
    best = None
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) > 500 and (best is None or len(xs) > best[0]):
            best = (len(xs), xs, ys)
    if best is None:
        return None
    _, xs, ys = best
    yb = int(ys.max())
    widths = [int((ys == y).sum()) for y in range(int(ys.min()), yb + 1)]
    return {"area": int(len(xs)),
            "bbox": [int(xs.min()), int(xs.max()), int(ys.min()), yb],
            "max_width": max(widths),
            "bottom_row_width": widths[-1],
            "bottom_ratio": round(widths[-1] / max(widths), 3),
            "widths_bottom5": widths[-5:]}


def feet_mid(a, x0, x1, y0, y1):
    ink = a.sum(axis=2) < 200
    sub = np.zeros_like(ink)
    sub[y0:y1, x0:x1] = ink[y0:y1, x0:x1]
    lab, n = ndimage.label(sub)
    comps = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) >= 80:
            comps.append((float(xs.mean()), float(ys.mean()), int(len(xs))))
    return sorted(comps)


def main():
    res = {}
    for job in ("R21", "R22"):
        for f in (0, 40, 79):
            res[f"dome_{job}_f{f}"] = dome(frame(job, 12, f))
            print(job, "dome f%02d" % f, res[f"dome_{job}_f{f}"])
        for f in (0, 27, 53):
            a = frame(job, 17, f)
            ds = discs(a)
            ft = feet_mid(a, 550, 950, 700, 820)
            res[f"s17_{job}_f{f}"] = {"discs": ds, "feet": ft}
            print(job, "s17 f%02d" % f, "discs:", ds, "feet:", ft)
        for f in (0, 46, 92):
            a = frame(job, 20, f)
            ds = discs(a)
            res[f"s20_{job}_f{f}"] = {"discs": ds}
            print(job, "s20 f%02d" % f, "discs:", ds)
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
