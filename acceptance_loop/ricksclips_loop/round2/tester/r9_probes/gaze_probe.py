"""R9 gaze probe — VALIDATED eye-row method only.

For every frame of reaction shots #2/#6/#9/#13/#14:
  head blobs from face-colour (247,243,232) components >=800px, near-square
  eye band: x +-0.80r, y [cy-0.25r, cy+0.20r] around head centre
  dark = R+G+B < 250; offset = dark-centroid x - head centre x
  report std of offset over all frames per head track.
Ring-alignment validation at each shot's mid-frame: dark px in the
annulus [r+6, r+18] (outer ring) around each centre — thousands = aligned.
Read-only: reads delivered frames, writes JSON + a face-strip PNG.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

JOB = Path("/home/hatch/workspace/agent/jobs/req_76dd3116401c/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r9_probes")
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
        cx = xs.mean() + sl[1].start
        cy = ys.mean() + sl[0].start
        out.append((cx, cy, (w + h) / 4.0))
    return sorted(out)


def ring_check(arr, cx, cy, r):
    yy, xx = np.mgrid[0:arr.shape[0], 0:arr.shape[1]]
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    ann = (dist >= r + 6) & (dist <= r + 18)
    dark = arr.sum(axis=2) < 250
    return int((dark & ann).sum()), int(ann.sum())


def main():
    report = {}
    strips = []
    for shot in SHOTS:
        d = JOB / f"shot_{shot:03d}"
        files = sorted(d.glob("f*.png"))
        tracks = []  # each: {"offsets": [], "centres": [], "rs": [], "darkfrac": []}
        mid_arr = None
        mid_heads = None
        for fi, fp in enumerate(files):
            arr = np.asarray(Image.open(fp).convert("RGB")).astype(int)
            heads = heads_in(arr)
            if fi == len(files) // 2:
                mid_arr, mid_heads = arr, heads
            # match heads to tracks by nearest centre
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
                rec = (off, (cx, cy), r, frac)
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
        # keep tracks spanning >= 80% of frames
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
            mcx = float(np.mean([c[0] for c in t["centres"]]))
            mcy = float(np.mean([c[1] for c in t["centres"]]))
            mr = float(np.mean(t["rs"]))
            info["tracks"].append({
                "mean_cx": round(mcx, 1), "mean_cy": round(mcy, 1),
                "mean_r": round(mr, 1), "n": int(len(ok)),
                "std": round(float(ok.std()), 2),
                "mean_offset": round(float(ok.mean()), 2),
                "min": round(float(ok.min()), 2), "max": round(float(ok.max()), 2),
                "darkfrac": round(float(np.mean(t["darkfrac"])), 3)})
        report[shot] = info
        print(f"shot #{shot}: {len(files)} frames, {len(keep)} tracks, "
              f"stds={[t['std'] for t in info['tracks']]}, "
              f"rings={[(r['dark'], r['annulus']) for r in rings]}", flush=True)
        # face strip: mid-frame crops around each head, 2x
        if mid_arr is not None and mid_heads:
            crops = []
            for (cx, cy, r) in mid_heads:
                x0, y0 = int(cx - 1.3 * r), int(cy - 1.3 * r)
                x1, y1 = int(cx + 1.3 * r), int(cy + 1.3 * r)
                crop = Image.fromarray(mid_arr.astype(np.uint8)).crop(
                    (max(x0, 0), max(y0, 0), x1, y1))
                crops.append(crop)
            w = sum(c.width for c in crops)
            h = max(c.height for c in crops)
            strip = Image.new("RGB", (w, h), (20, 20, 20))
            x = 0
            for c in crops:
                strip.paste(c, (x, 0))
                x += c.width
            strip.save(OUT / f"gaze_faces_s{shot}.png")
            strips.append(shot)
    json.dump(report, open(OUT / "s_gaze.json", "w"), indent=1)
    print("strips:", strips)


if __name__ == "__main__":
    main()
