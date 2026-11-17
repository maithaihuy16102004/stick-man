"""Measure the RicksClips-style reference stickman by code (no eyeballing).

Input : ~/workspace/user/media_library/image/image.png (1024x1024)
Output: reference_measurements.json + printed table.

Structure learned from a row-run diagnostic (diag_rows.py):
  * head: clean circle, top y=130, left wall x~378, right wall x~640.
    The raised arm/hand contaminates the right side below y~310 and the
    torso joins below y~360, so the circle fit uses ONLY the left wall
    (rows 140..330), the top arc (topmost pixel per column, x 400..620)
    and the right wall (rows 150..310).
  * eyes: two solid tall ovals inside the head; mouth: small horizontal
    stroke below them.
  * torso: solid tapered shape, narrow at shoulders, wider at the hip;
    legs split below the hip; legs are straight vertical lines.
  * raised arm: shoulder -> elbow (down-right) -> wrist (up-right) ->
    3-finger waving hand. hanging arm: shoulder -> wrist, hand with
    fingers pointing down.
  * feet: flat ellipses at the bottom of each leg; ground = thin
    horizontal sketch strokes at foot level + a small grass tuft.
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

REF = Path.home() / "workspace/user/media_library/image/image.png"
OUT = Path.home() / "workspace/acceptance_loop/stickman_v4/reference_measurements.json"

img = Image.open(REF).convert("RGB")
arr = np.asarray(img).astype(np.float32)
H, W = arr.shape[:2]
lum = arr.mean(axis=2)
ink = lum < 150
print(f"image {W}x{H}, ink pixels: {int(ink.sum())}")

lab, n = ndimage.label(ink)
sizes = ndimage.sum_labels(ink, lab, index=np.arange(1, n + 1))
order = np.argsort(-sizes)
body_id = int(order[0]) + 1
body = lab == body_id
bys, bxs = np.where(body)
body_top, body_bot = int(bys.min()), int(bys.max())


def runs_of(row_mask):
    runs, s = [], None
    for x, v in enumerate(row_mask):
        if v and s is None:
            s = x
        elif not v and s is not None:
            runs.append((s, x - 1))
            s = None
    if s is not None:
        runs.append((s, len(row_mask) - 1))
    return runs


# --- head circle fit (clean walls only) ------------------------------------
pts = []
for y in range(140, 331):  # left wall
    xs = np.where(body[y])[0]
    if len(xs):
        pts.append((xs.min(), y))
for x in range(400, 621):  # top arc
    ys = np.where(body[:, x])[0]
    if len(ys):
        pts.append((x, ys.min()))
for y in range(150, 311):  # right wall (clean above the raised arm)
    xs = np.where(body[y])[0]
    if len(xs):
        pts.append((xs.max(), y))
pts = np.array(pts, dtype=float)
A = np.column_stack([pts[:, 0], pts[:, 1], np.ones(len(pts))])
b = -(pts[:, 0] ** 2 + pts[:, 1] ** 2)
D, E, F = np.linalg.lstsq(A, b, rcond=None)[0]
cx, cy = -D / 2, -E / 2
r_fit = math.sqrt(max(0.0, (D * D + E * E) / 4 - F))
resid = np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r_fit)
print(f"head circle: centre=({cx:.1f},{cy:.1f}) r={r_fit:.1f} "
      f"d={2 * r_fit:.1f} median|resid|={np.median(resid):.2f} "
      f"p90|resid|={np.percentile(resid, 90):.2f} npts={len(pts)}")
# Note: fitted points are the OUTER edge of the ring; the ring has
# thickness ~21px, so the centreline radius is ~r_fit - 10. The visual
# head diameter (outer edge to outer edge) is 2*r_fit.

head_d = 2 * r_fit
total_h = body_bot - body_top + 1
print(f"total height head-top->foot-bottom: {total_h}px "
      f"(top {body_top}, bottom {body_bot})")
print(f"HEAD RATIO = {head_d:.1f}/{total_h} = {head_d / total_h:.4f}")

# --- outline thickness: left wall runs, rows 170..300 ----------------------
ows = []
for y in range(170, 301, 5):
    rs = runs_of(body[y])
    if rs:
        a, bb = rs[0]
        ows.append(bb - a + 1)
print(f"head outline thickness: median {np.median(ows):.1f} "
      f"mean {np.mean(ows):.1f} values={ows}")

# --- eyes + mouth ------------------------------------------------------------
inner = []
for i in range(1, n + 1):
    if i == body_id:
        continue
    ys, xs = np.where(lab == i)
    if len(xs) == 0:
        continue
    ccx, ccy = xs.mean(), ys.mean()
    if (ccx - cx) ** 2 + (ccy - cy) ** 2 < (r_fit * 0.95) ** 2:
        inner.append((i, int(sizes[i - 1]), int(xs.min()), int(xs.max()),
                      int(ys.min()), int(ys.max()), float(ccx), float(ccy)))
inner.sort(key=lambda t: -t[1])
eyes, mouth = [], None
for i, sz, x0, x1, y0, y1, ccx, ccy in inner:
    w, h = x1 - x0 + 1, y1 - y0 + 1
    print(f"  head blob comp {i}: size={sz} bbox x[{x0},{x1}] y[{y0},{y1}] "
          f"w={w} h={h} centre=({ccx:.1f},{ccy:.1f})")
    if sz > 150 and h > w:
        eyes.append((x0, x1, y0, y1, ccx, ccy))
    elif sz > 30:
        mouth = (x0, x1, y0, y1, ccx, ccy)
eyes.sort(key=lambda t: t[4])
assert len(eyes) == 2, f"expected 2 eyes, got {len(eyes)}"
(ax0, ax1, ay0, ay1, acx, acy), (bx0, bx1, by0, by1, bcx, bcy) = eyes
print(f"eyes: L w={ax1-ax0+1} h={ay1-ay0+1} c=({acx:.1f},{acy:.1f}) | "
      f"R w={bx1-bx0+1} h={by1-by0+1} c=({bcx:.1f},{bcy:.1f}) | "
      f"centre dist={bcx-acx:.1f}px ({(bcx-acx)/r_fit:.3f}r) | "
      f"inner gap={bx0-ax1-1}px | eye y - head cy = {acy-cy:.1f}px "
      f"({(acy-cy)/r_fit:.3f}r)")
mx0, mx1, my0, my1, mcx, mcy = mouth
print(f"mouth: w={mx1-mx0+1} h={my1-my0+1} c=({mcx:.1f},{mcy:.1f}) | "
      f"w={ (mx1-mx0+1)/r_fit:.3f}r | dy from head centre={mcy-cy:.1f}px "
      f"({(mcy-cy)/r_fit:.3f}r) | dx={mcx-cx:.1f}px")

# --- torso / hip ---------------------------------------------------------------
head_bottom = cy + r_fit
print(f"head bottom (circle): y={head_bottom:.1f}")
hip_y = None
for y in range(450, 700):
    rs = runs_of(body[y])
    # two leg runs: each 12..30px wide, gap between them > 25px
    if len(rs) >= 2:
        (a1, b1), (a2, b2) = rs[0], rs[1]
        if 12 <= b1 - a1 + 1 <= 30 and 12 <= b2 - a2 + 1 <= 30 \
                and a2 - b1 - 1 > 25:
            hip_y = y
            break
print(f"hip (legs split) y={hip_y}")
shoulder_y = int(round(head_bottom))
torso_len = hip_y - shoulder_y
print(f"torso: shoulder y~{shoulder_y} -> hip y={hip_y} = {torso_len}px "
      f"({torso_len / total_h:.4f} of H)")
torso_top_w, torso_bot_w = None, None
for y in range(shoulder_y + 15, hip_y - 5, 10):
    rs = runs_of(body[y])
    if rs:
        a, bb = max(rs, key=lambda t: t[1] - t[0])
        w = bb - a + 1
        if y < shoulder_y + 40:
            torso_top_w = w
        torso_bot_w = w
        print(f"  torso width y={y}: {w}px")
print(f"torso width: top ~{torso_top_w}px ({torso_top_w/total_h:.4f}H), "
      f"bottom ~{torso_bot_w}px ({torso_bot_w/total_h:.4f}H)")

# --- legs ----------------------------------------------------------------------
leg_ws, leg_centres = [], []
for y in range(hip_y + 40, 845, 8):
    rs = runs_of(body[y])
    for a, bb in rs:
        w = bb - a + 1
        if 12 <= w <= 30:
            leg_ws.append(w)
            leg_centres.append(((a + bb) / 2, y))
print(f"leg thickness: median {np.median(leg_ws):.1f} "
      f"({np.median(leg_ws)/total_h:.4f}H) n={len(leg_ws)}")
leg_l = [c for c in leg_centres if c[0] < cx]
leg_r = [c for c in leg_centres if c[0] > cx]
print(f"leg centres at y~750: L x={np.mean([c[0] for c in leg_l if abs(c[1]-750)<30]):.1f}, "
      f"R x={np.mean([c[0] for c in leg_r if abs(c[1]-750)<30]):.1f} "
      f"(spread {np.mean([c[0] for c in leg_r if abs(c[1]-750)<30]) - np.mean([c[0] for c in leg_l if abs(c[1]-750)<30]):.1f}px)")
leg_len = body_bot - hip_y
print(f"legs: hip y={hip_y} -> foot bottom y={body_bot} = {leg_len}px "
      f"({leg_len/total_h:.4f} of H)")

# --- arms ----------------------------------------------------------------------
# Hanging (left) arm centreline: leftmost run in rows 430..620.
hang = []
for y in range(430, 625, 6):
    rs = runs_of(body[y])
    if rs:
        a, bb = rs[0]
        if bb - a + 1 <= 30:
            hang.append(((a + bb) / 2, y))
print(f"hanging arm centreline: {[(round(x), y) for x, y in hang]}")
# shoulder estimate: extrapolate the centreline up to shoulder_y
(xs_h, ys_h) = np.array([p[0] for p in hang]), np.array([p[1] for p in hang])
coef = np.polyfit(ys_h, xs_h, 1)
sh_x = float(np.polyval(coef, shoulder_y))
print(f"hanging arm: shoulder ~({sh_x:.1f},{shoulder_y}) slope dx/dy={coef[0]:.3f}")
wrist = hang[-1]
arm_len_hang = math.hypot(wrist[0] - sh_x, wrist[1] - shoulder_y)
print(f"hanging arm shoulder->wrist length ~{arm_len_hang:.1f}px "
      f"({arm_len_hang/total_h:.4f} of H)")
# Raised arm: two diagonals. Upper arm = runs moving down-right in
# rows 430..480 (right of torso); forearm = runs moving up-right in
# rows 380..470.
up, fore = [], []
for y in range(430, 485, 5):
    rs = runs_of(body[y])
    for a, bb in rs:
        if a > cx + 30 and bb - a + 1 <= 30:
            up.append(((a + bb) / 2, y))
for y in range(375, 475, 5):
    rs = runs_of(body[y])
    for a, bb in rs:
        if a > cx + 90 and bb - a + 1 <= 30:
            fore.append(((a + bb) / 2, y))
print(f"raised upper-arm runs: {[(round(x), y) for x, y in up]}")
print(f"raised forearm runs: {[(round(x), y) for x, y in fore]}")
# elbow = intersection of the two fitted lines
if len(up) >= 2 and len(fore) >= 2:
    cu = np.polyfit([p[1] for p in up], [p[0] for p in up], 1)
    cf = np.polyfit([p[1] for p in fore], [p[0] for p in fore], 1)
    # solve cu[0]*y+cu[1] = cf[0]*y+cf[1]
    y_el = (cf[1] - cu[1]) / (cu[0] - cf[0])
    x_el = cu[0] * y_el + cu[1]
    print(f"raised elbow ~({x_el:.1f},{y_el:.1f})")
    sh_r = (cx + 35, shoulder_y + 15)  # right shoulder, near torso edge
    ua = math.hypot(x_el - sh_r[0], y_el - sh_r[1])
    # wrist = top end of forearm runs
    wx, wy = fore[0][0], fore[0][1]
    fa = math.hypot(wx - x_el, wy - y_el)
    print(f"raised arm: shoulder {sh_r} -> elbow ({x_el:.1f},{y_el:.1f}) "
          f"upper={ua:.1f}px ({ua/total_h:.3f}H); elbow -> wrist "
          f"({wx:.1f},{wy:.1f}) fore={fa:.1f}px ({fa/total_h:.3f}H); "
          f"total={ua+fa:.1f}px ({(ua+fa)/total_h:.3f}H)")

# arm thickness: median run width of arm runs
arm_ws = []
for pts_list in (hang, up, fore):
    for x, y in pts_list:
        rs = runs_of(body[y])
        for a, bb in rs:
            if abs((a + bb) / 2 - x) < 3 and 12 <= bb - a + 1 <= 30:
                arm_ws.append(bb - a + 1)
print(f"arm thickness (horizontal runs, diagonal arms read wide): "
      f"median {np.median(arm_ws):.1f} n={len(arm_ws)}")

# --- waving hand: fingers ------------------------------------------------------
print("hand region rows (x 640..730):")
finger_rows = []
for y in range(300, 400, 5):
    rs = [(a, b) for a, b in runs_of(body[y]) if a >= 640]
    if rs:
        finger_rows.append((y, rs))
        print(f"  y={y}: {[(a, b, b-a+1) for a, b in rs]}")
# finger count: max number of separate runs in the hand band y 320..370
hand_runs_max = max(len(rs) for y, rs in finger_rows if 320 <= y <= 370)
print(f"max separate finger runs in hand band: {hand_runs_max}")
# hanging hand: rows 615..665, left of x 460
print("hanging hand rows:")
for y in range(610, 670, 5):
    rs = [(a, b) for a, b in runs_of(body[y]) if b <= 460]
    if rs:
        print(f"  y={y}: {[(a, b, b-a+1) for a, b in rs]}")

# --- feet ------------------------------------------------------------------------
print("foot band rows y 845..903:")
for y in range(845, 904, 4):
    rs = runs_of(body[y])
    if rs:
        print(f"  y={y}: {[(a, b, b-a+1) for a, b in rs]}")
# foot ellipse: bottom-most rows of each leg column
for name, xlo, xhi in (("left foot", 380, 510), ("right foot", 510, 650)):
    sub = body[845:904, xlo:xhi]
    ys, xs = np.where(sub)
    if len(xs):
        print(f"{name}: x[{xs.min()+xlo},{xs.max()+xlo}] "
              f"y[{ys.min()+845},{ys.max()+845}] "
              f"w={xs.max()-xs.min()+1} h={ys.max()-ys.min()+1}")

# --- ground strokes ---------------------------------------------------------------
ground = []
for i in range(1, n + 1):
    if i == body_id:
        continue
    ys, xs = np.where(lab == i)
    if len(xs) == 0 or ys.min() < body_bot - 60:
        continue
    ground.append((i, int(sizes[i - 1]), int(xs.min()), int(xs.max()),
                   int(ys.min()), int(ys.max())))
print(f"ground components (y >= {body_bot-60}): {len(ground)}")
for g in sorted(ground, key=lambda t: -t[1]):
    print(f"  comp {g[0]}: size={g[1]} x[{g[2]},{g[3]}] y[{g[4]},{g[5]}] "
          f"w={g[3]-g[2]+1} h={g[5]-g[4]+1}")

# --- ink / paper colour -------------------------------------------------------------
dark = lum[ink]
med_rgb = np.median(arr[ink & (lum < np.percentile(dark, 50))], axis=0)
paper_rgb = np.median(arr[lum > 235], axis=0)
print(f"ink median RGB (darkest half): {med_rgb} -> "
      f"#{int(med_rgb[0]):02X}{int(med_rgb[1]):02X}{int(med_rgb[2]):02X}")
print(f"paper median RGB: {paper_rgb} -> "
      f"#{int(paper_rgb[0]):02X}{int(paper_rgb[1]):02X}{int(paper_rgb[2]):02X}")

# --- torso lean -----------------------------------------------------------------------
cen = []
for y in range(shoulder_y + 20, hip_y - 5, 10):
    xs = np.where(body[y])[0]
    if len(xs):
        cen.append((y, xs.mean()))
(y0, x0), (y1, x1) = cen[0], cen[-1]
lean = math.degrees(math.atan2(x1 - x0, y1 - y0))
print(f"torso lean: {lean:.1f} deg (top centre x={x0:.1f}, bottom x={x1:.1f})")

# --- assemble -------------------------------------------------------------------------
res = {
    "source": str(REF),
    "image_size": [W, H],
    "ink_threshold_lum": 150,
    "ink_hex_median_dark_half": "#%02X%02X%02X" % tuple(int(v) for v in med_rgb),
    "paper_hex_median": "#%02X%02X%02X" % tuple(int(v) for v in paper_rgb),
    "total_height_px": total_h,
    "head_ratio_measured": round(head_d / total_h, 4),
    "head": {
        "centre_px": [round(cx, 1), round(cy, 1)],
        "radius_px": round(r_fit, 1),
        "diameter_px": round(head_d, 1),
        "diameter_frac_of_total_height": round(head_d / total_h, 4),
        "top_y": body_top,
        "bottom_y": round(head_bottom, 1),
        "fit_median_resid_px": round(float(np.median(resid)), 2),
    },
    "outline": {
        "head_outline_thickness_median_px": round(float(np.median(ows)), 1),
        "head_outline_thickness_frac_of_total_height": round(float(np.median(ows)) / total_h, 4),
    },
    "eyes": {
        "count": 2,
        "left": {"w_px": ax1 - ax0 + 1, "h_px": ay1 - ay0 + 1,
                 "centre_px": [round(acx, 1), round(acy, 1)],
                 "w_frac_of_head_r": round((ax1 - ax0 + 1) / r_fit, 3),
                 "h_frac_of_head_r": round((ay1 - ay0 + 1) / r_fit, 3)},
        "right": {"w_px": bx1 - bx0 + 1, "h_px": by1 - by0 + 1,
                  "centre_px": [round(bcx, 1), round(bcy, 1)],
                  "w_frac_of_head_r": round((bx1 - bx0 + 1) / r_fit, 3),
                  "h_frac_of_head_r": round((by1 - by0 + 1) / r_fit, 3)},
        "centre_distance_px": round(bcx - acx, 1),
        "centre_distance_frac_of_head_r": round((bcx - acx) / r_fit, 3),
        "inner_gap_px": int(bx0 - ax1 - 1),
        "y_offset_from_head_centre_px": round(acy - cy, 1),
        "y_offset_frac_of_head_r": round((acy - cy) / r_fit, 3),
    },
    "mouth": {
        "w_px": mx1 - mx0 + 1, "h_px": my1 - my0 + 1,
        "centre_px": [round(mcx, 1), round(mcy, 1)],
        "w_frac_of_head_r": round((mx1 - mx0 + 1) / r_fit, 3),
        "y_offset_from_head_centre_px": round(mcy - cy, 1),
        "y_offset_frac_of_head_r": round((mcy - cy) / r_fit, 3),
        "x_offset_from_head_centre_px": round(mcx - cx, 1),
    },
    "torso": {
        "shoulder_y": shoulder_y,
        "hip_y": hip_y,
        "length_px": torso_len,
        "length_frac_of_total_height": round(torso_len / total_h, 4),
        "width_top_px": torso_top_w,
        "width_top_frac_of_total_height": round(torso_top_w / total_h, 4),
        "width_bottom_px": torso_bot_w,
        "width_bottom_frac_of_total_height": round(torso_bot_w / total_h, 4),
        "lean_deg": round(lean, 1),
    },
    "legs": {
        "hip_y": hip_y,
        "foot_bottom_y": body_bot,
        "length_px": leg_len,
        "length_frac_of_total_height": round(leg_len / total_h, 4),
        "thickness_median_px": round(float(np.median(leg_ws)), 1),
        "thickness_frac_of_total_height": round(float(np.median(leg_ws)) / total_h, 4),
    },
    "arms": {
        "hanging_shoulder_to_wrist_px": round(arm_len_hang, 1),
        "hanging_frac_of_total_height": round(arm_len_hang / total_h, 4),
        "raised_total_px": round(ua + fa, 1) if len(up) >= 2 and len(fore) >= 2 else None,
        "raised_total_frac_of_total_height": round((ua + fa) / total_h, 4) if len(up) >= 2 and len(fore) >= 2 else None,
        "thickness_median_px": round(float(np.median(arm_ws)), 1),
        "thickness_frac_of_total_height": round(float(np.median(arm_ws)) / total_h, 4),
    },
    "hands": {
        "waving_finger_runs_max": hand_runs_max,
        "waving_hand_x_range_px": [640, 723],
        "waving_hand_y_range_px": [300, 400],
    },
    "ground_strokes": [
        {"size": g[1], "x": [g[2], g[3]], "y": [g[4], g[5]],
         "w": g[3] - g[2] + 1, "h": g[5] - g[4] + 1}
        for g in sorted(ground, key=lambda t: -t[1])
    ],
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
print(f"\nwrote {OUT}")
