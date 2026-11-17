"""TEST B proof (directive): gait variants 12-15 s -- adult, elderly,
soldier, giant, ONE engine, parameters only. Four sequential shots
(hard cuts), each a full-body walk over the same 400 px path, except
the giant, whose path is 700 px so it takes a comparable number of
steps (2.5 vs 2.4-3.2); all measurements are in normalized
character-space units, which is what makes the variants comparable.

Renders real frames with the existing character_art renderer, then
measures each variant's travel slice. Outputs: test_b.mp4, frames/,
measurements.json, contact sheet.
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
    measure_locomotion,
)
from ai_clip_studio.animation.rig import Stickman
from ai_clip_studio.animation.silhouette import pairwise_report
from ai_clip_studio.expression_library import blink_times_for, params_at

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

OUT = os.path.join(HERE, "test_b")
FRAMES = os.path.join(OUT, "frames")

# (label, profile, char kwargs, path px, ground_y)
VARIANTS = [
    ("adult", "canonical",
     dict(height=560, hat="bowler", moustache_style="full",
          template="male", body_variant="standard", name="adult"),
     400, 920.0),
    ("elderly", "elderly",
     dict(height=560, hat="none", moustache_style="none",
          template="elderly", body_variant="slim", glasses=True,
          cane=True, hair_style="short", name="elderly"),
     400, 920.0),
    ("soldier", "soldier",
     dict(height=560, hat="none", moustache_style="toothbrush",
          template="male", body_variant="slim", costume="uniform",
          name="soldier"),
     400, 920.0),
    ("giant", "giant",
     dict(height=972, hat="none", moustache_style="full",
          template="male", body_variant="sturdy", name="giant"),
     700, 1000.0),
]


def main():
    os.makedirs(FRAMES, exist_ok=True)
    shots = []
    cursor = 0.0
    chars = {}
    for label, profile, kwargs, path_px, ground_y in VARIANTS:
        char = Stickman(**kwargs)
        chars[label] = char
        height = float(kwargs["height"])
        dur = duration_for_distance(path_px, height, profile)
        idle_dur = 0.4
        from_x = 760 - path_px / 2.0
        to_x = 760 + path_px / 2.0
        shots.append({
            "label": label, "profile": profile, "char": char,
            "ground_y": ground_y, "height": height,
            "idle": (cursor, cursor + idle_dur),
            "walk": (cursor + idle_dur, cursor + idle_dur + dur),
            "walk_dur": dur, "from_x": from_x, "to_x": to_x,
            "path_px": path_px,
        })
        cursor += idle_dur + dur
    total = cursor

    # Build the primitive closures (lazy capture: each segment's
    # first call sees the pose the previous segment left).
    for shot in shots:
        char = shot["char"]
        P.standing(char, shot["from_x"], shot["ground_y"], facing=1)
        shot["idle_fn"] = P.idle(char, 0.4, shot["ground_y"])
        shot["walk_fn"] = P.walk_to(
            char, shot["from_x"], shot["to_x"], shot["walk_dur"],
            shot["ground_y"], profile=shot["profile"])

    blinks = blink_times_for(total, seed=11)
    keyframes = [(0.0, "neutral")]
    n_frames = int(total * FPS) + 1
    sampled = {shot["label"]: [] for shot in shots}
    sheet_paths, sheet_labels = [], []
    for fi in range(n_frames):
        t = fi / FPS
        for shot in shots:
            idle_start, idle_end = shot["idle"]
            walk_start, walk_end = shot["walk"]
            if idle_start <= t < idle_end:
                shot["idle_fn"](t - idle_start)
                active, seg = shot, "IDLE"
                break
            if walk_start <= t <= walk_end:
                shot["walk_fn"](t - walk_start)
                active, seg = shot, "WALK"
                break
        else:
            active, seg = shots[-1], "IDLE"
        char = active["char"]
        joints = dict(char.joints())
        joints["_t"] = t
        joints["_facing"] = char.pose.get("facing", 1)
        joints["_turn_u"] = char.pose.get("turn_u", 0.0)
        sampled[active["label"]].append(joints)
        label = (f"TEST B  t={t:5.2f}s  {active['label']} "
                 f"({active['profile']})  {seg}")
        img, draw = base_frame(active["ground_y"], label)
        params = params_at(keyframes, t, blink_times=blinks)
        draw_character(draw, char, expression=params)
        path = os.path.join(FRAMES, f"{fi:04d}.png")
        img.save(path)
        # Two sheet frames per shot: mid-idle and mid-walk.
        walk_start, walk_end = active["walk"]
        mid_walk = (walk_start + walk_end) / 2.0
        if abs(t - mid_walk) < 1.0 / FPS / 2 + 0.001:
            sheet_paths.append(path)
            sheet_labels.append(f"{active['label']} t={t:.2f}s mid-walk")

    results = {}
    for shot in shots:
        label = shot["label"]
        walk_start, _ = shot["walk"]
        travel = [f for f in sampled[label]
                  if walk_start + 0.2 <= f["_t"]
                  <= walk_start + shot["walk_dur"] - 0.25]
        m = measure_locomotion(travel, FPS, shot["height"],
                               shot["ground_y"])
        results[label] = {
            "profile": shot["profile"],
            "path_px": shot["path_px"],
            "path_heights": round(shot["path_px"] / shot["height"], 3),
            "walk_duration_s": round(shot["walk_dur"], 3),
            "metrics": m.as_dict(),
            "facing_continuity_violations": check_facing_continuity(
                sampled[label]),
            "facing_vs_travel_violations": check_facing_vs_travel(
                sampled[label]),
        }
    silhouettes = pairwise_report(chars)

    mp4 = encode_video(FRAMES, os.path.join(OUT, "test_b.mp4"))
    sheet = contact_sheet(sheet_paths, sheet_labels,
                          os.path.join(OUT, "test_b_sheet.png"))
    report = {
        "test": "B gait variants",
        "duration_s": round(total, 3),
        "frames": n_frames,
        "mp4": mp4,
        "sheet": sheet,
        "variants": results,
        "silhouette_pairs": silhouettes,
    }
    write_json(os.path.join(OUT, "measurements.json"), report)
    print(f"TEST B: {total:.2f}s, {n_frames} frames -> {mp4}")
    for label, res in results.items():
        print(label, {k: round(v, 4) for k, v in res["metrics"].items()})
    for pair in silhouettes:
        print("silhouette", pair["a"], pair["b"],
              round(pair["distance"], 2), pair["distinguishable"])


if __name__ == "__main__":
    main()
