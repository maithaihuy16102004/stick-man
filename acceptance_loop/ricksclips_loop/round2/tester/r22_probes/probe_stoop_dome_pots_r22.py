"""R22 probe: stoop offsets (Loop 02 #17/#18/#19/#20), dome chord
(#12), pot visibility + head clearance (#17/#19). R21 vs R22.

Stoop: for each head disc, offset = disc_cx - legs_cx, where
legs_cx is the ink centroid x in the band [foot_bottom-120,
foot_bottom] within +-200px of the disc cx (foot_bottom = the
lowest ink pixel in that column). A forward-leaning character
has |offset| large toward facing; upright ~0. Viewed frames
are the primary evidence; this is the numeric anchor.

Dome: teal-dome component (sampled colour) bbox + bottom-row
width ratio (flat chord => bottom row nearly as wide as the
max width; full ellipse => bottom row tapers to a point).

Pots: dark-pot components (colour near (45,45,50)) in the wall
band of #17/#19 + head-disc/pot overlap check.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R21": "req_7fb12d9d28be", "R22": "req_d9fba13153f5"}
OUT = Path(__file__).resolve().parent / "stoop_dome_pots_r22.json"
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
            out.append({"area": int(len(xs)), "cx": float(xs.mean()),
                        "cy": float(ys.mean()),
                        "bbox": [int(xs.min()), int(xs.max()),
                                 int(ys.min()), int(ys.max())]})
    return sorted(out, key=lambda d: d["cx"])


def stoop_offsets(a, ds):
    ink = a.sum(axis=2) < 200
    out = []
    for d in ds:
        cx = d["cx"]
        x0, x1 = int(max(0, cx - 200)), int(min(1920, cx + 200))
        col = ink[:, x0:x1]
        ys, xs = np.where(col)
        if len(ys) == 0:
            out.append(None)
            continue
        foot_bottom = int(ys.max())
        band = ink[max(0, foot_bottom - 120):foot_bottom + 1, x0:x1]
        by, bx = np.where(band)
        legs_cx = float(bx.mean() + x0) if len(bx) else None
        # torso band: just below the head
        y0 = d["bbox"][3] + 10
        tband = ink[y0:y0 + 130, x0:x1]
        ty, tx = np.where(tband)
        torso_cx = float(tx.mean() + x0) if len(tx) else None
        out.append({"disc_cx": round(cx, 1), "disc_cy": round(d["cy"], 1),
                    "diam": d["bbox"][3] - d["bbox"][2],
                    "legs_cx": round(legs_cx, 1) if legs_cx else None,
                    "head_minus_legs": round(cx - legs_cx, 1) if legs_cx else None,
                    "torso_cx": round(torso_cx, 1) if torso_cx else None,
                    "head_minus_torso": round(cx - torso_cx, 1) if torso_cx else None})
    return out


def dome_stats(a):
    # Sample dome colour from the known dome centre region.
    patch = a[240:300, 1150:1250]
    # teal dome: G and B elevated, R low-ish, distinct from sky
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    m = (np.abs(r - 72) < 25) & (np.abs(g - 111) < 25) & (np.abs(b - 128) < 25)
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
    bottom_w = int(((ys == yb)).sum())
    widths = [int((ys == y).sum()) for y in range(int(ys.min()), yb + 1)]
    return {"area": int(len(xs)), "bbox": [int(xs.min()), int(xs.max()),
                                           int(ys.min()), yb],
            "max_width": max(widths), "bottom_row_width": bottom_w,
            "bottom_ratio": round(bottom_w / max(widths), 3)}


def pot_stats(a):
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    m = (np.abs(r - 45) < 22) & (np.abs(g - 45) < 22) & (np.abs(b - 50) < 22)
    # wall band only (pots hang high on the back wall)
    m[450:, :] = False
    lab, n = ndimage.label(m)
    comps = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) >= 300:
            comps.append({"area": int(len(xs)),
                          "cx": round(float(xs.mean()), 1),
                          "cy": round(float(ys.mean()), 1),
                          "bbox": [int(xs.min()), int(xs.max()),
                                   int(ys.min()), int(ys.max())]})
    return sorted(comps, key=lambda c: c["cx"])


def main():
    res = {}
    for job in ("R21", "R22"):
        for shot, frames in ((17, (0, 27, 53)), (18, (0, 47, 94)),
                             (19, (0, 42, 83)), (20, (0, 46, 92))):
            for f in frames:
                a = frame(job, shot, f)
                ds = discs(a)
                res[f"stoop_{job}_s{shot}_f{f}"] = stoop_offsets(a, ds)
                print(job, "shot", shot, "f%02d" % f,
                      res[f"stoop_{job}_s{shot}_f{f}"])
        # dome
        for f in (0, 40, 79):
            a = frame(job, 12, f)
            res[f"dome_{job}_f{f}"] = dome_stats(a)
            print(job, "dome f%02d" % f, res[f"dome_{job}_f{f}"])
        # pots + head/pot overlap
        for shot, frames in ((17, (0, 27, 53)), (19, (0, 42, 83))):
            for f in frames:
                a = frame(job, shot, f)
                pots = pot_stats(a)
                ds = discs(a)
                overlaps = []
                for d in pots:
                    for h in ds:
                        ox = max(0, min(d["bbox"][1], h["bbox"][1])
                                 - max(d["bbox"][0], h["bbox"][0]))
                        oy = max(0, min(d["bbox"][3], h["bbox"][3])
                                 - max(d["bbox"][2], h["bbox"][2]))
                        if ox > 0 and oy > 0:
                            overlaps.append((d["cx"], round(h["cx"], 1),
                                             ox * oy))
                res[f"pots_{job}_s{shot}_f{f}"] = {"pots": pots,
                                                   "overlaps": overlaps}
                print(job, "pots shot", shot, "f%02d" % f,
                      [(p["cx"], p["cy"], p["area"]) for p in pots],
                      "overlaps:", overlaps)
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
