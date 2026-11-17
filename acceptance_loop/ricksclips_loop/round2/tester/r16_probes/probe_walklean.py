"""R16 probe: walk-lean sign (R16-4) on DELIVERED pixels.

For each locomotion window, per frame: head-disc centre x, torso
lean = median dark-pixel x in the UPPER torso band minus the
LOWER band, and head-minus-hip x. Forward lean for a LEFTWARD
run: lean < 0 and head left of hips. For RIGHTWARD: lean > 0
and head right of hips. Windows (local frames):
  #19 Be Ti run left:  f43-f72  (64.69-65.89 s)
  #8  An walk right:   f0-f38   (29.16-30.76 s)
  #3  An run right:    f0-f29   (12.7-13.9 s)
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

FACE = np.array([247, 243, 232])
INK = np.array([23, 32, 51])
BASE = Path("/home/hatch/workspace/agent/jobs")
JOBS = {"R15": "req_80be4e5ca4dd", "R16": "req_b0fe5da148b7"}
OUT = Path(__file__).resolve().parent
WINDOWS = {19: (43, 72, "left"), 8: (0, 38, "right"), 3: (0, 29, "right")}


def frame(job, shot, f):
    p = BASE / JOBS[job] / "frames" / f"shot_{shot:03d}" / f"f{f:04d}.png"
    return np.asarray(Image.open(p).convert("RGB")).astype(int)


def discs(arr):
    mask = np.abs(arr - FACE).sum(axis=2) < 40
    lab, n = ndimage.label(mask)
    areas = np.bincount(lab.ravel(), minlength=n + 1)
    objs = ndimage.find_objects(lab)
    out = []
    for i in range(1, n + 1):
        if areas[i] < 1500:
            continue
        sl = objs[i - 1]
        ys, xs = np.where(lab[sl] == i)
        ys = ys + sl[0].start
        xs = xs + sl[1].start
        w, h = xs.max() - xs.min(), ys.max() - ys.min()
        if w < 50 or h < 50 or max(w, h) / max(min(w, h), 1) > 1.6:
            continue
        out.append({"cx": float(xs.mean()), "cy": float(ys.mean()),
                    "top": int(ys.min()), "bottom": int(ys.max()),
                    "diam": float((w + h) / 2), "area": int(len(xs))})
    return sorted(out, key=lambda d: d["cx"])


def pick_mover(all_discs, shot):
    """Track one disc across the window: the disc whose x moves most
    in the expected direction. Returns per-frame disc or None."""
    # Candidate: disc present in most frames; choose by travel.
    tracks = {}
    for f, ds in all_discs.items():
        for d in ds:
            key = None
            for k, tr in tracks.items():
                last = tr[-1][1]
                if abs(d["cx"] - last["cx"]) < 90 and abs(d["cy"] - last["cy"]) < 60:
                    key = k
                    break
            if key is None:
                key = len(tracks)
                tracks[key] = []
            tracks[key].append((f, d))
    best = None
    for tr in tracks.values():
        if len(tr) < 8:
            continue
        travel = tr[-1][1]["cx"] - tr[0][1]["cx"]
        if best is None or abs(travel) > abs(best[0]):
            best = (travel, tr)
    if best is None:
        return {}, 0.0
    return {f: d for f, d in best[1]}, best[0]


def torso_lean(arr, disc):
    """Upper-band vs lower-band median dark x below the head disc."""
    d = disc["diam"]
    x0 = max(0, int(disc["cx"] - d * 0.8))
    x1 = min(arr.shape[1], int(disc["cx"] + d * 0.8))
    y0 = disc["bottom"] + 2
    y1 = min(arr.shape[0], int(y0 + d * 1.6))
    if y1 - y0 < 20:
        return None
    band = arr[y0:y1, x0:x1]
    dark = np.abs(band - INK).sum(axis=2) < 90
    mid = dark.shape[0] // 2
    up_ys, up_xs = np.where(dark[:mid])
    lo_ys, lo_xs = np.where(dark[mid:])
    if len(up_xs) < 20 or len(lo_xs) < 20:
        return None
    up_x = float(np.median(up_xs)) + x0
    lo_x = float(np.median(lo_xs)) + x0
    return {"lean": round(up_x - lo_x, 1),
            "head_minus_hip": round(disc["cx"] - lo_x, 1),
            "upper_x": round(up_x, 1), "lower_x": round(lo_x, 1)}


def main():
    res = {}
    for shot, (f0, f1, direction) in WINDOWS.items():
        for job in ("R15", "R16"):
            all_discs, arrs = {}, {}
            for f in range(f0, f1 + 1):
                arr = frame(job, shot, f)
                arrs[f] = arr
                all_discs[f] = discs(arr)
            track, travel = pick_mover(all_discs, shot)
            series = []
            for f in sorted(track):
                tl = torso_lean(arrs[f], track[f])
                if tl:
                    series.append({"f": f, "cx": round(track[f]["cx"], 1),
                                   "cy": round(track[f]["cy"], 1),
                                   "diam": round(track[f]["diam"], 1), **tl})
            # Middle of the window (exclude anticipation/settle ends).
            mid = series[3:-3] if len(series) > 8 else series
            leans = [s["lean"] for s in mid]
            hh = [s["head_minus_hip"] for s in mid]
            row = {"direction": direction, "travel_px": round(float(travel), 1),
                   "n_frames": len(series),
                   "median_lean": round(float(np.median(leans)), 1) if leans else None,
                   "median_head_minus_hip": round(float(np.median(hh)), 1) if hh else None,
                   "frac_lean_correct": round(float(np.mean(
                       [(l < 0) if direction == "left" else (l > 0) for l in leans])), 2) if leans else None,
                   "series": series}
            res[f"shot{shot}_{job}"] = row
            print(f"shot {shot} {job}: travel={row['travel_px']} "
                  f"median_lean={row['median_lean']} "
                  f"median_h-m-h={row['median_head_minus_hip']} "
                  f"frac_correct={row['frac_lean_correct']} n={len(series)}")
    (OUT / "walklean.json").write_text(json.dumps(res, indent=1))
    print("wrote walklean.json")


if __name__ == "__main__":
    main()
