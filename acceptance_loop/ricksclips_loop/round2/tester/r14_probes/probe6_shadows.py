"""R14 probe 6: cast shadows on delivered outdoor frames.

R13 verdict was NOT VERIFIED (empty diff maps below the treeline).
Re-run the same method R14 vs R13: difference maps on #0/#1/#2,
ground-band darkening scan across ALL #1 frames (99.9th percentile
of per-pixel darkening in the ground band), feet zooms, and a
coherent-patch check: the largest connected darkened region in
the ground band of #1 f38.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

R14 = Path("/home/hatch/workspace/agent/jobs/req_b1e612da5b7c/frames")
R13 = Path("/home/hatch/workspace/agent/jobs/req_2bf9db5b8327/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r14_probes")


def diffmap(shot, fi, thr=15):
    a = np.asarray(Image.open(R14 / f"shot_{shot:03d}" / f"f{fi:04d}.png")
                   .convert("RGB")).astype(float)
    b = np.asarray(Image.open(R13 / f"shot_{shot:03d}" / f"f{fi:04d}.png")
                   .convert("RGB")).astype(float)
    d = np.abs(a - b).mean(axis=2)
    m = d > thr
    vis = np.zeros((*d.shape, 3), dtype=np.uint8) + 30
    vis[m] = [255, 80, 80]
    Image.fromarray(vis).save(OUT / f"diff14_shot{shot}_f{fi}.png")
    # Split: above treeline (y<330) vs ground band (y>=330).
    return {"changed_total": int(m.sum()),
            "changed_sky": int(m[:330].sum()),
            "changed_ground": int(m[330:].sum()),
            "ground_frac": round(float(m[330:].mean()), 4)}


def ground_scan(shot):
    """Max 99.9th-percentile darkening (R13-R14 luminance) in the
    ground band across all frames of the shot."""
    worst = 0.0
    worst_f = None
    for fp in sorted((R14 / f"shot_{shot:03d}").glob("f*.png")):
        a = np.asarray(Image.open(fp).convert("RGB")).astype(float)[330:]
        b = np.asarray(Image.open(R13 / f"shot_{shot:03d}" / fp.name)
                       .convert("RGB")).astype(float)[330:]
        dark = (b - a).mean(axis=2)
        p = float(np.percentile(dark, 99.9))
        if p > worst:
            worst, worst_f = p, fp.name
    return {"max_p999_darkening": round(worst, 1), "frame": worst_f}


def coherent_patch(shot, fi):
    a = np.asarray(Image.open(R14 / f"shot_{shot:03d}" / f"f{fi:04d}.png")
                   .convert("RGB")).astype(float)
    b = np.asarray(Image.open(R13 / f"shot_{shot:03d}" / f"f{fi:04d}.png")
                   .convert("RGB")).astype(float)
    dark = (b - a).mean(axis=2)
    band = np.zeros_like(dark, dtype=bool)
    band[330:] = dark[330:] > 20
    lab, n = ndimage.label(band)
    if n == 0:
        return {"n_patches": 0, "largest": 0}
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    return {"n_patches": int(n), "largest": int(sizes.max()),
            "top5": sorted(sizes.tolist(), reverse=True)[:5]}


def main():
    res = {}
    for shot, fi in ((1, 38), (0, 57), (2, 43)):
        res[f"#{shot}f{fi}"] = diffmap(shot, fi)
        res[f"#{shot}f{fi}"]["patch"] = coherent_patch(shot, fi)
        print(f"#{shot} f{fi}:", res[f"#{shot}f{fi}"], flush=True)
    res["scan_#1"] = ground_scan(1)
    res["scan_#0"] = ground_scan(0)
    print("SCAN:", res["scan_#1"], res["scan_#0"], flush=True)
    # Feet zooms: #1 f38, both rounds, same crop as R13 (feet zone).
    for label, job in (("R13", R13), ("R14", R14)):
        im = Image.open(job / "shot_001" / "f0038.png").convert("RGB")
        im.crop((550, 600, 1250, 900)).resize((1400, 600),
                                              Image.NEAREST).save(
            OUT / f"feet14_zoom_{label}.png")
    json.dump(res, open(OUT / "s_shadows.json", "w"), indent=1)


if __name__ == "__main__":
    main()
