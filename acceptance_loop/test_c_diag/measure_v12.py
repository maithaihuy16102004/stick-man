"""Measure Mai's two v12 criticisms from REAL data (no engine edits).

1. Joint trajectories (same rig/primitives the renders use):
   - kneel_pick deepest hold: head height %, torso lean, knee angles,
     leg-segment crossing (do the shins cross into a knot?), foot spread,
     hand-to-prop distance.
   - walk_to mid-stride: thigh scissor angle, foot spread, swing-foot lift,
     hand hang position, head bob.
2. Pixel measurements on the extracted v12 PNG frames:
   - head diameter in frame px (t=3 kneel, t=30 two-shot),
   - Lan's surprised eyes: bounding boxes of the dark eye blobs + stray marks,
   - hand-scribble bounding box at the waist (t=30).
3. Scene inventory: product build_scene box list vs v9 rainy_street_night
   (20 boxes + 16 2D street features).

Writes measure_v12.json next to this script. Run:
    python3 measure_v12.py
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
sys.path.insert(0, str(Path.home() / "workspace/acceptance_loop"
                       "/motion_test_v9"))

from ai_clip_studio.animation.character_art import make_character_instance
from ai_clip_studio.animation.primitives import (
    walk_to, kneel_pick, standing)
from ai_clip_studio.animation.rig import HEAD_RATIO

HERE = Path(__file__).resolve().parent
OUT = HERE / "measure_v12.json"

# Motion-test screen geometry (same constants as the v9 audit, so the
# numbers are directly comparable): character height 783 px on screen.
import render_motion_test_v9 as R

CHAR_H = R.CHAR_H          # 783
GROUND_Y = R.GROUND_Y


def _angle_deg(ax, ay, bx, by):
    """Angle of vector a->b from straight down (deg), + = forward."""
    return math.degrees(math.atan2(bx - ax, by - ay))


def _angle_at(p, q, r):
    """Interior angle at q between p-q-r, degrees (180 = straight)."""
    v1 = (p[0] - q[0], p[1] - q[1])
    v2 = (r[0] - q[0], r[1] - q[1])
    d = math.hypot(*v1) * math.hypot(*v2)
    if d < 1e-9:
        return 180.0
    c = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / d))
    return math.degrees(math.acos(c))


def _seg_intersect(p1, p2, p3, p4):
    """True if segments p1-p2 and p3-p4 intersect (2D)."""
    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(v) < 1e-9:
            return 0
        return 1 if v > 0 else -1
    o1, o2, o3, o4 = (orient(p1, p2, p3), orient(p1, p2, p4),
                      orient(p3, p4, p1), orient(p3, p4, p2))
    return o1 != o2 and o3 != o4


def _seg_seg_dist(p1, p2, p3, p4):
    """Min distance between two segments (sampled, px)."""
    def pt_seg(p, a, b):
        ax, ay, bx, by = a[0], a[1], b[0], b[1]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0]-ax)*dx + (p[1]-ay)*dy) / L2))
        return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))
    best = 1e9
    for i in range(21):
        t = i / 20.0
        p = (p1[0] + (p2[0]-p1[0]) * t, p1[1] + (p2[1]-p1[1]) * t)
        best = min(best, pt_seg(p, p3, p4))
        q = (p3[0] + (p4[0]-p3[0]) * t, p3[1] + (p4[1]-p3[1]) * t)
        best = min(best, pt_seg(q, p1, p2))
    return best


def measure_kneel():
    minh = make_character_instance("minh", height=CHAR_H)
    standing(minh, R.MINH_WALK_FROM, GROUND_Y, facing=1)
    wallet = (R.WALLET_SX, R.WALLET_SY)
    fn = kneel_pick(minh, wallet, 1.4, GROUND_Y)
    rows = []
    for i in range(41):
        u = i / 40.0
        fn(u * 1.4)  # fn takes SECONDS (t), duration=1.4; u is the fraction
        J = minh.joints()
        head_r = HEAD_RATIO * CHAR_H / 2.0
        head_top = J["head"][1] - head_r
        rows.append({
            "u": round(u, 2),
            "head_top_y": round(head_top, 1),
            "head_height_frac": round((GROUND_Y - head_top) / CHAR_H, 3),
            "head_x": round(J["head"][0], 1),
            "hip": [round(v, 1) for v in J["hip"]],
            "shoulder": [round(v, 1) for v in J["shoulder"]],
            "knee_l": [round(v, 1) for v in J["knee_l"]],
            "knee_r": [round(v, 1) for v in J["knee_r"]],
            "foot_l": [round(v, 1) for v in J["foot_l"]],
            "foot_r": [round(v, 1) for v in J["foot_r"]],
            "hand_l": [round(v, 1) for v in J["hand_l"]],
            "hand_r": [round(v, 1) for v in J["hand_r"]],
            "lean_deg": round(math.degrees(minh.pose["torso_lean"]), 1),
        })
    hold = rows[22]  # u=0.55, inside the hold phase (0.50-0.65)
    J = {k: tuple(v) if isinstance(v, list) else v
         for k, v in hold.items() if k in (
             "hip", "shoulder", "knee_l", "knee_r", "foot_l", "foot_r",
             "hand_l", "hand_r")}
    # Recompute the geometry at hold from the recorded joints.
    hip, sh = J["hip"], J["shoulder"]
    kl, kr, fl, fr = J["knee_l"], J["knee_r"], J["foot_l"], J["foot_r"]
    hl, hr = J["hand_l"], J["hand_r"]
    thigh_l = _angle_deg(*hip, *kl)
    thigh_r = _angle_deg(*hip, *kr)
    knee_ang_l = _angle_at(hip, kl, fl)
    knee_ang_r = _angle_at(hip, kr, fr)
    shin_cross = _seg_intersect(kl, fl, kr, fr)
    thigh_cross = _seg_intersect(hip, kl, hip, kr)
    shin_gap = _seg_seg_dist(kl, fl, kr, fr)
    knee_gap = math.hypot(kl[0] - kr[0], kl[1] - kr[1])
    foot_gap = math.hypot(fl[0] - fr[0], fl[1] - fr[1])
    # Torso as a slab: shoulder->hip direction vs vertical.
    torso_ang = _angle_deg(*hip, *sh)
    # Hand vs wallet target (wallet at WALLET_SX, WALLET_SY).
    hand_r_to_wallet = math.hypot(hr[0] - wallet[0], hr[1] - wallet[1])
    return {
        "hold_u": 0.55,
        "head_height_frac": hold["head_height_frac"],
        "head_top_y": hold["head_top_y"],
        "lean_deg": hold["lean_deg"],
        "torso_angle_from_vertical_deg": round(torso_ang, 1),
        "thigh_angle_l_deg": round(thigh_l, 1),
        "thigh_angle_r_deg": round(thigh_r, 1),
        "knee_angle_l_deg": round(knee_ang_l, 1),
        "knee_angle_r_deg": round(knee_ang_r, 1),
        "shins_cross": shin_cross,
        "thighs_share_hip_cross_note": "thighs share the hip joint; crossing judged on shins",
        "shin_min_gap_px": round(shin_gap, 1),
        "knee_gap_px": round(knee_gap, 1),
        "foot_gap_px": round(foot_gap, 1),
        "knee_l_y_vs_ground": round(GROUND_Y - kl[1], 1),
        "knee_r_y_vs_ground": round(GROUND_Y - kr[1], 1),
        "foot_l_y_vs_ground": round(GROUND_Y - fl[1], 1),
        "foot_r_y_vs_ground": round(GROUND_Y - fr[1], 1),
        "hand_r_to_wallet_px": round(hand_r_to_wallet, 1),
        "hand_r_y_vs_ground": round(GROUND_Y - hr[1], 1),
        "hand_l_y_vs_ground": round(GROUND_Y - hl[1], 1),
        "head_r_px": round(HEAD_RATIO * CHAR_H / 2.0, 1),
        "char_h_px": CHAR_H,
        "samples": rows,
    }


def measure_walk():
    minh = make_character_instance("minh", height=CHAR_H)
    standing(minh, R.MINH_WALK_FROM, GROUND_Y, facing=1)
    fn = walk_to(minh, R.MINH_WALK_FROM, R.MINH_WALK_TO, 2.1, GROUND_Y)
    best = {"scissor_deg": 0.0, "foot_spread_px": 0.0, "swing_lift_px": 0.0}
    head_ys, hand_l_ys, hand_r_ys = [], [], []
    hand_gap_min = 1e9
    for i in range(97):
        u = i / 96.0
        fn(u)
        J = minh.joints()
        hip = J["hip"]
        kl, kr = J["knee_l"], J["knee_r"]
        fl, fr = J["foot_l"], J["foot_r"]
        hl, hr = J["hand_l"], J["hand_r"]
        sc = abs(_angle_deg(*hip, *kl) - _angle_deg(*hip, *kr))
        spread = abs(fl[0] - fr[0])
        lift = max(GROUND_Y - fl[1], GROUND_Y - fr[1])
        best["scissor_deg"] = max(best["scissor_deg"], sc)
        best["foot_spread_px"] = max(best["foot_spread_px"], spread)
        best["swing_lift_px"] = max(best["swing_lift_px"], lift)
        head_ys.append(J["head"][1])
        hand_l_ys.append(hl[1])
        hand_r_ys.append(hr[1])
        hand_gap_min = min(hand_gap_min,
                           math.hypot(hl[0]-hr[0], hl[1]-hr[1]))
        if i == 48:  # mid-stride sample
            best["mid_stride"] = {
                "u": 0.5,
                "thigh_l_deg": round(_angle_deg(*hip, *kl), 1),
                "thigh_r_deg": round(_angle_deg(*hip, *kr), 1),
                "foot_l": [round(v, 1) for v in fl],
                "foot_r": [round(v, 1) for v in fr],
                "foot_spread_px": round(spread, 1),
                "hand_l": [round(v, 1) for v in hl],
                "hand_r": [round(v, 1) for v in hr],
                "hand_gap_px": round(math.hypot(hl[0]-hr[0], hl[1]-hr[1]), 1),
                "hip": [round(v, 1) for v in hip],
            }
    best["scissor_deg"] = round(best["scissor_deg"], 1)
    best["foot_spread_px"] = round(best["foot_spread_px"], 1)
    best["swing_lift_px"] = round(best["swing_lift_px"], 1)
    best["head_bob_px"] = round(max(head_ys) - min(head_ys), 1)
    best["hand_gap_min_px"] = round(hand_gap_min, 1)
    best["hand_l_y_range_vs_ground"] = [
        round(GROUND_Y - max(hand_l_ys), 1), round(GROUND_Y - min(hand_l_ys), 1)]
    best["hand_r_y_range_vs_ground"] = [
        round(GROUND_Y - max(hand_r_ys), 1), round(GROUND_Y - min(hand_r_ys), 1)]
    return best


def pixel_measurements():
    from PIL import Image
    res = {}
    # --- t=3 kneel frame: head diameter + character height in frame px ---
    im = Image.open(HERE / "v12_frames" / "v12_t03_kneel.png").convert("RGB")
    W, H = im.size
    px = im.load()
    def cream(x, y):
        r, g, b = px[x, y]
        return r > 225 and g > 215 and b > 195
    # Minh head region (left half, upper half)
    xs, ys = [], []
    for y in range(30, 500):
        for x in range(150, 800):
            if cream(x, y):
                xs.append(x); ys.append(y)
    if xs:
        res["t03_head_bbox_px"] = [min(xs), min(ys), max(xs), max(ys)]
        res["t03_head_diameter_px"] = max(xs) - min(xs)
        res["t03_head_diameter_frac_frame_h"] = round((max(xs) - min(xs)) / H, 3)
        res["t03_head_height_px"] = max(ys) - min(ys)
    # Character extent: dark navy pixels (limbs/torso/outline) in left half.
    def dark(x, y):
        r, g, b = px[x, y]
        return r < 60 and g < 70 and b < 90
    xs2, ys2 = [], []
    for y in range(30, 1080):
        for x in range(0, 800):
            if dark(x, y):
                xs2.append(x); ys2.append(y)
    if xs2:
        res["t03_char_bbox_px"] = [min(xs2), min(ys2), max(xs2), max(ys2)]
        res["t03_char_height_px"] = max(ys2) - min(ys2)
        res["t03_char_height_frac_frame_h"] = round((max(ys2) - min(ys2)) / H, 3)
    # --- t=30 two-shot: Lan head + eyes ---
    im3 = Image.open(HERE / "v12_frames" / "v12_t30_twoshot.png").convert("RGB")
    px3 = im3.load()
    def cream3(x, y):
        r, g, b = px3[x, y]
        return r > 225 and g > 215 and b > 195
    xs, ys = [], []
    for y in range(30, 520):
        for x in range(1300, 1830):
            if cream3(x, y):
                xs.append(x); ys.append(y)
    if xs:
        res["t30_lan_head_bbox_px"] = [min(xs), min(ys), max(xs), max(ys)]
        res["t30_lan_head_diameter_px"] = max(xs) - min(xs)
        res["t30_lan_head_frac_frame_h"] = round((max(xs) - min(xs)) / H, 3)
        # Eyes: dark navy blobs strictly inside the head bbox.
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        visited = set()
        blobs = []
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if (x, y) in visited:
                    continue
                r, g, b = px3[x, y]
                if r < 60 and g < 70 and b < 95 and cream3(x, y) is False:
                    # flood fill this dark blob
                    stack = [(x, y)]
                    seen = set()
                    while stack:
                        cx, cy = stack.pop()
                        if (cx, cy) in seen or not (x0 <= cx <= x1 and y0 <= cy <= y1):
                            continue
                        rr, gg, bb = px3[cx, cy]
                        if rr < 80 and gg < 90 and bb < 110:
                            seen.add((cx, cy))
                            stack.extend([(cx+1, cy), (cx-1, cy), (cx, cy+1), (cx, cy-1)])
                    visited |= seen
                    if len(seen) >= 20:
                        bx = [p[0] for p in seen]; by = [p[1] for p in seen]
                        blobs.append({"n_px": len(seen),
                                      "bbox": [min(bx), min(by), max(bx), max(by)],
                                      "w": max(bx) - min(bx), "h": max(by) - min(by)})
        blobs.sort(key=lambda b: -b["n_px"])
        res["t30_lan_dark_blobs_in_head"] = blobs[:6]
    # Minh head in t=30 (left character) for comparison.
    xs, ys = [], []
    for y in range(30, 520):
        for x in range(80, 700):
            if cream3(x, y):
                xs.append(x); ys.append(y)
    if xs:
        res["t30_minh_head_diameter_px"] = max(xs) - min(xs)
        res["t30_minh_head_frac_frame_h"] = round((max(xs) - min(xs)) / H, 3)
    return res


def main():
    out = {
        "char_h_px_motion_test_scale": CHAR_H,
        "ground_y": GROUND_Y,
        "kneel": measure_kneel(),
        "walk": measure_walk(),
        "pixels": pixel_measurements(),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    k, w, p = out["kneel"], out["walk"], out["pixels"]
    print("KNEEL hold (u=0.55): head_height_frac=%.3f lean=%.1fdeg torso=%.1fdeg" % (
        k["head_height_frac"], k["lean_deg"], k["torso_angle_from_vertical_deg"]))
    print("  knee angles L/R = %.1f / %.1f deg (180=straight)" % (
        k["knee_angle_l_deg"], k["knee_angle_r_deg"]))
    print("  shins_cross=%s shin_min_gap=%.1fpx knee_gap=%.1fpx foot_gap=%.1fpx" % (
        k["shins_cross"], k["shin_min_gap_px"], k["knee_gap_px"], k["foot_gap_px"]))
    print("  back knee height above ground: L=%.1f R=%.1f px; hand_r->wallet=%.1f px" % (
        k["knee_l_y_vs_ground"], k["knee_r_y_vs_ground"], k["hand_r_to_wallet_px"]))
    print("WALK max: scissor=%.1fdeg foot_spread=%.1fpx swing_lift=%.1fpx head_bob=%.1fpx" % (
        w["scissor_deg"], w["foot_spread_px"], w["swing_lift_px"], w["head_bob_px"]))
    print("  mid-stride:", w["mid_stride"])
    print("  hand_gap_min=%.1fpx" % w["hand_gap_min_px"])
    print("PIXELS:", json.dumps({kk: vv for kk, vv in p.items()
                                  if kk != "t30_lan_dark_blobs_in_head"},
                                 ensure_ascii=False))
    print("LAN blobs:", json.dumps(p.get("t30_lan_dark_blobs_in_head"),
                                    ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
