"""R11 probe 3: burst debris on #3 (strike shot).

Warm mask in the anvil floor band (x450-750, y880-1000), all frames,
R11 vs R10. The R10 floor pool (f45-60) is a confound, so also
measure a debris-only signature: warm pixels OUTSIDE the pool
ellipse centre but inside the band, plus per-frame series for both
rounds to see landing/persist/expiry shape.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

R11 = Path("/home/hatch/workspace/agent/jobs/req_112d2037105e/frames")
R10 = Path("/home/hatch/workspace/agent/jobs/req_f28d511157dc/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r11_probes")
BAND = (450, 880, 750, 1000)


def warm_count(arr, band=BAND):
    x0, y0, x1, y1 = band
    b = arr[y0:y1, x0:x1].astype(float)
    return int(((b[:, :, 0] > 170) & (b[:, :, 0] - b[:, :, 2] > 40)).sum())


def main():
    res = {}
    for label, job in (("R10", R10), ("R11", R11)):
        files = sorted((job / "shot_003").glob("f*.png"))
        series = []
        for fp in files:
            arr = np.asarray(Image.open(fp).convert("RGB"))
            series.append(warm_count(arr))
        res[label] = series
        print(f"{label}: " + " ".join(f"{i}:{v}" for i, v in
                                      enumerate(series) if i % 5 == 0),
              flush=True)
    # Key frames table.
    for fi in (10, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90):
        if fi < len(res["R11"]):
            print(f"f{fi}: R10={res['R10'][fi]} R11={res['R11'][fi]} "
                  f"d={res['R11'][fi] - res['R10'][fi]}")
    # Save side-by-side crops of the anvil floor zone at f30/40/50.
    for fi in (30, 40, 50):
        pair = []
        for label, job in (("R10", R10), ("R11", R11)):
            fp = job / "shot_003" / f"f{fi:04d}.png"
            im = Image.open(fp).convert("RGB").crop((350, 700, 900, 1080))
            im = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
            pair.append(im)
        sheet = Image.new("RGB", (pair[0].width * 2 + 10, pair[0].height),
                          (20, 20, 20))
        sheet.paste(pair[0], (0, 0))
        sheet.paste(pair[1], (pair[0].width + 10, 0))
        sheet.save(OUT / f"debris_anvil_f{fi}.png")
    json.dump(res, open(OUT / "s_debris.json", "w"), indent=1)


if __name__ == "__main__":
    main()
