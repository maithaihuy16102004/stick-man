"""RicksClips loop round 1: atmospheric perspective + FG blur.
Exact-match discipline."""
import py_compile
import sys

BASE = "/home/hatch/workspace/agent/"

EDITS = [
    ("ai_clip_studio/environment_v2.py",
     '''def render_environment(pkg: dict, camera, size=(1920, 1080),
                       draw_layers=("BG", "MG", "FG"), transparent=False,
                       textures=True, exclude_ids=None,
                       energy_glow=None, spark_frame: int = 0,
                       scoped_state=None, rain_frame: int = 0
                       ) -> Image.Image:''',
     '''# Atmospheric perspective (RicksClips loop round 1): distant
# elements tint toward the horizon sky colour. Absolute camera-depth
# anchors: nothing within 10 units hazes (interiors stay crisp),
# the full 0.40 mix applies at 30 units and beyond. The tint is
# applied to the element colour before dispatch, so flat fills and
# procedural textures (both derived from el["color"]) haze together.
_HAZE_NEAR = 10.0
_HAZE_FAR = 30.0
_HAZE_MAX = 0.40


def _haze_factor(depth: float) -> float:
    if depth <= _HAZE_NEAR:
        return 0.0
    if depth >= _HAZE_FAR:
        return _HAZE_MAX
    return _HAZE_MAX * (depth - _HAZE_NEAR) / (_HAZE_FAR - _HAZE_NEAR)


def _haze_color(color, sky_bottom, factor):
    return tuple(int(round(c * (1.0 - factor) + s * factor))
                 for c, s in zip(color[:3], sky_bottom[:3]))


def render_environment(pkg: dict, camera, size=(1920, 1080),
                       draw_layers=("BG", "MG", "FG"), transparent=False,
                       textures=True, exclude_ids=None,
                       energy_glow=None, spark_frame: int = 0,
                       scoped_state=None, rain_frame: int = 0,
                       fg_blur_radius: float = 0.0
                       ) -> Image.Image:'''),
    ("ai_clip_studio/environment_v2.py",
     '''    foreground-occlusion layer). Shadows always cover every layer
    in the opaque pass, so foreground occluders' contact shadows
    stay under the characters, as in the Scene25D path.
''',
     '''    foreground-occlusion layer). Shadows always cover every layer
    in the opaque pass, so foreground occluders' contact shadows
    stay under the characters, as in the Scene25D path.

    ``fg_blur_radius`` (RicksClips loop round 1) softens the
    transparent (foreground-occlusion) pass with a Gaussian blur
    of that radius in pixels: near-camera content reads out of
    focus, the reference's depth cue. Default 0.0 (crisp, previous
    behaviour). Only the transparent pass blurs; the opaque pass
    never does.
'''),
    ("ai_clip_studio/environment_v2.py",
     '''            _draw_element(img, draw, el, camera, rig, width, height,
                          textures, spark_frame)
        return img''',
     '''            _draw_element(img, draw, el, camera, rig, width, height,
                          textures, spark_frame)
        if fg_blur_radius > 0:
            img = img.filter(ImageFilter.GaussianBlur(fg_blur_radius))
        return img'''),
    ("ai_clip_studio/environment_v2.py",
     '''    for el in sorted(elements, key=_depth, reverse=True):
        if el.get("layer") not in draw_layers:
            continue
        _draw_element(img, draw, el, camera, rig, width, height,
                      textures, spark_frame)''',
     '''    for el in sorted(elements, key=_depth, reverse=True):
        if el.get("layer") not in draw_layers:
            continue
        factor = _haze_factor(_depth(el))
        if factor > 0:
            # Haze the colour before dispatch: fills and textures
            # both derive from el["color"], so they haze together.
            # The package element is never mutated.
            el = dict(el, color=_haze_color(el["color"], sky_bottom,
                                            factor))
        _draw_element(img, draw, el, camera, rig, width, height,
                      textures, spark_frame)'''),
    ("ai_clip_studio/product_renderer.py",
     '''            _fg = render_environment(
                _env_fitted, shot_cam, (W, H), draw_layers=("FG",),
                transparent=True)''',
     '''            _fg = render_environment(
                _env_fitted, shot_cam, (W, H), draw_layers=("FG",),
                transparent=True,
                fg_blur_radius=6.0 * (W / 1920.0))'''),
]


def main():
    touched = set()
    for rel, old, new in EDITS:
        path = BASE + rel
        text = open(path, encoding="utf-8").read()
        n = text.count(old)
        if n != 1:
            print(f"ABORT: {rel}: match count {n} for {old[:60]!r}")
            sys.exit(1)
        open(path, "w", encoding="utf-8").write(text.replace(old, new))
        touched.add(path)
        print(f"OK {rel}")
    for path in sorted(touched):
        py_compile.compile(path, doraise=True)
    print("COMPILE_OK", len(touched), "files,", len(EDITS), "edits")


if __name__ == "__main__":
    main()
