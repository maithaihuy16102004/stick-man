"""R17-4a (R16-D1): bystander-head exclusion for insert/ECU frames.
Assert-guarded; writes only if every assert passes."""
from pathlib import Path

p = Path.home() / "workspace" / "agent" / "ai_clip_studio" / "product_renderer.py"
t = p.read_text(encoding="utf-8")

# E1: shift helper after the insert constants.
old1 = '''_INSERT_PROP_MARGIN = 1.5
_INSERT_MIN_BOX_W = 180.0
_INSERT_MIN_BOX_H = 110.0
_INSERT_HAND_HALF = 60.0
'''
new1 = old1 + '''

def _shift_box_away_from_head(box, prop_xy, head_xy, cap_x, cap_y,
                              cum_x, cum_y, mag):
    """Shift a framing box AWAY from a head, capped so the prop
    stays inside the box. ``cum_x``/``cum_y`` is the shift already
    applied: the cap bounds the CUMULATIVE shift, so the prop
    stays inside no matter how many heads lean. Returns
    (box, (sx, sy)) or (box, None) when the capped shift is zero.
    """
    _dx, _dy = prop_xy[0] - head_xy[0], prop_xy[1] - head_xy[1]
    _dist = math.hypot(_dx, _dy)
    if _dist <= 0.0:
        return box, None
    _sx = max(-cap_x - cum_x,
              min(cap_x - cum_x, _dx / _dist * mag))
    _sy = max(-cap_y - cum_y,
              min(cap_y - cum_y, _dy / _dist * mag))
    if _sx == 0.0 and _sy == 0.0:
        return box, None
    return ({"cx": box["cx"] + _sx,
             "head_y": box["head_y"] + _sy,
             "foot_y": box["foot_y"] + _sy,
             "half_w": box["half_w"]}, (_sx, _sy))
'''
assert t.count(old1) == 1, t.count(old1)
t = t.replace(old1, new1)

# E2a: all-heads collection before the pairs loop.
old2a = '''        _pairs: list[tuple[tuple[float, float],
                           tuple[float, float]]] = []
        _heads: list[tuple[float, float]] = []
        _head_rs: list[float] = []
'''
new2a = old2a + '''        # Round 17 (R16-D1): every character's median head,
        # for the bystander lean below. Telemetry "hands" entries
        # carry all characters' joints, not just the holder's.
        _all_heads: dict[str, list[tuple[float, float]]] = {}
        _all_head_rs: dict[str, list[float]] = {}
        _holder_names: set = set()
        for _entry0 in telemetry or []:
            for _nm0, _jn0 in ((_entry0.get("hands") or {}).items()):
                _hp0 = _jn0.get("head")
                if _hp0 is not None:
                    _all_heads.setdefault(_nm0, []).append(
                        (float(_hp0[0]), float(_hp0[1])))
                _hr0 = _jn0.get("head_r")
                if isinstance(_hr0, (int, float)) and _hr0 > 0:
                    _all_head_rs.setdefault(_nm0, []).append(
                        float(_hr0))
'''
assert t.count(old2a) == 1, t.count(old2a)
t = t.replace(old2a, new2a)

# E2b: holder names from dominant-kind draws.
old2b = '''        for _entry in telemetry or []:
            _h = _entry.get("hands") or {}
            for _draw in _entry.get("draws") or []:
                if _draw.get("kind") != _akind:
                    continue
'''
new2b = '''        for _entry in telemetry or []:
            _h = _entry.get("hands") or {}
            for _draw in _entry.get("draws") or []:
                if _draw.get("kind") != _akind:
                    continue
                if _draw.get("holder"):
                    _holder_names.add(_draw.get("holder"))
'''
assert t.count(old2b) == 1, t.count(old2b)
t = t.replace(old2b, new2b)

