"""R10 gaze probe — VALIDATED eye-row method only (same as R9).

Head blobs from face-colour components; band x +-0.80r, y [cy-0.25r,
cy+0.20r]; dark = sum<250; offset = dark-centroid x - head centre x.
Plus head-relative face strips across time for #13/#14 (Linh) and #9
(Bé Nam): each crop centred on THAT FRAME's detected head centre, so
eye movement relative to the head is what shows.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

JOB = Path("/home/hatch/workspace/agent/jobs/req_f28d511157dc/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r10_probes")
FACE = np.array([247, 243, 232])
SHOTS = [2, 6, 9, 13, 14]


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


def ring_check(arr, cx, cy, r):
    yy, xx = np.mgrid[0:arr.shape[0], 0:arr.shape[1]]
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    ann = (dist >= r + 6) & (dist <= r + 18)
    dark = arr.sum(axis=2) < 250
    return int((dark & ann).sum()), int(ann.sum())


def main():
    report = {}
    for shot in SHOTS:
        d = JOB / f"shot_{shot:03d}"
        files = sorted(d.glob("f*.png"))
        tracks = []
        mid_arr = mid_heads = None
        for fi, fp in enumerate(files):
            arr = np.asarray(Image.open(fp).convert("RGB")).astype(int)
            heads = heads_in(arr)
            if fi == len(files) // 2:
                mid_arr, mid_heads = arr, heads
            used = set()
            new_tracks = []
            for (cx, cy, r) in heads:
                best, bestd = None, 1e9
                for ti, tr in enumerate(tracks):
                    if ti in used:
                        continue
                    pcx, pcy = tr["centres"][-1]
                    dd = (cx - pcx) ** 2 + (cy - pcy) ** 2
                    if dd < bestd:
                        best, bestd = ti, dd
                x0, x1 = int(cx - 0.8 * r), int(cx + 0.8 * r)
                y0, y1 = int(cy - 0.25 * r), int(cy + 0.20 * r)
                band = arr[max(y0, 0):y1, max(x0, 0):x1]
                dark = band.sum(axis=2) < 250
                ys, xs = np.where(dark)
                if len(xs) == 0:
                    off, frac = float("nan"), 0.0
                else:
                    off = float(xs.mean() + max(x0, 0) - cx)
                    frac = float(len(xs) / dark.size)
                if best is not None and bestd < 60 ** 2:
                    used.add(best)
                    tracks[best]["offsets"].append(off)
                    tracks[best]["centres"].append((cx, cy))
                    tracks[best]["rs"].append(r)
                    tracks[best]["darkfrac"].append(frac)
                else:
                    new_tracks.append({"offsets": [off], "centres": [(cx, cy)],
                                       "rs": [r], "darkfrac": [frac]})
            tracks.extend(new_tracks)
        keep = [t for t in tracks if len(t["offsets"]) >= 0.8 * len(files)]
        keep.sort(key=lambda t: np.mean([c[0] for c in t["centres"]]))
        rings = []
        if mid_arr is not None and mid_heads:
            for (cx, cy, r) in mid_heads:
                dc, tot = ring_check(mid_arr, cx, cy, r)
                rings.append({"cx": round(cx, 1), "cy": round(cy, 1),
                              "r": round(r, 1), "dark": dc, "annulus": tot})
        info = {"n_frames": len(files), "n_tracks": len(keep),
                "ring_check": rings, "tracks": []}
        for t in keep:
            offs = np.array(t["offsets"], dtype=float)
            ok = offs[~np.isnan(offs)]
            info["tracks"].append({
                "mean_cx": round(float(np.mean([c[0] for c in t["centres"]])), 1),
                "mean_cy": round(float(np.mean([c[1] for c in t["centres"]])), 1),
                "mean_r": round(float(np.mean(t["rs"])), 1),
                "n": int(len(ok)), "std": round(float(ok.std()), 2),
                "mean_offset": round(float(ok.mean()), 2),
                "min": round(float(ok.min()), 2), "max": round(float(ok.max()), 2),
                "darkfrac": round(float(np.mean(t["darkfrac"])), 3),
                "sway_x": round(float(np.std([c[0] for c in t["centres"]])), 1)})
        report[shot] = info
        print(f"shot #{shot}: {len(files)} frames, {len(keep)} tracks, "
              f"stds={[t['std'] for t in info['tracks']]}, "
              f"rings={[(r['dark'], r['annulus']) for r in rings]}", flush=True)
        if mid_arr is not None and mid_heads:
            crops = []
            for (cx, cy, r) in mid_heads:
                x0, y0 = int(cx - 1.3 * r), int(cy - 1.3 * r)
                x1, y1 = int(cx + 1.3 * r), int(cy + 1.3 * r)
                crops.append(Image.fromarray(mid_arr.astype(np.uint8)).crop(
                    (max(x0, 0), max(y0, 0), x1, y1)))
            w = sum(c.width for c in crops)
            h = max(c.height for c in crops)
            strip = Image.new("RGB", (w, h), (20, 20, 20))
            x = 0
            for c in crops:
                strip.paste(c, (x, 0))
                x += c.width
            strip.save(OUT / f"gaze_faces_s{shot}.png")
    json.dump(report, open(OUT / "s_gaze.json", "w"), indent=1)

    # ---- head-relative time strips: Linh in #13/#14, Bé Nam in #9 ----
    # Track identity by left-to-right order at mid-frame, checked
    # against the cast (Linh left w/ bun, Ông Ba middle, Bé Nam right).
    for shot, pick, name in ((14, 0, "linh14"), (13, 0, "linh13"),
                             (9, 2, "benam9")):
        d = JOB / f"shot_{shot:03d}"
        files = sorted(d.glob("f*.png"))
        idxs = [0, len(files) // 4, len(files) // 2,
                3 * len(files) // 4, len(files) - 1]
        cells = []
        for fi in idxs:
            arr = np.asarray(Image.open(files[fi]).convert("RGB"))
            heads = heads_in(arr.astype(int))
            if pick >= len(heads):
                continue
            cx, cy, r = heads[pick]
            x0, y0 = int(cx - 1.1 * r), int(cy - 1.1 * r)
            x1, y1 = int(cx + 1.1 * r), int(cy + 1.1 * r)
            crop = Image.fromarray(arr).crop(
                (max(x0, 0), max(y0, 0), x1, y1))
            crop = crop.resize((crop.width * 2, crop.height * 2),
                               Image.LANCZOS)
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
        strip.save(OUT / f"{name}_gaze_strip.png")
        print("strip", name, len(cells), "cells")


if __name__ == "__main__":
    main()
