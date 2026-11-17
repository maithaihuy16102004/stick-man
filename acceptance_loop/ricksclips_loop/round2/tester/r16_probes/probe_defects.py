"""R16 probe: residual defects on DELIVERED pixels.

D3  worn bag: tan pixels on An's torso band (shots #0/#1/#4/#18).
D9  straw hat: brim width above Chu Sau's head (#11/#14).
D11 FG trunk: trunk overlap with An's figure bbox (#3 f38).
D13 Ba Tu height: disc diameters + figure heights (#22 f58).
D12 forest: skyline ridge-profile correlation, forest shot #4
    vs village establishing shot #1 (reuse check).
D12 kitchen: dominant-colour inventory of #17 f27 (supporting
    datum only; the visual verdict governs).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
INK = np.array([23, 32, 51])
BAG = np.array([115, 113, 90])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R15": "req_80be4e5ca4dd", "R16": "req_b0fe5da148b7"}
OUT = Path(__file__).resolve().parent


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def discs(arr, min_area=1500):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(mask)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) < min_area:
            continue
        w, h = xs.max() - xs.min(), ys.max() - ys.min()
        if w < 50 or h < 50 or max(w, h) / max(min(w, h), 1) > 1.6:
            continue
        out.append({"cx": float(xs.mean()), "cy": float(ys.mean()),
                    "top": int(ys.min()), "bottom": int(ys.max()),
                    "left": int(xs.min()), "right": int(xs.max()),
                    "diam": float((w + h) / 2), "area": int(len(xs))})
    return sorted(out, key=lambda d: d["cx"])


def torso_tan(arr, disc):
    """Tan (bag-colour) pixels in the torso band below the head."""
    d = disc["diam"]
    x0 = max(0, int(disc["cx"] - d * 0.6))
    x1 = min(arr.shape[1], int(disc["cx"] + d * 0.6))
    y0 = disc["bottom"]
    y1 = min(arr.shape[0], int(y0 + d * 1.4))
    band = arr[y0:y1, x0:x1]
    tan = np.abs(band - BAG).sum(axis=2) < 60
    return {"tan_px": int(tan.sum()),
            "tan_frac": round(float(tan.mean()), 4),
            "band": [x0, y0, x1, y1]}


def brim_ratio(arr, disc):
    """Widest non-background run in the 30 px band above the disc,
    over disc diameter. A brim gives > 1.3."""
    y0 = max(0, disc["top"] - 30)
    band = arr[y0:disc["top"], :]
    bg = np.median(arr[:60, :], axis=(0, 1))
    fg = np.abs(band - bg).sum(axis=2) > 60
    widths = []
    for row in fg:
        xs = np.where(row)[0]
        if len(xs):
            widths.append(xs.max() - xs.min())
    w = max(widths) if widths else 0
    return {"band_max_width": int(w),
            "brim_ratio": round(w / disc["diam"], 2)}


def trunk_overlap(arr, disc):
    """Dark vertical trunk: columns in the figure's x-range whose
    dark-pixel run in the upper half exceeds 300 px; overlap with
    the figure bbox."""
    dark = np.abs(arr - INK).sum(axis=2) < 90
    upper = dark[:540, :]
    col_run = upper.sum(axis=0)
    trunk_cols = np.where(col_run > 300)[0]
    if len(trunk_cols) == 0:
        return {"trunk_cols": 0}
    # Largest contiguous trunk run.
    splits = np.where(np.diff(trunk_cols) > 3)[0]
    groups = np.split(trunk_cols, splits + 1)
    g = max(groups, key=len)
    t0, t1 = int(g.min()), int(g.max())
    fig = {"x0": disc["left"], "x1": disc["right"],
           "y0": disc["top"], "y1": disc["bottom"] + int(disc["diam"] * 2)}
    ox0, ox1 = max(t0, fig["x0"]), min(t1, fig["x1"])
    overlap = max(0, ox1 - ox0)
    return {"trunk_x": [t0, t1], "trunk_w": t1 - t0,
            "figure_bbox": fig,
            "overlap_px": int(overlap),
            "overlap_frac_of_fig_w": round(overlap / (fig["x1"] - fig["x0"]), 2)}


def ridge_profile(arr):
    """Horizontal luminance profile of the skyline band (rows
    100-300), smoothed; peak count like probe7."""
    lum = arr[100:300, :, :].mean(axis=(0, 2))
    k = np.ones(25) / 25
    sm = np.convolve(lum, k, mode="same")
    peaks = int(((sm[1:-1] > sm[:-2]) & (sm[1:-1] > sm[2:])).sum())
    return sm, peaks


def main():
    res = {}
    # D3: An = leftmost disc in #0/#1/#4; in #18 An is leftmost too.
    for shot, f in ((0, 60), (1, 8), (4, 40), (18, 40)):
        for job in ("R15", "R16"):
            arr = frame(job, shot, f)
            ds = discs(arr)
            row = {"discs": [(round(d["cx"]), round(d["cy"])) for d in ds]}
            if ds:
                row["an_torso_tan"] = torso_tan(arr, ds[0])
                # Whole-frame tan as a control (bag exists somewhere?).
                row["frame_tan_px"] = int((np.abs(arr - BAG).sum(axis=2) < 60).sum())
            res[f"D3_shot{shot}_{job}"] = row
            print(f"D3 shot{shot} f{f} {job}:", row)
    # D9: Chu Sau = rightmost disc in #11/#14.
    for shot, f in ((11, 48), (14, 64)):
        for job in ("R15", "R16"):
            arr = frame(job, shot, f)
            ds = discs(arr)
            row = {"discs": [(round(d["cx"]), round(d["cy"])) for d in ds]}
            if ds:
                row["sau_brim"] = brim_ratio(arr, ds[-1])
            res[f"D9_shot{shot}_{job}"] = row
            print(f"D9 shot{shot} f{f} {job}:", row)
    # D11: An in #3 f38.
    for job in ("R15", "R16"):
        arr = frame(job, 3, 38)
        ds = discs(arr)
        row = {"discs": [(round(d["cx"]), round(d["cy"])) for d in ds]}
        if ds:
            row["trunk"] = trunk_overlap(arr, ds[0])
        res[f"D11_{job}"] = row
        print(f"D11 #3 f38 {job}:", row)
    # D13: #22 f58, all discs + figure extents.
    for job in ("R15", "R16"):
        arr = frame(job, 22, 58)
        ds = discs(arr)
        for d in ds:
            x0 = max(0, int(d["cx"] - d["diam"] * 0.7))
            x1 = min(arr.shape[1], int(d["cx"] + d["diam"] * 0.7))
            band = arr[d["bottom"]:, x0:x1]
            dark = np.abs(band - INK).sum(axis=2) < 90
            ys, _ = np.where(dark)
            d["foot_y"] = int(ys.max()) + d["bottom"] if len(ys) else None
            d["extent"] = (d["foot_y"] - d["top"]) if d["foot_y"] else None
        res[f"D13_{job}"] = {"discs": ds}
        print(f"D13 #22 f58 {job}:",
              [(round(d['cx']), round(d['diam']), d['extent']) for d in ds])
    # D12 forest: ridge correlation #4 f40 vs #1 f40.
    for job in ("R15", "R16"):
        p4, pk4 = ridge_profile(frame(job, 4, 40))
        p1, pk1 = ridge_profile(frame(job, 1, 40))
        corr = float(np.corrcoef(p4, p1)[0, 1])
        res[f"D12forest_{job}"] = {"ridge_corr_4_vs_1": round(corr, 3),
                                   "peaks_4": pk4, "peaks_1": pk1}
        print(f"D12 forest {job}: corr={corr:.3f} peaks {pk4} vs {pk1}")
    # D12 kitchen: dominant colours in #17 f27.
    for job in ("R16",):
        arr = frame(job, 17, 27)
        px = arr.reshape(-1, 3)
        cols, counts = np.unique(px // 16 * 16, axis=0, return_counts=True)
        top = sorted(zip(counts.tolist(), cols.tolist()), reverse=True)[:8]
        res["D12kitchen_R16"] = {"dominant_quant16": [
            {"rgb": c, "frac": round(n / len(px), 3)} for n, c in top]}
        print("D12 kitchen R16:", res["D12kitchen_R16"])
    (OUT / "defects.json").write_text(json.dumps(res, indent=1))
    print("wrote defects.json")


if __name__ == "__main__":
    main()
