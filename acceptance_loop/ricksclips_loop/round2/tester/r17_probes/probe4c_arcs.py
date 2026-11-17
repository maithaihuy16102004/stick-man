"""R17 probe 4c: arc apex-vs-ends differential on DELIVERED #14 frames.

The R17 claim: the closed-eye happy arc is now a sheared polyline --
the apex moves MORE than the arc ends as gaze changes, so the arc
LEANS toward the look direction instead of translating rigidly.

Method (pixel-only, per-frame head centres from face-colour blobs,
same validated heads_in as probe4/4b -- no fixed centres, no tight
single-eye boxes, no whole-face diffs):
- Eye band: x +-0.80r, y [-0.25r, +0.20r] around the per-frame head
  centre. Dark = channel-sum < 250.
- Split the band into left/right eye halves at the head centre x.
- Per eye, take the dark component(s) in the LOWER 2/3 of the band
  (brows live in the upper band; the arcs sit below the brows --
  verified by crop inspection on the mid-frame).
- apex_x = mean x of the arc's topmost pixels (within 3 px of min y).
- ends_x = mean of (mean x of the leftmost 15% of arc pixels) and
  (mean x of the rightmost 15%).
- differential = apex_x - ends_x, per eye; report both eyes and
  their mean. A rigid translation gives differential ~ constant; a
  shear gives differential that VARIES with gaze.
- Also track the arc centroid x (translation) and correlate the
  differential with it: the shear predicts differential moves WITH
  the gaze offset.
- Dwell: hold-runs in the differential series (steps < 0.5 px) --
  a 0.25 s dwell should show ~5-frame runs.

Blink frames (arc nearly flat / very few dark px) are flagged, not
scored.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R17 = Path("/home/hatch/workspace/agent/jobs/req_9c93585753df/frames")
R16 = Path("/home/hatch/workspace/agent/jobs/req_91d34c59d0c3/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r17_probes")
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


def arc_metrics(ai, cx, cy, r):
    """Return (diff_left, diff_right, centroid_offset, npix) or None.

    Band x +-1.0r (the #14 face is turned, both arcs sit right of
    the blob centre -- +-0.80r clips the right arc's outer limb,
    verified by crop inspection). Lower 2/3 of the band (arcs, not
    brows; mouth is below the band). The two largest dark connected
    components are the two arcs.
    """
    x0, x1 = int(cx - 1.0 * r), int(cx + 1.0 * r)
    y0, y1 = int(cy - 0.25 * r), int(cy + 0.20 * r)
    band = ai[max(y0, 0):y1, max(x0, 0):x1]
    dark = band.sum(axis=2) < 250
    h = dark.shape[0]
    dark[: h // 3, :] = False
    lab, n = ndimage.label(dark)
    if n == 0:
        return None
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    order = np.argsort(sizes)[::-1]
    comps = [i for i in order[:2] if sizes[i] >= 10]
    if len(comps) < 2:
        return None
    diffs = []
    allx = []
    for i in comps:
        ys, xs = np.where(lab == i)
        allx.append(xs)
        top = ys.min()
        apex_x = xs[ys <= top + 3].mean()
        srt = np.sort(xs)
        k = max(1, len(srt) // 7)
        ends_x = (srt[:k].mean() + srt[-k:].mean()) / 2.0
        diffs.append((float(apex_x - ends_x), float(xs.mean())))
    # Order left-to-right by component centroid.
    diffs.sort(key=lambda t: t[1])
    xs_all = np.concatenate(allx)
    centroid = float(xs_all.mean() + max(x0, 0) - cx)
    return diffs[0][0], diffs[1][0], centroid, int(len(xs_all))


def series(job, shot=14, pick=0):
    files = sorted((job / f"shot_{shot:03d}").glob("f*.png"))
    mid = np.asarray(Image.open(files[len(files) // 2]).convert("RGB"))
    anchor = heads_in(mid.astype(int))[pick]
    rows = []
    for fp in files:
        arr = np.asarray(Image.open(fp).convert("RGB"))
        ai = arr.astype(int)
        heads = heads_in(ai)
        if not heads:
            rows.append(None)
            continue
        cx, cy, r = min(heads, key=lambda h: (h[0] - anchor[0]) ** 2 +
                        (h[1] - anchor[1]) ** 2)
        rows.append(arc_metrics(ai, cx, cy, r))
    return rows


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


def main():
    res = {}
    for label, job in (("R16", R16), ("R17", R17)):
        rows = series(job)
        dl = np.array([r[0] if r else np.nan for r in rows], dtype=float)
        dr = np.array([r[1] if r else np.nan for r in rows], dtype=float)
        cen = np.array([r[2] if r else np.nan for r in rows], dtype=float)
        npix = np.array([r[3] if r else 0 for r in rows], dtype=float)
        diff = np.nanmean(np.vstack([dl, dr]), axis=0)
        ok = ~np.isnan(diff)
        # Correlation differential vs centroid (gaze proxy).
        cc = float(np.corrcoef(diff[ok], cen[ok])[0, 1]) if ok.sum() > 5 else float("nan")
        steps = np.abs(np.diff(diff[ok]))
        runs = runs_below(steps)
        res[label] = {
            "n_frames": len(rows), "n_ok": int(ok.sum()),
            "diff_mean": round(float(np.nanmean(diff)), 2),
            "diff_std": round(float(np.nanstd(diff)), 2),
            "diff_min": round(float(np.nanmin(diff)), 2),
            "diff_max": round(float(np.nanmax(diff)), 2),
            "diff_left_std": round(float(np.nanstd(dl)), 2),
            "diff_right_std": round(float(np.nanstd(dr)), 2),
            "corr_diff_vs_centroid": round(cc, 3),
            "centroid_std": round(float(np.nanstd(cen)), 2),
            "median_step": round(float(np.median(steps)), 2),
            "longest_hold_run": max(runs) if runs else 0,
            "runs_ge5": sum(1 for r in runs if r >= 5),
            "snaps_gt3": int((steps > 3).sum()),
            "low_npix_frames": int((npix < 20).sum()),
        }
        print(label, json.dumps(res[label]))
        # Save the series for inspection.
        np.savetxt(OUT / f"arc_series_{label}.csv",
                   np.vstack([diff, cen, npix]).T, delimiter=",",
                   header="diff,centroid,npix", comments="")
    json.dump(res, open(OUT / "s_arcs.json", "w"), indent=1)


if __name__ == "__main__":
    main()
