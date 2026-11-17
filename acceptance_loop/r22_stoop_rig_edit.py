"""Round 22 item 3 (part 2): resting stoop as a property of the
rig, applied at geometry time.

A pose-overlay stoop is unsafe: the probe (r22_stoop_probe.py)
showed most primitives do NOT write torso_lean/head_look
absolutely every frame (nod/look_at write one channel, sit_down
and carry_bag write neither, wave/shield/hammer blend from the
incoming pose), so an additive overlay runs away and a
base-tracking overlay double-counts during blend windows. The
rig bias has no state and no interaction with primitives: every
window, every primitive, the stoop is present exactly once, and
staging/dressing read the same stooped joints the draw uses.
"""
from pathlib import Path

ROOT = Path("/home/hatch/workspace/agent")


def _edit(path, old, new, count=1):
    text = path.read_text()
    found = text.count(old)
    assert found == count, f"{path.name}: anchor {found}x, want {count}x"
    path.write_text(text.replace(old, new))


rig = ROOT / "ai_clip_studio/animation/rig.py"
_edit(rig,
      '                 eye_count=2, ears="none", tail="none", horns="none",\n'
      '                 face_markings="none"):\n',
      '                 eye_count=2, ears="none", tail="none", horns="none",\n'
      '                 face_markings="none", lean_bias=0.0, look_bias=0.0):\n')
_edit(rig,
      '        self.H = height\n',
      '        self.H = height\n'
      '        # Resting-posture bias (R22 stoop): added to torso_lean\n'
      '        # / head_look in joints() only. The pose dict keeps\n'
      '        # exactly what primitives wrote; geometry carries the\n'
      '        # stoop, uniformly, with no per-frame state.\n'
      '        self.lean_bias = float(lean_bias)\n'
      '        self.look_bias = float(look_bias)\n')
_edit(rig,
      '        lean = p["torso_lean"]\n',
      '        lean = p["torso_lean"] + self.lean_bias\n'
      '        head_look = p["head_look"] + self.look_bias\n')
_edit(rig,
      '        head_x = (neck_x + math.sin(lean + p["head_look"]) * self.head_r * 0.6\n'
      '                  + p.get("head_sway_x", 0.0))\n'
      '        head_y = neck_y - math.cos(lean + p["head_look"]) * self.head_r * 0.6\n',
      '        head_x = (neck_x + math.sin(lean + head_look) * self.head_r * 0.6\n'
      '                  + p.get("head_sway_x", 0.0))\n'
      '        head_y = neck_y - math.cos(lean + head_look) * self.head_r * 0.6\n')

art = ROOT / "ai_clip_studio/animation/character_art.py"
_edit(art,
      '    "glasses", "cane", "costume", "gait",\n',
      '    "glasses", "cane", "costume", "gait", "lean_bias", "look_bias",\n')
_edit(art,
      '    pose = char.pose\n'
      '    return float(pose.get("torso_lean", 0.0)\n'
      '                 + pose.get("head_look", 0.0))\n',
      '    pose = char.pose\n'
      '    return float(pose.get("torso_lean", 0.0)\n'
      '                 + getattr(char, "lean_bias", 0.0)\n'
      '                 + pose.get("head_look", 0.0)\n'
      '                 + getattr(char, "look_bias", 0.0))\n')

pr = ROOT / "ai_clip_studio/product_renderer.py"
_edit(pr,
      'def map_character(char: dict, index: int, costume_override=None,\n',
      '# Round 22 stoop: the resting lean of a stooped character.\n'
      '# 0.16 = _POSTURE_LEAN["stooped"] (0.28) - ["upright"] (0.12)\n'
      '# in animation/locomotion.py; the look bias compensates it\n'
      '# exactly so the face keeps its orientation while the torso\n'
      '# leans (joints() adds lean_bias to the torso and look_bias\n'
      '# to the head, and the head angle is lean + head_look).\n'
      '_STOOP_LEAN_BIAS = 0.16\n'
      '_STOOP_LOOK_BIAS = -0.16\n\n\n'
      'def map_character(char: dict, index: int, costume_override=None,\n')
_edit(pr,
      '    body = char.get("body_variant") or "standard"\n',
      '    body = char.get("body_variant") or "standard"\n'
      '    # Round 22: a stooped resting posture rides on the rig as a\n'
      '    # geometry bias (see rig.py); upright characters are\n'
      '    # untouched and registry instances keep locked behaviour.\n'
      '    _stooped = char.get("posture") == "stooped"\n')
_edit(pr,
      '    if costume_override in VALID_GARMENTS:\n',
      '    if _stooped:\n'
      '        kwargs["lean_bias"] = _STOOP_LEAN_BIAS\n'
      '        kwargs["look_bias"] = _STOOP_LOOK_BIAS\n'
      '    if costume_override in VALID_GARMENTS:\n')
print("stoop rig edits applied")
