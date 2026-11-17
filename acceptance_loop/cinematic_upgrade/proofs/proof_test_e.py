"""TEST E proof (directive): prop chain 10-15 s -- approach the desk,
sit, pick up the pen, write, sign, transfer the document. Driven by
the real primitives + PropStateMachine; props are drawn at the state
machine's transforms. Measured with verify_chain (order, teleports,
contacts) plus a pen-tip trajectory check.

Outputs: test_e.mp4, frames/, measurements.json, contact sheet.
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/workspace/agent"))

from ai_clip_studio.animation import primitives as P
from ai_clip_studio.animation.locomotion import duration_for_distance
from ai_clip_studio.animation.rig import Stickman
from ai_clip_studio.animation.primitives import pen_tip_position
from ai_clip_studio.expression_library import blink_times_for, params_at
from ai_clip_studio.prop_system import PropStateMachine, verify_chain

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from proof_common import (  # noqa: E402
    FPS,
    base_frame,
    contact_sheet,
    draw_chair,
    draw_character,
    draw_desk,
    draw_paper,
    draw_pen,
    encode_video,
    write_json,
)

OUT = os.path.join(HERE, "test_e")
FRAMES = os.path.join(OUT, "frames")
GROUND_Y = 920.0
PAPER = {"x": 990, "y": 690, "w": 220, "h": 140}
DESK = {"x": 1000, "top_y": 760}
PAPER_CENTRE = (1100.0, 760.0)
PEN_REST = (1050.0, 745.0)


def _event(action_id, action_type, actor_id, prop_id, start, end,
           params=None, target_id=None, contact_points=None):
    return {
        "action_id": action_id,
        "action_type": action_type,
        "actor_id": actor_id,
        "prop_id": prop_id,
        "target_id": target_id,
        "start_time": start,
        "end_time": end,
        "required_pose": {"primitive": action_type.lower(),
                          "params": params or {"hand": "r"}},
        "contact_points": contact_points or [],
    }


def main():
    os.makedirs(FRAMES, exist_ok=True)
    writer = Stickman(height=560, hat="bowler", moustache_style="full",
                      name="writer")
    receiver = Stickman(height=560, hat="none", moustache_style="none",
                        costume="uniform", name="receiver")
    # Receiver at 1300: the handover meeting point must be within
    # both characters' arm reach (0.283H each), or the IK clamp stops
    # the receiver's hand short (at 1350 the hand gap was 33 px).
    P.standing(receiver, 1300, GROUND_Y, facing=-1)
    P.standing(writer, 300, GROUND_Y, facing=1)

    walk_dur = duration_for_distance(700, 560.0, "canonical")
    bounds = [0.0]
    for dur in (walk_dur, 1.0, 1.0, 3.0, 1.2, 1.0, 1.5):
        bounds.append(bounds[-1] + dur)
    total = bounds[-1]

    segments = [
        (bounds[0], bounds[1],
         P.walk_to(writer, 300, 1000, walk_dur, GROUND_Y,
                   profile="canonical"), "APPROACH"),
        (bounds[1], bounds[2],
         P.sit_at_desk(writer, 1000, 770, 1.0, GROUND_Y, desk=DESK), "SIT"),
        (bounds[2], bounds[3],
         P.hold_pen(writer, PEN_REST, PAPER, 1.0), "PICK UP PEN"),
        (bounds[3], bounds[4],
         P.write_on_paper(writer, PAPER, 3.0, words=6), "WRITE"),
        (bounds[4], bounds[5],
         P.sign_document(writer, PAPER, 1.2), "SIGN"),
        (bounds[5], bounds[6],
         P.pick_up(writer, PAPER_CENTRE, 1.0, GROUND_Y, source="desk"),
         "PICK UP DOCUMENT"),
    ]
    prop_dict = {"x": PAPER_CENTRE[0], "y": PAPER_CENTRE[1]}
    handover = P.hand_over(writer, receiver, prop_dict, 1.5)
    receiver_idle = P.idle(receiver, total, GROUND_Y)

    events = [
        _event("E1", "HOLD_PEN", "CHAR_A", "prop_pen",
               bounds[2], bounds[3],
               contact_points=[{"joint": "hand_r", "target_kind": "prop",
                                "target_id": "prop_pen",
                                "tolerance_px": 60}]),
        _event("E2", "WRITE", "CHAR_A", "prop_pen",
               bounds[3], bounds[4],
               params={"hand": "r", "paper_id": "prop_paper",
                       "paper_size": (220, 140)},
               contact_points=[{"joint": "hand_r",
                                "target_kind": "prop_surface",
                                "target_id": "prop_paper",
                                "tolerance_px": 10}]),
        _event("E3", "SIGN", "CHAR_A", "prop_pen",
               bounds[4], bounds[5],
               params={"hand": "r", "paper_id": "prop_paper",
                       "paper_size": (220, 140)},
               contact_points=[{"joint": "hand_r",
                                "target_kind": "prop_surface",
                                "target_id": "prop_paper",
                                "tolerance_px": 10}]),
        _event("E4", "PICK_UP", "CHAR_A", "prop_paper",
               bounds[5], bounds[6],
               contact_points=[{"joint": "hand_r", "target_kind": "prop",
                                "target_id": "prop_paper",
                                "tolerance_px": 40}]),
        _event("E5", "HAND_OVER", "CHAR_A", "prop_paper",
               bounds[6], bounds[7], target_id="CHAR_B",
               contact_points=[{"joint": "hand_r",
                                "target_kind": "character_hand",
                                "target_id": "CHAR_B",
                                "tolerance_px": 60}]),
    ]
    psm = PropStateMachine(
        [{"id": "prop_pen", "kind": "pen"},
         {"id": "prop_paper", "kind": "paper"}],
        events,
        staging={"prop_pen": PEN_REST, "prop_paper": PAPER_CENTRE},
        ground_y=GROUND_Y)

    blinks = blink_times_for(total, seed=5)
    keyframes = [(0.0, "neutral")]
    n_frames = int(total * FPS) + 1
    samples = []
    tip_excursion = 0.0
    sheet_want = [bounds[0] + walk_dur / 2, bounds[2] + 0.5,
                  bounds[3] + 1.5, bounds[4] + 0.6, bounds[5] + 0.5,
                  bounds[6] + 1.4]
    sheet_paths, sheet_labels = [], []
    sheet_captured = set()
    for fi in range(n_frames):
        t = fi / FPS
        seg_name = "HAND OVER"
        for start, end, fn, name in segments:
            if start <= t <= end:
                fn(t - start)
                seg_name = name
                break
        receiver_idle(t)
        if bounds[6] <= t <= bounds[7]:
            handover(t - bounds[6])
        joints = {"CHAR_A": writer.joints(),
                  "CHAR_B": receiver.joints()}
        transforms = {pid: psm.transform_at(pid, t, joints)
                      for pid in ("prop_pen", "prop_paper")}
        samples.append({"t": t, "joints": joints,
                        "transforms": transforms})
        # Pen-tip trajectory during WRITE/SIGN: max distance outside
        # the paper rect (0.0 = the tip never leaves the paper).
        if bounds[3] <= t <= bounds[5]:
            hand = joints["CHAR_A"]["hand_r"]
            facing = writer.pose.get("facing", 1) or 1
            tip = pen_tip_position(hand, facing, 560.0)
            dx = max(PAPER["x"] - tip[0], 0.0,
                     tip[0] - (PAPER["x"] + PAPER["w"]))
            dy = max(PAPER["y"] - tip[1], 0.0,
                     tip[1] - (PAPER["y"] + PAPER["h"]))
            tip_excursion = max(tip_excursion, math.hypot(dx, dy))
        label = f"TEST E  t={t:5.2f}s  {seg_name}"
        img, draw = base_frame(GROUND_Y, label)
        draw_desk(draw, 880, 1250, DESK["top_y"], GROUND_Y)
        draw_chair(draw, 1000, 770, GROUND_Y)
        params = params_at(keyframes, t, blink_times=blinks)
        draw_character(draw, receiver, expression=params)
        draw_character(draw, writer, expression=params)
        px, py, _ang, _st, _h = transforms["prop_paper"]
        draw_paper(draw, px, py)
        pen_x, pen_y, pen_ang, _st2, _h2 = transforms["prop_pen"]
        draw_pen(draw, pen_x, pen_y, pen_ang)
        path = os.path.join(FRAMES, f"{fi:04d}.png")
        img.save(path)
        for wi, st in enumerate(sheet_want):
            if (wi not in sheet_captured
                    and abs(t - st) < 1.0 / FPS / 2 + 0.001):
                sheet_captured.add(wi)
                sheet_paths.append(path)
                sheet_labels.append(f"t={t:.2f}s {seg_name}")

    report_chain = verify_chain(psm, samples, events, ground_y=GROUND_Y)
    mp4 = encode_video(FRAMES, os.path.join(OUT, "test_e.mp4"))
    sheet = contact_sheet(sheet_paths, sheet_labels,
                          os.path.join(OUT, "test_e_sheet.png"))
    contact_summary = {
        aid: [{"satisfied": e["satisfied"], "measured": e["measured"],
               "reason": e["reason"]} for e in entries]
        for aid, entries in report_chain["contact"].items()
    }
    report = {
        "test": "E prop chain",
        "duration_s": round(total, 3),
        "frames": n_frames,
        "mp4": mp4,
        "sheet": sheet,
        "diagnostics": psm.diagnostics,
        "violations": report_chain["violations"],
        "teleports": report_chain["teleports"],
        "states": report_chain["states"],
        "contact": contact_summary,
        "contact_times": report_chain["contact_times"],
        "pen_tip_max_excursion_px": round(tip_excursion, 2),
        "paper_holder_at_end": prop_dict.get("holder"),
    }
    write_json(os.path.join(OUT, "measurements.json"), report)
    print(f"TEST E: {total:.2f}s, {n_frames} frames -> {mp4}")
    print("violations:", report_chain["violations"])
    print("diagnostics:", psm.diagnostics)
    print("teleports:", report_chain["teleports"])
    print("states:", report_chain["states"])
    print("contact:", contact_summary)
    print("pen tip excursion px:", round(tip_excursion, 2))
    print("holder at end:", prop_dict.get("holder"))


if __name__ == "__main__":
    main()
