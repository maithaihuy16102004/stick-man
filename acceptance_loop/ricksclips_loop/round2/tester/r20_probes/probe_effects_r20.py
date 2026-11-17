"""R20 probe: effects richness (Loop 01 #3 strike + #5 smoke/
clouds), R20 vs R19 control, delivered pixels, all measurements
localized to the effect's projected position.

#3 anchors: sparks centroid from the spark mask at f24 inside
the anvil neighbourhood (rows 500-1000, cols 400-800), per
round (the R20-D1 dressing loop moved the #3 crop 42px, so
anchors are computed per round, never shared).
  ring: near-white non-face px in the LOWER band (dist 10-48
    below the centroid) at f17..f21, f06, f30.
  speed lines: near-white non-face px in the corridor above
    the anvil (centroid x+/-80, y centroid-170..centroid-60)
    at f06/f17/f18/f20/f21/f30.
  burst variety: spark-mask components at f24 (count, bbox
    diagonal lengths, head-dots = compact bright blobs).
  secondary: spark px in the LOW/WIDE band + spark centroid y
    track f18..f36.
  debris: spark-mask components near the ground line
    (y > centroid+60) at f28/f32: size distribution.
#5 smoke: plume ROI (rows 0-90, cols 500-760) mean-brightness
series + frame-to-frame diff, all frames, both rounds; same
for the #3 smoke blob ROI (rows 40-200, cols 80-330).
#5 clouds: cloud-mask (135,124,116) top-edge roughness for the
two top-band blobs, both rounds.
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
                    "w": w, "h": h,
                    "diag": round(float(np.hypot(w, h)), 1),
                    "area": int(sizes[i])})
    return out

def main():
    res = {}
    # ---- anchors ----
    anchors = {}
    for job in ("R19", "R20"):
        a = frame(job, 3, 24)
        m = spark_mask(a)
        m[:500, :] = False; m[1000:, :] = False
        m[:, :400] = False; m[:, 800:] = False
        ys, xs = np.where(m)
        anchors[job] = (float(xs.mean()), float(ys.mean()), int(m.sum()))
        print(f"{job} #3 f24 spark centroid: ({xs.mean():.0f},{ys.mean():.0f}) px={m.sum()}")
    res["anchors"] = anchors
    # ---- ring + speed lines ----
    for job in ("R19", "R20"):
        cx, cy, _ = anchors[job]
        yy, xx = np.mgrid[0:1080, 0:1920]
        dist = np.hypot(xx - cx, yy - cy)
        ring_band = (dist >= 10) & (dist <= 48) & (yy > cy)
        corridor = np.zeros((1080, 1920), bool)
        corridor[int(cy - 170):int(cy - 60), int(cx - 80):int(cx + 80)] = True
        ring, corr = {}, {}
        for f in (6, 17, 18, 19, 20, 21, 30):
            b = bright_mask(frame(job, 3, f))
            ring[f] = int((b & ring_band).sum())
            corr[f] = int((b & corridor).sum())
        res[f"ring_{job}"] = ring
        res[f"corridor_{job}"] = corr
        print(f"{job} ring lower-band: {ring}")
        print(f"{job} corridor: {corr}")
    # ---- burst variety at f24 ----
    for job in ("R19", "R20"):
        a = frame(job, 3, 24)
        m = spark_mask(a)
        m[:500, :] = False; m[1000:, :] = False
        m[:, :400] = False; m[:, 800:] = False
        comps = components(m, 8)
        diags = sorted(c["diag"] for c in comps)
        # Head-dots: compact bright blobs in the burst region.
        b = bright_mask(a)
        b[:500, :] = False; b[1000:, :] = False
        b[:, :400] = False; b[:, 800:] = False
        dots = [c for c in components(b, 25)
                if c["area"] < 400 and max(c["w"], c["h"]) / max(min(c["w"], c["h"]), 1) < 1.8]
        res[f"burst_f24_{job}"] = {
            "n_components": len(comps),
            "diags": diags,
            "diag_mean": round(float(np.mean(diags)), 1) if diags else 0,
            "diag_std": round(float(np.std(diags)), 1) if diags else 0,
            "diag_max": max(diags) if diags else 0,
            "head_dots": len(dots)}
        print(f"{job} burst f24: n={len(comps)} diag_mean={np.mean(diags):.1f} "
              f"std={np.std(diags):.1f} max={max(diags)} head_dots={len(dots)}")
        print(f"   diags: {diags}")
    # ---- secondary: low/wide band + centroid track ----
    for job in ("R19", "R20"):
        cx, cy, _ = anchors[job]
        low, track = {}, []
        for f in range(18, 37):
            a = frame(job, 3, f)
            m = spark_mask(a)
            band = m[int(cy + 20):int(cy + 120), int(cx - 150):int(cx + 150)]
            low[f] = int(band.sum())
            mm = m.copy()
            mm[:500, :] = False; mm[1000:, :] = False
            mm[:, :400] = False; mm[:, 800:] = False
            ys, xs = np.where(mm)
            track.append({"f": f, "px": int(mm.sum()),
                          "cy": round(float(ys.mean()), 1) if len(ys) else None,
                          "cx": round(float(xs.mean()), 1) if len(xs) else None,
                          "y_spread": round(float(ys.std()), 1) if len(ys) else None})
        res[f"lowband_{job}"] = low
        res[f"centroid_track_{job}"] = track
        print(f"{job} low-band: {low}")
        print(f"{job} centroid track: {[(t['f'], t['px'], t['cy']) for t in track]}")
    # ---- debris near ground at f28/f32 ----
    for job in ("R19", "R20"):
        cx, cy, _ = anchors[job]
        for f in (28, 32):
            a = frame(job, 3, f)
            m = spark_mask(a)
            m[:int(cy + 60), :] = False; m[1000:, :] = False
            m[:, :400] = False; m[:, 800:] = False
            comps = components(m, 5)
            areas = sorted(c["area"] for c in comps)
            res[f"debris_f{f}_{job}"] = {"n": len(comps), "areas": areas}
            print(f"{job} debris f{f}: n={len(comps)} areas={areas}")
    # ---- smoke variation ----
    for job in ("R19", "R20"):
        for shot, roi, tag in ((5, (slice(0, 90), slice(500, 760)), "s5"),
                               (3, (slice(40, 200), slice(80, 330)), "s3")):
            d = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}"
            files = sorted(d.glob("f*.png"))
            means, diffs, prev = [], [], None
            for fp in files:
                arr = np.asarray(Image.open(fp).convert("RGB")).astype(float)
                patch = arr[roi].mean(axis=2)
                means.append(round(float(patch.mean()), 2))
                if prev is not None:
                    diffs.append(round(float(np.abs(patch - prev).mean()), 3))
                prev = patch
            m = np.array(means)
            res[f"smoke_{tag}_{job}"] = {
                "mean_min": round(float(m.min()), 2),
                "mean_max": round(float(m.max()), 2),
                "mean_range": round(float(m.max() - m.min()), 2),
                "mean_std": round(float(m.std()), 2),
                "framediff_mean": round(float(np.mean(diffs)), 3),
                "framediff_max": round(float(np.max(diffs)), 3),
                "means": means}
            print(f"{job} smoke {tag}: brightness range {m.min():.1f}-{m.max():.1f} "
                  f"std={m.std():.2f} framediff mean={np.mean(diffs):.3f} max={np.max(diffs):.3f}")
    # ---- cloud top-edge roughness, #5 f40 ----
    CLOUD = np.array([135, 124, 116])
    for job in ("R19", "R20"):
        a = frame(job, 5, 40)
        mask = np.abs(a - CLOUD).sum(axis=2) < 18
        band = mask[0:60, 900:1450]
        tops = []
        for x in range(band.shape[1]):
            col = np.where(band[:, x])[0]
            tops.append(int(col.min()) if len(col) else None)
        vals = [t for t in tops if t is not None]
        # Roughness: range of the top edge after a 9-wide median
        # smooth (kills single-px speckle, keeps bumps).
        sm = np.array(vals, dtype=float)
        ker = np.ones(9) / 9
        sms = np.convolve(sm, ker, mode="same")
        edge = sms[5:-5]
        res[f"cloud_{job}"] = {
            "n_cloud_cols": len(vals),
            "top_min": int(min(vals)), "top_max": int(max(vals)),
            "top_range_raw": int(max(vals) - min(vals)),
            "top_range_smooth": round(float(edge.max() - edge.min()), 1),
            "tops_sample": vals[::25]}
        print(f"{job} cloud: cols={len(vals)} raw_range={max(vals)-min(vals)} "
              f"smooth_range={edge.max()-edge.min():.1f} tops_sample={vals[::25]}")
    (OUT / "effects_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote effects_r20.json")

if __name__ == "__main__":
    main()
