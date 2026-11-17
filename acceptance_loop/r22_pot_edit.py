"""Round 22 item 2 (HELD — do not run until the combat full suite
has finished, so the suite result stays a clean read of the
combat-complete code): hanging-pot keep_visible flag.

1. environment_v2.py: the kitchen hanging pots carry
   extra={"keep_visible": True}.
2. product_renderer.py: _dressing_rects honours the flag —
   a flagged element bypasses the wall-trim skip and becomes
   protected dressing the loop keeps heads off.
"""
import sys
from pathlib import Path

ROOT = Path("/home/hatch/workspace/agent")


def _edit(path, old, new, count=1):
    text = path.read_text()
    found = text.count(old)
    assert found == count, f"{path.name}: anchor found {found}x, want {count}x"
    path.write_text(text.replace(old, new))


def main():
    env = ROOT / "ai_clip_studio/environment_v2.py"
    _edit(env,
          '        # Pots/pans hanging on the back wall: dark blobs between\n'
          '        # the windows, the picture and the pilasters (x -4.6 /\n'
          '        # -2.6 / +2.6, y 3.0 -- clear of every wall feature).\n',
          '        # Pots/pans hanging on the back wall: dark blobs between\n'
          '        # the windows, the picture and the pilasters (x -4.6 /\n'
          '        # -2.6 / +2.6, y 3.0 -- clear of every wall feature).\n'
          '        # Round 22: keep_visible so the dressing loop keeps\n'
          '        # heads off them (they hang on a trim wall).\n')
    _edit(env,
          '                                (px + 8.0 - 0.275) / 16.0,\n'
          '                                (4.5 - 3.0 - 0.275) / 4.5,\n'
          '                                (px + 8.0 + 0.275) / 16.0,\n'
          '                                (4.5 - 3.0 + 0.275) / 4.5)}))\n',
          '                                (px + 8.0 - 0.275) / 16.0,\n'
          '                                (4.5 - 3.0 - 0.275) / 4.5,\n'
          '                                (px + 8.0 + 0.275) / 16.0,\n'
          '                                (4.5 - 3.0 + 0.275) / 4.5)},\n'
          '                extra={"keep_visible": True}))\n')
    rend = ROOT / "ai_clip_studio/product_renderer.py"
    _edit(rend,
          '    pixels: {"id", "cx", "cy", "left", "right", "top",\n'
          '    "bottom"}. Skipped: other layers, sky kinds, wall trim\n'
          '    (self or any attachment ancestor), off-frame elements,\n',
          '    pixels: {"id", "cx", "cy", "left", "right", "top",\n'
          '    "bottom"}. Skipped: other layers, sky kinds, wall trim\n'
          '    (self or any attachment ancestor, unless the element\n'
          '    carries extra["keep_visible"]), off-frame elements,\n')
    _edit(rend,
          '        if _is_trim(el):\n'
          '            continue\n',
          '        # Round 22: builder-flagged dressing stays visible\n'
          '        # even though it hangs on a trim wall.\n'
          '        _keep = bool((el.get("extra") or {}).get("keep_visible"))\n'
          '        if _is_trim(el) and not _keep:\n'
          '            continue\n')
    print("r22 pot edits applied")


if __name__ == "__main__":
    main()
