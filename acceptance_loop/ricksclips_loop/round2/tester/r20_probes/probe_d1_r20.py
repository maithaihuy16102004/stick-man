"""R20 probe: R19-D1 lamp visibility + head separation (Loop 02
#17/#19), R20 vs R19 control, delivered pixels.

Lamp: #17 crop is identity, so the shade/pole sit at the same
delivered coords both rounds. Shade centre ~(860,356), pole
~(862,535) per the R20 diagnosis. Shade box x800-920 y300-420;
pole strip x845-880 y420-640. Measures: face-fill fraction in
the shade box (R19: 0.809), shade-colour (beige) presence, and
pole dark-pixel presence, EVERY frame. Plus the R19 d1_overlap
method (pairwise disc overlap, every 3rd frame) and #19 SRS
framing (edge-touch check, every 2nd frame).
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R19": "req_db6a67ff9ca3", "R20": "req_9525d57a99ee"}
OUT = Path(__file__).resolve().parent
SHADE_BOX = (slice(300, 420), slice(800, 920))
POLE_STRIP = (slice(420, 640), slice(845, 880))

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

def lamp_series(job):
    d = BASE / JOBS[job] / "frames" / "shot_017"
    files = sorted(d.glob("f*.png"))
    rows = []
    for i, fp in enumerate(files):
        arr = np.asarray(Image.open(fp).convert("RGB")).astype(int)
        shade = arr[SHADE_BOX]
        face_frac = float((np.abs(shade - FACE).sum(axis=2) < 40).mean())
        # Shade tones sampled from R20 f27: (140,108,60) left
        # half, (154,116,70) right half. Pole is (22,18,14):
        # R<30,G<25,B<25 separates it from ink (23,32,51).
        s1 = np.array([140, 108, 60]); s2 = np.array([154, 116, 70])
        tan = ((np.abs(shade - s1).sum(axis=2) < 25) |
               (np.abs(shade - s2).sum(axis=2) < 25))
        pole = arr[POLE_STRIP]
        pole_px = int(((pole[:, :, 0] < 30) & (pole[:, :, 1] < 25)
                       & (pole[:, :, 2] < 25)).sum())
        rows.append({"f": i, "shade_face_frac": round(face_frac, 3),
                     "shade_tan_px": int(tan.sum()),
                     "pole_px": pole_px})
    return rows

def track(shot, job, step=3):
    d = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}"
    files = sorted(d.glob("f*.png"))
    rows = []
    prev = None
    for i in range(0, len(files), step):
        ds = discs(frame(job, shot, i))
        if prev is not None and ds:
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
    for job in ("R19", "R20"):
        rows = lamp_series(job)
        ff = np.array([r["shade_face_frac"] for r in rows])
        tan = np.array([r["shade_tan_px"] for r in rows])
        pole = np.array([r["pole_px"] for r in rows])
        res[f"lamp17_{job}"] = {
            "n": len(rows),
            "shade_face_frac_mean": round(float(ff.mean()), 3),
            "shade_face_frac_max": round(float(ff.max()), 3),
            "shade_tan_px_mean": round(float(tan.mean()), 1),
            "shade_tan_px_min": int(tan.min()),
            "pole_px_mean": round(float(pole.mean()), 1),
            "pole_px_min": int(pole.min()),
            "rows": rows}
        print(f"lamp #17 {job}: face_frac mean={ff.mean():.3f} max={ff.max():.3f} "
              f"tan_px mean={tan.mean():.0f} min={tan.min()} "
              f"pole_px mean={pole.mean():.0f} min={pole.min()}")
    for shot in (17, 19):
        for job in ("R19", "R20"):
            rows, n = track(shot, job)
            worst, worst_f, pairs = -1e9, None, []
            for row in rows:
                ds = row["discs"]
                for a, b in zip(ds, ds[1:]):
                    ov = (a["r"] + b["r"] - float(np.hypot(a["cx"] - b["cx"], a["cy"] - b["cy"])))
                    pairs.append(round(ov, 1))
                    if ov > worst:
                        worst, worst_f = ov, row["f"]
            res[f"overlap_shot{shot}_{job}"] = {
                "n_frames": n, "sampled": len(rows),
                "worst_overlap_px": round(worst, 1), "worst_frame": worst_f,
                "frames_with_overlap": sum(1 for p in pairs if p > 0),
                "n_pairs": len(pairs),
                "median_gap_px": round(float(np.median([-p for p in pairs])), 1) if pairs else None,
                "rows": rows}
            print(f"#{shot} {job}: worst overlap {worst:.1f}px @f{worst_f}, "
                  f"frames w/ overlap: {sum(1 for p in pairs if p > 0)}/{len(rows)}")
    for job in ("R19", "R20"):
        d = BASE / JOBS[job] / "frames" / "shot_019"
        files = sorted(d.glob("f*.png"))
        cut, total, ndisc = 0, 0, []
        for i in range(0, len(files), 2):
            ds = discs(frame(job, 19, i))
            total += 1
            ndisc.append(len(ds))
            for dd in ds:
                l, t, r, b = dd["bbox"]
                if (l <= 2) or (r >= 1917) or (t <= 2) or (b >= 1077):
                    cut += 1
        res[f"srs19_cut_{job}"] = {"frames_sampled": total,
                                   "discs_touching_edge": cut,
                                   "disc_counts": sorted(set(ndisc))}
        print(f"#19 {job}: edge-touching discs: {cut} in {total} frames; disc counts {sorted(set(ndisc))}")
    (OUT / "d1_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote d1_r20.json")

if __name__ == "__main__":
    main()
