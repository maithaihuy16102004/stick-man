"""R18 probe 8: flame flicker on delivered #3 frames.

The forge fire (furnace mouth, left side of #3) must VARY frame
to frame. Warm mask in the flame box (x60-240, y680-800 on #3
f45 read); series over all 91 frames: distinct signatures, std,
range. Also the floor glow pool box (x60-300, y820-900): mean
warmth series must vary too. R17 control: same boxes (frozen
blob expected: low variance, repeated signatures).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

R18 = Path("/home/hatch/workspace/agent/jobs/req_013ab41d5b88/frames")
R17 = Path("/home/hatch/workspace/agent/jobs/req_9c93585753df/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r18_probes")
FLAME = (60, 680, 240, 800)
POOL = (60, 820, 300, 900)


def warm_series(job, box):
    x0, y0, x1, y1 = box
    counts, sigs, means = [], [], []
    for fp in sorted((job / "shot_003").glob("f*.png")):
        a = np.asarray(Image.open(fp).convert("RGB")).astype(int)
        b = a[y0:y1, x0:x1]
        m = (b[:, :, 0] > 180) & (b[:, :, 0] - b[:, :, 2] > 60)
        counts.append(int(m.sum()))
        sigs.append(m.tobytes())
        means.append(round(float(b[:, :, 0].mean()), 1))
    return counts, sigs, means


def main():
    res = {}
    for label, job in (("R17", R17), ("R18", R18)):
        c, s, m = warm_series(job, FLAME)
        cp, sp, mp = warm_series(job, POOL)
        res[label] = {
            "flame": {"min": min(c), "max": max(c),
                      "std": round(float(np.std(c)), 1),
                      "distinct_sigs": len(set(s)), "n": len(s),
                      "meanR_std": round(float(np.std(m)), 2)},
            "pool": {"min": min(cp), "max": max(cp),
                     "std": round(float(np.std(cp)), 1),
                     "distinct_sigs": len(set(sp)), "n": len(sp),
                     "meanR_std": round(float(np.std(mp)), 2)},
        }
        print(label, json.dumps(res[label]), flush=True)
        # Save flame crops at 4 frames for the visual read.
        for fi in (10, 30, 50, 70):
            im = Image.open(job / "shot_003" / f"f{fi:04d}.png").convert(
                "RGB").crop((0, 620, 360, 940))
            im.resize((720, 640), Image.NEAREST).save(
                OUT / f"flame_f{fi}_{label}.png")
    # Strip: R18 flame crops f10/30/50/70 side by side.
    cells = [Image.open(OUT / f"flame_f{fi}_R16.png") for fi in (10, 30, 50, 70)]
    strip = Image.new("RGB", (720 * 4 + 30, 640), (20, 20, 20))
    for i, c in enumerate(cells):
        strip.paste(c, (i * 730, 0))
    strip.save(OUT / "flame_strip_R16.png")
    json.dump(res, open(OUT / "s_flame.json", "w"), indent=1)


if __name__ == "__main__":
    main()
