"""F4 verification probe: point-light effect on the cave (torch)
and interior (lamp). Renders each background with and without its
point light, measures the warm pool near the source, saves frames
for reading by eye."""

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
           "round2/scene_richness_f4")
OUT.mkdir(parents=True, exist_ok=True)


def patch_mean(img, cx, cy, half=40):
    crop = img.crop((cx - half, cy - half, cx + half, cy + half))
    px = list(crop.getdata())
    n = len(px)
    return tuple(round(sum(p[ch] for p in px) / n, 1)
                 for ch in range(3))


def run(script_name, n_lines, want_scene, tag, probe_xy):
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
    cam = viewpoint_for_shot(
        shot.get("shot_type", "wide"), "eye_level",
        subject_pos=(0.0, 1.2, 0.0))
    print(f"{tag}: point_lights = {env_pkg.get('point_lights')}")
    lit = env2.render_environment(env_pkg, cam, (1920, 1080),
                                  draw_layers=("BG", "MG"))
    dark_pkg = dict(env_pkg, point_lights=[])
    dark = env2.render_environment(dark_pkg, cam, (1920, 1080),
                                   draw_layers=("BG", "MG"))
    lit.save(OUT / f"{tag}_lit.png")
    dark.save(OUT / f"{tag}_nolight.png")
    for label, (cx, cy) in probe_xy.items():
        print(f"  {label} {cx},{cy}: lit={patch_mean(lit, cx, cy)} "
              f"nolight={patch_mean(dark, cx, cy)}")


# Cave: probe the back wall just right of the flame (flame projects
# near x=775,y=355 in the F3 frame) and a far corner (control).
run("zeus_ep01_fall_of_cronus.studio.md", 40, 3, "cave",
    {"near_flame": (900, 400), "far_corner": (1700, 200)})
# Interior: probe the wall left of the lamp shade (lamp at x~490 in
# the F3 frame) and the far right wall (control).
run("hitler_ep01_munich_1914.studio.md", 9, 3, "interior",
    {"near_lamp": (400, 350), "far_wall": (1500, 250)})
print("done")
