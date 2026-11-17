"""R12 probe 4b: gaze dwell analysis on DELIVERED frames.

Two independent pixel methods, both using PER-FRAME head centres
from face-colour blobs (sway-compensated by construction; fixed
head centres are a known-bad method and are NOT used):

A) Validated centroid step analysis: eye-row dark-mass centroid
   offset relative to the per-frame head centre (band x +-0.80r,
   y [-0.25r, +0.20r], dark sum<250). A 0.25 s dwell with 1-frame
   snaps should show runs of ~5 small steps (<0.5 px) punctuated
   by single large jumps. Report step distribution, hold-runs,
   and snap counts.

B) Head-aligned eye-band diff: the eye band resampled to a fixed
   grid in head-centred/r-normalised coordinates; mean abs diff
   between consecutive frames. During a fixation the aligned band
   should be near-identical (low diff); snaps and blinks spike.
   Blink frames are expected spikes, not failures.

Also saves a dense 1x strip (f30-41) for the visual read.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

R12 = Path("/home/hatch/workspace/agent/jobs/req_e07ea01471d1/frames")
R11 = Path("/home/hatch/workspace/agent/jobs/req_112d2037105e/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r12_probes")
FACE = np.array([247, 243, 232])


def heads_in(arr):
    d = np.abs(arr.astype(np.int16) - FACE).sum(axis=2)
    lab, n = ndimage.label(d < 40)
    if n == 0:
        return []
    sizes = np.bincount(lab.ravel())
    objs = ndimage.find_objects(lab)
    out = []
    for i in range(1, n + 1):
        if sizes[i] < 800:
            continue
        sl = objs[i - 1]
        h = sl[0].stop - sl[0].start
        w = sl[1].stop - sl[1].start
        if w < 40 or h < 40 or abs(w - h) / max(w, h) > 0.35:
            continue
        sub = lab[sl] == i
        ys, xs = np.where(sub)
        out.append((xs.mean() + sl[1].start, ys.mean() + sl[0].start,
                    (w + h) / 4.0))
    return sorted(out)


def track_series(job, shot, pick=0):
    """Follow one head (pick-th from left at mid-frame) across the
    shot; return per-frame (offset, aligned band array)."""
    files = sorted((job / f"shot_{shot:03d}").glob("f*.png"))
    # Anchor: head identity from the mid-frame.
    mid = np.asarray(Image.open(files[len(files) // 2]).convert("RGB"))
    anchor = heads_in(mid.astype(int))[pick]
    offs, bands, centres = [], [], []
    for fp in files:
        arr = np.asarray(Image.open(fp).convert("RGB"))
        ai = arr.astype(int)
        heads = heads_in(ai)
        if not heads:
            offs.append(float("nan"))
            bands.append(None)
            centres.append(None)
            continue
        # Nearest head to the anchor (heads move slowly).
        cx, cy, r = min(heads, key=lambda h: (h[0] - anchor[0]) ** 2 +
                        (h[1] - anchor[1]) ** 2)
        x0, x1 = int(cx - 0.8 * r), int(cx + 0.8 * r)
        y0, y1 = int(cy - 0.25 * r), int(cy + 0.20 * r)
        band = ai[max(y0, 0):y1, max(x0, 0):x1]
        dark = band.sum(axis=2) < 250
        ys, xs = np.where(dark)
        off = float(xs.mean() + max(x0, 0) - cx) if len(xs) else float("nan")
        offs.append(off)
        centres.append((cx, cy, r))
        # Aligned band: resample the eye band to a fixed grid.
        crop = Image.fromarray(arr).crop(
            (max(x0, 0), max(y0, 0), min(x1, 1920), min(y1, 1080)))
        crop = crop.resize((120, 36), Image.BILINEAR)
        bands.append(np.asarray(crop).astype(float))
    return files, np.array(offs, dtype=float), bands, centres


def runs_below(steps, thr=0.5):
    runs, cur = [], 0
    for s in steps:
        if s < thr:
            cur += 1
        else:
            if cur:
                runs.append(cur)
            cur = 0
    if cur:
        runs.append(cur)
    return runs


def analyse(job, shot, pick, label):
    files, offs, bands, centres = track_series(job, shot, pick)
    ok = ~np.isnan(offs)
    o = offs[ok]
    steps = np.abs(np.diff(o))
    r = runs_below(steps)
    # Aligned-band diffs (consecutive valid frames).
    diffs = []
    for a, b in zip(bands, bands[1:]):
        if a is None or b is None:
            diffs.append(float("nan"))
        else:
            diffs.append(float(np.abs(a - b).mean()))
    diffs = np.array(diffs, dtype=float)
    dok = diffs[~np.isnan(diffs)]
    druns = runs_below(dok, thr=2.0)
    res = {
        "n_frames": len(files), "n_valid": int(ok.sum()),
        "std": round(float(o.std()), 2),
        "centroid_steps": {
            "median": round(float(np.median(steps)), 2),
            "frac_below_0.5": round(float((steps < 0.5).mean()), 3),
            "n_below_0.5": int((steps < 0.5).sum()),
            "n_steps": int(len(steps)),
            "longest_hold_run": int(max(r)) if r else 0,
            "runs_ge_4": int(sum(1 for x in r if x >= 4)),
            "runs_ge_5": int(sum(1 for x in r if x >= 5)),
            "n_snaps_gt_3px": int((steps > 3).sum()),
            "n_snaps_gt_2px": int((steps > 2).sum()),
            "max_step": round(float(steps.max()), 2)},
        "aligned_band_diffs": {
            "median": round(float(np.median(dok)), 2),
            "frac_below_2": round(float((dok < 2.0).mean()), 3),
            "longest_low_run": int(max(druns)) if druns else 0,
            "runs_ge_4": int(sum(1 for x in druns if x >= 4)),
            "runs_ge_5": int(sum(1 for x in druns if x >= 5)),
            "n_spikes_gt_8": int((dok > 8).sum())},
    }
    print(f"{label} #{shot} pick{pick}: std={res['std']} "
          f"medstep={res['centroid_steps']['median']} "
          f"small={res['centroid_steps']['n_below_0.5']}/"
          f"{res['centroid_steps']['n_steps']} "
          f"longest_run={res['centroid_steps']['longest_hold_run']} "
          f"runs>=5={res['centroid_steps']['runs_ge_5']} "
          f"snaps>3px={res['centroid_steps']['n_snaps_gt_3px']} | "
          f"band meddiff={res['aligned_band_diffs']['median']} "
          f"lowfrac={res['aligned_band_diffs']['frac_below_2']} "
          f"lowrun={res['aligned_band_diffs']['longest_low_run']} "
          f"runs>=5={res['aligned_band_diffs']['runs_ge_5']}",
          flush=True)
    return res


def dense_strip(job, shot, pick, label, f0=30, f1=41):
    files = sorted((job / f"shot_{shot:03d}").glob("f*.png"))
    cells = []
    for fi in range(f0, f1 + 1):
        arr = np.asarray(Image.open(files[fi]).convert("RGB"))
        heads = heads_in(arr.astype(int))
        if pick >= len(heads):
            continue
        cx, cy, r = heads[pick]
        x0, y0 = int(cx - 1.1 * r), int(cy - 1.1 * r)
        x1, y1 = int(cx + 1.1 * r), int(cy + 1.1 * r)
        crop = Image.fromarray(arr).crop((max(x0, 0), max(y0, 0), x1, y1))
        dr = ImageDraw.Draw(crop)
        dr.text((8, 8), f"f{fi}", fill=(255, 0, 0))
        cells.append(crop)
    w = sum(c.width for c in cells)
    h = max(c.height for c in cells)
    strip = Image.new("RGB", (w, h), (20, 20, 20))
    x = 0
    for c in cells:
        strip.paste(c, (x, 0))
        x += c.width
    strip.save(OUT / f"linh14_dense_{label}.png")
    print("dense strip", label, len(cells), "cells", strip.size)


def main():
    res = {}
    for shot, pick in ((14, 0), (13, 0), (9, 2)):
        for label, job in (("R11", R11), ("R12", R12)):
            res[f"#{shot}p{pick}_{label}"] = analyse(job, shot, pick, label)
    dense_strip(R12, 14, 0, "R12")
    dense_strip(R11, 14, 0, "R11")
    json.dump(res, open(OUT / "s_dwell.json", "w"), indent=1)


if __name__ == "__main__":
    main()
