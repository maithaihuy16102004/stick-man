"""R19 probe: R18-D1 head-disc overlap (Loop 02 #17/#19) + SRS
framing (Loop 02 #19). Delivered pixels, R19 vs R18 control,
every 3rd frame.

Discs: face-fill mask components (min area 1500, near-round).
Overlap = (r1 + r2) - centre distance, using the fitted disc
radii (bbox mean/2). Positive = discs overlap. Identity by
nearest-centre tracking from f0 (An = red cap, leftmost in #17;
Ba Tu = bun/grey hair; Be Ti = smallest/yellow shirt, rightmost).
In #19 only Ba Tu + Be Ti are staged; An must be fully OUT.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R18": "req_c9c37b84b269", "R19": "req_db6a67ff9ca3"}
OUT = Path(__file__).resolve().parent


def discs(arr, min_area=1500):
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
                    "r": float((w + h) / 4),
                    "bbox": [int(xs.start), int(ys.start),
                             int(xs.stop - 1), int(ys.stop - 1)],
                    "area": int(sizes[i])})
    return sorted(out, key=lambda d: d["cx"])


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def track(shot, job, step=3):
    d = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}"
    files = sorted(d.glob("f*.png"))
    rows = []
    prev = None
    for i in range(0, len(files), step):
        ds = discs(frame(job, shot, i))
        if prev is not None and ds:
            # Reorder by nearest centre to previous frame's discs.
            used, ordered = set(), []
            for p in prev:
                best, bd = None, 1e9
                for k, dd in enumerate(ds):
                    if k in used:
                        continue
                    dist = abs(dd["cx"] - p["cx"]) + abs(dd["cy"] - p["cy"])
                    if dist < bd:
                        best, bd = k, dist
                if best is not None and bd < 400:
                    used.add(best)
                    ordered.append(ds[best])
            for k, dd in enumerate(ds):
                if k not in used:
                    ordered.append(dd)
            ds = ordered
        prev = ds
        rows.append({"f": i, "discs": [
            {k: round(v, 1) if isinstance(v, float) else v
             for k, v in dd.items()} for dd in ds]})
    return rows, len(files)


def main():
    res = {}
    for shot in (17, 19):
        for job in ("R18", "R19"):
            rows, n = track(shot, job)
            # Pairwise overlap between adjacent discs (by cx order
            # in each frame; identities tracked, so adjacency is
            # meaningful).
            worst, worst_f, pairs = -1e9, None, []
            for row in rows:
                ds = row["discs"]
                for a, b in zip(ds, ds[1:]):
                    ov = (a["r"] + b["r"]
                          - float(np.hypot(a["cx"] - b["cx"],
                                           a["cy"] - b["cy"])))
                    pairs.append(round(ov, 1))
                    if ov > worst:
                        worst, worst_f = ov, row["f"]
            res[f"overlap_shot{shot}_{job}"] = {
                "n_frames": n, "sampled": len(rows),
                "worst_overlap_px": round(worst, 1),
                "worst_frame": worst_f,
                "frames_with_overlap": sum(1 for p in pairs if p > 0),
                "n_pairs": len(pairs),
                "median_gap_px": round(float(np.median([-p for p in pairs])), 1)
                if pairs else None,
                "rows": rows}
            print(f"#{shot} {job}: worst overlap {worst:.1f}px @f{worst_f}, "
                  f"frames w/ overlap: {sum(1 for p in pairs if p > 0)}/{len(rows)}, "
                  f"median gap {-float(np.median(pairs)):.1f}px")
    # --- #19 SRS framing: Be Ti fully in/out, Ba Tu face visible ---
    for job in ("R18", "R19"):
        d = BASE / JOBS[job] / "frames" / "shot_019"
        files = sorted(d.glob("f*.png"))
        cut, total = 0, 0
        worst_cut = None
        for i in range(0, len(files), 2):
            arr = frame(job, 19, i)
            ds = discs(arr)
            total += 1
            for dd in ds:
                l, t, r, b = dd["bbox"]
                # A disc is half-cut if it touches a frame edge
                # with a substantial chord (not just a 1-2px graze).
                touches = (l <= 2) or (r >= 1917) or (t <= 2) or (b >= 1077)
                if touches:
                    cut += 1
                    worst_cut = (i, dd)
        res[f"srs19_cut_{job}"] = {"frames_sampled": total,
                                   "discs_touching_edge": cut,
                                   "worst": worst_cut}
        print(f"#19 {job}: discs touching frame edge: {cut} in {total} sampled frames")
    (OUT / "d1_overlap.json").write_text(json.dumps(res, indent=1))
    print("wrote d1_overlap.json")


if __name__ == "__main__":
    main()
