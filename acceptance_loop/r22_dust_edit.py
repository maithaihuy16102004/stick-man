"""Round 22 item 7: dust tail lasts ~18 frames, not ~10.

The impact search gate (0 <= age < 10) capped the dust life a
second time on top of its own fade. Widen the gate to the dust
lifetime: glow (<8), ring (<3) and star (<2) self-gate, so only
the dust gains frames. The fade turns tail-heavy and the
expansion slows so the tail lingers instead of racing away.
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
      '# Round 22: reaction face-size floor (delivered pixels). A\n',
      '# Round 22: dust-tail lifetime (frames). The impact search\n'
      '# gate runs to this age; glow/ring/star self-gate earlier,\n'
      '# so only the dust puff gains the extra frames.\n'
      '_DUST_LIFETIME = 18.0\n\n'
      '# Round 22: reaction face-size floor (delivered pixels). A\n')
_edit(pr,
      '            _age_f = None\n'
      '            for (_mt, _mkind, _mpt, _mnm) in _impact_moments:\n'
      '                _a = (_now - _mt) * FPS\n'
      '                if not 0 <= _a < 10:\n'
      '                    continue\n',
      '            _age_f = None\n'
      '            for (_mt, _mkind, _mpt, _mnm) in _impact_moments:\n'
      '                _a = (_now - _mt) * FPS\n'
      '                if not 0 <= _a < _DUST_LIFETIME:\n'
      '                    continue\n')
_edit(pr,
      '                # Dust: five dots fanning out and down from the\n'
      '                # contact, expanding and fading over 10 frames.\n'
      '                _dust_a = int(150 * (1.0 - _age_f / 10.0))\n'
      '                if _dust_a > 0:\n'
      '                    for _ang in (20.0, 60.0, 90.0, 120.0, 160.0):\n'
      '                        _rad = math.radians(_ang)\n'
      '                        _dist = 16.0 + 7.0 * _age_f\n',
      '                # Dust: five dots fanning out and down from the\n'
      '                # contact, expanding and fading over the dust\n'
      '                # lifetime (Round 22: tail-heavy fade, slower\n'
      '                # expansion -- the tail lingers).\n'
      '                _dust_a = int(150 * max(\n'
      '                    0.0, 1.0 - _age_f / _DUST_LIFETIME) ** 1.5)\n'
      '                if _dust_a > 0:\n'
      '                    for _ang in (20.0, 60.0, 90.0, 120.0, 160.0):\n'
      '                        _rad = math.radians(_ang)\n'
      '                        _dist = 16.0 + 5.0 * _age_f\n')
_edit(pr,
      '                        _dr = 5.0 + 1.6 * _age_f\n',
      '                        _dr = 5.0 + 1.2 * _age_f\n')
print("dust edits applied")
