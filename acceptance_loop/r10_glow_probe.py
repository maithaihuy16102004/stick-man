"""R10 triage probe: decompose the bolt-glow diff bbox into halo + pool.

Spies on product_renderer's paint_energy_glow / paint_light_pool during
the same Zeus scene-8 still render the test uses, then predicts the
diff-bbox union from the spied geometry and compares with the measured
diff bbox (glow render vs energy-stripped render).
"""
import copy
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

import ai_clip_studio.product_renderer as PR
from ai_clip_studio.tests.test_energy_glow_wiring import (
    _render_shot, _zeus_package_and_shots)

package, shots = _zeus_package_and_shots()
bolt = [p["id"] for p in package["props"] if p["kind"] == "bolt"][0]
target = None
with tempfile.TemporaryDirectory() as tmp:
    for shot in shots:
        if shot.get("scene") != 8:
            continue
        result = _render_shot({
            "shot": shot, "package": package,
            "out_dir": str(Path(tmp) / f"s{shot['index']}"),
            "still_only": True})
        draws = dict(result["prop_draws"])
        if draws.get(bolt) in ("GRASPED", "ATTACHED_TO_HAND", "IN_USE"):
            target = shot
            break
assert target is not None
print("target shot index:", target["index"])

calls = {"halo": [], "pool": []}
orig_halo = PR.paint_energy_glow
orig_pool = PR.paint_light_pool


def spy_halo(img, record, *a, **k):
    calls["halo"].append(dict(record))
    return orig_halo(img, record, *a, **k)


def spy_pool(img, record, ground_y, *a, **k):
    calls["pool"].append((dict(record), float(ground_y)))
    return orig_pool(img, record, ground_y, *a, **k)


def render(pkg):
    with tempfile.TemporaryDirectory() as tmp:
        result = _render_shot({
            "shot": copy.deepcopy(target), "package": pkg,
            "out_dir": str(Path(tmp) / "shot"),
            "still_only": True})
        return np.asarray(
            Image.open(result["still"]).convert("RGB")).astype(int)


PR.paint_energy_glow = spy_halo
PR.paint_light_pool = spy_pool
try:
    glow = render(package)
finally:
    PR.paint_energy_glow = orig_halo
    PR.paint_light_pool = orig_pool

stripped = copy.deepcopy(package)
for prop in stripped["props"]:
    prop.pop("energy", None)
plain = render(stripped)

diff = (np.abs(glow - plain).sum(axis=2) > 0)
ys, xs = np.nonzero(diff)
print("measured diff bbox: x", xs.min(), xs.max(), "w",
      xs.max() - xs.min(), "| y", ys.min(), ys.max(), "h",
      ys.max() - ys.min(), "| changed px", int(diff.sum()))

for rec in calls["halo"]:
    print("halo record: pos", rec.get("source_position"),
          "radius", rec.get("radius"), "intensity",
          rec.get("intensity"))
for rec, gy in calls["pool"]:
    print("pool record: pos", rec.get("source_position"),
          "radius", rec.get("radius"), "ground_y", gy)

# Predict the union from the spied geometry: halo disc centred on the
# source; pool ellipse centred at (source_x, ground_y), rx = 1.6R,
# ry = 0.38 * 1.6R = 0.608R.
if calls["halo"] and calls["pool"]:
    h = calls["halo"][0]
    sx, sy = (float(v) for v in h["source_position"])
    R = float(h["radius"])
    gy = calls["pool"][0][1]
    pred_top = sy - R
    pred_bottom = gy + 0.608 * R
    pred_left = sx - 1.6 * R
    pred_right = sx + 1.6 * R
    print("predicted union: x", pred_left, pred_right, "w",
          pred_right - pred_left, "| y", pred_top, pred_bottom, "h",
          pred_bottom - pred_top)
    print("drop ground_y - source_y:", gy - sy)
