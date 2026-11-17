"""Test F proof (b): Zeus approaches, the Cyclops hands over the
lightning bolt, Zeus grips it. Driven by the real walk_to /
turn_to / hand_over primitives + PropStateMachine; the bolt is
drawn from the engine shape spec at the state machine's transform.
The energy_glow record is shown as DATA in the frame label (the
lighting response is Subagent B's area -- no glow is drawn here).

Known limit, stated plainly: the engine's handover receives with
the LEFT hand (give_to / PropStateMachine hardcode it); the script
says Zeus receives with the right hand. Parameterising the receiver
hand is flagged for ATLAS in the report; this proof shows the
engine behaviour honestly.

Outputs: testf_handover.mp4, frames/, measurements.json, sheet.
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/workspace/agent"))

from ai_clip_studio.animation import primitives as P
from ai_clip_studio.animation.character_art import (
    draw_character_v4,
    make_character_from_data,
    resolve_view,
)
from ai_clip_studio.animation.locomotion import duration_for_distance
from ai_clip_studio.expression_library import blink_times_for, params_at
from ai_clip_studio.prop_system import PropStateMachine, verify_chain

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "proofs"))
sys.path.insert(0, HERE)
from proof_common import (  # noqa: E402
    FPS,
    base_frame,
    contact_sheet,
    encode_video,
    write_json,
)
from testf_proof_common import draw_bolt  # noqa: E402

OUT = os.path.join(HERE, "proof_handover")
FRAMES = os.path.join(OUT, "frames")
GROUND_Y = 920.0
# Staging: the Cyclops stands right, Zeus approaches from the left
# and stops 320 px away -- inside combined arm reach (Cyclops 210 px
# + Zeus 155 px reach circles overlap) with a clear gap between the
# bodies, so the bolt hangs in the gap, not in front of a face.
CYCLOPS_X = 1200.0
ZEUS_START_X = 750.0
ZEUS_END_X = 880.0
HANDOVER_DUR = 1.5
HOLD_DUR = 0.9
BOLT_LENGTH = 180.0


def main():
    os.makedirs(FRAMES, exist_ok=True)
    cyclops = make_character_from_data({
        "template": "male", "name": "cyclops", "height": 756,
        "body_variant": "massive", "eye_count": 1,
        "hair_style": "short", "moustache_style": "full",
        "hat": "none", "suit": "#5A4632",
    })
    zeus = make_character_from_data({
        "template": "male", "name": "zeus", "height": 560,
        "body_variant": "standard", "eye_count": 2,
        "hair_style": "short", "moustache_style": "none",
        "hat": "none", "suit": "#2E4A6B",
    })
    P.standing(cyclops, CYCLOPS_X, GROUND_Y, facing=-1)
    P.standing(zeus, ZEUS_START_X, GROUND_Y, facing=1)

    walk_dur = duration_for_distance(ZEUS_END_X - ZEUS_START_X, 560.0,
                                     "canonical")
    t_walk_end = walk_dur
    t_handover_start = t_walk_end
    t_handover_end = t_handover_start + HANDOVER_DUR
    total = t_handover_end + HOLD_DUR

    walk_fn = P.walk_to(zeus, ZEUS_START_X, ZEUS_END_X, walk_dur,
                        GROUND_Y, profile="canonical")
    prop = {"x": CYCLOPS_X, "y": GROUND_Y - 200.0}
    handover_fn = P.hand_over(cyclops, zeus, prop, HANDOVER_DUR)
    cyclops_idle = P.idle(cyclops, total, GROUND_Y)
    zeus_idle = P.idle(zeus, total, GROUND_Y)

    events = [
        {"action_id": "P0", "action_type": "PICK_UP",
         "actor_id": "CHAR_A", "prop_id": "prop_bolt",
         "start_time": -1.0, "end_time": 0.0,
         "required_pose": {"primitive": "pick_up",
                           "params": {"hand": "r"}},
         "contact_points": []},
        {"action_id": "H1", "action_type": "HAND_OVER",
         "actor_id": "CHAR_A", "target_id": "CHAR_B",
         "prop_id": "prop_bolt", "start_time": t_handover_start,
         "end_time": t_handover_end,
         "required_pose": {"primitive": "hand_over",
                           "params": {"hand": "r"}},
         "contact_points": [
             {"joint": "hand_r", "target_kind": "character_hand",
              "target_id": "CHAR_B", "tolerance_px": 20.0},
             {"joint": "hand_r", "target_kind": "prop",
              "target_id": "prop_bolt", "tolerance_px": 15.0}]},
    ]
    psm = PropStateMachine(
        [{"id": "prop_bolt", "kind": "bolt", "length_px": BOLT_LENGTH,
          "energy": {"color": (120, 180, 255), "radius_px": 260.0}}],
        events,
        staging={"prop_bolt": (CYCLOPS_X, GROUND_Y - 200.0)},
        ground_y=GROUND_Y)

    blinks = blink_times_for(total, seed=5)
    keyframes = [(0.0, "neutral")]
    n_frames = int(total * FPS) + 1
    samples = []
    gaps = {}
    glow_series = []
    sheet_want = [walk_dur / 2,
                  t_handover_start + HANDOVER_DUR / 2,
                  t_handover_start + 0.6 * HANDOVER_DUR,
                  t_handover_end + HOLD_DUR / 2]
    sheet_paths, sheet_labels = [], []
    sheet_captured = set()
    for fi in range(n_frames):
        t = fi / FPS
        # Idle first, then the segment primitive overrides (the TEST E
        # pattern): during the handover window hand_over drives both
        # characters after the idle call.
        cyclops_idle(t)
        if t < t_walk_end:
            walk_fn(t)
            seg = "APPROACH"
        elif t < t_handover_end:
            handover_fn(t - t_handover_start)
            seg = "HAND OVER"
        else:
            # HOLD: keep the handover end pose (hands converged, bolt
            # gripped) -- calling zeus_idle here would reclaim the
            # hand and teleport the bolt (measured on the first run:
            # 309 px jump + 185 px contact gap). The idle runs first
            # so the body keeps breathing under the pinned hand.
            zeus_idle(t)
            handover_fn(HANDOVER_DUR)
            seg = "GRIP HOLD"
        joints = {"CHAR_A": dict(cyclops.joints()),
                  "CHAR_B": dict(zeus.joints())}
        joints["CHAR_A"]["_H"] = float(cyclops.H)
        joints["CHAR_B"]["_H"] = float(zeus.H)
        transform = psm.transform_at("prop_bolt", t, joints)
        glow = psm.energy_glow_at("prop_bolt", t, joints)
        samples.append({"t": t, "joints": joints,
                        "transforms": {"prop_bolt": transform}})
        if glow is not None:
            glow_series.append((round(t, 3), round(glow["intensity"], 3),
                                glow["holder"], glow["state"]))
        gap = math.hypot(
            joints["CHAR_A"]["hand_r"][0]
            - joints["CHAR_B"]["hand_l"][0],
            joints["CHAR_A"]["hand_r"][1]
            - joints["CHAR_B"]["hand_l"][1])
        if t >= t_handover_start:
            gaps[round(t, 3)] = round(gap, 3)
        bx, by, _ang, _state, _hand = transform
        glow_label = ("glow n/a" if glow is None else
                      f"glow I={glow['intensity']:.2f} "
                      f"r={glow['radius']:.0f}px {glow['holder']}")
        label = f"TEST F (b) HANDOVER  t={t:5.2f}s  {seg}  {glow_label}"
        img, draw = base_frame(GROUND_Y, label)
        params = params_at(keyframes, t, blink_times=blinks)
        draw_character_v4(draw, cyclops, expression=params,
                          view="profile", hand_grips={"r": "grip"})
        draw_character_v4(draw, zeus, expression=params,
                          view=resolve_view(zeus),
                          hand_grips={"l": "grip"})
        draw_bolt(draw, bx, by, angle_deg=0.0, length=BOLT_LENGTH)
        path = os.path.join(FRAMES, f"{fi:04d}.png")
        img.save(path)
        for wi, st in enumerate(sheet_want):
            if (wi not in sheet_captured
                    and abs(t - st) < 1.0 / FPS / 2 + 0.001):
                sheet_captured.add(wi)
                sheet_paths.append(path)
                sheet_labels.append(f"t={t:.2f}s {seg}")

    report_chain = verify_chain(psm, samples, events, ground_y=GROUND_Y)
    transfer_t = t_handover_start + 0.6 * HANDOVER_DUR
    gap_at_transfer = min(
        ((abs(t - transfer_t), g) for t, g in gaps.items()))[1]
    # Hands meet at the event END (HAND_OVER's contact moment); the
    # transfer-u gap is mid-convergence by design, not a defect.
    gap_at_end = min(
        ((abs(t - t_handover_end), g) for t, g in gaps.items()))[1]
    mp4 = encode_video(FRAMES, os.path.join(OUT, "testf_handover.mp4"))
    sheet = contact_sheet(sheet_paths, sheet_labels,
                          os.path.join(OUT, "testf_handover_sheet.png"))
    report = {
        "proof": "Test F (b) handover + grip",
        "duration_s": round(total, 3),
        "frames": n_frames,
        "mp4": mp4,
        "sheet": sheet,
        "segments": {"walk_s": round(walk_dur, 3),
                     "handover_s": HANDOVER_DUR,
                     "hold_s": HOLD_DUR},
        "handover_gap_at_transfer_px": gap_at_transfer,
        "handover_gap_at_end_px": gap_at_end,
        "violations": report_chain["violations"],
        "teleports": report_chain["teleports"],
        "states": report_chain["states"],
        "contact": {aid: [{"satisfied": e["satisfied"],
                           "measured": e["measured"],
                           "reason": e["reason"]} for e in entries]
                    for aid, entries in report_chain["contact"].items()},
        "contact_times": report_chain["contact_times"],
        "prop_holder_at_end": prop.get("holder"),
        "glow_samples": glow_series[::12],
        "glow_holder_switches": sorted(
            {holder for _t, _i, holder, _s in glow_series}),
    }
    write_json(os.path.join(OUT, "measurements.json"), report)
    print(f"HANDOVER: {total:.2f}s, {n_frames} frames -> {mp4}")
    print("gap at transfer px:", gap_at_transfer, "at end:", gap_at_end)
    print("violations:", report_chain["violations"])
    print("teleports:", report_chain["teleports"])
    print("states:", report_chain["states"])
    print("holder at end:", prop.get("holder"))


if __name__ == "__main__":
    main()
