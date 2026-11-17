"""R20 probe follow-up: ring (corrected anchor), head-dots,
secondary width. The v1 ring band used the f24 burst centroid,
~107px above the contact point; the ring sits at the contact.
Here the ring ROI is the anvil neighbourhood (rows 650-950,
cols 450-750), big enough to absorb the 42px crop shift, and
the bright mask excludes sparks (B<120) and faces.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R19": "req_020fca22ae34", "R20": "req_c15fc20a2a07"}
OUT = Path(__file__).resolve().parent

def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)

def spark_mask(a):
    return ((a[:, :, 0] > 200) & (a[:, :, 1] > 90) & (a[:, :, 1] < 210)
            & (a[:, :, 2] < 120))

def bright_mask(a):
    face = np.abs(a - FACE).sum(axis=2) < 40
    bright = ((a[:, :, 0] > 240) & (a[:, :, 1] > 235) & (a[:, :, 2] > 210))
    return bright & ~face

def components(mask, min_area):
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
        out.append({"cx": float(xx.mean() + xs.start),
                    "cy": float(yy.mean() + ys.start),
                    "w": w, "h": h, "area": int(sizes[i]),
                    "aspect": round(max(w, h) / max(min(w, h), 1), 2)})
    return out

def main():
    res = {}
    # ---- ring: bright px in anvil neighbourhood ----
    for job in ("R19", "R20"):
        series = {}
        for f in (6, 17, 18, 19, 20, 21, 22, 30):
            b = bright_mask(frame(job, 3, f))
            roi = b[650:950, 450:750]
            series[f] = int(roi.sum())
            if f in (19, 20) and series[f]:
                ys, xs = np.where(roi)
                series[f"_bbox_{f}"] = [int(xs.min()) + 450, int(ys.min()) + 650,
                                        int(xs.max()) + 450, int(ys.max()) + 650]
        res[f"ring_roi_{job}"] = series
        print(f"{job} ring ROI bright px: {series}")
    # ---- head-dots: compact round spark-mask blobs at f24 ----
    for job in ("R19", "R20"):
        a = frame(job, 3, 24)
        m = spark_mask(a)
        m[:500, :] = False; m[1000:, :] = False
        m[:, :400] = False; m[:, 800:] = False
        comps = components(m, 8)
        dots = [c for c in comps if c["aspect"] < 1.7 and 30 <= c["area"] <= 500]
        streaks = [c for c in comps if c["aspect"] >= 3.0]
        res[f"dots_f24_{job}"] = {"n_comp": len(comps), "n_dots": len(dots),
                                  "dots": dots, "n_streaks": len(streaks)}
        print(f"{job} f24: {len(comps)} comps, {len(dots)} round dots, {len(streaks)} streaks")
        print(f"   dots: {[(d['cx'], d['cy'], d['area']) for d in dots]}")
    # ---- secondary width: spark x-spread + side-band px ----
    for job in ("R19", "R20"):
        rows = []
        for f in (20, 22, 24, 26, 28, 30, 32, 34):
            a = frame(job, 3, f)
            m = spark_mask(a)
            m[:500, :] = False; m[1000:, :] = False
            m[:, :400] = False; m[:, 800:] = False
            ys, xs = np.where(m)
            if len(xs) == 0:
                rows.append({"f": f, "px": 0})
                continue
            cxm = xs.mean()
            side = int((np.abs(xs - cxm) > 60).sum())
            rows.append({"f": f, "px": int(m.sum()),
                         "x_std": round(float(xs.std()), 1),
                         "x_range": int(xs.max() - xs.min()),
                         "side_px": side,
                         "y_mean": round(float(ys.mean()), 1)})
        res[f"width_{job}"] = rows
        print(f"{job} width: {[(r['f'], r['px'], r.get('x_std'), r.get('x_range'), r.get('side_px')) for r in rows]}")
    (OUT / "effects2_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote effects2_r20.json")

if __name__ == "__main__":
    main()
