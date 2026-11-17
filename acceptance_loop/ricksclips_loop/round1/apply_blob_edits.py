"""RicksClips loop round 1: kind-driven blob structure. Exact-match discipline."""
import py_compile
import sys

BASE = "/home/hatch/workspace/agent/"
PATH = BASE + "ai_clip_studio/environment_v2.py"

OLD = '''def _draw_blob(img, draw, el, camera, rig, width, height):
    x, y, scale, vis = camera.project(el["center"], width, height)
    if not vis:
        return
    rx = el["size"][0] / 2 * scale
    ry = el["size"][1] / 2 * scale
    if rx < 1 or ry < 1:
        return
    colour = shade_with_points(el["color"], rig, el["center"],
                               (0.0, 0.0, 1.0))
    outline = tuple(int(c * 0.6) for c in colour)
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], fill=colour,
                 outline=outline)
'''

NEW = '''# Blob structure (RicksClips loop round 1): one flat ellipse reads
# as a sticker -- the ENV-BLOB defect (flat magenta shrub, flat blue
# domes, flat grey clouds). Foliage, domes and clouds carry internal
# structure driven ONLY by the element kind, so every archetype
# benefits and no per-scene code is involved. Footprints too small
# for structure to read keep the plain ellipse.
_BLOB_FOLIAGE_KINDS = frozenset(
    ("canopy", "bush", "undergrowth", "hedgerow", "flowering_shrub"))
_BLOB_CLOUD_KINDS = frozenset(("cloud", "smoke", "steam"))
_BLOB_MIN_STRUCTURE_RX = 14.0


def _stable_seed(text: str) -> int:
    """A deterministic seed from an element id (``hash`` is salted
    per process and must never drive pixels)."""
    seed = 7
    for ch in text:
        seed = (seed * 31 + ord(ch)) & 0xFFFFFFFF
    return seed


def _scale_color(color, factor):
    return tuple(max(0, min(255, int(round(c * factor))))
                 for c in color[:3])


def _draw_foliage_blob(draw, x, y, rx, ry, colour, outline, rng):
    """A leafy mass: base ellipse + seeded light/shadow lobes.

    Lobe offsets and radii are bounded so every lobe stays inside
    the base silhouette (|dx| + lr <= 0.93 rx, |dy| + lr <= 0.85 ry).
    """
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], fill=colour)
    light = _scale_color(colour, 1.18)
    dark = _scale_color(colour, 0.82)
    lobes = 5 if rx >= 40 else 3
    for i in range(lobes):
        dx = rng.uniform(-0.38, 0.38) * rx
        dy = rng.uniform(-0.30, 0.30) * ry
        lrx = rng.uniform(0.42, 0.55) * rx
        lry = rng.uniform(0.42, 0.55) * ry
        tone = light if i % 2 == 0 else dark
        draw.ellipse([x + dx - lrx, y + dy - lry,
                      x + dx + lrx, y + dy + lry], fill=tone)
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], outline=outline)


def _draw_dome_blob(draw, x, y, rx, ry, colour, outline):
    """A dome: base ellipse + a sunlit upper-left cap.

    The highlight ellipse is sized and placed to stay inside the
    base silhouette (worst corner norm 0.75 < 1).
    """
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], fill=colour)
    hx, hy = x - 0.26 * rx, y - 0.32 * ry
    hrx, hry = 0.38 * rx, 0.26 * ry
    draw.ellipse([hx - hrx, hy - hry, hx + hrx, hy + hry],
                 fill=_scale_color(colour, 1.28))
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], outline=outline)


def _draw_cloud_blob(draw, x, y, rx, ry, colour, outline):
    """A puffy cloud: base ellipse + light puffs + a shaded base.

    The fixed puff layout keeps every cloud in one package
    coherent; puff extents stay inside the base silhouette
    (worst corner norm 0.97 < 1).
    """
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], fill=colour)
    light = _scale_color(colour, 1.12)
    for fx, fy, pr in ((-0.52, 0.08, 0.46), (-0.18, -0.18, 0.58),
                       (0.18, -0.22, 0.62), (0.52, 0.02, 0.44)):
        px, py = x + fx * rx, y + fy * ry
        draw.ellipse([px - pr * rx, py - pr * ry,
                      px + pr * rx, py + pr * ry], fill=light)
    draw.ellipse([x - 0.62 * rx, y + 0.42 * ry,
                  x + 0.62 * rx, y + 0.72 * ry],
                 fill=_scale_color(colour, 0.85))
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], outline=outline)


def _draw_blob(img, draw, el, camera, rig, width, height):
    x, y, scale, vis = camera.project(el["center"], width, height)
    if not vis:
        return
    rx = el["size"][0] / 2 * scale
    ry = el["size"][1] / 2 * scale
    if rx < 1 or ry < 1:
        return
    colour = shade_with_points(el["color"], rig, el["center"],
                               (0.0, 0.0, 1.0))
    outline = tuple(int(c * 0.6) for c in colour)
    kind = el.get("kind", "")
    if rx < _BLOB_MIN_STRUCTURE_RX or (
            kind not in _BLOB_FOLIAGE_KINDS
            and kind not in _BLOB_CLOUD_KINDS and kind != "dome"):
        draw.ellipse([x - rx, y - ry, x + rx, y + ry], fill=colour,
                     outline=outline)
        return
    if kind in _BLOB_FOLIAGE_KINDS:
        rng = random.Random(_stable_seed(str(el.get("id", ""))))
        _draw_foliage_blob(draw, x, y, rx, ry, colour, outline, rng)
    elif kind == "dome":
        _draw_dome_blob(draw, x, y, rx, ry, colour, outline)
    else:
        _draw_cloud_blob(draw, x, y, rx, ry, colour, outline)
'''


def main():
    text = open(PATH, encoding="utf-8").read()
    n = text.count(OLD)
    if n != 1:
        print(f"ABORT: match count {n}")
        sys.exit(1)
    open(PATH, "w", encoding="utf-8").write(text.replace(OLD, NEW))
    py_compile.compile(PATH, doraise=True)
    print("OK environment_v2.py blob structure")


if __name__ == "__main__":
    main()
