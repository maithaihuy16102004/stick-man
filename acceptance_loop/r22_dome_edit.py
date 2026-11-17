"""Round 22 item 4: the Mediterranean dome reads as a roof dome,
not a floating teal oval (Loop 02 #12).

_draw_dome_blob draws a complete ellipse + highlight, which reads
as a balloon when the lower half shows against the sky. A roof
dome is the ellipse clipped at a base chord; the builder sets
extra["base_frac"] from the geometry it knows. Coal/boulder keep
the heap draw.
"""
from pathlib import Path

ROOT = Path("/home/hatch/workspace/agent")


def _edit(path, old, new, count=1):
    text = path.read_text()
    found = text.count(old)
    assert found == count, f"{path.name}: anchor {found}x, want {count}x"
    path.write_text(text.replace(old, new))


env = ROOT / "ai_clip_studio/environment_v2.py"

_edit(env,
      '    draw.ellipse([x - rx, y - ry, x + rx, y + ry], outline=outline)\n'
      '\n\n'
      'def _draw_hanging_pot(draw, x, y, rx, ry, colour, outline):\n',
      '    draw.ellipse([x - rx, y - ry, x + rx, y + ry], outline=outline)\n'
      '\n\n'
      'def _draw_roof_dome(draw, x, y, rx, ry, colour, outline,\n'
      '                    base_frac=0.0):\n'
      '    """A roof dome: the ellipse clipped at a base chord, never a\n'
      '    floating full oval (tester R22: the Mediterranean dome read\n'
      '    as a teal balloon in the night sky).\n'
      '\n'
      '    ``base_frac`` is how far below the centre line (in units of\n'
      '    ``ry``) the base chord sits: 0.0 clips at the centre (a\n'
      '    strict half-dome). The builder sets it from the geometry it\n'
      '    knows; the draw function never guesses a roofline. The\n'
      '    highlight cap stays in the upper half.\n'
      '    """\n'
      '    f = max(0.0, min(0.95, float(base_frac)))\n'
      '    alpha = math.degrees(math.asin(f))\n'
      '    start, end = 180.0 - alpha, 360.0 + alpha\n'
      '    draw.pieslice([x - rx, y - ry, x + rx, y + ry], start, end,\n'
      '                  fill=colour)\n'
      '    draw.arc([x - rx, y - ry, x + rx, y + ry], start, end,\n'
      '             fill=outline)\n'
      '    half = rx * math.sqrt(max(0.0, 1.0 - f * f))\n'
      '    chord_y = y + f * ry\n'
      '    draw.line([(x - half, chord_y), (x + half, chord_y)],\n'
      '              fill=outline)\n'
      '    hx, hy = x - 0.26 * rx, y - 0.32 * ry\n'
      '    hrx, hry = 0.38 * rx, 0.26 * ry\n'
      '    draw.ellipse([hx - hrx, hy - hry, hx + hrx, hy + hry],\n'
      '                 fill=_blend(colour, (255, 255, 255), 0.35))\n'
      '\n\n'
      'def _draw_hanging_pot(draw, x, y, rx, ry, colour, outline):\n')

_edit(env,
      '    elif kind in _BLOB_DOME_KINDS:\n'
      '        _draw_dome_blob(draw, x, y, rx, ry, colour, outline)\n',
      '    elif kind in _BLOB_DOME_KINDS:\n'
      '        if kind == "dome":\n'
      '            # Round 22: a roof dome is clipped at its base chord\n'
      '            # (extra["base_frac"], set by the builder); coal and\n'
      '            # boulder keep the heap draw.\n'
      '            _draw_roof_dome(\n'
      '                draw, x, y, rx, ry, colour, outline,\n'
      '                base_frac=float((el.get("extra") or {}).get(\n'
      '                    "base_frac", 0.0)))\n'
      '        else:\n'
      '            _draw_dome_blob(draw, x, y, rx, ry, colour, outline)\n')

_edit(env,
      '    # Blue dome on the tallest house.\n'
      '    elements.append(_el(\n'
      '        "dome", "dome", "BG", "blob", (3.6, 0.5 + 2.8 + 0.5, -11.2),\n'
      '        (1.6, 1.0, 1.6), (52, 98, 168), "painted",\n'
      '        attachment={"parent": "house3", "relation": "on_top",\n'
      '                    "local_rect": None}))\n',
      '    # Blue dome on the tallest house. Round 22: base_frac 0.68\n'
      '    # puts the dome\'s base chord at the roofline (roof top 3.46,\n'
      '    # dome centre 3.8, half-height 0.5) so it reads as a roof\n'
      '    # dome, not a floating oval.\n'
      '    elements.append(_el(\n'
      '        "dome", "dome", "BG", "blob", (3.6, 0.5 + 2.8 + 0.5, -11.2),\n'
      '        (1.6, 1.0, 1.6), (52, 98, 168), "painted",\n'
      '        attachment={"parent": "house3", "relation": "on_top",\n'
      '                    "local_rect": None},\n'
      '        extra={"base_frac": 0.68}))\n')
print("roof dome edits applied")
