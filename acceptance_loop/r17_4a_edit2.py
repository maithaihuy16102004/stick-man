"""R17-4a (R16-D1), second attempt: crop-level bystander exclusion.
The subject box (180x120 floor) is far smaller than the ECU crop
(565x318 at the 3.4x scale cap), so the exclusion must shift the
pass-2 crop rect itself, keeping the prop anchor inside with
margin. Assert-guarded; writes only if every assert passes."""
from pathlib import Path

p = Path.home() / "workspace" / "agent" / "ai_clip_studio" / "product_renderer.py"
t = p.read_text(encoding="utf-8")

# E1: helpers before _insert_anchor_subjects.
old1 = '''def _insert_anchor_subjects(telemetry: list[dict],
'''
new1 = '''def _median_bystander_heads(telemetry: list[dict]):
    """Median (name, head_x, head_y, head_r) for characters who
    never hold a drawn prop in ``telemetry``.

    Round 17 (R16-D1): the crop-level bystander exclusion needs
    every non-subject head. Holders (any draw's holder) are the
    shot's subjects -- their faces are the insert's context, and
    the holder lean already handles them. Heads come from the
    telemetry "hands" entries, which carry all characters' joints.
    """
    _holders = set()
    _heads: dict[str, list[tuple[float, float]]] = {}
    _head_rs: dict[str, list[float]] = {}
    for _entry in telemetry or []:
        for _draw in _entry.get("draws") or []:
            if _draw.get("holder"):
                _holders.add(_draw.get("holder"))
        for _nm, _jn in ((_entry.get("hands") or {}).items()):
            _hp = _jn.get("head")
            if _hp is not None:
                _heads.setdefault(_nm, []).append(
                    (float(_hp[0]), float(_hp[1])))
            _hr = _jn.get("head_r")
            if isinstance(_hr, (int, float)) and _hr > 0:
                _head_rs.setdefault(_nm, []).append(float(_hr))

    def _med(_pts):
        _xs = sorted(q[0] for q in _pts)
        _ys = sorted(q[1] for q in _pts)
        _n = len(_pts)
        return ((_xs[_n // 2] if _n % 2
                 else (_xs[_n // 2 - 1] + _xs[_n // 2]) / 2.0),
                (_ys[_n // 2] if _n % 2
                 else (_ys[_n // 2 - 1] + _ys[_n // 2]) / 2.0))

    _out = []
    for _nm, _pts in _heads.items():
        if _nm in _holders:
            continue
        _hx, _hy = _med(_pts)
        _hrs = sorted(_head_rs.get(_nm, []))
        _hr = _hrs[len(_hrs) // 2] if _hrs else 120.0
        _out.append((_nm, _hx, _hy, _hr))
    return _out


def _exclude_heads_from_crop(crop_rect, prop_xy, heads, margin,
                             frame_w, frame_h):
    """Shift ``crop_rect`` (same size) away from intruding head
    discs. The prop anchor stays inside the rect with ``margin``,
    and the rect stays inside the frame. Heads are processed
    nearest-first; each disc is pushed out in up to 4 steps, and
    the shift stops at the first head the slack cannot clear.
    Returns (new_rect, record) or (crop_rect, None) when nothing
    intrudes or no shift is possible. The shift is computed once
    from median positions, so the crop stays frozen in the shot.
    """
    _x0, _y0, _x1, _y1 = (float(v) for v in crop_rect)
    _w, _h = _x1 - _x0, _y1 - _y0
    _px, _py = float(prop_xy[0]), float(prop_xy[1])
    _shifts = []
    _cleared = []
    _remaining = []
    _step = max(24.0, 0.2 * min(_w, _h))
    for _nm, _hx, _hy, _hr in sorted(
            heads, key=lambda hd: math.hypot(
                hd[1] - _px, hd[2] - _py)):
        _done = False
        for _attempt in range(4):
            _nx = min(max(_hx, _x0), _x1)
            _ny = min(max(_hy, _y0), _y1)
            if math.hypot(_hx - _nx, _hy - _ny) >= _hr:
                _done = True
                break
            _dx, _dy = _px - _hx, _py - _hy
            _dist = math.hypot(_dx, _dy)
            if _dist <= 0.0:
                break
            _sx = _dx / _dist * _step
            _sy = _dy / _dist * _step
            # Clamp: prop inside with margin, rect inside frame.
            _sx = max(_px + margin - _x1,
                      min(_px - margin - _x0, _sx))
            _sx = max(-_x0, min(frame_w - _x1, _sx))
            _sy = max(_py + margin - _y1,
                      min(_py - margin - _y0, _sy))
            _sy = max(-_y0, min(frame_h - _y1, _sy))
            if _sx == 0.0 and _sy == 0.0:
                break
            _x0 += _sx
            _x1 += _sx
            _y0 += _sy
            _y1 += _sy
            _shifts.append({"name": _nm, "shift_x": round(_sx, 1),
                            "shift_y": round(_sy, 1)})
        (_cleared if _done else _remaining).append(_nm)
    if not _shifts:
        return list(crop_rect), None
    _record = {"shifts": _shifts, "cleared": _cleared,
               "remaining": _remaining,
               "crop_rect": [round(_x0, 1), round(_y0, 1),
                             round(_x1, 1), round(_y1, 1)]}
    return [_x0, _y0, _x1, _y1], _record


def _insert_anchor_subjects(telemetry: list[dict],
'''
assert t.count(old1) == 1, t.count(old1)
t = t.replace(old1, new1)

# E2: pass-2 call site -- shift the frozen crop before re-cropping.
old2 = '''        _insert_anchor["applied_scale"] = float(
            safe_shot["camera"]["scale"])
        _crop_notes.extend(_notes2)
'''
new2 = '''        _insert_anchor["applied_scale"] = float(
            safe_shot["camera"]["scale"])
        # Round 17 (R16-D1): bystander-head exclusion for the
        # deferred crop. The subject box is small (180x120 floor)
        # but the ECU crop at the 3.4x scale cap is 565x318, so a
        # bystander staged near the insert point lands inside the
        # crop even though no subject box touches them (Loop 02
        # ECU: Ba Tu's face top-right in every frame). Shift the
        # crop rect away from intruding non-subject heads; the
        # prop anchor stays inside with margin and the rect stays
        # in frame. Computed once from medians: the crop stays
        # frozen within the shot (the RicksClips rule).
        if _insert_anchor.get("x") is not None:
            _heads2 = _median_bystander_heads(_grip_telemetry)
            _rect2, _excl2 = _exclude_heads_from_crop(
                list(_frozen_crop2["crop_rect"]),
                (_insert_anchor["x"], _insert_anchor["y"]),
                _heads2, 40.0, W, H)
            if _excl2 is not None:
                _frozen_crop2["crop_rect"] = _rect2
                _frozen = (_safe_shot2, _safe_focus2, _frozen_crop2)
                safe_shot, safe_focus, _frozen_crop = _frozen
                _insert_anchor["bystander_crop_exclusion"] = _excl2
                _crop_notes.append(
                    "bystander crop exclusion: "
                    f"cleared={_excl2['cleared']} "
                    f"remaining={_excl2['remaining']}")
        _crop_notes.extend(_notes2)
'''
assert t.count(old2) == 1, t.count(old2)
t = t.replace(old2, new2)

p.write_text(t, encoding="utf-8")
print("R17-4a crop-level exclusion applied")
