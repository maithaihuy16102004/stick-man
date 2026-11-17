"""R13 probe 1b: adjudicate the sky-band question on #1.

The full-width row-block metric may be dragged down by the new dark
FG foliage in the top corners. Measure: (a) full-width band,
(b) centre-column band (x 600-1320, clear of the corner foliage),
(c) sky-blue pixel fraction in the top 260 px, full width and
centre. Save side-by-side #1 frames for the visual read.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

R13 = Path("/home/hatch/workspace/agent/jobs/req_2bf9db5b8327/frames")
R12 = Path("/home/hatch/workspace/agent/jobs/req_e07ea01471d1/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r13_probes")


def band(arr, x0=None, x1=None):
    n = 0
    for y in range(0, 1080, 20):
        b = arr[y:y + 20, x0:x1].astype(float)
        if b[:, :, 2].mean() > b[:, :, 0].mean() + 15:
            n += 20
        else:
            break
    return n


def skyfrac(arr, x0=None, x1=None, y1=260):
    b = arr[:y1, x0:x1].astype(float)
    return round(float(((b[:, :, 2] > b[:, :, 0] + 15) &
                        (b[:, :, 2] > 120)).mean()), 3)


def main():
    res = {}
    for label, job in (("R12", R12), ("R13", R13)):
        d = job / "shot_001"
        files = sorted(d.glob("f*.png"))
        vals, cvals, fr, cfr = [], [], [], []
        for fi in list(range(0, len(files), 8)) + [len(files) // 2]:
            arr = np.asarray(Image.open(files[fi]).convert("RGB"))
            vals.append(band(arr))
            cvals.append(band(arr, 600, 1320))
            fr.append(skyfrac(arr))
            cfr.append(skyfrac(arr, 600, 1320))
        res[label] = {"full_band": vals, "centre_band": cvals,
                      "full_skyfrac_top260": fr,
                      "centre_skyfrac_top260": cfr}
        print(label, "full band:", vals, "centre band:", cvals)
        print(label, "skyfrac full:", fr, "centre:", cfr)
    # Side-by-side mid frames.
    ims = []
    for job in (R12, R13):
        files = sorted((job / "shot_001").glob("f*.png"))
        ims.append(Image.open(files[len(files) // 2]).convert("RGB"))
    sheet = Image.new("RGB", (1920, 1080 * 2 + 10), (20, 20, 20))
    sheet.paste(ims[0], (0, 0))
    sheet.paste(ims[1], (0, 1090))
    sheet.save(OUT / "sky_shot1_R12_top_R13_bottom.png")
    json.dump(res, open(OUT / "s_sky_read.json", "w"), indent=1)


if __name__ == "__main__":
    main()
