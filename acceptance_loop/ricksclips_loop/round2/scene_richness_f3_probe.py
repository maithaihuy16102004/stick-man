"""F3 verification probe: interior + cave with the product-flow FG
treatment (frustum fit + blurred FG composite). Prints FG
validation (central standing box) and saves composited frames."""

import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from PIL import Image  # noqa: E402
from ai_clip_studio import environment_v2 as env2  # noqa: E402
from ai_clip_studio.camera_planner import viewpoint_for_shot  # noqa: E402
from ai_clip_studio.product_renderer import (  # noqa: E402
    build_scene_ex_with_package, plan_shots)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402

EXAMPLES = Path("/home/hatch/workspace/agent/examples")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/"
           "round2/scene_richness_f3")
OUT.mkdir(parents=True, exist_ok=True)


def run(script_name, n_lines, want_scene, tag):
    text = (EXAMPLES / script_name).read_text(encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0}
                  for i in range(n_lines)])
    shot = next(s for s in shots
                if (s.get("scene_id") or s.get("scene")) == want_scene)
    (_boxes, _st, _sb, rainy, _gc, env_pkg, is_map) = \
        build_scene_ex_with_package(
            shot.get("location_keyword", "street"),
            shot.get("setting", ""),
            shot.get("mood", "warm"),
            shot.get("time_of_day", "day"),
            location_data=shot.get("v1_location"),
            location_text=shot.get("location_text", ""))
    shot_cam = viewpoint_for_shot(
        shot.get("shot_type", "wide"), "eye_level",
        subject_pos=(0.0, 1.2, 0.0))
    # Production fits FG against the SHOT camera (round 2 fix).
    fitted = env2.fit_foreground_to_frustum(env_pkg, shot_cam,
                                            (1920, 1080))
    print(f"{tag}: fg_fit moved = "
          f"{fitted['provenance']['fg_fit']['moved']}")
    val = env2.validate_fg_composition(
        fitted, shot_cam, (1920, 1080),
        subject_boxes=[(700, 300, 1220, 900)])
    print(f"{tag}: FG validation ok={val['ok']} errors={val['errors']} "
          f"warnings={val['warnings']}")
    for el in val["elements"]:
        print(f"   {el}")
    bg = env2.render_environment(fitted, shot_cam, (1920, 1080),
                                 draw_layers=("BG", "MG"))
    fg = env2.render_environment(fitted, shot_cam, (1920, 1080),
                                 draw_layers=("FG",), transparent=True,
                                 fg_blur_radius=6.0)
    comp = bg.convert("RGBA")
    comp.alpha_composite(fg)
    comp.convert("RGB").save(OUT / f"{tag}.png")
    print(f"{tag}: saved")


run("hitler_ep01_munich_1914.studio.md", 9, 3, "interior_fg")
run("zeus_ep01_fall_of_cronus.studio.md", 40, 3, "cave_fg")
print("done")