# E3: holder lean via the helper + bystander lean loop.
old3 = '''        # Head lean: when the holder's head sits close to the
        # prop (a bowed writing pose), a prop-centred crop is
        # dominated by the face -- the exact defect Mai flagged.
        # Translate the framing box AWAY from the head so the
        # crop leans toward the prop + hands and the head slides
        # toward (or out of) the frame edge. The shift is capped
        # per axis so the prop always stays inside the box with
        # margin; the anchor point (the prop) does not move.
        _lean = None
        if _heads and _pair_anchored:
            _hx, _hy = _median_pt(_heads)
            _hr = (sorted(_head_rs)[len(_head_rs) // 2]
                   if _head_rs else 120.0)
            _dxh, _dyh = _ax - _hx, _ay - _hy
            _dist = math.hypot(_dxh, _dyh)
            if 0.0 < _dist < 2.0 * _hr:
                _hw = _fields["box_w"] / 2.0
                _hh = _fields["box_h"] / 2.0
                _mag = 0.75 * min(_hw, _hh)
                _cap_x = max(0.0, _hw
                             - _fields["prop_w"] / 2.0 - 8.0)
                _cap_y = max(0.0, _hh
                             - _fields["prop_h"] / 2.0 - 8.0)
                _sx = max(-_cap_x, min(
                    _cap_x, _dxh / _dist * _mag))
                _sy = max(-_cap_y, min(
                    _cap_y, _dyh / _dist * _mag))
                if _sx != 0.0 or _sy != 0.0:
                    _box = {"cx": _box["cx"] + _sx,
                            "head_y": _box["head_y"] + _sy,
                            "foot_y": _box["foot_y"] + _sy,
                            "half_w": _box["half_w"]}
                    _lean = {"head_x": _hx, "head_y": _hy,
                             "head_r": _hr,
                             "shift_x": _sx, "shift_y": _sy}
'''
new3 = '''        # Head lean: when the holder's head sits close to the
        # prop (a bowed writing pose), a prop-centred crop is
        # dominated by the face -- the exact defect Mai flagged.
        # Translate the framing box AWAY from the head so the
        # crop leans toward the prop + hands and the head slides
        # toward (or out of) the frame edge. The shift is capped
        # per axis so the prop always stays inside the box with
        # margin; the anchor point (the prop) does not move.
        # Round 17 (R16-D1): the same lean applies to BYSTANDER
        # heads -- a non-subject face inside the insert frame
        # (Ba Tu in the Loop 02 ECU) pushes the box away too,
        # iterating until the disc clears the box or the slack
        # runs out. The cap bounds the CUMULATIVE shift, so the
        # prop stays inside no matter how many heads lean.
        _lean = None
        _bystander_leans = []
        _hw = _fields["box_w"] / 2.0
        _hh = _fields["box_h"] / 2.0
        _mag = 0.75 * min(_hw, _hh)
        _cap_x = max(0.0, _hw - _fields["prop_w"] / 2.0 - 8.0)
        _cap_y = max(0.0, _hh - _fields["prop_h"] / 2.0 - 8.0)
        _cum_sx, _cum_sy = 0.0, 0.0
        if _heads and _pair_anchored:
            _hx, _hy = _median_pt(_heads)
            _hr = (sorted(_head_rs)[len(_head_rs) // 2]
                   if _head_rs else 120.0)
            if 0.0 < math.hypot(_ax - _hx, _ay - _hy) < 2.0 * _hr:
                _box, _sh = _shift_box_away_from_head(
                    _box, (_ax, _ay), (_hx, _hy),
                    _cap_x, _cap_y, _cum_sx, _cum_sy, _mag)
                if _sh is not None:
                    _cum_sx += _sh[0]
                    _cum_sy += _sh[1]
                    _lean = {"head_x": _hx, "head_y": _hy,
                             "head_r": _hr,
                             "shift_x": _sh[0], "shift_y": _sh[1]}
        for _nm, _hpts in sorted(
                _all_heads.items(),
                key=lambda kv: math.hypot(
                    _median_pt(kv[1])[0] - _ax,
                    _median_pt(kv[1])[1] - _ay)):
            if _nm in _holder_names:
                continue
            _hx, _hy = _median_pt(_hpts)
            _hrs = sorted(_all_head_rs.get(_nm, []))
            _hr = _hrs[len(_hrs) // 2] if _hrs else 120.0
            for _attempt in range(3):
                _x0 = _box["cx"] - _box["half_w"]
                _x1 = _box["cx"] + _box["half_w"]
                _y0, _y1 = _box["head_y"], _box["foot_y"]
                _nx = min(max(_hx, _x0), _x1)
                _ny = min(max(_hy, _y0), _y1)
                if math.hypot(_hx - _nx, _hy - _ny) >= _hr:
                    break
                _box, _sh = _shift_box_away_from_head(
                    _box, (_ax, _ay), (_hx, _hy),
                    _cap_x, _cap_y, _cum_sx, _cum_sy, _mag)
                if _sh is None:
                    break
                _cum_sx += _sh[0]
                _cum_sy += _sh[1]
                _bystander_leans.append(
                    {"name": _nm, "head_x": _hx, "head_y": _hy,
                     "head_r": _hr, "shift_x": _sh[0],
                     "shift_y": _sh[1]})
'''
assert t.count(old3) == 1, t.count(old3)
t = t.replace(old3, new3)

# E4: record bystander leans.
old4 = '''        if _lean is not None:
            _record["lean"] = _lean
'''
new4 = '''        if _lean is not None:
            _record["lean"] = _lean
        if _bystander_leans:
            _record["bystander_leans"] = _bystander_leans
'''
assert t.count(old4) == 1, t.count(old4)
t = t.replace(old4, new4)

p.write_text(t, encoding="utf-8")
print("R17-4a edits applied")
