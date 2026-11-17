"""Measure the v4 character by the SAME pixel method as the reference.

Renders one v4 male character (front view, neutral, H=774) on a
1024x1024 white canvas with the head top at y=130, then measures it
with the same techniques as measure_reference.py (circle fit on the
head ring, connected-component eyes/mouth, run-length limb widths).

Key structural fact: the v3 head ring is its OWN connected component
(the head outline does not touch the torso), so the head is identified
by the component whose bbox contains the head joint -- not by the
largest component (that is torso+limbs).
Writes v3_measurements.json with the same schema as
reference_measurements.json, plus a gap table vs the reference.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))

from ai_clip_studio.animation.rig import plant_feet  # noqa: E402
from ai_clip_studio.animation.character_art import (  # noqa: E402
    make_character, draw_character_v3, STYLE_LOCK,
)

HERE = Path.home() / "workspace/acceptance_loop/stickman_v4"
REF_JSON = HERE / "reference_measurements.json"
OUT = HERE / "v4_measurements.json"
V3_JSON = HERE / "v3_measurements.json"
RENDER = HERE / "v4_single_front.png"

H_CHAR = 774
CANVAS = 1024

# --- render ---------------------------------------------------------------
img = Image.new("RGBA", (CANVAS, CANVAS), (255, 255, 255, 255))
d = ImageDraw.Draw(img, "RGBA")
ch = make_character("male", height=H_CHAR)
# v4 rig: head top = root_y - torso - 2.0*head_r (lean 0). Standing
# pose uses root_y = ground - 0.96*legs (legs slightly bent so the
# +/-0.06H foot spread is reachable -- see rig.plant_feet).
ground_target = 904
root_y = ground_target - 0.96 * (ch.u_leg + ch.l_leg)
ch.set_pose(root_x=CANVAS / 2, root_y=root_y, facing=1,
            thigh_l=0.08, thigh_r=-0.08, knee_l=0.12, knee_r=0.12,
            arm_l=0.08, arm_r=0.08, elbow_l=0.15, elbow_r=0.15,
            bob=0.0, torso_lean=0.0, head_look=0.0)
plant_feet(ch, ground_target)
J = draw_character_v3(d, ch, expression="neutral", view="front")
img.convert("RGB").save(RENDER)
print(f"rendered {RENDER}")
print(f"joints: head={J['head']} hip={J['hip']} shoulder={J['shoulder']} "
      f"foot_l={J['foot_l']} foot_r={J['foot_r']}")
print(f"STYLE_LOCK head_ratio={STYLE_LOCK['head_ratio']} "
      f"limb_w_frac={STYLE_LOCK['limb_w_frac']} "
      f"outline_w_frac={STYLE_LOCK['outline_w_frac']} "
      f"torso_top_half={STYLE_LOCK['torso_top_half_frac']} "
      f"torso_bottom_half={STYLE_LOCK['torso_bottom_half_frac']}")

arr = np.asarray(img.convert("RGB")).astype(np.float32)
lum = arr.mean(axis=2)
ink = lum < 150
lab, n = ndimage.label(ink)
sizes = ndimage.sum_labels(ink, lab, index=np.arange(1, n + 1))
order = np.argsort(-sizes)
body_id = int(order[0]) + 1
body = lab == body_id
bys, bxs = np.where(body)
body_top, body_bot = int(bys.min()), int(bys.max())
print(f"largest comp (torso+limbs): y[{body_top},{body_bot}] "
      f"size={int(sizes[body_id - 1])}")

# --- head: CONNECTED to the torso in v4 (head bottom sits exactly at
# shoulder level), so the head ring is part of the largest component.
# Fit the circle on that component's pixels in the head band, exactly
# as for the reference (left/right walls + top arc).
hx, hy = J["head"]
head_id = body_id  # head ring merged into the body component
head = body
head_top = body_top
r = ch.head_r
print(f"head merged into body comp (v4: head bottom at shoulder level)")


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


# --- head circle fit on the head component ----------------------------------
pts = []
for y in range(int(hy - r * 0.7), int(hy + r * 0.7)):
    xs = np.where(head[y])[0]
    if len(xs):
        pts.append((xs.min(), y))
        pts.append((xs.max(), y))
for x in range(int(hx - r * 0.8), int(hx + r * 0.8)):
    ys = np.where(head[:, x])[0]
    if len(ys):
        pts.append((x, ys.min()))
pts = np.array(pts, dtype=float)
A = np.column_stack([pts[:, 0], pts[:, 1], np.ones(len(pts))])
b = -(pts[:, 0] ** 2 + pts[:, 1] ** 2)
D, E, F = np.linalg.lstsq(A, b, rcond=None)[0]
cx, cy = -D / 2, -E / 2
r_fit = math.sqrt(max(0.0, (D * D + E * E) / 4 - F))
resid = np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r_fit)
head_d = 2 * r_fit
# Foot bottom (drawn): front view feet sit at ground_y_front =
# hip_y + u_leg + l_leg; foot ellipse bottom = that + 0.05*foot_h.
ground_y_front = J["hip"][1] + ch.u_leg + ch.l_leg
foot_h = STYLE_LOCK["foot_h_frac"] * H_CHAR
foot_bottom = ground_y_front + 0.05 * foot_h
total_h = foot_bottom - head_top
print(f"head circle: centre=({cx:.1f},{cy:.1f}) r={r_fit:.1f} d={head_d:.1f} "
      f"median|resid|={np.median(resid):.2f}")
print(f"head top={head_top} foot bottom~{foot_bottom:.1f} "
      f"total_h={total_h:.1f} (nominal H={H_CHAR})")
print(f"HEAD RATIO (measured, vs drawn total height) = "
      f"{head_d:.1f}/{total_h:.1f} = {head_d / total_h:.4f} "
      f"(nominal rig HEAD_RATIO={STYLE_LOCK['head_ratio']})")

ows = []
for y in range(int(cy - r_fit * 0.6), int(cy + r_fit * 0.6), 5):
    rs = runs_of(head[y])
    if rs:
        ows.append(rs[0][1] - rs[0][0] + 1)
print(f"head outline thickness: median {np.median(ows):.1f} "
      f"({np.median(ows)/total_h:.4f} of drawn H)")

# --- eyes + mouth + brows (blobs inside the head circle) ----------------------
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
eyes, mouth, brows = [], None, []
# First pass: eyes are the tall solid ovals.
for i, sz, x0, x1, y0, y1, ccx, ccy in inner:
    w, h = x1 - x0 + 1, y1 - y0 + 1
    if sz > 50 and h > w * 0.8:
        eyes.append((x0, x1, y0, y1, ccx, ccy))
eye_y = sum(e[5] for e in eyes) / len(eyes) if eyes else cy
# Second pass: blobs above the eye line are brows, below are the mouth.
for i, sz, x0, x1, y0, y1, ccx, ccy in inner:
    w, h = x1 - x0 + 1, y1 - y0 + 1
    print(f"  head blob comp {i}: size={sz} bbox x[{x0},{x1}] y[{y0},{y1}] "
          f"w={w} h={h} centre=({ccx:.1f},{ccy:.1f})")
    if (x0, x1, y0, y1, ccx, ccy) in eyes:
        continue
    if ccy < eye_y - 0.1 * r_fit:
        brows.append((x0, x1, y0, y1, ccx, ccy))
    elif sz > 20:
        mouth = (x0, x1, y0, y1, ccx, ccy)
eyes.sort(key=lambda t: t[4])
print(f"eyes found: {len(eyes)}, brows: {len(brows)}, mouth: {mouth is not None}")
if len(eyes) == 2:
    (ax0, ax1, ay0, ay1, acx, acy), (bx0, bx1, by0, by1, bcx, bcy) = eyes
    print(f"eyes: L w={ax1-ax0+1} h={ay1-ay0+1} | R w={bx1-bx0+1} h={by1-by0+1} | "
          f"centre dist={bcx-acx:.1f}px ({(bcx-acx)/r_fit:.3f}r) | "
          f"y offset={acy-cy:.1f}px ({(acy-cy)/r_fit:.3f}r)")
if mouth:
    mx0, mx1, my0, my1, mcx, mcy = mouth
    print(f"mouth: w={mx1-mx0+1} h={my1-my0+1} "
          f"w={ (mx1-mx0+1)/r_fit:.3f}r y offset={mcy-cy:.1f}px "
          f"({(mcy-cy)/r_fit:.3f}r)")

# --- torso / legs ---------------------------------------------------------------
shoulder_y = int(round(J["shoulder"][1]))
hip_y = int(round(J["hip"][1]))
torso_len = hip_y - shoulder_y
print(f"torso: shoulder y={shoulder_y} hip y={hip_y} len={torso_len}px "
      f"({torso_len/total_h:.4f} of drawn H)")
twidths = []
for y in range(shoulder_y + 15, hip_y - 5, 8):
    rs = runs_of(body[y])
    # the run containing the torso centre x=512
    for a, bb in rs:
        if a <= 512 <= bb:
            twidths.append((y, bb - a + 1))
            break
print(f"torso widths (run containing centre): {twidths}")
leg_ws = []
for y in range(hip_y + 60, int(ground_y_front) - 30, 6):
    for a, bb in runs_of(body[y]):
        w = bb - a + 1
        if 5 <= w <= 30:
            leg_ws.append(w)
print(f"leg thickness: median {np.median(leg_ws):.1f} "
      f"({np.median(leg_ws)/total_h:.4f} of drawn H) n={len(leg_ws)}")
leg_len = foot_bottom - hip_y
print(f"legs: hip y={hip_y} -> foot bottom y={foot_bottom:.1f} = "
      f"{leg_len:.1f}px ({leg_len/total_h:.4f} of drawn H)")

# --- arms (drawn front-view geometry: shoulder -> elbow -> hand) --------------
# front-view limbs: elbow_l=(sh_x-0.10H, sh_y+u_arm), hand_l=(sh_x-0.13H,
# sh_y+u_arm+l_arm). Measure run widths outside the torso centre band.
arm_ws = []
for y in range(shoulder_y + 60, shoulder_y + int(ch.u_arm + ch.l_arm) - 20, 6):
    for a, bb in runs_of(body[y]):
        w = bb - a + 1
        mid = (a + bb) / 2
        if 5 <= w <= 30 and (mid < 512 - 40 or mid > 512 + 40):
            arm_ws.append(w)
print(f"arm thickness: median {np.median(arm_ws):.1f} "
      f"({np.median(arm_ws)/total_h:.4f} of drawn H) n={len(arm_ws)}")
arm_total_rig = ch.u_arm + ch.l_arm
print(f"arm rig total: {arm_total_rig:.1f}px = {arm_total_rig/H_CHAR:.4f} "
      f"of nominal H, {arm_total_rig/total_h:.4f} of drawn H")

# --- feet -------------------------------------------------------------------------
foot_ws = []
for y in range(int(ground_y_front) - 25, int(ground_y_front) - 2, 3):
    for a, bb in runs_of(body[y]):
        w = bb - a + 1
        if 30 <= w <= 90:
            foot_ws.append(w)
print(f"foot width (rows just above ground): {foot_ws} "
      f"median {np.median(foot_ws) if foot_ws else float('nan'):.1f} "
      f"({np.median(foot_ws)/total_h:.4f} of drawn H)" if foot_ws else "n/a")
print(f"foot height (rig): {foot_h:.1f}px ({foot_h/total_h:.4f} of drawn H)")

# --- hands: finger runs below the drawn wrist --------------------------------------
# drawn front-view hand_l = (sh_x - 0.13H, sh_y + u_arm + l_arm)
hand_x = 512 - 0.13 * H_CHAR
hand_y = shoulder_y + ch.u_arm + ch.l_arm
print(f"drawn hand_l ~({hand_x:.0f},{hand_y:.0f}); scan rows below wrist:")
for y in range(int(hand_y) - 5, int(hand_y) + 45, 6):
    rs = [(a, b) for a, b in runs_of(body[y])
          if a < hand_x + 45 and b > hand_x - 45]
    if rs:
        print(f"  y={y}: {[(a, b, b-a+1) for a, b in rs]}")

# --- assemble + gap table ---------------------------------------------------------------
ref = json.loads(REF_JSON.read_text())


def eye_rec(e):
    x0, x1, y0, y1, ccx, ccy = e
    return {"w_px": x1 - x0 + 1, "h_px": y1 - y0 + 1,
            "centre_px": [round(ccx, 1), round(ccy, 1)],
            "w_frac_of_head_r": round((x1 - x0 + 1) / r_fit, 3),
            "h_frac_of_head_r": round((y1 - y0 + 1) / r_fit, 3)}


res = {
    "source": "v4 render (ai_clip_studio.animation.character_art v4, male, front, neutral)",
    "render_file": str(RENDER),
    "nominal_H": H_CHAR,
    "total_height_px": round(total_h, 1),
    "head_ratio_measured": round(head_d / total_h, 4),
    "head_ratio_nominal": STYLE_LOCK["head_ratio"],
    "head": {
        "centre_px": [round(cx, 1), round(cy, 1)],
        "radius_px": round(r_fit, 1),
        "diameter_px": round(head_d, 1),
        "diameter_frac_of_total_height": round(head_d / total_h, 4),
        "top_y": head_top,
        "bottom_y": round(cy + r_fit, 1),
        "fit_median_resid_px": round(float(np.median(resid)), 2),
    },
    "outline": {
        "head_outline_thickness_median_px": round(float(np.median(ows)), 1),
        "head_outline_thickness_frac_of_total_height": round(float(np.median(ows)) / total_h, 4),
    },
    "eyes": None,
    "mouth": None,
    "torso": {
        "shoulder_y": shoulder_y,
        "hip_y": hip_y,
        "length_px": torso_len,
        "length_frac_of_total_height": round(torso_len / total_h, 4),
        "width_top_px": twidths[0][1] if twidths else None,
        "width_top_frac_of_total_height": round(twidths[0][1] / total_h, 4) if twidths else None,
        "width_bottom_px": twidths[-1][1] if twidths else None,
        "width_bottom_frac_of_total_height": round(twidths[-1][1] / total_h, 4) if twidths else None,
        "widths_by_y": twidths,
    },
    "legs": {
        "hip_y": hip_y,
        "foot_bottom_y": round(foot_bottom, 1),
        "length_px": round(leg_len, 1),
        "length_frac_of_total_height": round(leg_len / total_h, 4),
        "thickness_median_px": round(float(np.median(leg_ws)), 1),
        "thickness_frac_of_total_height": round(float(np.median(leg_ws)) / total_h, 4),
    },
    "arms": {
        "rig_total_px": round(arm_total_rig, 1),
        "rig_total_frac_of_nominal_H": round(arm_total_rig / H_CHAR, 4),
        "rig_total_frac_of_drawn_H": round(arm_total_rig / total_h, 4),
        "thickness_median_px": round(float(np.median(arm_ws)), 1),
        "thickness_frac_of_total_height": round(float(np.median(arm_ws)) / total_h, 4),
    },
    "feet": {
        "width_median_px": round(float(np.median(foot_ws)), 1) if foot_ws else None,
        "width_frac_of_total_height": round(float(np.median(foot_ws)) / total_h, 4) if foot_ws else None,
        "height_px": round(foot_h, 1),
        "height_frac_of_total_height": round(foot_h / total_h, 4),
    },
}
if len(eyes) == 2:
    (ax0, ax1, ay0, ay1, acx, acy), (bx0, bx1, by0, by1, bcx, bcy) = eyes
    res["eyes"] = {
        "count": 2,
        "left": eye_rec(eyes[0]),
        "right": eye_rec(eyes[1]),
        "centre_distance_px": round(bcx - acx, 1),
        "centre_distance_frac_of_head_r": round((bcx - acx) / r_fit, 3),
        "inner_gap_px": int(bx0 - ax1 - 1),
        "y_offset_from_head_centre_px": round(acy - cy, 1),
        "y_offset_frac_of_head_r": round((acy - cy) / r_fit, 3),
    }
if mouth:
    mx0, mx1, my0, my1, mcx, mcy = mouth
    res["mouth"] = {
        "w_px": mx1 - mx0 + 1, "h_px": my1 - my0 + 1,
        "centre_px": [round(mcx, 1), round(mcy, 1)],
        "w_frac_of_head_r": round((mx1 - mx0 + 1) / r_fit, 3),
        "y_offset_from_head_centre_px": round(mcy - cy, 1),
        "y_offset_frac_of_head_r": round((mcy - cy) / r_fit, 3),
        "x_offset_from_head_centre_px": round(mcx - cx, 1),
    }

v3 = json.loads(V3_JSON.read_text()) if V3_JSON.exists() else {}
gaps = [
    ("headRatio (đầu / chiều cao)", ref["head_ratio_measured"], res["head_ratio_measured"]),
    ("outline đầu (frac H)", ref["outline"]["head_outline_thickness_frac_of_total_height"],
     res["outline"]["head_outline_thickness_frac_of_total_height"]),
    ("mắt: rộng (frac r)", ref["eyes"]["left"]["w_frac_of_head_r"],
     res["eyes"]["left"]["w_frac_of_head_r"] if res["eyes"] else None),
    ("mắt: cao (frac r)", ref["eyes"]["left"]["h_frac_of_head_r"],
     res["eyes"]["left"]["h_frac_of_head_r"] if res["eyes"] else None),
    ("mắt: khoảng cách tâm (frac r)", ref["eyes"]["centre_distance_frac_of_head_r"],
     res["eyes"]["centre_distance_frac_of_head_r"] if res["eyes"] else None),
    ("mắt: y offset vs tâm đầu (frac r)", ref["eyes"]["y_offset_frac_of_head_r"],
     res["eyes"]["y_offset_frac_of_head_r"] if res["eyes"] else None),
    ("miệng: rộng (frac r)", ref["mouth"]["w_frac_of_head_r"],
     res["mouth"]["w_frac_of_head_r"] if res["mouth"] else None),
    ("miệng: y offset vs tâm đầu (frac r)", ref["mouth"]["y_offset_frac_of_head_r"],
     res["mouth"]["y_offset_frac_of_head_r"] if res["mouth"] else None),
    ("thân: dài (frac H)", ref["torso"]["length_frac_of_total_height"],
     res["torso"]["length_frac_of_total_height"]),
    ("thân: rộng trên (frac H)", ref["torso"]["width_top_frac_of_total_height"],
     res["torso"]["width_top_frac_of_total_height"]),
    ("thân: rộng dưới (frac H)", ref["torso"]["width_bottom_frac_of_total_height"],
     res["torso"]["width_bottom_frac_of_total_height"]),
    ("chân: dài (frac H)", ref["legs"]["length_frac_of_total_height"],
     res["legs"]["length_frac_of_total_height"]),
    ("chân: dày (frac H)", ref["legs"]["thickness_frac_of_total_height"],
     res["legs"]["thickness_frac_of_total_height"]),
    ("tay: dài tổng (frac H)", ref["arms"]["hanging_frac_of_total_height"],
     res["arms"]["rig_total_frac_of_drawn_H"]),
    ("tay/chân: dày (frac H)", ref["arms"]["thickness_frac_of_total_height"],
     res["arms"]["thickness_frac_of_total_height"]),
    ("bàn chân: rộng (frac H)", 0.125,
     res["feet"]["width_frac_of_total_height"]),
    ("bàn chân: cao (frac H)", 0.054,
     res["feet"]["height_frac_of_total_height"]),
]
print("\n=== GAP TABLE: reference vs v4 (fractions of drawn total height) ===")
for name, rv, vv in gaps:
    if rv is None or vv is None:
        print(f"{name:38s} ref={rv} v4={vv}  (không đo được)")
        continue
    ratio = vv / rv if rv else float("nan")
    print(f"{name:38s} ref={rv:.4f}  v4={vv:.4f}  v4/ref={ratio:.2f}  "
          f"gap={(vv - rv):+.4f}")
res["gap_table"] = [
    {"item": n, "reference": r, "v4": v,
     "v4_over_ref": round(v / r, 3) if r and v else None,
     "v3": (v3.get("gap_table", [{}] * len(gaps))[i].get("v3")
            if v3 else None)}
    for i, (n, r, v) in enumerate(gaps)
]
OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
print(f"\nwrote {OUT}")
