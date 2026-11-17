"""R20-3b + 3c wiring (product_renderer): animated rising smoke
(flagged elements only) drawn per frame before the characters,
and the strike impact overlay -- an expanding ring at contact
plus speed lines trailing the hammer through the STRIKE phase.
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
    "ai_clip_studio/product_renderer.py",
    '''from .environment_v2 import (
    _DEBRIS_LIFETIME, _ENCLOSED_ARCHETYPES, _FLICKER_KINDS,
    _SPARK_BURST_LIFETIME,
    _draw_flames, _draw_sparks,''',
    '''from .environment_v2 import (
    _DEBRIS_LIFETIME, _ENCLOSED_ARCHETYPES, _FLICKER_KINDS,
    _SMOKE_KINDS, _SPARK_BURST_LIFETIME,
    _draw_flames, _draw_smoke, _draw_sparks,''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''from .animation.primitives import (
    HAMMER_CYCLE_STRIKE_U,''',
    '''from .animation.primitives import (
    HAMMER_CYCLE_HOLD_U, HAMMER_CYCLE_SEC, HAMMER_CYCLE_STRIKE_U,''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''        _animated_ids = [e["id"] for e in
                         _env_fitted.get("elements", [])
                         if isinstance(e, dict)
                         and (e.get("kind") == "sparks"
                              or e.get("geometry") == "sparks"
                              or e.get("kind") in _FLICKER_KINDS)]
        _flame_els = [e for e in _env_fitted.get("elements", [])
                      if isinstance(e, dict)
                      and e.get("kind") in _FLICKER_KINDS]''',
    '''        # Round 20: rising smoke (flagged ``rises`` by the
        # builder -- chimney/hearth smoke only; distant
        # artillery smoke and steam keep the static blob)
        # joins the animated set, drawn per frame by
        # _draw_smoke in _build_frame.
        _smoke_els = [e for e in _env_fitted.get("elements", [])
                      if isinstance(e, dict)
                      and e.get("kind") in _SMOKE_KINDS
                      and (e.get("extra") or {}).get("rises")]
        _animated_ids = [e["id"] for e in
                         _env_fitted.get("elements", [])
                         if isinstance(e, dict)
                         and (e.get("kind") == "sparks"
                              or e.get("geometry") == "sparks"
                              or e.get("kind") in _FLICKER_KINDS)]
        _animated_ids += [e["id"] for e in _smoke_els]
        _flame_els = [e for e in _env_fitted.get("elements", [])
                      if isinstance(e, dict)
                      and e.get("kind") in _FLICKER_KINDS]''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''        for _fel in _flame_els:
            _draw_flames(img, d, _fel, shot_cam, W, H, frame=fi)''',
    '''        for _fel in _flame_els:
            _draw_flames(img, d, _fel, shot_cam, W, H, frame=fi)
        # Round 20: rising smoke draws per frame on the
        # background copy, before the characters, like the
        # flames -- a character in front of the chimney
        # correctly occludes the plume.
        for _sel in _smoke_els:
            _draw_smoke(img, d, _sel, shot_cam, W, H, frame=fi)''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''    # Round-7 contact snaps (R5-A2): frames where the drawn hammer
    # head was extended to the anvil top at the contact instant.
    # Closure-appended by _build_frame; reported on the shot result.
    _contact_snaps: list[dict] = []''',
    '''    # Round-7 contact snaps (R5-A2): frames where the drawn hammer
    # head was extended to the anvil top at the contact instant.
    # Closure-appended by _build_frame; reported on the shot result.
    _contact_snaps: list[dict] = []
    # Round 20: previous frame's hammer screen position, for the
    # impact speed lines (the trail follows the hammer head's
    # own motion, never an invented path).
    _prev_hammer_xy: list = [None]''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''                _draw_prop(_d2, _wd["bx"], _wd["by"], kind="bag",
                           w=_wd["w"], h=_wd["h"])
        # Grip telemetry draws (sprint section 10): every prop draw''',
    '''                _draw_prop(_d2, _wd["bx"], _wd["by"], kind="bag",
                           w=_wd["w"], h=_wd["h"])
        # Round 20 (effects richness): the strike impact
        # overlay -- an expanding ring at the contact point for
        # 3 frames after each strike moment, plus speed lines
        # trailing the hammer through the STRIKE phase
        # ([HOLD_U, STRIKE_U] of the cycle). Both anchor on
        # real state only: the sparks element's projected
        # centre (no sparks element / off-camera -> nothing)
        # and the hammer's own drawn position (machine draw,
        # else the striker's hammer hand). The overlay draws
        # last, over the characters, like a comic impact beat.
        _sparks_xy = _reactive_anchors.get("sparks_xy")
        _now = _t0 + t
        if _sparks_xy is not None and _strike_moments:
            _sx, _sy = _sparks_xy
            for _sm in _strike_moments:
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
                    break
            _strike_window = (HAMMER_CYCLE_STRIKE_U
                              - HAMMER_CYCLE_HOLD_U) \\
                * HAMMER_CYCLE_SEC
            _in_strike = any(
                _sm - _strike_window <= _now < _sm
                for _sm in _strike_moments)
            _hammer_xy = None
            for (_pid, _dx, _dy, _dkind, _ou, _st, _tip) \\
                    in _machine_draws:
                if _dkind == "hammer":
                    _hammer_xy = (_dx, _dy)
                    break
            if _hammer_xy is None:
                for (_nm, _ss, _se) in _strike_spans:
                    if _ss <= _now <= _se and _nm in joints_now:
                        _hammer_xy = joints_now[_nm].get("hand_r")
                        break
            _prev = _prev_hammer_xy[0]
            if (_in_strike and _hammer_xy is not None
                    and _prev is not None):
                _vx = _hammer_xy[0] - _prev[0]
                _vy = _hammer_xy[1] - _prev[1]
                if _vy > 6.0 and (_vx * _vx + _vy * _vy) ** 0.5 > 8.0:
                    _sp = (_vx * _vx + _vy * _vy) ** 0.5
                    _ux, _uy = _vx / _sp, _vy / _sp
                    _px, _py = -_uy, _ux
                    for _off, _wd in ((-12.0, 2), (0.0, 3),
                                      (12.0, 2)):
                        _bx = _hammer_xy[0] + _px * _off
                        _by = _hammer_xy[1] + _py * _off
                        d.line([(_bx - _ux * _sp * 1.1,
                                 _by - _uy * _sp * 1.1),
                                (_bx - _ux * _sp * 0.4,
                                 _by - _uy * _sp * 0.4)],
                               fill=(255, 248, 230), width=_wd)
            _prev_hammer_xy[0] = _hammer_xy
        # Grip telemetry draws (sprint section 10): every prop draw''',
)
print("ALL EDITS APPLIED")
