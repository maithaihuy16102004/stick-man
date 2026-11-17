"""R19 probe: walk swing, background-subtracted hand reach.

The plain ink-extremes probe is pinned by environment ink
outlines. This version subtracts the per-shot temporal median
background (the camera is fixed, the character walks through),
then measures, in an annulus sector around the shoulder
(radius 0.18H-0.32H, outside the torso column), the min/max x
of changed ink pixels relative to the shoulder. That is the
swinging hand's reach. Same shots as probe_swing.py (R19 #6 /
R18 #7). Bystanders measured the same way (their reach must
stay ~still).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
INK = np.array([20, 34, 43])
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
                    "bottom": int(ys.start + yy.max()),
                    "diam": float((w + h) / 2)})
    return sorted(out, key=lambda d: d["cx"])


def run(tag, job, shot):
    d = BASE / job / "frames" / f"shot_{shot:03d}"
    files = sorted(d.glob("f*.png"))
    # Temporal median background from every 4th frame, uint8,
    # computed in row bands to bound memory.
    sample = [np.asarray(Image.open(fp).convert("RGB"))
              for fp in files[::4]]
    stack = np.stack(sample)  # uint8
    bg = np.median(stack, axis=0)
    del stack, sample
    reach = [[], [], []]
    for fp in files:
        arr = np.asarray(Image.open(fp).convert("RGB")).astype(int)
        ds = discs(arr)
        if len(ds) != 3:
            for r in reach:
                r.append(None)
            continue
        changed = (np.abs(arr - bg).sum(axis=2) > 60)
        ink = (np.abs(arr - INK).sum(axis=2) < 50)
        hand = changed & ink
        for k, disc in enumerate(ds):
            H = disc["diam"] / 0.34
            sx, sy = disc["cx"], disc["bottom"] + 5
            r0, r1 = 0.18 * H, 0.34 * H
            x0, x1 = int(sx - r1), int(sx + r1)
            # Below the shoulder ONLY: the first version of
            # this probe let the annulus reach up into the
            # head disc, and the head outline pinned the
            # extremes. Hands hang below the shoulder.
            y0, y1 = int(sy), int(sy + r1)
            sub = hand[y0:y1, x0:x1]
            yy, xx = np.where(sub)
            if len(xx) == 0:
                reach[k].append(None)
                continue
            px, py = xx + x0, yy + y0
            dist = np.hypot(px - sx, py - sy)
            keep = (dist >= r0) & (dist <= r1) & (np.abs(px - sx) > 0.08 * H)
            if not keep.any():
                reach[k].append(None)
                continue
            rel = px[keep] - sx
            reach[k].append((round(float(rel.min()), 1),
                             round(float(rel.max()), 1)))
    res = {"shot": shot, "n_frames": len(files)}
    for k, name in enumerate(("left", "middle", "right")):
        rr = [r for r in reach[k] if r]
        if not rr:
            # No changed ink in the annulus at all: the
            # figure is still (correct for a bystander).
            res[name] = {"hand_lo_min": None, "hand_lo_max": None,
                         "hand_hi_min": None, "hand_hi_max": None,
                         "lo_travel": 0.0, "hi_travel": 0.0,
                         "lo_series": [], "hi_series": [],
                         "n_samples": 0}
            print(f"{tag} #{shot} {name}: STILL (no changed ink)")
            continue
        lo = np.array([r[0] for r in rr])
        hi = np.array([r[1] for r in rr])
        # Figure height from the disc track (recompute quickly).
        res[name] = {
            "n_samples": len(rr),
            "hand_lo_min": round(float(lo.min()), 1),
            "hand_lo_max": round(float(lo.max()), 1),
            "hand_hi_min": round(float(hi.min()), 1),
            "hand_hi_max": round(float(hi.max()), 1),
            "lo_travel": round(float(lo.max() - lo.min()), 1),
            "hi_travel": round(float(hi.max() - hi.min()), 1),
            "lo_series": [round(float(v), 1) for v in lo],
            "hi_series": [round(float(v), 1) for v in hi]}
        print(f"{tag} #{shot} {name}: hand lo travel "
              f"{res[name]['lo_travel']:.0f}px, hi travel "
              f"{res[name]['hi_travel']:.0f}px "
              f"(lo {lo.min():.0f}..{lo.max():.0f}, hi {hi.min():.0f}..{hi.max():.0f})")
    return res


def main():
    res = {"R19": run("R19", "req_020fca22ae34", 6),
           "R20": run("R20", "req_c15fc20a2a07", 6)}
    (OUT / "swing2_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote swing2_r20.json")


if __name__ == "__main__":
    main()
