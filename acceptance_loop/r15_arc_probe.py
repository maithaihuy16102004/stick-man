"""Round 15 (R15-5) measurement: does Linh's arc differential
step with the gaze fixations, or drift with head motion?

Shot #14 (Loop 01 R14 job), frames 1226-1312. Crop covers
Linh's two closed-eye arcs only (no brows, no mouth, no head
outline). Per frame, per arc: centroid (translation tracker)
and lean = apex-region centroid x minus ends-region centroid
x (shape tracker; the R13 shear moves the apex with gaze).
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

JOB = "/home/hatch/workspace/agent/jobs/req_b1e612da5b7c/flat_frames"
# Linh's arcs: x 400-650, y 340-430 (read off f1250).
X0, X1, Y0, Y1 = 400, 650, 340, 430


def arc_stats(frame_idx):
    img = np.asarray(Image.open(
        f"{JOB}/f{frame_idx:04d}.png").convert("RGB")).astype(int)
    crop = img[Y0:Y1, X0:X1]
    ink = (crop.sum(axis=2) < 180)
    lab, n = ndimage.label(ink)
    comps = []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        if len(xs) < 15:
            continue
        comps.append((len(xs), xs, ys))
    comps.sort(key=lambda t: t[0], reverse=True)
    if len(comps) < 2:
        return None
    out = []
    for _, xs, ys in comps[:2]:
        # Apex = top third of rows; ends = bottom two thirds.
        top = ys <= np.percentile(ys, 33)
        bot = ~top
        lean = xs[top].mean() - xs[bot].mean()
        out.append((xs.mean(), ys.mean(), lean, len(xs)))
    out.sort(key=lambda t: t[0])
    return out


def main():
    rows = []
    for fi in range(1226, 1313):
        st = arc_stats(fi)
        if st is None:
            print(fi, "NO_ARCS")
            continue
        rows.append((fi, st))
    # Left arc (near eye) series.
    lean = np.array([r[1][0][2] for r in rows])
    cx = np.array([r[1][0][0] for r in rows])
    cy = np.array([r[1][0][1] for r in rows])
    dlean = np.abs(np.diff(lean))
    dcx = np.abs(np.diff(cx))
    dcy = np.abs(np.diff(cy))
    print(f"frames: {len(rows)}")
    print(f"lean: median|d|={np.median(dlean):.3f} mean|d|={dlean.mean():.3f} "
          f"max|d|={dlean.max():.3f} range={lean.min():.2f}..{lean.max():.2f}")
    print(f"cx: median|d|={np.median(dcx):.3f} mean|d|={dcx.mean():.3f} "
          f"range={cx.min():.2f}..{cx.max():.2f}")
    print(f"cy: median|d|={np.median(dcy):.3f} mean|d|={dcy.mean():.3f} "
          f"range={cy.min():.2f}..{cy.max():.2f}")
    # Hold runs: consecutive frames with |dLean| < 0.25.
    runs, run = [], 1
    for d in dlean:
        if d < 0.25:
            run += 1
        else:
            runs.append(run)
            run = 1
    runs.append(run)
    print(f"lean hold runs (|d|<0.25): {runs}")
    # Correlation: does lean move WITH the centroid?
    if len(lean) > 3:
        print(f"corr(lean, cx)={np.corrcoef(lean, cx)[0,1]:.3f} "
              f"corr(lean, cy)={np.corrcoef(lean, cy)[0,1]:.3f} "
              f"corr(dLean, dCx)={np.corrcoef(dlean, dcx)[0,1]:.3f}")
    # Print the lean series in 6-frame (dwell) blocks.
    print("lean series (6-frame blocks):")
    for i in range(0, len(lean), 6):
        print(" ", " ".join(f"{v:5.2f}" for v in lean[i:i + 6]))


if __name__ == "__main__":
    main()
