"""Test F proof (c): Zeus reacts to the newly acquired power -- the
general "awe" expression interpolating from neutral, head tilting
back slightly, the bolt gripped throughout. Front view (the face
reads best uncompressed). The energy_glow record is shown as DATA
in the frame label (the lighting response is Subagent B's area).

Outputs: testf_reaction.mp4, frames/, measurements.json, sheet.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.expanduser("~/workspace/agent"))

from ai_clip_studio.animation import primitives as P
from ai_clip_studio.animation.character_art import (
    draw_character_v4,
    make_character_from_data,
)
from ai_clip_studio.expression_library import (
    blink_times_for,
    interpret_params,
    params_at,
    schedule_transitions,
    validate_transitions,
)
from ai_clip_studio.prop_system import PropStateMachine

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

OUT = os.path.join(HERE, "proof_reaction")
FRAMES = os.path.join(OUT, "frames")
GROUND_Y = 920.0
ZEUS_X = 960.0
DURATION = 2.5
REACT_START = 0.3
REACT_END = 1.5
BOLT_LENGTH = 180.0


def main():
    os.makedirs(FRAMES, exist_ok=True)
    zeus = make_character_from_data({
        "template": "male", "name": "zeus", "height": 560,
        "body_variant": "standard", "eye_count": 2,
        "hair_style": "short", "moustache_style": "none",
        "hat": "none", "suit": "#2E4A6B",
    })
    P.standing(zeus, ZEUS_X, GROUND_Y, facing=1)
    awe_params = interpret_params("awe")
    keyframes = [(0.0, "neutral"), (REACT_START, "neutral"),
                 (REACT_END, awe_params)]
    _kf, transitions, warnings = schedule_transitions(
        [(REACT_END, "neutral", "awe", "cut")],
        cut_times=(REACT_END,))
    violations = validate_transitions(transitions, cut_times=(REACT_END,))
    tilt_fn = P.head_tilt(zeus, REACT_END - REACT_START,
                          head_look=-0.15, torso_lean=-0.06)
    events = [
        {"action_id": "P0", "action_type": "PICK_UP",
         "actor_id": "CHAR_B", "prop_id": "prop_bolt",
         "start_time": -1.0, "end_time": 0.0,
         "required_pose": {"primitive": "pick_up",
                           "params": {"hand": "r"}},
         "contact_points": []},
    ]
    psm = PropStateMachine(
        [{"id": "prop_bolt", "kind": "bolt", "length_px": BOLT_LENGTH,
          "energy": {"color": (120, 180, 255), "radius_px": 260.0}}],
        events,
        staging={"prop_bolt": (ZEUS_X, GROUND_Y - 200.0)},
        ground_y=GROUND_Y)
    blinks = blink_times_for(DURATION, seed=5)
    n_frames = int(DURATION * FPS) + 1
    eye_h_series = []
    glow_series = []
    sheet_want = [0.0, REACT_START, 0.9, REACT_END, DURATION - 0.05]
    sheet_paths, sheet_labels = [], []
    sheet_captured = set()
    for fi in range(n_frames):
        t = fi / FPS
        if REACT_START <= t <= REACT_END:
            tilt_fn(t - REACT_START)
        joints = {"CHAR_B": dict(zeus.joints())}
        joints["CHAR_B"]["_H"] = float(zeus.H)
        transform = psm.transform_at("prop_bolt", t, joints)
        glow = psm.energy_glow_at("prop_bolt", t, joints)
        params = params_at(keyframes, t, blink_times=blinks)
        eye_h_series.append((round(t, 3), round(params["eye_h"], 3)))
        if glow is not None:
            glow_series.append((round(t, 3), round(glow["intensity"], 3)))
        bx, by, _ang, _state, _hand = transform
        glow_label = ("glow n/a" if glow is None else
                      f"glow I={glow['intensity']:.2f} "
                      f"r={glow['radius']:.0f}px")
        label = (f"TEST F (c) REACTION  t={t:5.2f}s  "
                 f"eye_h={params['eye_h']:.2f}  {glow_label}")
        img, draw = base_frame(GROUND_Y, label)
        draw_character_v4(draw, zeus, expression=params, view="front",
                          hand_grips={"r": "grip"})
        draw_bolt(draw, bx, by, angle_deg=0.0, length=BOLT_LENGTH)
        path = os.path.join(FRAMES, f"{fi:04d}.png")
        img.save(path)
        for wi, st in enumerate(sheet_want):
            if (wi not in sheet_captured
                    and abs(t - st) < 1.0 / FPS / 2 + 0.001):
                sheet_captured.add(wi)
                sheet_paths.append(path)
                sheet_labels.append(f"t={t:.2f}s")
    mp4 = encode_video(FRAMES, os.path.join(OUT, "testf_reaction.mp4"))
    sheet = contact_sheet(sheet_paths, sheet_labels,
                          os.path.join(OUT, "testf_reaction_sheet.png"))
    # Monotonic eye_h over the reaction window (blinks excluded by
    # sampling the envelope-free interpolation separately).
    clean_eye_hs = [params_at(keyframes, t)["eye_h"]
                    for t in (0.0, 0.6, 0.9, 1.2, REACT_END)]
    monotonic = all(a <= b + 1e-9
                    for a, b in zip(clean_eye_hs, clean_eye_hs[1:]))
    report = {
        "proof": "Test F (c) awe reaction",
        "duration_s": DURATION,
        "frames": n_frames,
        "mp4": mp4,
        "sheet": sheet,
        "awe_params": {k: round(v, 3) for k, v in awe_params.items()},
        "transition_violations": violations,
        "transition_warnings": warnings,
        "eye_h_monotonic": monotonic,
        "eye_h_start": eye_h_series[0][1],
        "eye_h_end": eye_h_series[-1][1],
        "eye_h_series": eye_h_series[::6],
        "glow_final_intensity": glow_series[-1][1] if glow_series else None,
        "blink_times": [round(b, 3) for b in blinks],
    }
    write_json(os.path.join(OUT, "measurements.json"), report)
    print(f"REACTION: {DURATION}s, {n_frames} frames -> {mp4}")
    print("eye_h:", eye_h_series[0][1], "->", eye_h_series[-1][1])
    print("transition violations:", violations, "monotonic:", monotonic)


if __name__ == "__main__":
    main()
