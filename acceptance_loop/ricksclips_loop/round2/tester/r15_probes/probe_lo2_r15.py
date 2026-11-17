"""R15 Loop 02 probes: dusk windows, dusk sky band, night clouds, moon
placement, brass key, bag kind, blue contact shadow. Old job
req_b1f6b9669724 vs new job req_80be4e5ca4dd. Read-only."""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

OLD = Path("/home/hatch/workspace/agent/jobs/req_b1f6b9669724/frames")
NEW = Path("/home/hatch/workspace/agent/jobs/req_80be4e5ca4dd/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r15_probes")


def load(base, shot, f):
    return np.asarray(Image.open(base / f"shot_{shot:03d}" / f"f{f:04d}.png").convert("RGB")).astype(int)


def box_med(arr, x0, y0, x1, y1):
    b = arr[y0:y1, x0:x1].reshape(-1, 3)
    return tuple(int(v) for v in np.median(b, axis=0))


def warm_frac(arr, x0, y0, x1, y1):
    b = arr[y0:y1, x0:x1]
    m = (b[:, :, 0] > 200) & (b[:, :, 1] > 140) & (b[:, :, 0] - b[:, :, 2] > 60)
    return float(m.mean())


res = {}

# 1. Dusk windows: #7 f38 facade band. Warm-lit pane fraction + pane samples.
for tag, base in (("old", OLD), ("new", NEW)):
    a = load(base, 7, 38)
    res[f"dusk7_warmfrac_{tag}"] = round(warm_frac(a, 650, 100, 1900, 420), 4)
    # specific panes (from the viewed frame: left-centre facade windows)
    res[f"dusk7_paneA_{tag}"] = box_med(a, 720, 180, 760, 235)
    res[f"dusk7_paneB_{tag}"] = box_med(a, 1330, 150, 1380, 215)
    res[f"dusk7_paneC_{tag}"] = box_med(a, 1700, 150, 1760, 215)
    # sky band left of sun (pink check), avoiding the sun disc at x~350-560
    res[f"dusk7_sky_{tag}"] = box_med(a, 60, 30, 260, 180)
    res[f"dusk7_skyRB_{tag}"] = round(res[f"dusk7_sky_{tag}"][0] / max(1, res[f"dusk7_sky_{tag}"][2]), 3)
    # facade TOD box
    res[f"dusk7_facade_{tag}"] = box_med(a, 1280, 300, 1420, 380)

# 2. Morning control: #1 f43 facade (windows should stay dark in the morning).
for tag, base in (("old", OLD), ("new", NEW)):
    a = load(base, 1, 43)
    res[f"morn1_warmfrac_{tag}"] = round(warm_frac(a, 650, 100, 1900, 420), 4)

# 3. Night windows: #12 f40 hut windows.
for tag, base in (("old", OLD), ("new", NEW)):
    a = load(base, 12, 40)
    res[f"night12_winA_{tag}"] = box_med(a, 580, 490, 650, 585)  # left hut window
    res[f"night12_winB_{tag}"] = box_med(a, 1450, 450, 1510, 525)  # right hut window

# 4. Night clouds: colour + distance from local sky in #12 f40.
#    Cloud discs: top-left (x40-320,y80-180), centre (x650-1100,y190-290).
for tag, base in (("old", OLD), ("new", NEW)):
    a = load(base, 12, 40)
    sky = box_med(a, 750, 30, 1100, 120)
    res[f"night12_sky_{tag}"] = sky
    for name, (x0, y0, x1, y1) in (("cloudTL", (40, 80, 320, 180)),
                                   ("cloudC", (650, 190, 1100, 290))):
        c = box_med(a, x0, y0, x1, y1)
        res[f"night12_{name}_{tag}"] = c
        res[f"night12_{name}_dist_{tag}"] = round(float(np.linalg.norm(np.array(c) - np.array(sky))), 1)

# 5. Moon disc centre + size in night shots (bright pale component, top half).
def moon(arr):
    top = arr[:540].astype(int)
    bright = (top[:, :, 0] > 200) & (top[:, :, 1] > 200) & (top[:, :, 2] > 200)
    lab, n = ndimage.label(bright)
    if n == 0:
        return None
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    k = int(np.argmax(sizes))
    ys, xs = np.where(lab == k)
    return {"cx": round(float(xs.mean()), 1), "cy": round(float(ys.mean()), 1),
            "w": int(xs.max() - xs.min()), "h": int(ys.max() - ys.min()),
            "px": int(sizes[k])}


for shot, f in ((11, 48), (12, 40), (14, 64)):
    for tag, base in (("old", OLD), ("new", NEW)):
        res[f"moon_s{shot}_{tag}"] = moon(load(base, shot, f))

# 6. Brass key: #15 f20 insert key box — brass-pixel count + median of key mask.
for tag, base in (("old", OLD), ("new", NEW)):
    a = load(base, 15, 20)
    b = a[470:610, 760:1170]
    brass = (b[:, :, 0] > 170) & (b[:, :, 0] < 235) & (b[:, :, 1] > 120) & \
            (b[:, :, 1] < 190) & (b[:, :, 2] < 120) & (b[:, :, 0] - b[:, :, 2] > 70)
    res[f"key15_brasspx_{tag}"] = int(brass.sum())
    if brass.sum() > 50:
        res[f"key15_brassmed_{tag}"] = tuple(int(v) for v in np.median(b[brass], axis=0))
    # dark-navy key pixels (old behaviour)
    navy = (b[:, :, 2] > 40) & (b[:, :, 2] < 110) & (b[:, :, 0] < 90) & (b[:, :, 1] < 110)
    res[f"key15_navypx_{tag}"] = int(navy.sum())

# 7. Bag kind: #1 f8 prop box at An's waist — mean colour + tan fraction.
for tag, base in (("old", OLD), ("new", NEW)):
    a = load(base, 1, 8)
    b = a[615:685, 945:1035]
    res[f"bag_prop_med_{tag}"] = box_med(a, 945, 615, 1035, 685)
    tan = (b[:, :, 0] > 140) & (b[:, :, 0] < 210) & (b[:, :, 1] > 110) & \
          (b[:, :, 1] < 175) & (b[:, :, 2] < 130)
    res[f"bag_tanfrac_{tag}"] = round(float(tan.mean()), 3)
    white = (b[:, :, 0] > 220) & (b[:, :, 1] > 220) & (b[:, :, 2] > 210)
    res[f"bag_whitefrac_{tag}"] = round(float(white.mean()), 3)

# 8. Blue contact shadow: #1 f8 under An's feet.
for tag, base in (("old", OLD), ("new", NEW)):
    a = load(base, 1, 8)
    res[f"shadow_med_{tag}"] = box_med(a, 880, 768, 1110, 795)
    c = np.array(res[f"shadow_med_{tag}"])
    res[f"shadow_BminusR_{tag}"] = int(c[2] - c[0])

print(json.dumps(res, indent=1))
(OUT / "s_loop02_r15.json").write_text(json.dumps(res, indent=1))
