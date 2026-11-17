"""Visual proofs for Subagent A (actions / props / acting).

Renders DIRECTLY with the real rig + real package dicts from job
req_c4f037b79499 (map_character + draw_character_v4 + the recovery
primitives + PropStateMachine). No pipeline run, no :8788 server.

Staging (desk, paper, ground line, prop glyphs) is drawn as minimal
flat shapes ONLY to make contact measurable in the frame -- it is
not environment art (Subagent B owns environments). Every proof
writes its MEASURED numbers to measurements.json next to the frames;
the numbers, not the pictures, are the evidence.

Outputs (under acceptance_loop/visual_recovery/proofs_A/):
  a_sit_write_handover_*.png   sit -> write -> sign -> stand -> hand over
  b_wallet_*.png               wallet take-out / open / close / put-away
  c_walk_carry_*.png           prop attached through a mud walk
  d_portraits_*.png            4 views x 4 expressions + blend + negation
  contact_sheet.png            all proofs on one sheet
  measurements.json            measured numbers for every proof
"""
from __future__ import annotations

import json
import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/workspace/video-16x9-v2"))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from ai_clip_studio.action_compiler import compile_actions  # noqa: E402
from ai_clip_studio.animation import primitives as P  # noqa: E402
from ai_clip_studio.animation.character_art import draw_character_v4  # noqa: E402
from ai_clip_studio.animation.rig import check_bone_lengths  # noqa: E402
from ai_clip_studio.expression_library import (  # noqa: E402
    blend, interpret_detailed)
from ai_clip_studio.prop_system import (  # noqa: E402
    PropStateMachine, sampled_max_jump)
from ai_clip_studio.product_renderer import map_character  # noqa: E402

OUT = os.path.expanduser(
    "~/workspace/acceptance_loop/visual_recovery/proofs_A")
JOB = os.path.expanduser(
    "~/workspace/video-16x9-v2/jobs/req_c4f037b79499")
W, H = 960, 540
GROUND_Y = 470.0
SCALE = 0.72  # rig H 560 -> ~403 px tall in a 540 px frame


def _font(size=18):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "/usr/share/fonts/TTF/DejaVuSans.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _knee_angle(joints, side):
    hip, knee, foot = (joints["hip"], joints["knee_" + side],
                       joints["foot_" + side])
    v1 = (hip[0] - knee[0], hip[1] - knee[1])
    v2 = (foot[0] - knee[0], foot[1] - knee[1])
    dot = v1[0] * v2[0] + v1[1] * v2[1]
    mag = math.hypot(*v1) * math.hypot(*v2)
    if mag < 1e-9:
        return 180.0
    return math.degrees(math.acos(max(-1.0, min(1.0, dot / mag))))


def _canvas(title):
    img = Image.new("RGB", (W, H), (242, 240, 232))
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rectangle([0, 0, W, 34], fill=(23, 32, 51))
    draw.text((12, 8), title, fill=(255, 255, 255), font=_font(16))
    # Ground line (staging).
    draw.line([(0, GROUND_Y), (W, GROUND_Y)], fill=(23, 32, 51), width=3)
    return img, draw


def _draw_desk(draw, chair_x, seat_y, top_y, paper):
    # Chair: seat + legs. Desk: top + legs. Paper: white rect.
    draw.rectangle([chair_x - 90, seat_y, chair_x + 10, seat_y + 10],
                   fill=(120, 90, 60))
    draw.rectangle([chair_x - 86, seat_y + 10, chair_x - 76, GROUND_Y],
                   fill=(120, 90, 60))
    draw.rectangle([chair_x - 4, seat_y + 10, chair_x + 6, GROUND_Y],
                   fill=(120, 90, 60))
    draw.rectangle([chair_x + 30, top_y, chair_x + 330, top_y + 12],
                   fill=(150, 110, 70))
    draw.rectangle([chair_x + 310, top_y + 12, chair_x + 322, GROUND_Y],
                   fill=(150, 110, 70))
    draw.rectangle([paper["x"], paper["y"],
                    paper["x"] + paper["w"], paper["y"] + paper["h"]],
                   fill=(255, 255, 255), outline=(23, 32, 51), width=2)


