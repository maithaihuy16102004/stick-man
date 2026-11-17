"""R22 stocky probe (item 8): torso width / head diameter / limb
thickness for sturdy characters (Chú Sáu L02 #14, Ông Ba L01 #3/#5)
R21 vs R22, plus sturdy-vs-standard (An) in the same frame.

Method: head disc from the face-fill mask; torso width = ink+suit
run at 40% of the head-bottom-to-ground span, centred on the
head cx (profile torso column); arm width = vertical ink run
through the upper arm where it leaves the shoulder. All on
delivered frames.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R21_L02": "req_7fb12d9d28be", "R22_L02": "req_d9fba13153f5",
        "R21_L01": "req_92bfac980854", "R22_L01": "req_51209f418a59"}
OUT = Path(__file__).resolve().parent / "stocky_r22.json"
FACE = np.array([247, 243, 232])


def frame(key, shot, f):
    p = BASE / JOBS[key] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def discs(a, min_area=2000):
    m = np.abs(a - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(m)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) >= min_area:
            out.append({"cx": float(xs.mean()), "cy": float(ys.mean()),
                        "diam": int(ys.max() - ys.min()),
                        "top": int(ys.min()), "bot": int(ys.max()),
                        "left": int(xs.min()), "right": int(xs.max())})
    return sorted(out, key=lambda d: d["cx"])


def torso_width(a, disc, frac=0.45):
    """Widest dark+suit run in the torso band below the head."""
    ink = a.sum(axis=2) < 420  # ink + dark suit colours, not wall
    y0 = disc["bot"] + 10
    y1 = disc["bot"] + 160
    band = ink[y0:y1, :]
    widths = []
    for r in band:
        xs = np.where(r)[0]
        # runs near the head column: within +-150px of head cx
        near = xs[(xs > disc["cx"] - 150) & (xs < disc["cx"] + 150)]
        if len(near):
            widths.append(int(near.max() - near.min()))
    if not widths:
        return None
    return int(np.median(widths))


def main():
    res = {}
    # Chú Sáu: L02 #14 — identify by the straw hat: the disc whose
    # head has the widest brim is ambiguous; use all discs and let
    # the reader match by position (Chú Sáu is the right character
    # in #14 per the R21 coverage).
    for key, shot, f in [("R21_L02", 14, 64), ("R22_L02", 14, 64),
                         ("R21_L02", 14, 10), ("R22_L02", 14, 10),
                         ("R21_L01", 3, 45), ("R22_L01", 3, 45),
                         ("R21_L01", 5, 70), ("R22_L01", 5, 70)]:
        a = frame(key, shot, f)
        ds = discs(a)
        rows = []
        for d in ds:
            rows.append({"cx": round(d["cx"]), "cy": round(d["cy"]),
                         "diam": d["diam"],
                         "torso_w": torso_width(a, d)})
        res[f"{key}_s{shot}_f{f}"] = rows
        print(key, shot, f, rows)
    json.dump(res, open(OUT, "w"), indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
