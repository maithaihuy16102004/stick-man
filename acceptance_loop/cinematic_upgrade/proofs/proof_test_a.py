"""TEST A proof (directive): canonical walk 8-12 s -- start, stable
walk, stop, turn, walk back. Full-body, one continuous clip with a
hard cut only at the turn's expression change (cut-aligned).

Renders real frames with the existing character_art renderer, then
measures the sampled joints with locomotion.measure_locomotion and
the facing guards. Outputs: test_a.mp4, frames/, measurements.json,
contact sheet.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.expanduser("~/workspace/agent"))

from ai_clip_studio.animation import primitives as P
from ai_clip_studio.animation.locomotion import (
    check_facing_continuity,
    check_facing_vs_travel,
    duration_for_distance,
    footfall_times,
    measure_locomotion,
    plan_locomotion,
    state_at,
)
from ai_clip_studio.animation.rig import Stickman, check_bone_lengths
from ai_clip_studio.cinematic_contracts import LocomotionState
from ai_clip_studio.expression_library import (
    blink_times_for,
    params_at,
    validate_transitions,
)
from ai_clip_studio.cinematic_contracts import ExpressionTransition

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from proof_common import (  # noqa: E402
    FPS,
    base_frame,
    contact_sheet,
    draw_character,
    encode_video,
    write_json,
)

OUT = os.path.join(HERE, "test_a")
FRAMES = os.path.join(OUT, "frames")
GROUND_Y = 920.0
CHAR_H = 560.0


def main():
    os.makedirs(FRAMES, exist_ok=True)
    char = Stickman(height=560, hat="bowler", moustache_style="full",
                    name="walker")
    P.standing(char, 400, GROUND_Y, facing=1)

    walk1_dur = duration_for_distance(900, CHAR_H, "canonical")
    walk2_dur = duration_for_distance(600, CHAR_H, "canonical")

    # Locomotion plan (states the primitives realize; the walk's
    # anticipation/settle are START_WALK/STOP_WALK).
    plan = plan_locomotion([
        {"state": "IDLE", "duration": 1.0},
        {"state": "START_WALK", "duration": 0.2, "direction": 1},
        {"state": "WALK", "duration": walk1_dur - 0.45, "direction": 1},
        {"state": "STOP_WALK", "duration": 0.25},
        {"state": "IDLE", "duration": 0.8},
        {"state": "TURN", "duration": 0.35},
        {"state": "START_WALK", "duration": 0.2, "direction": -1},
        {"state": "WALK", "duration": walk2_dur - 0.45, "direction": -1},
        {"state": "STOP_WALK", "duration": 0.25},
        {"state": "IDLE", "duration": 0.5},
    ])
    total = plan[-1]["end"]
    turn_start = 1.0 + walk1_dur + 0.8

    segments = [
        (0.0, 1.0, P.idle(char, 1.0, GROUND_Y), "IDLE"),
        (1.0, 1.0 + walk1_dur,
         P.walk_to(char, 400, 1300, walk1_dur, GROUND_Y,
                   profile="canonical"), "WALK right"),
        (1.0 + walk1_dur, turn_start,
         P.idle(char, 0.8, GROUND_Y), "STOP / IDLE"),
        (turn_start, turn_start + 0.35,
         P.turn_to(char, -1, duration=0.35), "TURN"),
        (turn_start + 0.35, turn_start + 0.35 + walk2_dur,
         P.walk_to(char, 1300, 700, walk2_dur, GROUND_Y,
                   profile="canonical"), "WALK left"),
        (turn_start + 0.35 + walk2_dur, total,
         P.idle(char, 0.5, GROUND_Y), "IDLE"),
    ]

    # Expression: neutral -> thinking, aligned to the cut at the turn.
    transitions = [(turn_start, ExpressionTransition(
        from_state="neutral", to_state="thinking", align="cut"))]
    violations = validate_transitions(transitions, cut_times=[turn_start])
    keyframes = [(0.0, "neutral"), (turn_start, "thinking")]
    blinks = blink_times_for(total, seed=7)

    n_frames = int(total * FPS) + 1
    sampled = []
    sheet_times = [0.5, 1.5, 3.5, 1.0 + walk1_dur + 0.4,
                   turn_start + 0.17, turn_start + 1.0,
                   turn_start + 2.5, total - 0.25]
    sheet_paths, sheet_labels = [], []
    bone_violations = 0
    bone_checked = 0
    for fi in range(n_frames):
        t = fi / FPS
        for start, end, fn, _name in segments:
            if start <= t <= end:
                fn(t - start)
                seg_name = _name
                break
        else:
            seg_name = "IDLE"
        joints = dict(char.joints())
        joints["_t"] = t
        joints["_facing"] = char.pose.get("facing", 1)
        joints["_turn_u"] = char.pose.get("turn_u", 0.0)
        joints["_segment"] = seg_name
        sampled.append(joints)
        if fi % 12 == 0:
            bone_checked += 1
            bone_violations += len(check_bone_lengths(joints, char))
        state = state_at(plan, t)
        label = (f"TEST A  t={t:5.2f}s  {seg_name}  "
                 f"state={state.value if state else '?'}")
        img, draw = base_frame(GROUND_Y, label)
        params = params_at(keyframes, t, blink_times=blinks)
        draw_character(draw, char, expression=params)
        path = os.path.join(FRAMES, f"{fi:04d}.png")
        img.save(path)
        if any(abs(t - st) < 1.0 / FPS / 2 + 0.001 for st in sheet_times):
            sheet_paths.append(path)
            sheet_labels.append(f"t={t:.2f}s {seg_name}")

    # Measurements on the travel slices of both walks.
    def travel_slice(walk_start, walk_dur):
        return [f for f in sampled
                if walk_start + 0.2 <= f["_t"] <= walk_start + walk_dur - 0.25]
    m1 = measure_locomotion(travel_slice(1.0, walk1_dur), FPS, CHAR_H,
                            GROUND_Y)
    w2_start = turn_start + 0.35
    m2 = measure_locomotion(travel_slice(w2_start, walk2_dur), FPS, CHAR_H,
                            GROUND_Y)
    facing_bad = check_facing_continuity(sampled)
    travel_bad = check_facing_vs_travel(sampled)
    falls = footfall_times(sampled, FPS, GROUND_Y)

    mp4 = encode_video(FRAMES, os.path.join(OUT, "test_a.mp4"))
    sheet = contact_sheet(sheet_paths, sheet_labels,
                          os.path.join(OUT, "test_a_sheet.png"))
    report = {
        "test": "A canonical walk",
        "duration_s": round(total, 3),
        "frames": n_frames,
        "mp4": mp4,
        "sheet": sheet,
        "plan_states": [s["state"].value for s in plan],
        "expression_violations": violations,
        "blink_times": blinks,
        "walk_1": m1.as_dict(),
        "walk_2": m2.as_dict(),
        "facing_continuity_violations": facing_bad,
        "facing_vs_travel_violations": travel_bad,
        "footfalls": len(falls),
        "bone_length_violations": bone_violations,
        "bone_frames_checked": bone_checked,
    }
    write_json(os.path.join(OUT, "measurements.json"), report)
    print(f"TEST A: {total:.2f}s, {n_frames} frames -> {mp4}")
    print("walk1:", {k: round(v, 4) for k, v in m1.as_dict().items()})
    print("walk2:", {k: round(v, 4) for k, v in m2.as_dict().items()})
    print("facing violations:", facing_bad, travel_bad)
    print("expression violations:", violations)
    print("bone violations:", bone_violations, "/", bone_checked)


if __name__ == "__main__":
    main()
