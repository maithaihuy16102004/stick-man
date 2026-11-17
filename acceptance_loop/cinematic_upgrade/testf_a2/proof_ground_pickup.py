"""A2 proof (iii): Minh picks up the wallet from the ground.

Same engine: the genuine ground-pickup sentence is resolved and
compiled (BEND_PICK); the compiled event drives kneel_pick and the
PropStateMachine; the wallet is drawn from the semantic geometry
spec at the PSM transform. The wallet rests visibly ON THE GROUND
before the grasp (ON_GROUND is the only ground-rest-allowed
location) and follows the hand after it.

This is the TRUE case the phrase-aware cue fix must preserve:
bend_pick MUST fire here, and ground staging MUST happen here --
and only here (contrast proof (i), where the same wallet never
touches the ground).

Outputs: proof_ground_pickup/proof_ground_pickup.mp4, frames/,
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
    make_minh,
    proof_materials_for,
)

OUT = os.path.join(HERE, "proof_ground_pickup")
FRAMES = os.path.join(OUT, "frames")
GROUND_Y = 920.0
CHAR_X = 960.0
CHAR_H = 560.0
WALLET_LENGTH, WALLET_HEIGHT = 130.0, 84.0
# Staging: wallet on the ground, in front of Minh.
WALLET_REST = (CHAR_X + 110.0, GROUND_Y - WALLET_HEIGHT / 2)
HOLD_DUR = 0.6

SENTENCES = ["Minh cúi người, đưa tay nhặt chiếc ví lên."]


def _package():
    return {
        "characters": [
            {"id": "CHAR_MINH", "name": "Minh", "gender": "male",
             "template": "male", "voice_id": "V_M",
             "costume": "green jacket"},
        ],
        "props": [{"id": "prop_wallet", "name": "wallet",
                   "kind": "wallet", "owner": "",
                   "length_px": WALLET_LENGTH,
                   "height_px": WALLET_HEIGHT}],
        "scenes": [{
            "id": "SC01", "number": 1, "location_id": "LOC_STREET",
            "shots": [{"id": "SC01_SH01", "camera": "MEDIUM",
                       "action": " ".join(SENTENCES),
                       "expression": ""}],
            "v1_scene": {
                "id": "SC01", "number": 1,
                "shots": [{"id": "SC01_SH01", "camera": "MEDIUM",
                           "expression": "",
                           "fields": {"ACTION": list(SENTENCES)}}]},
        }],
    }


def main():
    os.makedirs(FRAMES, exist_ok=True)
    text = " ".join(SENTENCES)
    cues = extract_action_cues(text)
    assert cues == ["bend_pick"], f"true case broken: {cues}"

    pkg = _package()
    events, unsupported = compile_actions(pkg, {})
    assert not unsupported, unsupported
    assert [e["action_type"] for e in events] == ["KNEEL_PICK"]
    assert [e["semantic_action_type"] for e in events] == ["BEND_PICK"]
    rec = resolve_semantic_action(
        SENTENCES[0], actor_id="CHAR_MINH", source_scene_id="SC01",
        source_shot_id="SC01_SH01", source_directive_id="PROOF")
    assert rec is not None and rec.action_type == "BEND_PICK"
    assert rec.source_location == "ground"
    total = events[-1]["end_time"] + HOLD_DUR
    event = events[0]
    dur = event["end_time"] - event["start_time"]

    char = make_minh(CHAR_H)
    P.standing(char, CHAR_X, GROUND_Y, facing=1)
    idle_fn = P.idle(char, total, GROUND_Y)
    pick_fn = P.kneel_pick(char, WALLET_REST, dur, GROUND_Y,
                           hand="r")

    psm = PropStateMachine(
        pkg["props"], events,
        staging={"prop_wallet": WALLET_REST}, ground_y=GROUND_Y)
    tracker = psm.semantic_tracker
    assert tracker.initial_location("prop_wallet") == "ON_GROUND"

    blinks = blink_times_for(total, seed=5)
    keyframes = [(0.0, "neutral")]
    n_frames = int(total * FPS) + 1
    samples = []
    rest_gap = None
    grasp_t = event["start_time"] + 0.50 * dur
    attached_gap_max = 0.0
    ground_flags = []
    sheet_want = [0.2, grasp_t, event["end_time"],
                  event["end_time"] + HOLD_DUR / 2]
    sheet_paths, sheet_labels = [], []
    sheet_captured = set()
    for fi in range(n_frames):
        t = fi / FPS
        idle_fn(t)
        if t < event["end_time"]:
            pick_fn(t - event["start_time"])
            seg = "KNEEL PICK"
        else:
            pick_fn(dur)
            seg = "HOLD"
        joints = {"CHAR_MINH": dict(char.joints())}
        joints["CHAR_MINH"]["_H"] = float(char.H)
        transform = psm.transform_at("prop_wallet", t, joints)
        samples.append({"t": t, "joints": joints,
                        "transforms": {"prop_wallet": transform}})
        bx, by, angle, state, _hand = transform
        spec = geometry_for_prop(pkg["props"][0], H=CHAR_H)
        if rest_gap is None and t < grasp_t:
            rest_gap = GROUND_Y - (by + 0.5 * (spec["bbox"][3]
                                               - spec["bbox"][1]))
        if t >= event["end_time"]:
            hand = joints["CHAR_MINH"]["hand_r"]
            attached_gap_max = max(
                attached_gap_max,
                math.hypot(bx - hand[0], by - hand[1]))
        ground_flags.append(
            tracker.ground_rest_allowed("prop_wallet", t))
        label = (f"A2 (iii) GROUND PICKUP  t={t:5.2f}s  {seg}  "
                 f"semantic=BEND_PICK  state={state}  "
                 f"ground_rest_allowed={ground_flags[-1]}")
        img, draw = base_frame(GROUND_Y, label)
        params = params_at(keyframes, t, blink_times=blinks)
        draw_character_v4(draw, char, expression=params,
                          view="profile", hand_grips={"r": "grip"})
        # ON_GROUND rests are visible: the wallet lies on the
        # ground until grasped, then follows the hand.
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

    report_chain = verify_chain(psm, samples, events,
                                ground_y=GROUND_Y)
    mp4 = encode_video(FRAMES, os.path.join(
        OUT, "proof_ground_pickup.mp4"))
    sheet = contact_sheet(sheet_paths, sheet_labels,
                          os.path.join(OUT, "proof_ground_pickup_sheet.png"))
    report = {
        "proof": "A2 (iii) Minh picks up the wallet from the ground",
        "sentences": SENTENCES,
        "cues": cues,
        "compiled_verbs": [e["action_type"] for e in events],
        "semantic_types": [e["semantic_action_type"] for e in events],
        "duration_s": round(total, 3),
        "frames": n_frames,
        "mp4": mp4,
        "sheet": sheet,
        "tracker_initial_location": tracker.initial_location(
            "prop_wallet"),
        "ground_rest_allowed_at_start": ground_flags[0],
        "ground_rest_allowed_at_end": ground_flags[-1],
        "wallet_rest_gap_to_ground_px": round(rest_gap, 1),
        "wallet_hand_gap_after_grasp_max_px": round(
            attached_gap_max, 2),
        "violations": report_chain["violations"],
        "teleports": report_chain["teleports"],
        "states": report_chain["states"],
        "staging": {"char_x": CHAR_X, "wallet_rest": list(WALLET_REST),
                    "wallet_size_px": [WALLET_LENGTH, WALLET_HEIGHT],
                    "palette": "STAGING ONLY"},
    }
    write_json(os.path.join(OUT, "measurements.json"), report)
    print(f"GROUND PICKUP: {total:.2f}s, {n_frames} frames -> {mp4}")
    print("cues:", cues, "| rest gap px:", round(rest_gap, 1),
          "| attached gap max px:", round(attached_gap_max, 2))
    print("violations:", report_chain["violations"],
          "| teleports:", report_chain["teleports"])


if __name__ == "__main__":
    main()
