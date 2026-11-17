"""Round 22 item 5: reaction face-size floor.

A reaction shot frames ALL names as subjects, so a wide group
pulls the crop back until the lead face is small (Loop 02 #22:
231px). When the fitted lead face is below the floor, refit with
the lead alone as the subject and the rest as others: safe_frame
rule 2 keeps each other fully in or fully out, so the reaction
belongs to the lead and the others may exit. The refit is used
only when it actually enlarges the lead face. Floor value: start
320px delivered face diameter; the tester calibrates it against
reference reaction frames (recorded in the design doc at
closeout, never a bare constant).
"""
from pathlib import Path

ROOT = Path("/home/hatch/workspace/agent")


def _edit(path, old, new, count=1):
    text = path.read_text()
    found = text.count(old)
    assert found == count, f"{path.name}: anchor {found}x, want {count}x"
    path.write_text(text.replace(old, new))


pr = ROOT / "ai_clip_studio/product_renderer.py"
_edit(pr,
      '    "medium_close_up": 1.6, "graphic_insert": 1.0,\n'
      '}\n',
      '    "medium_close_up": 1.6, "graphic_insert": 1.0,\n'
      '}\n\n'
      '# Round 22: reaction face-size floor (delivered pixels). A\n'
      '# reaction shot whose fitted lead face is smaller than this\n'
      '# refits with the lead alone as the subject (see the freeze\n'
      '# site). Starting value 320; the tester calibrates it\n'
      '# against reference reaction frames.\n'
      '_REACTION_FACE_FLOOR_PX = 320.0\n')
_edit(pr,
      '    _frozen = None\n'
      '    _crop_notes: list = []\n'
      '    if _anchor_subjects is not None:\n'
      '        (_safe_shot_a, _safe_focus_a, _crop_notes,\n'
      '         _frozen_crop_a) = _freeze_anchor(_anchor_subjects,\n'
      '                                          _anchor_others)\n'
      '        _frozen = (_safe_shot_a, _safe_focus_a, _frozen_crop_a)\n',
      '    _frozen = None\n'
      '    _crop_notes: list = []\n'
      '    _reaction_face_floor = None\n'
      '    if _anchor_subjects is not None:\n'
      '        (_safe_shot_a, _safe_focus_a, _crop_notes,\n'
      '         _frozen_crop_a) = _freeze_anchor(_anchor_subjects,\n'
      '                                          _anchor_others)\n'
      '        _frozen = (_safe_shot_a, _safe_focus_a, _frozen_crop_a)\n'
      '        # Round 22: reaction face-size floor. A wide group\n'
      '        # pulls the crop back until the lead face is small;\n'
      '        # refit with the lead alone (others become safe_frame\n'
      '        # others: fully in or fully out) and keep the refit\n'
      '        # only when it enlarges the lead face.\n'
      '        if (_anchor_st == "reaction" and _anchor_lead is not None\n'
      '                and len(names) > 1 and _anchor_lead in chars):\n'
      '            _lead_hr = float(getattr(chars[_anchor_lead],\n'
      '                                     "head_r", 0.0))\n'
      '            _face_px = (2.0 * _lead_hr\n'
      '                        * float(_frozen_crop_a["scale"]))\n'
      '            _reaction_face_floor = {\n'
      '                "lead": _anchor_lead,\n'
      '                "face_px_before": round(_face_px, 1),\n'
      '                "applied": False}\n'
      '            if 0.0 < _face_px < _REACTION_FACE_FLOOR_PX:\n'
      '                _lead_box = _walk_path_box(\n'
      '                    _standing_box(_anchor_lead, _head_kind),\n'
      '                    _anchor_lead)\n'
      '                _other_boxes = [_walk_path_box(\n'
      '                    _standing_box(n, _head_kind), n)\n'
      '                    for n in names if n != _anchor_lead]\n'
      '                (_safe_shot_b, _safe_focus_b, _notes_b,\n'
      '                 _frozen_crop_b) = _freeze_anchor(\n'
      '                     [_lead_box], _other_boxes)\n'
      '                _face_px_b = (2.0 * _lead_hr\n'
      '                              * float(_frozen_crop_b["scale"]))\n'
      '                if _face_px_b > _face_px:\n'
      '                    _frozen = (_safe_shot_b, _safe_focus_b,\n'
      '                               _frozen_crop_b)\n'
      '                    _crop_notes = _notes_b\n'
      '                    _reaction_face_floor.update({\n'
      '                        "applied": True,\n'
      '                        "face_px_after": round(_face_px_b, 1)})\n')
_edit(pr,
      '        "crop_notes": list(_crop_notes),\n',
      '        "crop_notes": list(_crop_notes),\n'
      '        "reaction_face_floor": _reaction_face_floor,\n')
print("face-floor edits applied")
