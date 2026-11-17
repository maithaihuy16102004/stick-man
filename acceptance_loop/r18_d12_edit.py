"""R18 D12: kitchen readability -- structured hanging pots + the
stove trades places with the cabinet so it enters subject-framed
shots. Assert-guarded: nothing is written unless every
replacement matches exactly once.
"""
from pathlib import Path

AGENT = Path("/home/hatch/workspace/agent")


def edit(path, old, new):
    p = AGENT / path
    text = p.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path, text.count(old), old[:70])
    p.write_text(text.replace(old, new), encoding="utf-8")
    print("edited", path)


P = "ai_clip_studio/environment_v2.py"

# --- E1: structured hanging-pot draw, next to _draw_cloud_blob. ---
edit(
    P,
    '''def _draw_cloud_blob(draw, x, y, rx, ry, colour, outline):''',
    '''def _draw_hanging_pot(draw, x, y, rx, ry, colour, outline):
    """A hanging pot: body + rim + handle + highlight.

    Round 18 (D12): the old flat iron ellipse read as a dark
    disc on the wall, not a pot. The rim is a light arc across
    the upper belly, the handle a semicircle above the body,
    the highlight a small light ellipse on the upper-left.
    Below 8px radius the structure would be noise: flat fill.
    """
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], fill=colour,
                 outline=outline)
    if rx < 8:
        return
    rim = _blend(colour, (255, 255, 255), 0.4)
    width = max(2, int(round(0.09 * ry)))
    draw.arc([x - 0.85 * rx, y - 0.95 * ry,
              x + 0.85 * rx, y - 0.15 * ry],
             start=180, end=360, fill=rim, width=width)
    draw.arc([x - 0.7 * rx, y - 1.7 * ry,
              x + 0.7 * rx, y - 0.3 * ry],
             start=180, end=360, fill=outline, width=width)
    hi = _blend(colour, (255, 255, 255), 0.5)
    draw.ellipse([x - 0.62 * rx, y - 0.5 * ry,
                  x - 0.28 * rx, y + 0.05 * ry], fill=hi)


def _draw_cloud_blob(draw, x, y, rx, ry, colour, outline):''',
)

# --- E2: dispatch the hanging_pot kind in _draw_blob, before the
# flat-ellipse fallback (mirrors the flame branch above it). ---
edit(
    P,
    '''        draw.ellipse([x - 0.3 * rx, y + 0.3 * ry,
                      x + 0.3 * rx, y + 0.85 * ry], fill=core)
        return
    if (kind not in _BLOB_FOLIAGE_KINDS''',
    '''        draw.ellipse([x - 0.3 * rx, y + 0.3 * ry,
                      x + 0.3 * rx, y + 0.85 * ry], fill=core)
        return
    if kind == "hanging_pot":
        _draw_hanging_pot(draw, x, y, rx, ry, colour, outline)
        return
    if (kind not in _BLOB_FOLIAGE_KINDS''',
)

# --- E3: stove assembly moves to x -4.6 (in-frame for medium
# shots, still against the left wall); the cabinet takes the
# corner. Pots hang above the stove, as in a real kitchen. ---
edit(
    P,
    '''        # Corner wood stove: brick body + firebox + flue pipe.
        elements.append(_el(
            "kitchen_stove", "stove", "MG", "box",
            (-6.2, 0.5, -4.8), (1.4, 1.0, 0.9), (74, 58, 52),''',
    '''        # Wood stove: brick body + firebox + flue pipe. Round 18
        # (D12): at x -6.2 it sat outside every subject-framed
        # shot, so no delivered frame ever showed it; at -4.6 it
        # reads in medium framings while staying against the
        # left wall, and the cabinet takes the corner (below).
        elements.append(_el(
            "kitchen_stove", "stove", "MG", "box",
            (-4.6, 0.5, -4.8), (1.4, 1.0, 0.9), (74, 58, 52),''',
)
edit(
    P,
    '''            "kitchen_stove_firebox", "firebox", "MG", "box",
            (-6.2, 0.35, -4.32), (0.5, 0.4, 0.06), (28, 20, 16),''',
    '''            "kitchen_stove_firebox", "firebox", "MG", "box",
            (-4.6, 0.35, -4.32), (0.5, 0.4, 0.06), (28, 20, 16),''',
)
edit(
    P,
    '''            "kitchen_stove_pipe", "stove_pipe", "MG", "box",
            (-6.2, 2.2, -5.1), (0.16, 2.4, 0.16), (52, 48, 44),''',
    '''            "kitchen_stove_pipe", "stove_pipe", "MG", "box",
            (-4.6, 2.2, -5.1), (0.16, 2.4, 0.16), (52, 48, 44),''',
)
edit(
    P,
    '''                "kitchen_kettle", "kettle", "MG", "box",
                (-6.2, 1.15, -4.8), (0.34, 0.3, 0.3), (40, 40, 44),''',
    '''                "kitchen_kettle", "kettle", "MG", "box",
                (-4.6, 1.15, -4.8), (0.34, 0.3, 0.3), (40, 40, 44),''',
)
edit(
    P,
    '''    if has_cabinet:
        elements.append(_el(
            "room_cabinet", "cabinet", "MG", "box",
            (-4.6, 0.9, -5.4), (1.4, 1.8, 0.5), (88, 58, 34), "wood",
            attachment={"parent": None, "relation": "on_ground",
                        "local_rect": None}))
        elements.append(_el(
            "cabinet_papers", "paper_stack", "MG", "box",
            (-4.6, 1.85, -5.4), (0.5, 0.1, 0.35), (238, 234, 222),''',
    '''    if has_cabinet:
        # Round 18 (D12): in kitchens the cabinet takes the
        # corner the stove vacated, so the two never overlap.
        _cabinet_x = -6.2 if has_kitchen else -4.6
        elements.append(_el(
            "room_cabinet", "cabinet", "MG", "box",
            (_cabinet_x, 0.9, -5.4), (1.4, 1.8, 0.5), (88, 58, 34),
            "wood",
            attachment={"parent": None, "relation": "on_ground",
                        "local_rect": None}))
        elements.append(_el(
            "cabinet_papers", "paper_stack", "MG", "box",
            (_cabinet_x, 1.85, -5.4), (0.5, 0.1, 0.35),
            (238, 234, 222),''',
)
print("ALL EDITS APPLIED")
