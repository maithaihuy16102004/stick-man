"""Test F proof (a): Cyclops working at the anvil, 3.33 s, 4 hammer
strike cycles. Driven by the real hammer_strike primitive; the
hammer is drawn from the engine grip geometry and the anvil is
staging geometry (environment art is Subagent B's area).

Outputs: testf_anvil.mp4, frames/, measurements.json, contact sheet.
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
)
from ai_clip_studio.animation.primitives import (
    hammer_grip_angle,
    hammer_head_position,
    hammer_strike,
    hammer_strike_times,
)
from ai_clip_studio.animation.rig import check_foot_contact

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
from testf_proof_common import draw_anvil, draw_hammer  # noqa: E402

OUT = os.path.join(HERE, "proof_anvil")
FRAMES = os.path.join(OUT, "frames")
GROUND_Y = 920.0
STRIKE = (850.0, 700.0)
# Frame-aligned strikes: 4 cycles of 20 frames (0.833 s); each
# strike lands exactly on a frame (12, 32, 52, 72), so rendered
# frames SHOW the contact instead of sampling around it.
DURATION = 80.0 / FPS
CYCLES = 4


def _cyclops():
    return make_character_from_data({
        "template": "male", "name": "cyclops", "height": 756,
        "body_variant": "massive", "eye_count": 1,
        "hair_style": "short", "moustache_style": "full",
        "hat": "none", "suit": "#5A4632",
    })


def main():
    os.makedirs(FRAMES, exist_ok=True)
    char = _cyclops()
    P.standing(char, 700, GROUND_Y, facing=1)
    fn = hammer_strike(char, STRIKE, DURATION, GROUND_Y, cycles=CYCLES)
    strike_times = hammer_strike_times(DURATION, CYCLES)

    # Exact-time contact: a second forward run through the strike
    # times themselves (they fall between frames).
    probe_char = _cyclops()
    P.standing(probe_char, 700, GROUND_Y, facing=1)
    probe_fn = hammer_strike(probe_char, STRIKE, DURATION, GROUND_Y,
                             cycles=CYCLES)
    probe_times = sorted(
        {fi / FPS for fi in range(int(DURATION * FPS) + 1)}
        | set(strike_times))
    exact_errors = {}
    for t in probe_times:
        probe_fn(t)
        if t in strike_times:
            joints = probe_char.joints()
            head = hammer_head_position(joints["hand_r"],
                                        joints["facing"],
                                        probe_char.H)
            exact_errors[round(t, 3)] = round(
                math.hypot(head[0] - STRIKE[0], head[1] - STRIKE[1]),
                3)

    n_frames = int(DURATION * FPS) + 1
    frame_errors = {}
    max_foot_move = 0.0
    first_feet = None
    foot_bad = 0
    sheet_want = [7 / FPS, 9 / FPS, 12 / FPS, 16 / FPS, 52 / FPS]
    sheet_paths, sheet_labels = [], []
    sheet_captured = set()
    for fi in range(n_frames):
        t = fi / FPS
        fn(t)
        joints = char.joints()
        # Cycle phase for the articulating grip angle.
        u_global = min(1.0, t / DURATION)
        cycle_u = u_global * CYCLES - min(
            CYCLES - 1, int(u_global * CYCLES))
        if first_feet is None:
            first_feet = (joints["foot_l"], joints["foot_r"])
        for foot, first in zip((joints["foot_l"], joints["foot_r"]),
                               first_feet):
            max_foot_move = max(
                max_foot_move,
                math.hypot(foot[0] - first[0], foot[1] - first[1]))
        if check_foot_contact(joints, GROUND_Y):
            foot_bad += 1
        head = hammer_head_position(joints["hand_r"], joints["facing"],
                                    char.H)
        nearest_strike = min(strike_times, key=lambda s: abs(s - t))
        if abs(t - nearest_strike) < 1.0 / FPS / 2 + 0.001:
            frame_errors[round(nearest_strike, 3)] = round(
                math.hypot(head[0] - STRIKE[0], head[1] - STRIKE[1]),
                3)
        label = f"TEST F (a) ANVIL  t={t:5.2f}s  strike@{nearest_strike:.2f}s"
        img, draw = base_frame(GROUND_Y, label)
        draw_anvil(draw, 780, 920, 700, GROUND_Y)
        draw_character_v4(draw, char, expression="neutral",
                          view="profile", hand_grips={"r": "grip"})
        draw_hammer(draw, joints["hand_r"], joints["facing"], char.H,
                    hammer_grip_angle(cycle_u))
        if abs(t - nearest_strike) < 1.0 / FPS / 2 + 0.001:
            draw.ellipse([STRIKE[0] - 12, STRIKE[1] - 12,
                          STRIKE[0] + 12, STRIKE[1] + 12],
                         outline=(200, 40, 40), width=3)
        path = os.path.join(FRAMES, f"{fi:04d}.png")
        img.save(path)
        for wi, st in enumerate(sheet_want):
            if (wi not in sheet_captured
                    and abs(t - st) < 1.0 / FPS / 2 + 0.001):
                sheet_captured.add(wi)
                sheet_paths.append(path)
                sheet_labels.append(f"t={t:.2f}s")

    mp4 = encode_video(FRAMES, os.path.join(OUT, "testf_anvil.mp4"))
    sheet = contact_sheet(sheet_paths, sheet_labels,
                          os.path.join(OUT, "testf_anvil_sheet.png"))
    report = {
        "proof": "Test F (a) Cyclops at anvil",
        "duration_s": DURATION,
        "frames": n_frames,
        "mp4": mp4,
        "sheet": sheet,
        "strike_times_s": [round(t, 3) for t in strike_times],
        "contact_error_exact_px": exact_errors,
        "contact_error_nearest_frame_px": frame_errors,
        "max_foot_displacement_px": round(max_foot_move, 3),
        "frames_with_bad_foot_contact": foot_bad,
        "strike_point": STRIKE,
        "character": {"height": 756, "body_variant": "massive",
                      "eye_count": 1, "head_ratio": 0.34},
    }
    write_json(os.path.join(OUT, "measurements.json"), report)
    print(f"ANVIL: {DURATION}s, {n_frames} frames -> {mp4}")
    print("exact contact errors px:", exact_errors)
    print("nearest-frame contact errors px:", frame_errors)
    print("max foot displacement px:", round(max_foot_move, 3))


if __name__ == "__main__":
    main()
