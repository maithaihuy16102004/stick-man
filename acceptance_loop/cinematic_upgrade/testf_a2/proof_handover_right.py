"""A2 proof (ii): Zeus receives the lightning bolt with the RIGHT hand.

Same engine: the verbatim SC08_SH02 sentences (with the Cyclops
named, so the compiler can resolve the giver -- the unnamed
"Một Cyclops" actor gap is the adapter's extras issue, flagged in
the report) are resolved and compiled (GIVE + RECEIVE_PROP, RIGHT
hand, paired transfer). The compiled events drive walk_to (staging
approach) / hand_over with receive_hand="r" / receive_prop with
hand="r", and the PropStateMachine; the bolt is drawn from the
NEW semantic geometry spec (lit) at the PSM transform.

Staging limits, stated plainly: the giver's hand stays pinned at
the meeting point through the receive + hold (no withdraw
primitive is staged here -- same as A's proof); the bolt is drawn
on top of the hands (finger wrap needs the product renderer's
hands-over-prop pass); the energy_glow record is DATA in the
frame label (lighting is B's area), while the halo part of the
bolt geometry itself is drawn. The compiled events are shifted
in time by the staging walk duration; their content (verbs,
params, semantic types, pairing) is untouched.

Outputs: proof_handover_right/proof_handover_right.mp4, frames/,
measurements.json, sheet.
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/workspace/agent"))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "proofs"))

from ai_clip_studio.action_compiler import (  # noqa: E402
    compile_actions,
    resolve_semantic_action,
)
from ai_clip_studio.animation import primitives as P  # noqa: E402
from ai_clip_studio.animation.character_art import (  # noqa: E402
    draw_character_v4,
    resolve_view,
)
from ai_clip_studio.animation.locomotion import (  # noqa: E402
    duration_for_distance,
)
from ai_clip_studio.expression_library import (  # noqa: E402
    blink_times_for,
    params_at,
)
from ai_clip_studio.prop_system import (  # noqa: E402
    PropStateMachine,
    draw_prop_geometry,
    geometry_for_prop,
    verify_chain,
)
from ai_clip_studio.vi_script_parser import extract_action_cues  # noqa: E402
from proof_common import (  # noqa: E402
    FPS,
    base_frame,
    contact_sheet,
    encode_video,
    write_json,
)
from testf_a2_proof_common import (  # noqa: E402
    make_cyclops,
    make_zeus,
    proof_materials_for,
)

OUT = os.path.join(HERE, "proof_handover_right")
FRAMES = os.path.join(OUT, "frames")
GROUND_Y = 920.0
CYCLOPS_X = 1200.0
ZEUS_START_X = 750.0
ZEUS_END_X = 880.0
BOLT_LENGTH = 180.0
HOLD_DUR = 0.9

SENTENCES = [
    "Cyclops đưa tia sét thần thánh cho Zeus.",
    "Zeus nhận bằng tay phải.",
]


def _package():
    return {
        "characters": [
            {"id": "CHAR_CYCLOPS", "name": "Cyclops", "gender": "male",
             "template": "male", "voice_id": "V_C",
             "costume": "leather apron"},
            {"id": "CHAR_ZEUS", "name": "Zeus", "gender": "male",
             "template": "male", "voice_id": "V_Z",
             "costume": "blue robe"},
        ],
        "props": [{"id": "prop_lightning", "name": "PROP_LIGHTNING",
                   "kind": "generic",
                   "description": "Divine lightning bolt",
                   "length_px": BOLT_LENGTH,
                   "energy": {"color": (120, 180, 255),
                              "radius_px": 260.0}}],
        "scenes": [{
            "id": "SC08", "number": 8, "location_id": "LOC_FORGE",
            "shots": [{"id": "SC08_SH02", "camera": "MEDIUM",
                       "action": " ".join(SENTENCES),
                       "expression": ""}],
            "v1_scene": {
                "id": "SC08", "number": 8,
                "shots": [{"id": "SC08_SH02", "camera": "MEDIUM",
                           "expression": "",
                           "fields": {"ACTION": list(SENTENCES)}}]},
        }],
    }


def main():
    os.makedirs(FRAMES, exist_ok=True)
    cues = extract_action_cues(" ".join(SENTENCES))
    assert "bend_pick" not in cues, cues

    pkg = _package()
    events, unsupported = compile_actions(pkg, {})
    assert not unsupported, unsupported
    assert [e["action_type"] for e in events] == [
        "HAND_OVER", "RECEIVE_PROP"], [e["action_type"] for e in events]
    assert [e["semantic_action_type"] for e in events] == [
        "GIVE", "RECEIVE_PROP"]
    assert events[0]["prop_id"] == "prop_lightning"
    assert events[1]["prop_id"] == "prop_lightning"  # carry-over
    assert events[0]["required_pose"]["params"]["receive_hand"] == "r"
    assert events[1]["required_pose"]["params"]["hand"] == "r"
    recv = resolve_semantic_action(
        SENTENCES[1], actor_id="CHAR_ZEUS", source_scene_id="SC08",
        source_shot_id="SC08_SH02", source_directive_id="PROOF")
    assert recv.action_type == "RECEIVE_PROP"
    assert recv.interaction_hand == "RIGHT"

    cyclops = make_cyclops(756)
    zeus = make_zeus(560)
    P.standing(cyclops, CYCLOPS_X, GROUND_Y, facing=-1)
    P.standing(zeus, ZEUS_START_X, GROUND_Y, facing=1)

    walk_dur = duration_for_distance(ZEUS_END_X - ZEUS_START_X,
                                     560.0, "canonical")
    ho_dur = events[0]["end_time"] - events[0]["start_time"]
    recv_dur = events[1]["end_time"] - events[1]["start_time"]
    t_ho_start = walk_dur
    t_ho_end = t_ho_start + ho_dur
    t_recv_end = t_ho_end + recv_dur
    total = t_recv_end + HOLD_DUR

    # Shift the compiled events by the staging walk; content
    # (verbs, params, semantic types, pairing) is untouched.
    shifted = []
    for event in events:
        shifted.append({**event,
                        "start_time": event["start_time"] + walk_dur,
                        "end_time": event["end_time"] + walk_dur})
    pre_grasp = {
        "action_id": "P0", "action_type": "HOLD",
        "actor_id": "CHAR_CYCLOPS", "prop_id": "prop_lightning",
        "start_time": -1.0, "end_time": 0.0,
        "required_pose": {"primitive": "hold",
                          "params": {"hand": "r"}},
        "contact_points": [],
        "semantic_action_type": "HOLD",
    }
    psm_events = [pre_grasp] + shifted
    psm = PropStateMachine(
        pkg["props"], psm_events,
        staging={"prop_lightning": (CYCLOPS_X, GROUND_Y - 200.0)},
        ground_y=GROUND_Y)
    tracker = psm.semantic_tracker

    walk_fn = P.walk_to(zeus, ZEUS_START_X, ZEUS_END_X, walk_dur,
                        GROUND_Y, profile="canonical")
    prop = {"x": CYCLOPS_X, "y": GROUND_Y - 200.0}
    # Meeting point: probe with a THROWAWAY handover fn at the
    # handover positions (Zeus at END_X). hand_over captures start
    # positions lazily on first call, so probing with the real fn
    # -- or at the pre-walk positions -- would poison it.
    P.standing(zeus, ZEUS_END_X, GROUND_Y, facing=1)
    probe_fn = P.hand_over(cyclops, zeus, prop, ho_dur,
                           receive_hand="r")
    probe_fn(ho_dur)
    meeting = zeus.joints()["hand_r"]
    P.standing(cyclops, CYCLOPS_X, GROUND_Y, facing=-1)
    P.standing(zeus, ZEUS_START_X, GROUND_Y, facing=1)
    handover_fn = P.hand_over(cyclops, zeus, prop, ho_dur,
                              receive_hand="r")
    receive_fn = P.receive_prop(zeus, meeting, recv_dur, hand="r")
    cyclops_idle = P.idle(cyclops, total, GROUND_Y)
    zeus_idle = P.idle(zeus, total, GROUND_Y)

    blinks = blink_times_for(total, seed=5)
    keyframes = [(0.0, "neutral")]
    n_frames = int(total * FPS) + 1
    samples = []
    gaps = {}
    glow_series = []
    bolt_hand_gap_max = 0.0
    sheet_want = [walk_dur / 2, t_ho_start + ho_dur / 2,
                  t_ho_start + 0.6 * ho_dur,
                  t_recv_end + HOLD_DUR / 2]
    sheet_paths, sheet_labels = [], []
    sheet_captured = set()
    for fi in range(n_frames):
        t = fi / FPS
        # Idle/breathing must NOT run on Zeus during the walk or
        # the handover: idle() re-asserts the construction-time
        # root_x and would snap him back to the walk start
        # (measured: 880 -> 753 in one frame, 121px hand gap).
        # A's structure: Cyclops idles always; Zeus idles only in
        # HOLD, with the end poses re-pinned after.
        cyclops_idle(t)
        if t < t_ho_start:
            walk_fn(t)
            seg = "APPROACH"
        elif t < t_ho_end:
            handover_fn(t - t_ho_start)
            seg = "HAND OVER (RIGHT)"
        elif t < t_recv_end:
            # Re-pin the meeting pose, then the receive pulls in.
            handover_fn(ho_dur)
            receive_fn(t - t_ho_end)
            seg = "RECEIVE RIGHT"
        else:
            zeus_idle(t)
            handover_fn(ho_dur)
            receive_fn(recv_dur)
            seg = "GRIP HOLD"
        joints = {"CHAR_CYCLOPS": dict(cyclops.joints()),
                  "CHAR_ZEUS": dict(zeus.joints())}
        joints["CHAR_CYCLOPS"]["_H"] = float(cyclops.H)
        joints["CHAR_ZEUS"]["_H"] = float(zeus.H)
        transform = psm.transform_at("prop_lightning", t, joints)
        glow = psm.energy_glow_at("prop_lightning", t, joints)
        samples.append({"t": t, "joints": joints,
                        "transforms": {"prop_lightning": transform}})
        if glow is not None:
            glow_series.append((round(t, 3),
                                round(glow["intensity"], 3),
                                glow["holder"], glow["state"]))
        gap = math.hypot(
            joints["CHAR_CYCLOPS"]["hand_r"][0]
            - joints["CHAR_ZEUS"]["hand_r"][0],
            joints["CHAR_CYCLOPS"]["hand_r"][1]
            - joints["CHAR_ZEUS"]["hand_r"][1])
        if t >= t_ho_start:
            gaps[round(t, 3)] = round(gap, 3)
        bx, by, angle, _state, _hand = transform
        if t >= t_recv_end:
            hand = joints["CHAR_ZEUS"]["hand_r"]
            bolt_hand_gap_max = max(
                bolt_hand_gap_max,
                math.hypot(bx - hand[0], by - hand[1]))
        glow_label = ("glow n/a" if glow is None else
                      f"glow I={glow['intensity']:.2f} "
                      f"r={glow['radius']:.0f}px {glow['holder']}")
        label = (f"A2 (ii) RIGHT-HAND HANDOVER  t={t:5.2f}s  {seg}  "
                 f"{glow_label}")
        img, draw = base_frame(GROUND_Y, label)
        params = params_at(keyframes, t, blink_times=blinks)
        draw_character_v4(draw, cyclops, expression=params,
                          view="profile", hand_grips={"r": "grip"})
        draw_character_v4(draw, zeus, expression=params,
                          view=resolve_view(zeus),
                          hand_grips={"r": "grip"})
        spec = geometry_for_prop(pkg["props"][0], H=560)
        draw_prop_geometry(draw, spec, bx, by, angle,
                           proof_materials_for(spec))
        path = os.path.join(FRAMES, f"{fi:04d}.png")
        img.save(path)
        for wi, st in enumerate(sheet_want):
            if (wi not in sheet_captured
                    and abs(t - st) < 1.0 / FPS / 2 + 0.001):
                sheet_captured.add(wi)
                sheet_paths.append(path)
                sheet_labels.append(f"t={t:.2f}s {seg}")

    report_chain = verify_chain(psm, samples, psm_events,
                                ground_y=GROUND_Y)
    gap_at_end = min(
        ((abs(t - t_ho_end), g) for t, g in gaps.items()))[1]
    mp4 = encode_video(FRAMES, os.path.join(
        OUT, "proof_handover_right.mp4"))
    sheet = contact_sheet(sheet_paths, sheet_labels,
                          os.path.join(OUT, "proof_handover_right_sheet.png"))
    report = {
        "proof": "A2 (ii) Zeus receives the bolt with the RIGHT hand",
        "sentences": SENTENCES,
        "cues": cues,
        "compiled_verbs": [e["action_type"] for e in events],
        "semantic_types": [e["semantic_action_type"] for e in events],
        "receive_hand": "r (RIGHT)",
        "duration_s": round(total, 3),
        "frames": n_frames,
        "mp4": mp4,
        "sheet": sheet,
        "segments": {"walk_s": round(walk_dur, 3),
                     "handover_s": ho_dur,
                     "receive_s": recv_dur,
                     "hold_s": HOLD_DUR},
        "handover_gap_at_end_px": gap_at_end,
        "bolt_to_right_hand_gap_max_px": round(bolt_hand_gap_max, 2),
        "tracker_transitions": [
            {"action": tr["action"], "from": tr["from"],
             "to": tr["to"]} for tr in tracker.transitions
            if tr["prop_id"] == "prop_lightning"],
        "violations": report_chain["violations"],
        "teleports": report_chain["teleports"],
        "states": report_chain["states"],
        "contact": {aid: [{"satisfied": e["satisfied"],
                           "measured": e["measured"],
                           "reason": e["reason"]} for e in entries]
                    for aid, entries in
                    report_chain["contact"].items()},
        "glow_samples": glow_series[::12],
        "glow_holder_switches": sorted(
            {holder for _t, _i, holder, _s in glow_series}),
        "staging": {"cyclops_x": CYCLOPS_X,
                    "zeus_walk": [ZEUS_START_X, ZEUS_END_X],
                    "bolt_length_px": BOLT_LENGTH,
                    "palette": "STAGING ONLY",
                    "limits": [
                        "giver hand pinned at meeting point "
                        "through receive + hold",
                        "bolt drawn on top of hands "
                        "(finger wrap needs hands-over-prop pass)",
                        "glow record is DATA in the label; "
                        "lighting is B's area"]},
    }
    write_json(os.path.join(OUT, "measurements.json"), report)
    print(f"HANDOVER RIGHT: {total:.2f}s, {n_frames} frames -> {mp4}")
    print("gap at HO end px:", gap_at_end,
          "| bolt-hand gap max px:", round(bolt_hand_gap_max, 2))
    print("transitions:", report["tracker_transitions"])
    print("violations:", report_chain["violations"],
          "| teleports:", report_chain["teleports"])


if __name__ == "__main__":
    main()
