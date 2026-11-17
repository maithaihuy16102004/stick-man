"""R12-4: sway-compensated gaze measurement on the R11 probe
render of shot #14. Eye-row dark-mass centroid RELATIVE to the
per-frame head centre from grip telemetry (mapped through the
frozen crop anchor), so head sway/breathing cannot masquerade
as gaze motion. Hold analysis: runs of frames with |delta
offset| < 0.5 px. Dwell = 0.25 s = 6 frames; runs >= 4 count
(allowing eased saccade edges).
"""
import json
import numpy as np
from PIL import Image
from pathlib import Path

D = Path("/home/hatch/workspace/acceptance_loop/r11_delivered_shot14")
res = json.load(open(D / "result.json"))
cr = res["crop_anchor"]["crop_rect"]
scale = res["crop_anchor"]["scale"]
R_STAGE = 119.68

offsets = []
for entry in res["grip_telemetry"]:
    f = entry["frame"]
    hx, hy = entry["hands"]["Linh"]["head"]
    dx = (hx - cr[0]) * scale
    dy = (hy - cr[1]) * scale
    r = R_STAGE * scale
    img = np.asarray(Image.open(
        D / f"shot_014/f{f:04d}.png").convert("RGB")).astype(float)
    x0, x1 = int(dx - 0.80 * r), int(dx + 0.80 * r)
    y0, y1 = int(dy - 0.25 * r), int(dy + 0.20 * r)
    band = img[y0:y1, x0:x1]
    lum = band.mean(axis=2)
    mask = lum < 90
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        offsets.append(None)
        continue
    cx = xs.mean() + x0 - dx
    cy = ys.mean() + y0 - dy
    offsets.append((cx, cy))

valid = [(i, o) for i, o in enumerate(offsets) if o is not None]
print("frames:", len(offsets), "valid:", len(valid))
steps = []
for (i0, o0), (i1, o1) in zip(valid, valid[1:]):
    if i1 == i0 + 1:
        steps.append(((o1[0] - o0[0]) ** 2 + (o1[1] - o0[1]) ** 2) ** 0.5)
steps = np.array(steps)
print("median step: %.2f px; steps <0.5px: %d/%d" % (
    np.median(steps), int((steps < 0.5).sum()), len(steps)))
# Hold runs: consecutive steps < 0.5 px.
runs, cur = [], 1
for s in steps:
    if s < 0.5:
        cur += 1
    else:
        runs.append(cur)
        cur = 1
runs.append(cur)
print("hold runs (frames):", sorted(runs, reverse=True)[:10])
print("runs >= 4 frames:", sum(1 for r in runs if r >= 4))
xs = np.array([o[0] for _, o in valid])
ys = np.array([o[1] for _, o in valid])
print("offset std x: %.2f y: %.2f; range x: %.1f y: %.1f" % (
    xs.std(), ys.std(), xs.max() - xs.min(), ys.max() - ys.min()))
