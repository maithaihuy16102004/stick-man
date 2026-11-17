"""F1 A/B probe: texture-gate threshold vs detail/noise/cost.

Renders the BG+MG background of the first shot of every scene
(Zeus + Ep1) at MIN_FACE_PX = 40 (production), 24, 16 and counts
textured/small/unmapped faces + render time at each threshold.
Frames are READ by eye: does the lower gate add readable surface
detail, or noise? Does a wide shot get muddy?
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio import environment_v2 as env2  # noqa: E402
from ai_clip_studio import paint_textures as pt  # noqa: E402
from ai_clip_studio.camera_planner import viewpoint_for_shot  # noqa: E402
from ai_clip_studio.product_renderer import (  # noqa: E402
    build_scene_ex_with_package, plan_shots)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402

EXAMPLES = Path("/home/hatch/workspace/agent/examples")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/"
           "round2/texture_gate_ab")
OUT.mkdir(parents=True, exist_ok=True)


def first_shots(script_name, n_lines):
    text = (EXAMPLES / script_name).read_text(encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0}
                  for i in range(n_lines)])
    seen = set()
    out = []
    for shot in shots:
        scene = shot.get("scene_id") or shot.get("scene")
        if scene in seen:
            continue
        seen.add(scene)
        out.append(shot)
    return out


def render_one(shot, threshold):
    (boxes, _st, _sb, rainy, _gc, env_pkg, is_map) = \
        build_scene_ex_with_package(
            shot.get("location_keyword", "street"),
            shot.get("setting", ""),
            shot.get("mood", "warm"),
            shot.get("time_of_day", "day"),
            location_data=shot.get("v1_location"),
            location_text=shot.get("location_text", ""))
    if is_map or env_pkg is None:
        return None, None, None
    cam = viewpoint_for_shot(
        shot.get("shot_type", "wide"), "eye_level",
        subject_pos=(0.0, 1.2, 0.0))
    buckets = {"textured": 0, "small": 0, "unmapped": 0}
    orig = env2._face_texture

    def counting(el, normal, pts, wm, hm):
        res = orig(el, normal, pts, wm, hm)
        if res is not None:
            buckets["textured"] += 1
        else:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if (max(xs) - min(xs) < env2.MIN_FACE_PX
                    or max(ys) - min(ys) < env2.MIN_FACE_PX):
                buckets["small"] += 1
            else:
                buckets["unmapped"] += 1
        return res

    env2.MIN_FACE_PX = threshold
    env2._face_texture = counting
    before = len(pt._TEXTURE_CACHE)
    t0 = time.monotonic()
    try:
        img = env2.render_environment(
            env_pkg, cam, (1920, 1080), draw_layers=("BG", "MG"))
    finally:
        env2._face_texture = orig
        env2.MIN_FACE_PX = 40
    dt = time.monotonic() - t0
    return env_pkg.get("archetype"), buckets, (img, dt,
                                               len(pt._TEXTURE_CACHE) - before)


for script, n in [("zeus_ep01_fall_of_cronus.studio.md", 40),
                  ("hitler_ep01_munich_1914.studio.md", 9)]:
    for shot in first_shots(script, n):
        tag = f"{script[:4]}_{shot.get('scene_id') or shot.get('scene')}"
        for threshold in (40, 24, 16):
            arch, buckets, res = render_one(shot, threshold)
            if arch is None:
                print(f"{tag}: MAP/legacy path, skipped")
                break
            img, dt, new_tex = res
            img.save(OUT / f"{tag}_{arch}_t{threshold}.png")
            print(f"{tag} arch={arch} t={threshold}: faces={buckets} "
                  f"time={dt:.2f}s new_textures={new_tex}")
print("done")
