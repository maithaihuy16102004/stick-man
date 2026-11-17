"""R18 follow-up measurements (read-only).

1. ECU shackle: brass in the UPPER-LEFT DIAGONAL of the lock body
   (the open shackle swings up-left, missed by the axis-aligned
   regions in probe_ecu).
2. D9 brim, fixed: foreground width restricted to the head band
   (cx +/- 1.6 diameters), band above the disc top.
3. Sit pairing correction: An = middle disc in #13 (not leftmost;
   the leftmost disc is a static background element, identical in
   both rounds); An vs Sau head drop + extent drop.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
INK = np.array([23, 32, 51])
BRASS = np.array([203, 160, 72])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R17": "req_7107b941a959", "R18": "req_c9c37b84b269"}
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
                    "diam": float((w + h) / 2), "area": int(len(xs))})
    return sorted(out, key=lambda d: d["cx"])


def main():
    res = {}
    # 1. Shackle diagonal: use the f0 lock-body bbox as the anchor.
    for job, frames in (("R18", (0, 14, 27)),):
        arr0 = frame(job, 21, 0)
        brass0 = np.abs(arr0 - BRASS).sum(axis=2) < 40
        lab, n = ndimage.label(brass0)
        best = None
        for i in range(1, n + 1):
            ys, xs = np.where(lab == i)
            if len(xs) < 200 and (best is None or len(xs) > best[0]):
                best = (len(xs), xs, ys)
            elif best is None or len(xs) > best[0]:
                best = (len(xs), xs, ys)
        _, xs, ys = best
        bx0, by0, bx1 = int(xs.min()), int(ys.min()), int(xs.max())
        for f in frames:
            arr = frame(job, 21, f)
            brass = np.abs(arr - BRASS).sum(axis=2) < 40
            diag = brass[max(0, by0 - 140):by0, max(0, bx0 - 160):bx0].sum()
            above = brass[max(0, by0 - 140):by0, bx0:bx1].sum()
            res[f"shackle_f{f}"] = {"diag_upper_left_brass": int(diag),
                                    "above_body_brass": int(above),
                                    "body_bbox": [bx0, by0, bx1, int(ys.max())]}
            print(f"shackle f{f}: diag={diag} above={above}")
    # 2. Brim fix.
    for shot, f in ((11, 48), (14, 64)):
        for job in ("R17", "R18"):
            arr = frame(job, shot, f)
            ds = discs(arr)
            sau = ds[-1]
            d = sau["diam"]
            x0 = max(0, int(sau["cx"] - 1.6 * d))
            x1 = min(arr.shape[1], int(sau["cx"] + 1.6 * d))
            y0 = max(0, sau["top"] - 30)
            band = arr[y0:sau["top"], x0:x1]
            bg = np.median(arr[:60, :], axis=(0, 1))
            fg = np.abs(band - bg).sum(axis=2) > 60
            widths = []
            for row in fg:
                xs = np.where(row)[0]
                if len(xs):
                    widths.append(xs.max() - xs.min())
            w = max(widths) if widths else 0
            res[f"brim_shot{shot}_{job}"] = {
                "band_max_width": int(w), "diam": round(d, 1),
                "brim_ratio": round(w / d, 2)}
            print(f"brim shot{shot} {job}: width={w} diam={d:.0f} ratio={w / d:.2f}")
    # 3. Sit pairing correction from sit.json discs.
    sit = json.loads((OUT / "sit.json").read_text())
    for shot in (11, 13, 14):
        for job in ("R17", "R18"):
            ds = sit[f"shot{shot}_{job}"]["discs"]
            print(f"sit shot{shot} {job} discs:",
                  [(round(d["cx"]), round(d["cy"]), round(d["diam"]),
                    d.get("extent")) for d in ds])
    # #13: An = disc nearest cx 950-1000; Sau = rightmost.
    for job in ("R17", "R18"):
        ds = sit[f"shot13_{job}"]["discs"]
        an = min(ds, key=lambda d: abs(d["cx"] - 960))
        sau = ds[-1]
        res[f"sit13_{job}"] = {
            "an_cy": round(an["cy"], 1), "sau_cy": round(sau["cy"], 1),
            "dcy": round(an["cy"] - sau["cy"], 1),
            "dcy_over_sau_diam": round((an["cy"] - sau["cy"]) / sau["diam"], 3),
            "an_extent": an.get("extent"), "sau_extent": sau.get("extent")}
        print(f"sit13 {job}:", res[f"sit13_{job}"])
    (OUT / "followup.json").write_text(json.dumps(res, indent=1))
    print("wrote followup.json")


if __name__ == "__main__":
    main()
