"""Scene-richness audit probe (round-2 system 6).

Per scene, first shot: archetype actually selected, element counts
by layer, FG presence, ground kind, point lights, and the texture
gate's effect at the production camera (faces textured vs gated
small vs unmapped material). Plus: do shots carry EXPRESSION fields?
"""

import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio import environment_v2 as env2  # noqa: E402
from ai_clip_studio.paint_textures import texture_for_material  # noqa: E402
from ai_clip_studio.product_renderer import (  # noqa: E402
    build_scene_ex_with_package, plan_shots)
from ai_clip_studio.studio_script_v1 import (  # noqa: E402
    parse_studio_script_v1)
from ai_clip_studio.studio_script_v1_adapter import (  # noqa: E402
    adapt_document)
from ai_clip_studio.camera_planner import viewpoint_for_shot  # noqa: E402

EXAMPLES = Path("/home/hatch/workspace/agent/examples")


def audit(script_name, n_lines):
    text = (EXAMPLES / script_name).read_text(encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0}
                  for i in range(n_lines)])
    print(f"=== {script_name}: {len(shots)} shots, "
          f"{len(package.get('scenes', []))} scenes ===")
    expr_shots = [s for s in shots if s.get("expression")]
    print(f"shots with 'expression' field: {len(expr_shots)}")
    expr_keys = set()
    for s in shots:
        for k in s:
            if "expr" in k.lower() or "face" in k.lower():
                expr_keys.add(k)
    print("expression/face-ish shot keys:", sorted(expr_keys) or "NONE")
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
            print(f"  {scene}: MAP-or-legacy path "
                  f"(is_map={is_map}, pkg={env_pkg is None})")
            continue
        layers = env_pkg.get("layers", {})
        counts = {k: len(v) for k, v in layers.items()}
        ground = env_pkg.get("ground", {})
        lights = env_pkg.get("point_lights", [])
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
            env2.render_environment(env_pkg, cam, (1920, 1080),
                                    draw_layers=("BG", "MG"))
        finally:
            env2._face_texture = orig
        print(f"  {scene}: arch={env_pkg.get('archetype')} "
              f"kw={shot.get('location_keyword')} "
              f"layers={counts} ground={ground.get('kind')} "
              f"lights={len(lights)} rainy={rainy} "
              f"faces={buckets}")


audit("zeus_ep01_fall_of_cronus.studio.md", 40)
audit("hitler_ep01_munich_1914.studio.md", 9)
