"""R16 probe 1: sun/moon disc on delivered frames.

Detect a bright warm disc in the sky band (top 260 px) of outdoor
shots (#0/#1/#2, village morning) and assert absence in enclosed
shots (#3/#6 forge, #9 cave, #11 house). Sky is blue (B>R); the
sun is pale cream (R,G high, R-B>20). Largest warm-bright
component in the band, roughly circular, is the disc. Halo: mean
luminance in a 30-60 px ring around the disc vs the far-sky mean.
Also saves sky crops and R15/R16 side-by-sides.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R16 = Path("/home/hatch/workspace/agent/jobs/req_91d34c59d0c3/frames")
R15 = Path("/home/hatch/workspace/agent/jobs/req_fda6b9c59f7e/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r16_probes")


def disc_in(arr, band_h=260):
    sky = arr[:band_h].astype(int)
    warm = (sky[:, :, 0] > 220) & (sky[:, :, 1] > 200) & \
           (sky[:, :, 0] - sky[:, :, 2] > 20)
    lab, n = ndimage.label(warm)
    if n == 0:
        return None
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    i = int(np.argmax(sizes))
    if sizes[i] < 500:
        return None
    ys, xs = np.where(lab == i)
    h = ys.max() - ys.min() + 1
    w = xs.max() - xs.min() + 1
    cy, cx = float(ys.mean()), float(xs.mean())
    # Halo: ring 30-60 px outside the component bbox vs far sky.
    yy, xx = np.mgrid[0:band_h, 0:arr.shape[1]]
    r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    rad = max(w, h) / 2.0
    lum = arr[:band_h].astype(float).mean(axis=2)
    ring = lum[(r > rad + 10) & (r < rad + 60)]
    far = lum[r > rad + 200]
    return {"px": int(sizes[i]), "bbox": [int(xs.min()), int(ys.min()),
                                          int(xs.max()), int(ys.max())],
            "w": int(w), "h": int(h), "centre": [round(cx, 1), round(cy, 1)],
            "fill": round(float(sizes[i]) / (np.pi * rad * rad), 3),
            "ring_lum": round(float(ring.mean()), 1) if ring.size else None,
            "far_lum": round(float(far.mean()), 1) if far.size else None,
            "centre_rgb": [int(v) for v in arr[int(cy), int(cx)]]}


def main():
    res = {}
    for shot, fi in ((0, 57), (1, 38), (2, 43), (3, 45), (6, 42),
                     (9, 44), (11, 50)):
        row = {}
        for label, job in (("R15", R15), ("R16", R16)):
            arr = np.asarray(Image.open(
                job / f"shot_{shot:03d}" / f"f{fi:04d}.png").convert("RGB"))
            row[label] = disc_in(arr)
            # Save sky crop for the visual read.
            Image.open(job / f"shot_{shot:03d}" / f"f{fi:04d}.png").convert(
                "RGB").crop((0, 0, 1920, 330)).save(
                    OUT / f"sky_#{shot}_{label}.png")
        res[f"#{shot}f{fi}"] = row
        print(f"#{shot} f{fi}: R15={row['R15']} R16={row['R16']}",
              flush=True)
    # Side-by-side sky strips for #0 and #1.
    for shot in (0, 1):
        pair = [Image.open(OUT / f"sky_#{shot}_{lab}.png")
                for lab in ("R15", "R16")]
        sheet = Image.new("RGB", (1920, 330 * 2 + 10), (20, 20, 20))
        sheet.paste(pair[0], (0, 0))
        sheet.paste(pair[1], (0, 340))
        sheet.save(OUT / f"sky_sbs_#{shot}.png")
    json.dump(res, open(OUT / "s_sun.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
