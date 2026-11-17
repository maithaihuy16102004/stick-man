"""R19 animation gap 2: front-view lean.

The rig's x-axis is the SAGITTAL plane: a forward lean shifts
the shoulder/head sideways by sin(lean) * torso. In profile
that reads as a forward lean; in front view -- where the
character faces the camera -- the whole upper body slid
sideways while the hips stayed put. In front view the lean
must read through the vertical axis instead: the head drops
and the torso compresses (the y values already carry the
cos(lean) foreshortening). Drawn-space only, the _squash
precedent: J is untouched, the head keeps its lateral sway,
and profile / three-quarter / back drawings are unchanged.
Assert-guarded.
"""
from pathlib import Path

AGENT = Path("/home/hatch/workspace/agent")


def edit(path, old, new):
    p = AGENT / path
    text = p.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path, text.count(old), old[:70])
    p.write_text(text.replace(old, new), encoding="utf-8")
    print("edited", path)


edit(
    "ai_clip_studio/animation/character_art.py",
    '''    J = char.joints()
    f = J["facing"]
    hip = J["hip"]
    shoulder = J["shoulder"]
    head = J["head"]
    limb_w = limb_width(char)''',
    '''    J = char.joints()
    f = J["facing"]
    hip = J["hip"]
    shoulder = J["shoulder"]
    head = J["head"]
    # Round 19 (front-view lean): the rig's x-axis is the
    # sagittal plane, so in front view a forward lean must
    # not slide the upper body sideways -- the head drops
    # and the torso compresses vertically (the y values
    # already carry the cos(lean) foreshortening). The head
    # keeps its lateral sway. Drawn-space only (the _squash
    # precedent): J is untouched, and the other views keep
    # the exact previous drawing.
    if view == "front":
        shoulder = (hip[0], shoulder[1])
        head = (hip[0] + float(
            char.pose.get("head_sway_x", 0.0) or 0.0), head[1])
    limb_w = limb_width(char)''',
)
print("ALL EDITS APPLIED")
