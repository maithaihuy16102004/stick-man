"""R19 probe: wider walk swing (claim 5).

Loop 01 tracking shot: R19 #6 vs R18 #7 (both 2.8s/67 frames,
same directive content, cues walk+wave). ATLAS measured on the
render path: walker hand travel 0.11H -> 0.20H, bystanders
~0.01H. Delivered-frame proxies:
 1. Head-disc cx tracks: the walker travels, bystanders stay.
 2. Arm-band ink extremes per character: in the band below the
    head (0.30H tall), the min/max ink x relative to the head
    centre. In profile the arms swing along x, so the extremes
    oscillate with the gait; a static bystander holds still.
Amplitudes are reported as fractions of the figure height
(disc_diam / 0.34) so a crop difference cannot fake the result.
A background-patch check reports whether the two crops align.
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
                    "top": int(ys.start + yy.min()),
                    "bottom": int(ys.start + yy.max()),
                    "diam": float((w + h) / 2), "area": int(sizes[i])})
    return sorted(out, key=lambda d: d["cx"])


def run(tag, job, shot):
    d = BASE / job / "frames" / f"shot_{shot:03d}"
    files = sorted(d.glob("f*.png"))
    tracks = [[], [], []]
    extremes = [[], [], []]
    for fp in files:
        arr = np.asarray(Image.open(fp).convert("RGB")).astype(int)
        ds = discs(arr)
        if len(ds) != 3:
            for t in tracks:
                t.append(None)
            for e in extremes:
                e.append(None)
            continue
        ink = (np.abs(arr - np.array([20, 34, 43])).sum(axis=2) < 50)
        for k, disc in enumerate(ds):
            tracks[k].append((round(disc["cx"], 1), round(disc["cy"], 1),
                              round(disc["diam"], 1)))
            H = disc["diam"] / 0.34
            # Hands swing through the mid-torso-to-hip zone; the
            # first version of this probe banded the upper arms
            # near the shoulder pivot (which barely moves) and
            # read ~0. The thighs stay within +/-0.15H of the
            # hip, so the band extremes are hand-dominated.
            y0 = int(disc["bottom"] + 5 + 0.12 * H)
            y1 = int(disc["bottom"] + 5 + 0.45 * H)
            x0 = int(disc["cx"] - 0.45 * H)
            x1 = int(disc["cx"] + 0.45 * H)
            band = ink[y0:y1, x0:x1]
            ys, xs = np.where(band)
            if len(xs) == 0:
                extremes[k].append(None)
                continue
            extremes[k].append((round(float(xs.min() + x0 - disc["cx"]), 1),
                                round(float(xs.max() + x0 - disc["cx"]), 1)))
    res = {"shot": shot, "n_frames": len(files)}
    for k, name in enumerate(("left", "middle", "right")):
        tr = [t for t in tracks[k] if t]
        cxs = np.array([t[0] for t in tr])
        diams = np.array([t[2] for t in tr])
        H = float(np.median(diams)) / 0.34
        ex = [e for e in extremes[k] if e]
        lo = np.array([e[0] for e in ex])
        hi = np.array([e[1] for e in ex])
        res[name] = {
            "head_cx_range": round(float(cxs.max() - cxs.min()), 1),
            "head_cx_range_over_H": round(float((cxs.max() - cxs.min()) / H), 3),
            "median_diam": round(float(np.median(diams)), 1),
            "arm_lo_range": round(float(lo.max() - lo.min()), 1),
            "arm_hi_range": round(float(hi.max() - hi.min()), 1),
            "arm_lo_range_over_H": round(float((lo.max() - lo.min()) / H), 3),
            "arm_hi_range_over_H": round(float((hi.max() - hi.min()) / H), 3),
            "arm_lo_series": [round(float(v), 1) for v in lo],
            "arm_hi_series": [round(float(v), 1) for v in hi],
            "head_cx_series": [round(float(v), 1) for v in cxs]}
        print(f"{tag} #{shot} {name}: head travel "
              f"{res[name]['head_cx_range_over_H']:.3f}H, arm lo range "
              f"{res[name]['arm_lo_range_over_H']:.3f}H, hi range "
              f"{res[name]['arm_hi_range_over_H']:.3f}H")
    return res


def main():
    # Background alignment: same wall patch both rounds?
    a = np.asarray(Image.open(BASE / "req_013ab41d5b88" / "frames" /
                              "shot_007" / "f0000.png").convert("RGB")).astype(int)
    b = np.asarray(Image.open(BASE / "req_020fca22ae34" / "frames" /
                              "shot_006" / "f0000.png").convert("RGB")).astype(int)
    dd = np.abs(a - b).sum(axis=2)
    wall = dd[40:200, 700:1200]
    print("tracking f0: wall-patch mean diff",
          round(float(wall.mean()), 3), "changed:", int((wall > 30).sum()),
          "| full-frame changed:", int((dd > 30).sum()))
    res = {"wall_patch_mean_diff": round(float(wall.mean()), 3),
           "R18": run("R18", "req_013ab41d5b88", 7),
           "R19": run("R19", "req_020fca22ae34", 6)}
    (OUT / "swing.json").write_text(json.dumps(res, indent=1))
    print("wrote swing.json")


if __name__ == "__main__":
    main()
