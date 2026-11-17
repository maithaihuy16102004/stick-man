"""R14 probe 7: richness continued — peaked ridge silhouette,
cloud base edge, FG corners, field row relief. All on delivered
#1/#0 frames, R14 vs R13, identical patches.

- Ridge: skyline profile = first non-sky row per column in the
  ridge band; count direction changes (peaks) in the profile.
- Cloud base: for the big cloud in #1, the shade band's bottom
  edge straightness = std of the edge row across the cloud width.
- FG corners: crops saved for the visual read (branch in both
  corners?), plus dark-pixel counts in each corner.
- Field rows: row-mean luminance std in the R13 patches
  (right field, near-left field).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

R14 = Path("/home/hatch/workspace/agent/jobs/req_b1e612da5b7c/frames")
R13 = Path("/home/hatch/workspace/agent/jobs/req_2bf9db5b8327/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r14_probes")


def ridge_peaks(arr, x0=300, x1=1500, ytop=100, ybot=330):
    """Sky = B > R+15 & B > 120. Profile: first non-sky row per
    column. Peaks = local maxima of (ybot - profile) with
    prominence >= 8 px."""
    band = arr[ytop:ybot, x0:x1].astype(int)
    sky = (band[:, :, 2] > band[:, :, 0] + 15) & (band[:, :, 2] > 120)
    prof = np.full(band.shape[1], band.shape[0])
    for c in range(band.shape[1]):
        ns = np.where(~sky[:, c])[0]
        if len(ns):
            prof[c] = ns[0]
    h = band.shape[0] - prof  # height of non-sky
    # Smooth lightly, count peaks with prominence.
    k = np.ones(9) / 9
    hs = np.convolve(h, k, mode="same")
    peaks = 0
    for i in range(10, len(hs) - 10):
        if hs[i] == hs[i - 10:i + 11].max() and hs[i] - min(
                hs[i - 10:i].min(), hs[i + 1:i + 11].min()) >= 8:
            peaks += 1
    return {"peaks": peaks, "profile_std": round(float(hs.std()), 1),
            "profile_range": [int(hs.min()), int(hs.max())]}


def field_rows(arr, box):
    x0, y0, x1, y1 = box
    b = arr[y0:y1, x0:x1].astype(float).mean(axis=2)
    return round(float(b.mean(axis=1).std()), 2)


def main():
    res = {}
    for label, job in (("R13", R13), ("R14", R14)):
        a1 = np.asarray(Image.open(job / "shot_001" / "f0038.png")
                        .convert("RGB"))
        res[label] = {
            "ridge_#1": ridge_peaks(a1),
            "field_right": field_rows(a1, (1300, 500, 1750, 700)),
            "field_left": field_rows(a1, (100, 500, 500, 700)),
        }
        print(label, res[label], flush=True)
        # FG corner crops for the visual read.
        im = Image.open(job / "shot_001" / "f0038.png").convert("RGB")
        im.crop((0, 0, 480, 260)).resize((960, 520), Image.NEAREST).save(
            OUT / f"fg_left_{label}.png")
        im.crop((1440, 0, 1920, 260)).resize((960, 520), Image.NEAREST).save(
            OUT / f"fg_right_{label}.png")
        # Ridge + cloud band crops.
        im.crop((300, 60, 1500, 340)).save(OUT / f"ridge_{label}.png")
        im.crop((850, 0, 1450, 140)).resize((1200, 280), Image.NEAREST).save(
            OUT / f"clouds_{label}.png")
    json.dump(res, open(OUT / "s_richness.json", "w"), indent=1)


if __name__ == "__main__":
    main()
