"""R21 overlay completion (product_renderer): glow pulse + dust
puff at the strike, stronger speed lines.

Why: tester R20 -- the strike has a ring/star and ~1-frame
speed lines but no impact shake, dust puff, or glow pulse,
and the lines read weak. NO camera shake is added: the
camera stays FIXED within a shot (D2 rule; the wall-MAD
holds forbid it). The beat is an effect, not a camera move.

The ring/star drawing is byte-identical in behaviour (same
age windows, same geometry); the moment loop only widens
its search window so the glow (8f) and dust (10f) can share
the same most-recent strike. Speed lines keep their gate
(phase window + downward speed) and gain longer trails and
thicker strokes: the R21 probe showed they already fire on
f16-f18 (the "1 frame" reading was the tester's fixed burst
corridor vs the travelling hammer), so the fix is presence,
not gating.
"""
from pathlib import Path

p = Path("ai_clip_studio/product_renderer.py")
t = p.read_text()

old1 = '''            for _sm in _strike_moments:
                _age_f = (_now - _sm) * FPS
                if 0 <= _age_f < 3:
                    _rr = 12.0 + 11.0 * _age_f
                    d.ellipse([_sx - _rr, _sy - _rr * 0.62,
                               _sx + _rr, _sy + _rr * 0.62],
                              outline=(255, 250, 235), width=3)
                    if _age_f < 2:
                        _sl = 30.0 - 8.0 * _age_f
                        d.line([(_sx - _sl, _sy), (_sx + _sl, _sy)],
                               fill=(255, 250, 235), width=2)
                        d.line([(_sx, _sy - _sl), (_sx, _sy + _sl)],
                               fill=(255, 250, 235), width=2)
                    break'''
new1 = '''            # Round 21: one most-recent strike drives the
            # whole impact beat -- glow pulse (8f) + dust puff
            # (10f) + ring (3f) + star (2f). The ring/star
            # drawing below is unchanged; the wider search
            # window only adds the glow and dust. No camera
            # shake: the camera stays FIXED within the shot.
            _age_f = None
            for _sm in _strike_moments:
                _a = (_now - _sm) * FPS
                if 0 <= _a < 10:
                    _age_f = _a
                    break
            if _age_f is not None:
                _glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                _gd = ImageDraw.Draw(_glow)
                if _age_f < 8:
                    _fade = 1.0 - _age_f / 8.0
                    _grow = 1.0 + 0.08 * _age_f
                    for _gr, _ga in ((46, 24), (30, 42), (16, 66)):
                        _r = _gr * _grow
                        _gd.ellipse(
                            [_sx - _r, _sy - _r * 0.62,
                             _sx + _r, _sy + _r * 0.62],
                            fill=(255, 190, 110, int(_ga * _fade)))
                # Dust: five dots fanning out and down from the
                # contact, expanding and fading over 10 frames.
                _dust_a = int(105 * (1.0 - _age_f / 10.0))
                if _dust_a > 0:
                    for _ang in (20.0, 60.0, 90.0, 120.0, 160.0):
                        _rad = math.radians(_ang)
                        _dist = 12.0 + 5.5 * _age_f
                        _dx = _sx + math.cos(_rad) * _dist
                        _dy = (_sy + 8.0
                               + math.sin(_rad) * _dist * 0.55)
                        _dr = 3.5 + 1.2 * _age_f
                        _gd.ellipse(
                            [_dx - _dr * 1.6, _dy - _dr,
                             _dx + _dr * 1.6, _dy + _dr],
                            fill=(185, 168, 138, _dust_a // 2))
                        _gd.ellipse(
                            [_dx - _dr, _dy - _dr * 0.7,
                             _dx + _dr, _dy + _dr * 0.7],
                            fill=(185, 168, 138, _dust_a))
                img.paste(_glow, (0, 0), _glow)
                if _age_f < 3:
                    _rr = 12.0 + 11.0 * _age_f
                    d.ellipse([_sx - _rr, _sy - _rr * 0.62,
                               _sx + _rr, _sy + _rr * 0.62],
                              outline=(255, 250, 235), width=3)
                    if _age_f < 2:
                        _sl = 30.0 - 8.0 * _age_f
                        d.line([(_sx - _sl, _sy), (_sx + _sl, _sy)],
                               fill=(255, 250, 235), width=2)
                        d.line([(_sx, _sy - _sl), (_sx, _sy + _sl)],
                               fill=(255, 250, 235), width=2)'''
assert t.count(old1) == 1, t.count(old1)
t = t.replace(old1, new1)

old2 = '''                    for _off, _wd in ((-12.0, 2), (0.0, 3),
                                      (12.0, 2)):
                        _bx = _hammer_xy[0] + _px * _off
                        _by = _hammer_xy[1] + _py * _off
                        d.line([(_bx - _ux * _sp * 1.1,
                                 _by - _uy * _sp * 1.1),
                                (_bx - _ux * _sp * 0.4,
                                 _by - _uy * _sp * 0.4)],
                               fill=(255, 248, 230), width=_wd)'''
new2 = '''                    # Round 21: longer trails (1.2x speed
                    # span, was 0.7x) and thicker strokes -- the
                    # lines already fire on f16-f18; they must
                    # READ at full-frame distance.
                    for _off, _wd in ((-12.0, 3), (0.0, 4),
                                      (12.0, 3)):
                        _bx = _hammer_xy[0] + _px * _off
                        _by = _hammer_xy[1] + _py * _off
                        d.line([(_bx - _ux * _sp * 1.5,
                                 _by - _uy * _sp * 1.5),
                                (_bx - _ux * _sp * 0.3,
                                 _by - _uy * _sp * 0.3)],
                               fill=(255, 248, 230), width=_wd)'''
assert t.count(old2) == 1, t.count(old2)
t = t.replace(old2, new2)

p.write_text(t)
print("R21 overlay edits applied")
