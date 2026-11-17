"""Round 22 item 3 (part 1): derive posture="stooped" from the
BODY_TYPE field and carry it through the adapter cast dict.

Only explicit bent-back markers stoop a character; age alone
never does. Mirrors _stature (same field, same word-boundary
matching). Vocabulary matches cinematic_contracts.py (upright |
stooped | military | regal); only stooped is derived today.
"""
from pathlib import Path

ROOT = Path("/home/hatch/workspace/agent")


def _edit(path, old, new, count=1):
    text = path.read_text()
    found = text.count(old)
    assert found == count, f"{path.name}: anchor {found}x, want {count}x"
    path.write_text(text.replace(old, new))


td = ROOT / "ai_clip_studio/trait_derivation.py"
_edit(td,
      'BODY_VARIANTS = ("slim", "standard", "sturdy")\n',
      'BODY_VARIANTS = ("slim", "standard", "sturdy")\n'
      'POSTURES = ("upright", "stooped")\n')
_edit(td,
      '    return 1.0\n\n\ndef _template(scan_text: str, gender: str, fields) -> str:\n',
      '    return 1.0\n\n\n_STOOPED_MARKERS = ("bent back", "stooped", "hunched", "hunchback",\n'
      '                       "còng", "gù", "khom lưng", "lưng khom",\n'
      '                       "lưng còng", "lưng gù")\n\n\n'
      'def _posture(body_type_text: str) -> str:\n'
      '    """Resting posture from the BODY_TYPE field only (R22).\n\n'
      '    Only explicit bent-back markers stoop a character; age\n'
      '    alone never does (an upright elder stays upright). The\n'
      '    field is ABOUT the body, so bare words are safe here --\n'
      '    the same rule _stature relies on.\n'
      '    """\n'
      '    text = _norm(body_type_text or "")\n'
      '    if _has_any_word(text, _STOOPED_MARKERS):\n'
      '        return "stooped"\n'
      '    return "upright"\n\n\n'
      'def _template(scan_text: str, gender: str, fields) -> str:\n')
_edit(td,
      '        "stature": _stature(_field_text(fields, "BODY_TYPE"), _tmpl),\n',
      '        "stature": _stature(_field_text(fields, "BODY_TYPE"), _tmpl),\n'
      '        "posture": _posture(_field_text(fields, "BODY_TYPE")),\n')
_edit(td,
      '        ("beard_style", BEARD_STYLES),\n    )\n',
      '        ("beard_style", BEARD_STYLES), ("posture", POSTURES),\n    )\n')

ad = ROOT / "ai_clip_studio/studio_script_v1_adapter.py"
_edit(ad,
      '            "stature": render_traits["stature"],\n',
      '            "stature": render_traits["stature"],\n'
      '            "posture": render_traits["posture"],\n')
print("stoop trait+adapter edits applied")
