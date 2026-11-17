"""R12 gaze probe — VALIDATED eye-row method only (same as R9/R11),
plus 1x (NOT zoomed) head-relative strips for readability at
full-frame distance. Strips govern; numbers are secondary.

Head blobs from face-colour components; band x +-0.80r, y
[cy-0.25r, cy+0.20r]; dark = sum<250; offset = dark-centroid x -
head centre x.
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


def measure(job, shots):
    report = {}
    for shot in shots:
        d = job / f"shot_{shot:03d}"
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
                    off = float("nan")
                else:
                    off = float(xs.mean() + max(x0, 0) - cx)
                if best is not None and bestd < 60 ** 2:
                    used.add(best)
                    tracks[best]["offsets"].append(off)
                    tracks[best]["centres"].append((cx, cy))
                    tracks[best]["rs"].append(r)
                else:
                    new_tracks.append({"offsets": [off],
                                       "centres": [(cx, cy)],
                                       "rs": [r]})
            tracks.extend(new_tracks)
        keep = [t for t in tracks if len(t["offsets"]) >= 0.8 * len(files)]
        keep.sort(key=lambda t: np.mean([c[0] for c in t["centres"]]))
        rings = []
        if mid_arr is not None and mid_heads:
            for (cx, cy, r) in mid_heads:
                dc, tot = ring_check(mid_arr, cx, cy, r)
                rings.append({"dark": dc, "annulus": tot})
        info = {"n_frames": len(files), "n_tracks": len(keep),
                "ring_check": rings, "tracks": []}
        for t in keep:
            offs = np.array(t["offsets"], dtype=float)
            ok = offs[~np.isnan(offs)]
            info["tracks"].append({
                "mean_cx": round(float(np.mean([c[0] for c in t["centres"]])), 1),
                "mean_r": round(float(np.mean(t["rs"])), 1),
                "n": int(len(ok)), "std": round(float(ok.std()), 2),
                "mean_offset": round(float(ok.mean()), 2),
                "min": round(float(ok.min()), 2),
                "max": round(float(ok.max()), 2)})
        report[shot] = info
        print(f"shot #{shot}: {len(files)} frames, {len(keep)} tracks, "
              f"stds={[t['std'] for t in info['tracks']]}, "
              f"rings={[r['dark'] for r in rings]}", flush=True)
    return report


def strip_1x(job, shot, pick, name, label):
    """1x head-relative strip: 5 cells, NO resize (100% view)."""
    d = job / f"shot_{shot:03d}"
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
    strip.save(OUT / f"{name}_1x_{label}.png")
    print("strip", name, label, len(cells), "cells", strip.size)


def main():
    print("== R12 ==")
    r11 = measure(R12, SHOTS)
    print("== R11 (same method, same shots) ==")
    r10 = measure(R11, SHOTS)
    json.dump({"R12": r11, "R11": r10},
              open(OUT / "s_gaze.json", "w"), indent=1)
    for shot, pick, name in ((14, 0, "linh14"), (13, 0, "linh13"),
                             (9, 2, "benam9")):
        strip_1x(R12, shot, pick, name, "R12")
        strip_1x(R11, shot, pick, name, "R11")


if __name__ == "__main__":
    main()
