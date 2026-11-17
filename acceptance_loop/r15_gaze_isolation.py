"""Round 15 (R15-5) decisive probe: isolate the gaze signal from
head motion and background.

1. gaze_wander(t) sampled at 24 fps: does the SIGNAL step in
   6-frame (0.25 s) holds?
2. _draw_face with a FIXED head (no sway, no camera): does the
   drawn arc lean step with the signal, or does rasterization
   smear it into drift?

If (1) steps and (2) steps, the delivered-frame drift is head
motion -> the fix is head-motion quantization to the fixation
grid. If (1) drifts, the gaze function itself is the problem.
"""
import math

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from ai_clip_studio.animation.character_art import _draw_face
from ai_clip_studio.animation.rig import Stickman
from ai_clip_studio.expression_library import (
    EXPRESSIONS, gaze_wander, params_at,
)

SEED = 7
FPS = 24
N = 87


def gaze_series():
    return [gaze_wander(k / FPS, SEED) for k in range(N)]


def hold_runs(series, tol=1e-9):
    runs, run = [], 1
    for a, b in zip(series, series[1:]):
        if abs(a - b) <= tol:
            run += 1
        else:
            runs.append(run)
            run = 1
    runs.append(run)
    return runs


def drawn_lean_series(gaze):
    char = Stickman(height=800.0, template="default")
    params = dict(EXPRESSIONS["happy"])
    leans = []
    for g in gaze:
        img = Image.new("RGB", (400, 400), (245, 240, 230))
        draw = ImageDraw.Draw(img)
        _draw_face(draw, char, 200, 200, "front", 0.0, params,
                   (20, 30, 60), {}, gaze=g)
        arr = np.asarray(img).astype(int)
        ink = (arr.sum(axis=2) < 180)
        lab, n = ndimage.label(ink)
        comps = []
        for i in range(1, n + 1):
            ys, xs = np.nonzero(lab == i)
            if len(xs) >= 12:
                comps.append((len(xs), xs, ys))
        comps.sort(key=lambda t: t[0], reverse=True)
        # The arcs sit at y ~ 165-190 on this canvas (debug
        # render); brows are at y ~ 130 and the raw-dict happy
        # mouth (giant without params_at interpolation) starts
        # at y ~ 190. The narrow band isolates the arcs.
        comps = [c for c in comps
                 if 130 <= c[1].mean() <= 280
                 and 160 <= c[2].mean() <= 188]
        if len(comps) < 2:
            leans.append(float("nan"))
            continue
        _, xs, ys = comps[0]
        top = ys <= np.percentile(ys, 33)
        leans.append(float(xs[top].mean() - xs[~top].mean()))
    return leans


def main():
    gaze = gaze_series()
    gx = [g[0] for g in gaze]
    print("gaze_x holds (|d|<=1e-9):", hold_runs(gx))
    print("gaze_x first 18:", " ".join(f"{v:6.3f}" for v in gx[:18]))
    leans = drawn_lean_series(gaze)
    la = np.array(leans)
    print("drawn lean: nans =", int(np.isnan(la).sum()))
    dl = np.abs(np.diff(la[~np.isnan(la)]))
    print(f"drawn lean: median|d|={np.median(dl):.3f} "
          f"mean|d|={dl.mean():.3f} max|d|={dl.max():.3f}")
    clean = [v for v in leans if not math.isnan(v)]
    print("drawn lean holds (|d|<0.25):", hold_runs(clean, tol=0.25))
    print("drawn lean first 18:",
          " ".join(f"{v:6.2f}" for v in clean[:18]))
    # Correlation between drawn lean and gaze_x (both should
    # step together if rasterization is faithful).
    gxc = [g[0] for g, l in zip(gaze, leans) if not math.isnan(l)]
    print(f"corr(drawn_lean, gaze_x)={np.corrcoef(clean, gxc)[0,1]:.3f}")


if __name__ == "__main__":
    main()
