"""R18 probes: FG sweep (D11), legacy hold (D7), worn bag (D3),
ECU bystander (R16-D1), head clearance (R16-O1), puddle (D15).
All on DELIVERED pixels, R18 vs R17 control.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
INK = np.array([23, 32, 51])
BRASS = np.array([203, 160, 72])
BAG = np.array([150, 130, 90])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R19": "req_db6a67ff9ca3", "R20": "req_9525d57a99ee"}
OUT = Path(__file__).resolve().parent


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def _components(mask, min_area):
    """Label once; sizes via bincount; geometry only for big comps."""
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
        out.append({"cx": float(xx.mean() + xs.start),
                    "cy": float(yy.mean() + ys.start),
                    "top": int(ys.start), "bottom": int(ys.stop - 1),
                    "left": int(xs.start), "right": int(xs.stop - 1),
                    "diam": float(((xs.stop - xs.start) +
                                   (ys.stop - ys.start)) / 2),
                    "bbox": [int(xs.start), int(ys.start),
                             int(xs.stop - 1), int(ys.stop - 1)],
                    "area": int(sizes[i])})
    return out


def discs(arr, min_area=1500):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    out = []
    for d in _components(mask, min_area):
        w = d["right"] - d["left"]
        h = d["bottom"] - d["top"]
        if w < 50 or h < 50 or max(w, h) / max(min(w, h), 1) > 1.6:
            continue
        out.append(d)
    return sorted(out, key=lambda d: d["cx"])


def brass_components(arr, min_area=60):
    mask = np.abs(arr - BRASS).sum(axis=2) < 40
    return sorted(_components(mask, min_area), key=lambda c: -c["area"])


def bag_components(arr, min_area=200):
    mask = np.abs(arr - BAG).sum(axis=2) < 60
    return sorted(_components(mask, min_area), key=lambda c: -c["area"])


def main():
    res = {}
    # ---- D11: head-blob stability across the run, shot #3 f0..f60 ----
    for job in ("R19", "R20"):
        areas, tracks = [], []
        for f in range(0, 61):
            arr = frame(job, 3, f)
            ds = discs(arr, min_area=2000)
            # An: the disc that moves right; in #3 she is the only
            # character, take the largest disc.
            if ds:
                d = max(ds, key=lambda d: d["area"])
                areas.append(d["area"])
                tracks.append((f, round(d["cx"]), round(d["cy"]),
                               round(d["diam"])))
            else:
                areas.append(0)
                tracks.append((f, None, None, None))
        areas = np.array(areas, dtype=float)
        med = float(np.median(areas[areas > 0])) if (areas > 0).any() else 0
        res[f"D11_{job}"] = {
            "median_head_area": round(med, 1),
            "min_head_area": round(float(areas.min()), 1),
            "min_over_median": round(float(areas.min() / med), 3) if med else None,
            "frames_below_half_median": int((areas < 0.5 * med).sum()),
            "n_no_disc": int((areas == 0).sum()),
            "track": tracks[::10],
        }
        print(f"D11 {job}: median_area={med:.0f} min={areas.min():.0f} "
              f"min/med={res[f'D11_{job}']['min_over_median']} "
              f"below_half={(areas < 0.5 * med).sum()} nodisc={(areas == 0).sum()}")
    # ---- D7: key position in #11 f48 and #17 f27 ----
    for shot, f in ((11, 48), (17, 27)):
        for job in ("R19", "R20"):
            arr = frame(job, shot, f)
            ds = discs(arr)
            an = ds[0] if ds else None
            br = brass_components(arr)
            row = {"discs": [(round(d["cx"]), round(d["cy"]),
                              round(d["diam"])) for d in ds],
                   "brass": br}
            if an and br:
                # Key = brass component nearest An's figure.
                def dist(c):
                    return abs(c["cx"] - an["cx"]) + abs(c["cy"] - an["cy"])
                key = min(br, key=dist)
                row["key_nearest_an"] = key
                row["key_to_head_centre"] = round(
                    float(np.hypot(key["cx"] - an["cx"],
                                   key["cy"] - an["cy"])), 1)
                row["key_to_head_centre_over_diam"] = round(
                    row["key_to_head_centre"] / an["diam"], 2)
                row["key_below_head_bottom"] = round(
                    key["cy"] - an["bottom"], 1)
            res[f"D7_shot{shot}_{job}"] = row
            print(f"D7 shot{shot} f{f} {job}: discs={row['discs']} "
                  f"key={row.get('key_nearest_an')} "
                  f"d/diam={row.get('key_to_head_centre_over_diam')} "
                  f"below_head={row.get('key_below_head_bottom')}")
    # ---- D3: bag at hip in #0 f60 / #18 f40; count in #1 ----
    for shot, f in ((0, 60), (18, 40)):
        for job in ("R19", "R20"):
            arr = frame(job, shot, f)
            ds = discs(arr)
            an = ds[0] if ds else None
            bags = bag_components(arr)
            row = {"discs": [(round(d["cx"]), round(d["cy"])) for d in ds],
                   "bag_components": bags}
            if an:
                near = [b for b in bags
                        if abs(b["cx"] - an["cx"]) < 1.5 * an["diam"]
                        and an["bottom"] - 40 < b["cy"] < an["bottom"] + 2.2 * an["diam"]]
                row["bags_near_an_hip"] = near
            res[f"D3_shot{shot}_{job}"] = row
            print(f"D3 shot{shot} f{f} {job}: near_hip={row.get('bags_near_an_hip')}")
    for job in ("R19", "R20"):
        counts = []
        for f in range(0, 87):
            arr = frame(job, 1, f)
            ds = discs(arr)
            if not ds:
                counts.append(-1)
                continue
            an = ds[0]
            bags = [b for b in bag_components(arr)
                    if abs(b["cx"] - an["cx"]) < 2.0 * an["diam"]
                    and an["top"] - 40 < b["cy"] < an["bottom"] + 2.5 * an["diam"]]
            counts.append(len(bags))
        counts = np.array(counts)
        res[f"D3_shot1_counts_{job}"] = {
            "frames": len(counts),
            "frames_with_1": int((counts == 1).sum()),
            "frames_with_0": int((counts == 0).sum()),
            "frames_with_2plus": int((counts >= 2).sum()),
            "frames_no_disc": int((counts == -1).sum()),
        }
        print(f"D3 shot1 {job}: {res[f'D3_shot1_counts_{job}']}")
    # ---- R16-D1: face-fill in the ECU top-right corner, all frames ----
    for job in ("R19", "R20"):
        fracs = []
        for f in range(0, 29):
            arr = frame(job, 21, f)
            corner = arr[0:405, 1588:1920]
            frac = float((np.abs(corner - FACE).sum(axis=2) < 40).mean())
            fracs.append(round(frac, 4))
        fracs_np = np.array(fracs)
        res[f"D1_corner_{job}"] = {
            "fracs": fracs, "max": float(fracs_np.max()),
            "mean": round(float(fracs_np.mean()), 4),
            "frames_above_2pct": int((fracs_np > 0.02).sum()),
        }
        print(f"D1 corner {job}: max={fracs_np.max():.4f} mean={fracs_np.mean():.4f} "
              f"frames>2%={(fracs_np > 0.02).sum()}")
    # ---- R16-O1: brass vs head discs in #4 f40 / #19 f55 ----
    for shot, f in ((4, 40), (19, 55)):
        for job in ("R19", "R20"):
            arr = frame(job, shot, f)
            ds = discs(arr)
            br = brass_components(arr, min_area=40)
            overlaps = []
            for d in ds:
                r = d["diam"] / 2
                for b in br:
                    dist = float(np.hypot(b["cx"] - d["cx"], b["cy"] - d["cy"]))
                    overlaps.append({
                        "head_cx": round(d["cx"]), "head_cy": round(d["cy"]),
                        "key_cx": round(b["cx"]), "key_cy": round(b["cy"]),
                        "dist_over_r": round(dist / r, 2),
                        "key_area": b["area"]})
            res[f"O1_shot{shot}_{job}"] = {
                "discs": [(round(d["cx"]), round(d["cy"]), round(d["diam"])) for d in ds],
                "key_head": overlaps}
            print(f"O1 shot{shot} f{f} {job}: {overlaps}")
    # ---- D15: blue ellipse colour in the ground band, shot #0 ----
    puddle = np.array([52, 74, 110])
    for job in ("R19", "R20"):
        for f in (0, 30, 60):
            arr = frame(job, 0, f)
            band = arr[700:1080, :]
            mask = np.abs(band - puddle).sum(axis=2) < 45
            res[f"D15_f{f}_{job}"] = {"puddle_px": int(mask.sum())}
            print(f"D15 #0 f{f} {job}: puddle_px={int(mask.sum())}")
    (OUT / "staging_r20.json").write_text(json.dumps(res, indent=1))
    print("wrote staging_r20.json")


if __name__ == "__main__":
    main()
