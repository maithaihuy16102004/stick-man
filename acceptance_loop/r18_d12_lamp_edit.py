"""R18 D12 follow-up: in kitchens the floor lamp moves clear of
the stove sightline (at x -2.5 it projected exactly onto the
stove from subject-framed cameras, hiding the flue pipe and
kettle). Assert-guarded.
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

edit(
    P,
    '''    # Floor lamp.
    elements.append(_el("room_lamp_pole", "lamp_post", "MG", "box",
                        (-2.5, 0.85, -2.0), (0.08, 1.7, 0.08),''',
    '''    # R17-D12 gate, hoisted: the lamp placement below depends
    # on whether this room is a kitchen.
    has_kitchen = any(w in trait_text for w in (
        "bếp", "kitchen", "stove"))
    # Floor lamp. Round 18 (D12): in kitchens it stands beside
    # the table (x -0.5) instead of x -2.5, where it projected
    # exactly onto the stove from subject-framed cameras and
    # hid the flue pipe and kettle.
    _lamp_x = -0.5 if has_kitchen else -2.5
    elements.append(_el("room_lamp_pole", "lamp_post", "MG", "box",
                        (_lamp_x, 0.85, -2.0), (0.08, 1.7, 0.08),''',
)
edit(
    P,
    '''    elements.append(_el("room_lamp_shade", "lamp_shade", "MG", "box",
                        (-2.5, 1.85, -2.0), (0.4, 0.3, 0.4),''',
    '''    elements.append(_el("room_lamp_shade", "lamp_shade", "MG", "box",
                        (_lamp_x, 1.85, -2.0), (0.4, 0.3, 0.4),''',
)
edit(
    P,
    '''    has_kitchen = any(w in trait_text for w in (
        "bếp", "kitchen", "stove"))
    has_pots = any(w in trait_text for w in (
        "nồi", "niêu", "chảo", "pot", "pan"))''',
    '''    has_pots = any(w in trait_text for w in (
        "nồi", "niêu", "chảo", "pot", "pan"))''',
)
print("ALL EDITS APPLIED")
