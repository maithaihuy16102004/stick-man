"""Round 22 item 6 (part 1): front-view arms follow the rig +
CHARACTER_VIEW shot key so a script can hold a front-facing shot.

The renderer already honours shot character_view (resolve_view
default); only the parser key was missing. The front-view arm
projection maps the rig's sagittal hand motion onto the frontal
plane per arm: height from the rig, forward extension as lateral
spread. Legs stay synthetic.
"""
from pathlib import Path

ROOT = Path("/home/hatch/workspace/agent")


def _edit(path, old, new, count=1):
    text = path.read_text()
    found = text.count(old)
    assert found == count, f"{path.name}: anchor {found}x, want {count}x"
    path.write_text(text.replace(old, new))


art = ROOT / "ai_clip_studio/animation/character_art.py"
_edit(art,
      '    # --- limbs: front view is symmetric, other views use the rig -------\n'
      '    if view == "front":\n'
      '        ground_y = hip[1] + char.u_leg + char.l_leg\n'
      '        limbs = {\n'
      '            "knee_l": (hip[0] - 0.045 * H, hip[1] + char.u_leg),\n'
      '            "foot_l": (hip[0] - 0.060 * H, ground_y),\n'
      '            "knee_r": (hip[0] + 0.045 * H, hip[1] + char.u_leg),\n'
      '            "foot_r": (hip[0] + 0.060 * H, ground_y),\n'
      '            "elbow_l": (shoulder[0] - 0.09 * H, shoulder[1] + char.u_arm),\n'
      '            "hand_l": (shoulder[0] - 0.11 * H, shoulder[1] + char.u_arm + char.l_arm),\n'
      '            "elbow_r": (shoulder[0] + 0.09 * H, shoulder[1] + char.u_arm),\n'
      '            "hand_r": (shoulder[0] + 0.11 * H, shoulder[1] + char.u_arm + char.l_arm),\n'
      '        }\n',
      '    # --- limbs: front view is symmetric, other views use the rig -------\n'
      '    if view == "front":\n'
      '        ground_y = hip[1] + char.u_leg + char.l_leg\n'
      '        # Round 22: front-view ARMS follow the rig. The fixed\n'
      '        # hanging arms ignored every gesture, so a wave facing\n'
      '        # front rendered as still arms. Each arm projects the\n'
      '        # rig\'s sagittal hand motion onto the frontal plane:\n'
      '        # the hand keeps its rig HEIGHT (a raised hand rises)\n'
      '        # and its forward extension becomes lateral SPREAD (a\n'
      '        # reach opens outward). Legs stay synthetic: the rig\'s\n'
      '        # sagittal leg swing has no frontal meaning for a\n'
      '        # standing figure. J is untouched; other views keep\n'
      '        # the exact previous drawing.\n'
      '        _sh_raw_x = J["shoulder"][0]\n'
      '\n'
      '        def _frontal_hand(_side, _jkey):\n'
      '            _jx, _jy = J[_jkey]\n'
      '            _ext = (_jx - _sh_raw_x) * f\n'
      '            _ext = max(0.0, min(0.28 * H, _ext))\n'
      '            return (shoulder[0] + _side * (0.11 * H + 0.5 * _ext),\n'
      '                    _jy)\n'
      '\n'
      '        def _frontal_elbow(_side, _hand):\n'
      '            return ((shoulder[0] + _hand[0]) / 2.0\n'
      '                    + _side * 0.02 * H,\n'
      '                    (shoulder[1] + _hand[1]) / 2.0)\n'
      '\n'
      '        _hand_l = _frontal_hand(-1.0, "hand_l")\n'
      '        _hand_r = _frontal_hand(1.0, "hand_r")\n'
      '        limbs = {\n'
      '            "knee_l": (hip[0] - 0.045 * H, hip[1] + char.u_leg),\n'
      '            "foot_l": (hip[0] - 0.060 * H, ground_y),\n'
      '            "knee_r": (hip[0] + 0.045 * H, hip[1] + char.u_leg),\n'
      '            "foot_r": (hip[0] + 0.060 * H, ground_y),\n'
      '            "elbow_l": _frontal_elbow(-1.0, _hand_l),\n'
      '            "hand_l": _hand_l,\n'
      '            "elbow_r": _frontal_elbow(1.0, _hand_r),\n'
      '            "hand_r": _hand_r,\n'
      '        }\n')

ps = ROOT / "ai_clip_studio/studio_script_v1.py"
_edit(ps,
      '    "CAMERA",\n'
      '    "CAMERA_MOVEMENT",\n'
      '    "SUBJECT",\n',
      '    "CAMERA",\n'
      '    "CAMERA_MOVEMENT",\n'
      '    "CHARACTER_VIEW",\n'
      '    "SUBJECT",\n')
print("front-view edits applied")