def _draw_prop_glyph(draw, x, y, angle, kind, open_u=0.0, label=""):
    draw.ellipse([x - 5, y - 5, x + 5, y + 5], outline=(200, 30, 30),
                 width=2)
    if kind == "wallet":
        w, h = 46, 30
        draw.rectangle([x - w / 2, y - h / 2, x + w / 2, y + h / 2],
                       fill=(140, 70, 30), outline=(23, 32, 51), width=2)
        if open_u > 0.05:
            draw.rectangle([x - w / 2, y - h / 2,
                            x - w / 2 + w * open_u, y + h / 2],
                           fill=(220, 180, 120),
                           outline=(23, 32, 51), width=1)
    elif kind == "pen":
        rad = math.radians(angle)
        x2, y2 = x + 44 * math.cos(rad), y + 44 * math.sin(rad)
        draw.line([(x, y), (x2, y2)], fill=(30, 30, 200), width=4)
        draw.ellipse([x2 - 3, y2 - 3, x2 + 3, y2 + 3], fill=(200, 30, 30))
    elif kind == "letter":
        draw.rectangle([x - 20, y - 28, x + 20, y + 28],
                       fill=(255, 255, 255), outline=(23, 32, 51),
                       width=2)
    elif kind == "bag":
        draw.rectangle([x - 24, y - 10, x + 24, y + 34],
                       fill=(90, 110, 60), outline=(23, 32, 51), width=2)
    if label:
        draw.text((x + 10, y - 24), label, fill=(200, 30, 30),
                  font=_font(14))


def _to_frame(joints_value):
    """Rig coords (H=560 space, ground 1000) -> frame coords."""
    return joints_value * SCALE


def _rig_to_frame_xy(x, y):
    # Rig space: ground_y=1000, character heights ~560. Frame space:
    # scale 0.72 about the ground line, x centred on 480.
    return (480.0 + (x - 960.0) * SCALE, GROUND_Y - (1000.0 - y) * SCALE)


