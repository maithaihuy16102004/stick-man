"""F1+F2 verification probe: production backgrounds after the gate
change (24) and the rock/sand/whitewash painters. Saves one BG+MG
frame per scene + face buckets, for reading by eye."""

import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio import environment_v2 as env2  # noqa: E402
from ai_clip_studio.camera_planner import viewpoint_for_shot  # noqa: E402
from ai_clip_studio.product_renderer import (  # noqa: E402
    build_scene_ex_with_package, plan_shots)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402

EXAMPLES = Path("/home/hatch/workspace/agent/examples")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/"
           "round2/scene_richness_f1f2")
OUT.mkdir(parents=True, exist_ok=True)


def run(script_name, n_lines):
    text = (EXAMPLES / script_name).read_text(encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0}
                  for i in range(n_lines)])
    seen = set()
    for shot in shots:
        scene = shot.get("scene_id") or shot.get("scene")
        if scene in seen:
            continue
        seen.add(scene)
        (boxes, _st, _sb, rainy, _gc, env_pkg, is_map) = \
            build_scene_ex_with_package(
                shot.get("location_keyword", "street"),
                shot.get("setting", ""),
                shot.get("mood", "warm"),
                shot.get("time_of_day", "day"),
                location_data=shot.get("v1_location"),
                location_text=shot.get("location_text", ""))
        if is_map or env_pkg is None:
            print(f"{scene}: MAP/legacy, skipped")
            continue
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

        env2._face_texture = counting
        try:
            img = env2.render_environment(
                env_pkg, cam, (1920, 1080), draw_layers=("BG", "MG"))
        finally:
            env2._face_texture = orig
        tag = f"{script_name[:4]}_{scene}_{env_pkg.get('archetype')}"
        img.save(OUT / f"{tag}.png")
        print(f"{tag}: faces={buckets} gate={env2.MIN_FACE_PX}")


run("zeus_ep01_fall_of_cronus.studio.md", 40)
run("hitler_ep01_munich_1914.studio.md", 9)
print("done")
