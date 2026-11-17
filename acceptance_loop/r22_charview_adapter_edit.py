"""Round 22 item 6 (part 2): carry CHARACTER_VIEW from the parsed
shot fields into shot_directives. The renderer normalizes it
downstream; absent/invalid degrades to the profile default.
"""
from pathlib import Path

ROOT = Path("/home/hatch/workspace/agent")


def _edit(path, old, new, count=1):
    text = path.read_text()
    found = text.count(old)
    assert found == count, f"{path.name}: anchor {found}x, want {count}x"
    path.write_text(text.replace(old, new))


ad = ROOT / "ai_clip_studio/studio_script_v1_adapter.py"
_edit(ad,
      'def _shot_line_ids(shot: dict, scene_lines: list[dict]) -> list[str]:\n',
      'def _shot_character_view(shot: dict):\n'
      '    """CHARACTER_VIEW verbatim (front / three_quarter /\n'
      '    profile / back); None when not declared. The renderer\n'
      '    normalizes it (_normalize_character_view) and an absent\n'
      '    or invalid value degrades to the profile default.\n'
      '    """\n'
      '    fields = shot.get("fields") \\\n'
      '        if isinstance(shot.get("fields"), dict) else {}\n'
      '    text = _field_text(fields, "CHARACTER_VIEW")\n'
      '    return text or None\n\n\n'
      'def _shot_line_ids(shot: dict, scene_lines: list[dict]) -> list[str]:\n')
_edit(ad,
      '                "location_override": sh.get("location_override"),\n'
      '                "trigger": sh.get("trigger") or None,\n'
      '            })\n',
      '                "location_override": sh.get("location_override"),\n'
      '                "trigger": sh.get("trigger") or None,\n'
      '                "character_view": _shot_character_view(sh),\n'
      '            })\n')
_edit(ad,
      '                "camera_movement_text": "",\n'
      '                "location_override": None,\n'
      '                "trigger": None,\n'
      '            })\n',
      '                "camera_movement_text": "",\n'
      '                "location_override": None,\n'
      '                "trigger": None,\n'
      '                "character_view": None,\n'
      '            })\n')
print("character_view adapter edits applied")