def _set_frame_geometry(char):
    """Scale a mapped character into frame space (H -> 403 px).

    All H-derived segment lengths are recomputed from the rig's own
    fractions (imported, not copied numbers) so joints() and the
    bone-length checks stay exact in frame space.
    """
    from ai_clip_studio.animation.rig import (
        HIP_HALF_FRAC,
        LOWER_ARM_FRAC,
        LOWER_LEG_FRAC,
        SHOULDER_HALF_FRAC,
        TORSO_FRAC,
        UPPER_ARM_FRAC,
        UPPER_LEG_FRAC,
    )
    char.H = 560.0 * SCALE
    char.head_r = 0.34 * char.H / 2
    char.torso = TORSO_FRAC * char.H
    char.u_leg = UPPER_LEG_FRAC * char.H
    char.l_leg = LOWER_LEG_FRAC * char.H
    char.u_arm = UPPER_ARM_FRAC * char.H
    char.l_arm = LOWER_ARM_FRAC * char.H
    char.sh_half = SHOULDER_HALF_FRAC * char.H
    char.hip_half = HIP_HALF_FRAC * char.H
    return char


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(JOB, "scene_package.json"),
              encoding="utf-8") as fh:
        package = json.load(fh)
    with open(os.path.join(JOB, "timeline.json"),
              encoding="utf-8") as fh:
        timeline = json.load(fh)
    events, unsupported = compile_actions(package, timeline)
    measurements = {
        "compile": {"events": len(events),
                    "unsupported": len(unsupported),
                    "total": len(events) + len(unsupported)},
        "proofs": {},
    }
    by_id = {c["id"]: c for c in package["characters"]}
    hitler_dict = by_id["CHAR_HITLER"]
    soldier_dict = by_id["CHAR_SOLDIER"]

    # --- Proof A: sit -> write -> sign -> stand -> hand over --------
    # Frame-space staging (rig space x960 centre, ground 1000).
    chair_x, seat_y, top_y = 960.0, 820.0, 760.0
    paper = {"x": 1040.0, "y": 770.0, "w": 120.0, "h": 70.0}
    char = _set_frame_geometry(map_character(hitler_dict, 0))
    fx = lambda x, y: _rig_to_frame_xy(x, y)  # noqa: E731
    # Work in rig space for the primitives, then draw in frame space
    # by re-posing a frame-space twin. Simpler: run primitives on the
    # frame-space char with frame-space staging.
    f_chair_x, f_seat_y = fx(chair_x, seat_y)
    f_top_y = fx(0, top_y)[1]
    f_paper = {"x": fx(paper["x"], 0)[0], "y": fx(0, paper["y"])[1],
               "w": paper["w"] * SCALE, "h": paper["h"] * SCALE}
    f_ground = GROUND_Y
    P.standing(char, fx(960.0, 0)[0], f_ground)
    sequence = [
        ("sit", P.sit_at_desk(char, f_chair_x, f_seat_y, 1.2, f_ground,
                              desk={"x": f_chair_x, "top_y": f_top_y})),
        ("hold_pen", P.hold_pen(char, fx(1080.0, 760.0), f_paper, 0.8)),
        ("write", P.write_on_paper(char, f_paper, 1.6, words=6)),
        ("sign", P.sign_document(char, f_paper, 1.0)),
    ]
    frames_a = []
    knee_angles = {}
    max_outside = 0.0
    bone_bad = []
    for name, fn in sequence:
        dur = {"sit": 1.2, "hold_pen": 0.8, "write": 1.6,
               "sign": 1.0}[name]
        steps = 25
        for i in range(steps + 1):
            fn(dur * i / steps)
            joints = char.joints()
            bone_bad += check_bone_lengths(joints, char)
            if name == "write":
                tip = P.pen_tip_position(joints["hand_r"],
                                         joints["facing"], char.H)
                dx = max(f_paper["x"] - tip[0], 0.0,
                         tip[0] - (f_paper["x"] + f_paper["w"]))
                dy = max(f_paper["y"] - tip[1], 0.0,
                         tip[1] - (f_paper["y"] + f_paper["h"]))
                max_outside = max(max_outside, math.hypot(dx, dy))
        joints = char.joints()
        if name == "sit":
            knee_angles = {"knee_l_deg": round(_knee_angle(joints, "l"), 1),
                           "knee_r_deg": round(_knee_angle(joints, "r"), 1),
                           "hip_y": round(joints["hip"][1], 1),
                           "seat_y": round(f_seat_y, 1),
                           "foot_l_y": round(joints["foot_l"][1], 1),
                           "foot_r_y": round(joints["foot_r"][1], 1),
                           "ground_y": f_ground}
        frames_a.append((name, dict(char.pose),
                         dict(char.__dict__)))
    # Render the four key frames by replaying poses.
    # (Re-run the sequence, snapshotting pose dicts at each end.)
    char2 = _set_frame_geometry(map_character(hitler_dict, 0))
    P.standing(char2, fx(960.0, 0)[0], f_ground)
    poses = []
    for name, make in [
            ("sit", lambda: P.sit_at_desk(
                char2, f_chair_x, f_seat_y, 1.2, f_ground,
                desk={"x": f_chair_x, "top_y": f_top_y})),
            ("hold_pen", lambda: P.hold_pen(
                char2, fx(1080.0, 760.0), f_paper, 0.8)),
            ("write", lambda: P.write_on_paper(char2, f_paper, 1.6,
                                               words=6)),
            ("sign", lambda: P.sign_document(char2, f_paper, 1.0))]:
        fn = make()
        dur = {"sit": 1.2, "hold_pen": 0.8, "write": 1.6,
               "sign": 1.0}[name]
        for i in range(25):
            fn(dur * i / 24.0)
        fn(dur)
        poses.append((name, dict(char2.pose),
                      char2.hand_target_l, char2.hand_target_r,
                      char2.foot_target_l, char2.foot_target_r))
    for name, pose, htl, htr, ftl, ftr in poses:
        img, draw = _canvas(f"A: {name} (profile, real rig + real "
                            f"package dict CHAR_HITLER)")
        _draw_desk(draw, f_chair_x, f_seat_y, f_top_y, f_paper)
        c = _set_frame_geometry(map_character(hitler_dict, 0))
        c.pose.update(pose)
        c.hand_target_l, c.hand_target_r = htl, htr
        c.foot_target_l, c.foot_target_r = ftl, ftr
        joints = draw_character_v4(draw, c, expression="thinking",
                                   view="profile")
        tip = P.pen_tip_position(joints["hand_r"], joints["facing"],
                                 c.H)
        _draw_prop_glyph(draw, joints["hand_r"][0],
                         joints["hand_r"][1], 65.0, "pen",
                         label="pen tip")
        draw.ellipse([tip[0] - 4, tip[1] - 4, tip[0] + 4, tip[1] + 4],
                     fill=(200, 30, 30))
        img.save(os.path.join(OUT, f"a_{name}.png"))
    # Stand + hand over (two characters).
    giver = _set_frame_geometry(map_character(hitler_dict, 0))
    receiver = _set_frame_geometry(map_character(soldier_dict, 1))
    P.standing(giver, fx(880.0, 0)[0], f_ground)
    P.standing(receiver, fx(1060.0, 0)[0], f_ground, facing=-1)
    prop = {"x": 0.0, "y": 0.0, "holder": None}
    fn = P.hand_over(giver, receiver, prop, 1.0)
    holders = []
    for i in range(25):
        fn(1.0 * i / 24.0)
        holders.append(prop["holder"])
    fn(1.0)
    img, draw = _canvas("A: hand_over end (letter at receiver hand, "
                        "holder == receiver)")
    draw_character_v4(draw, giver, expression="neutral", view="profile")
    draw_character_v4(draw, receiver, expression="neutral",
                      view="profile")
    _draw_prop_glyph(draw, prop["x"], prop["y"], 0.0, "letter",
                     label="holder=" + str(prop["holder"]))
    img.save(os.path.join(OUT, "a_hand_over.png"))
    measurements["proofs"]["A_sit_write_handover"] = {
        "knee_angles_at_sit": knee_angles,
        "write_pen_tip_max_outside_paper_px": round(max_outside, 2),
        "bone_violations": len(bone_bad),
        "handover_holder_sequence": [holders[0], holders[12],
                                     holders[-1]],
        "handover_prop": {k: round(v, 1) if isinstance(v, float) else v
                          for k, v in prop.items()},
    }

    # --- Proof B: wallet open/close in hand -------------------------
    # The wallet-manipulation events come from the REAL compile
    # (TAKE_OUT / OPEN_WALLET / CLOSE_WALLET / PUT_AWAY on
    # prop_wallet); their estimated times are rescheduled onto the
    # 4 s proof window so the state machine and the animation share
    # one schedule. The rescheduling is recorded in measurements.
    wallet_events = [e for e in events
                     if e["prop_id"] == "prop_wallet"
                     and e["action_type"] in (
                         "TAKE_OUT", "OPEN_WALLET", "CLOSE_WALLET",
                         "PUT_AWAY")]
    pocket_rig = (990.0, 830.0)
    hip_y_rig = 1000.0 - 0.429 * 560.0 * 0.93
    proof_events = []
    for i, event in enumerate(wallet_events):
        proof_events.append({**event, "start_time": float(i),
                             "end_time": float(i + 1)})
    sm = PropStateMachine(
        package["props"], proof_events,
        staging={"prop_wallet": {"kind": "pocket",
                                 "anchor_id": "CHAR_HITLER",
                                 "offset": (pocket_rig[0] - 960.0,
                                            pocket_rig[1] - hip_y_rig)}},
        ground_y=1000.0)
    char_b = _set_frame_geometry(map_character(hitler_dict, 0))
    P.standing(char_b, fx(960.0, 0)[0], f_ground)
    wallet_prop = {"open_u": 0.0}
    b_fns = [
        ("take_out", P.pick_up(char_b, fx(*pocket_rig), 1.0, f_ground,
                               hand="r", source="pocket")),
        ("open", P.open_wallet(char_b, 1.0, prop=wallet_prop)),
        ("close", P.close_wallet(char_b, 1.0, prop=wallet_prop)),
        ("put_away", P.put_away(char_b, fx(*pocket_rig), 1.0,
                                hand="r", prop={"x": 0.0, "y": 0.0})),
    ]
    b_samples = []
    t_cursor = 0.0
    open_us = {}
    for name, fn in b_fns:
        for i in range(25):
            t = t_cursor + 1.0 * i / 24.0
            fn(1.0 * i / 24.0)
            joints = char_b.joints()
            joints_map = {"CHAR_HITLER": {
                "hip": joints["hip"], "hand_r": joints["hand_r"],
                "hand_l": joints["hand_l"], "facing": joints["facing"]}}
            # State machine runs in rig space; scale joints up.
            rig_joints = {"CHAR_HITLER": {
                "hip": (960.0 + (joints["hip"][0] - 480.0) / SCALE,
                        1000.0 - (f_ground - joints["hip"][1]) / SCALE),
                "hand_r": (960.0 + (joints["hand_r"][0] - 480.0) / SCALE,
                           1000.0 - (f_ground - joints["hand_r"][1]) / SCALE),
                "hand_l": (960.0 + (joints["hand_l"][0] - 480.0) / SCALE,
                           1000.0 - (f_ground - joints["hand_l"][1]) / SCALE),
                "facing": joints["facing"]}}
            x, y, angle, state, hand = sm.transform_at(
                "prop_wallet", t, rig_joints)
            b_samples.append((t, x, y))
            if name in ("open", "close"):
                open_us.setdefault(name, []).append(
                    sm.detail_at("prop_wallet", t)["open_u"])
        t_cursor += 1.0
        joints = char_b.joints()
        img, draw = _canvas(f"B: wallet {name} (prop follows hand, "
                            f"state machine)")
        draw_character_v4(draw, char_b, expression="neutral",
                          view="profile",
                          hand_grips={"l": "grip", "r": "grip"})
        rig_joints = {"CHAR_HITLER": {
            "hip": (960.0 + (joints["hip"][0] - 480.0) / SCALE,
                    1000.0 - (f_ground - joints["hip"][1]) / SCALE),
            "hand_r": (960.0 + (joints["hand_r"][0] - 480.0) / SCALE,
                       1000.0 - (f_ground - joints["hand_r"][1]) / SCALE),
            "hand_l": (960.0 + (joints["hand_l"][0] - 480.0) / SCALE,
                       1000.0 - (f_ground - joints["hand_l"][1]) / SCALE),
            "facing": joints["facing"]}}
        x, y, angle, state, hand = sm.transform_at(
            "prop_wallet", t_cursor - 0.001, rig_joints)
        fx2, fy2 = fx(x, y)
        _draw_prop_glyph(draw, fx2, fy2, angle, "wallet",
                         open_u=sm.detail_at(
                             "prop_wallet",
                             t_cursor - 0.001)["open_u"],
                         label=f"{state} hand={hand}")
        img.save(os.path.join(OUT, f"b_wallet_{name}.png"))
    jump = sampled_max_jump(b_samples)
    measurements["proofs"]["B_wallet"] = {
        "compiled_wallet_events": len(wallet_events),
        "max_speed_px_per_sec": round(jump["max_speed_px_per_sec"], 1),
        "teleport": jump["teleport"],
        "open_u_at_open_end": round(open_us["open"][-1], 3),
        "open_u_at_close_end": round(open_us["close"][-1], 3),
        "min_wallet_y_rig_space": round(min(s[2] for s in b_samples), 1),
        "ground_y_rig_space": 1000.0,
        "state_machine_diagnostics": sm.diagnostics,
    }

    # --- Proof C: prop attached through a mud walk ------------------
    char_c = _set_frame_geometry(map_character(hitler_dict, 0))
    P.standing(char_c, fx(700.0, 0)[0], f_ground)
    bag_events = [{
        "action_id": "PROOF_C_ACT01", "actor_id": "CHAR_HITLER",
        "action_type": "CARRY", "target_id": None,
        "prop_id": "prop_military_bag", "start_time": 0.0,
        "end_time": 3.0,
        "required_pose": {"pose": "carry_bag",
                          "params": {"hand": "r"}},
        "contact_points": [],
    }]
    sm_c = PropStateMachine(
        package["props"], bag_events,
        staging={"prop_military_bag": {"kind": "point", "x": 700.0,
                                       "y": 900.0}},
        ground_y=1000.0)
    fn_walk = P.walk_mud(char_c, fx(700.0, 0)[0], fx(1100.0, 0)[0],
                         3.0, f_ground)
    fn_carry = P.carry_bag(char_c, 3.0, hand="r",
                           bag={"x": 0.0, "y": 0.0})
    c_samples = []
    c_frames = {}
    for i in range(73):
        t = 3.0 * i / 72.0
        fn_walk(t)
        fn_carry(t)
        joints = char_c.joints()
        rig_joints = {"CHAR_HITLER": {
            "hip": (960.0 + (joints["hip"][0] - 480.0) / SCALE,
                    1000.0 - (f_ground - joints["hip"][1]) / SCALE),
            "hand_r": (960.0 + (joints["hand_r"][0] - 480.0) / SCALE,
                       1000.0 - (f_ground - joints["hand_r"][1]) / SCALE),
            "hand_l": (960.0 + (joints["hand_l"][0] - 480.0) / SCALE,
                       1000.0 - (f_ground - joints["hand_l"][1]) / SCALE),
            "facing": joints["facing"]}}
        x, y, angle, state, hand = sm_c.transform_at(
            "prop_military_bag", t, rig_joints)
        c_samples.append((t, x, y))
        if i in (0, 24, 48, 72):
            c_frames[i] = (dict(char_c.pose), char_c.hand_target_l,
                           char_c.hand_target_r, char_c.foot_target_l,
                           char_c.foot_target_r, (x, y, state))
    for i, (pose, htl, htr, ftl, ftr, bag) in sorted(c_frames.items()):
        img, draw = _canvas(f"C: mud walk t={3.0 * i / 72.0:.2f}s "
                            f"(bag attached to hand, never on ground)")
        c = _set_frame_geometry(map_character(hitler_dict, 0))
        c.pose.update(pose)
        c.hand_target_l, c.hand_target_r = htl, htr
        c.foot_target_l, c.foot_target_r = ftl, ftr
        draw_character_v4(draw, c, expression="worried", view="profile")
        bx, by = fx(bag[0], bag[1])
        _draw_prop_glyph(draw, bx, by + 30, 0.0, "bag",
                         label=f"bag {bag[2]}")
        img.save(os.path.join(OUT, f"c_walk_{i:02d}.png"))
    jump_c = sampled_max_jump(c_samples)
    measurements["proofs"]["C_walk_carry"] = {
        "max_speed_px_per_sec": round(jump_c["max_speed_px_per_sec"], 1),
        "teleport": jump_c["teleport"],
        "min_bag_y_rig_space": round(min(s[2] for s in c_samples), 1),
        "ground_y_rig_space": 1000.0,
        "ground_clearance_px": round(
            1000.0 - max(s[2] for s in c_samples), 1),
    }

    # --- Proof D: expression portraits, 4 views ---------------------
    expressions = ["happy", "sad", "surprised", "angry"]
    views = ["front", "three_quarter", "profile", "back"]
    for expr in expressions:
        tiles = []
        for view in views:
            c = _set_frame_geometry(map_character(hitler_dict, 0))
            P.standing(c, 480.0, f_ground)
            img, draw = _canvas(f"D: {expr} / {view}")
            draw_character_v4(draw, c, expression=expr, view=view)
            path = os.path.join(OUT, f"d_{expr}_{view}.png")
            img.save(path)
            tiles.append(path)
    # Blend + negation.
    c = _set_frame_geometry(map_character(hitler_dict, 0))
    P.standing(c, 480.0, f_ground)
    img, draw = _canvas("D: blend happy->sad u=0.5 (profile)")
    draw_character_v4(draw, c, expression="happy", view="profile",
                      expression_blend=("sad", 0.5))
    img.save(os.path.join(OUT, "d_blend_happy_sad.png"))
    detail = interpret_detailed("không sợ")
    c = _set_frame_geometry(map_character(hitler_dict, 0))
    P.standing(c, 480.0, f_ground)
    img, draw = _canvas(f"D: negation 'không sợ' -> "
                        f"{detail['expression']} (negated="
                        f"{detail['negated']}, NOT worried)")
    draw_character_v4(draw, c, expression=detail["expression"],
                      view="profile")
    img.save(os.path.join(OUT, "d_negation_khong_so.png"))
    measurements["proofs"]["D_portraits"] = {
        "expressions": expressions,
        "views": views,
        "blend_params": {k: round(v, 3)
                         for k, v in blend("happy", "sad", 0.5).items()},
        "negation_case": {"text": "không sợ",
                          "expression": detail["expression"],
                          "negated": detail["negated"]},
    }

    # --- Contact sheet ----------------------------------------------
    names = sorted(f for f in os.listdir(OUT) if f.endswith(".png"))
    cols = 4
    rows = (len(names) + cols - 1) // cols
    thumb_w, thumb_h = 480, 270
    sheet = Image.new("RGB", (cols * thumb_w, rows * thumb_h),
                      (255, 255, 255))
    for idx, name in enumerate(names):
        tile = Image.open(os.path.join(OUT, name)).resize(
            (thumb_w, thumb_h))
        sheet.paste(tile, ((idx % cols) * thumb_w,
                           (idx // cols) * thumb_h))
    sheet.save(os.path.join(OUT, "contact_sheet.png"))
    with open(os.path.join(OUT, "measurements.json"), "w",
              encoding="utf-8") as fh:
        json.dump(measurements, fh, indent=2, ensure_ascii=False)
    print(json.dumps(measurements, indent=2, ensure_ascii=False))
    print("frames:", names)


if __name__ == "__main__":
    main()
