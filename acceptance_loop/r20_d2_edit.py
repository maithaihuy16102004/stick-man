"""R20-D2: held props stay visible over worn bags.

Loop 02 #11 f48: the wider R19 walk swing carries An's hand
(and the key at hand+(10,14)) to the dead centre of her worn
letter bag's rect; the bag draws after the props, so the key
reads 0 brass px. Fix (the _clear_head precedent, generalized
to rects): compute the worn-bag presentations once per frame
from the pre-draw joints, push every held-prop DRAW position
radially out of every worn-bag rect (machine + legacy paths,
same held-state/kind gating as _clear_head), and draw the
worn bags from the same precomputed positions so the
clearance rects exactly match the drawn bags. The hand never
moves; the push is continuous (radial), so no pops. Known
corner: when the machine stages the bag itself, the hip rect
is phantom for that frame (the bag draws at the hand) -- a
second held prop near the hip is pushed needlessly, small
and continuous.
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
    '''def char_metrics(cam, world_x: float, world_z: float = WORLD_Z,
                 base_scale: float = 1.0):''',
    '''def _clear_rect_radial(point, rect, margin: float = 6.0):
    """Push a drawn prop point radially out of a rect.

    Round 20 (R19-D2): the _clear_head rule generalized to
    rects. ``rect`` is (left, top, right, bottom). A point
    inside the margin-expanded rect moves along the ray from
    the rect centre to the rect boundary + margin; a point
    already clear is untouched. Continuous in the prop
    position except exactly at the centre (falls back to
    straight down), so no pops.
    """
    x, y = float(point[0]), float(point[1])
    left, top, right, bottom = (float(v) for v in rect)
    if not (left - margin <= x <= right + margin
            and top - margin <= y <= bottom + margin):
        return (x, y)
    cx, cy = (left + right) / 2.0, (top + bottom) / 2.0
    hw, hh = (right - left) / 2.0, (bottom - top) / 2.0
    dx, dy = x - cx, y - cy
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        dx, dy, dist = 0.0, 1.0, 1.0
    ux, uy = dx / dist, dy / dist
    sx = hw / abs(ux) if abs(ux) > 1e-9 else float("inf")
    sy = hh / abs(uy) if abs(uy) > 1e-9 else float("inf")
    s = min(sx, sy) + margin
    return (cx + ux * s, cy + uy * s)


def _clear_worn_bags(point, rects, margin: float = 6.0):
    """Push a held-prop draw point out of every worn-bag
    rect, radially, in order (bag rects rarely overlap)."""
    x, y = float(point[0]), float(point[1])
    for rect in rects:
        x, y = _clear_rect_radial((x, y), rect, margin)
    return (x, y)


def char_metrics(cam, world_x: float, world_z: float = WORLD_Z,
                 base_scale: float = 1.0):''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''        joints_pre = {n: chars[n].joints() for n in names}''',
    '''        joints_pre = {n: chars[n].joints() for n in names}
        # Round 20 (R19-D2): worn-bag presentations, computed
        # once per frame from the pre-draw joints. The held-
        # prop clearance (machine + legacy paths below) and
        # the worn draw block share these positions, so the
        # clearance rects exactly match the drawn bags. The
        # rect covers the bag body plus the handle arc above
        # it (the _draw_prop "bag" branch geometry).
        _worn_draws: list[dict] = []
        if _worn_bag_pids and _char_elev_deg < 45.0:
            for _pid in _worn_bag_pids:
                _owner = _worn_bag_owner(
                    _compiled_all, _pid, _t0 + t, _id_to_name)
                if _owner is None or _owner not in joints_pre:
                    continue
                _jn = joints_pre[_owner]
                _sc = float(chars[_owner].H) / 560.0
                _facing = chars[_owner].pose.get(
                    "facing", facings.get(_owner, 1))
                _shx, _shy = _jn["shoulder"]
                _hpx, _hpy = _jn["hip"]
                _bx = _hpx + _facing * 52.0 * _sc
                _by = _hpy + 26.0 * _sc
                _fw, _fh = geometry_footprint("bag")
                _w, _h = _fw * _sc, _fh * _sc
                _worn_draws.append({
                    "pid": _pid, "bx": _bx, "by": _by,
                    "w": _w, "h": _h,
                    "strap_from": (_shx, _shy),
                    "strap_to": (_bx, _by - 20.0 * _sc),
                    "strap_w": max(3, int(6 * _sc)),
                    "rect": (_bx - _w / 2.0, _by - _h / 2.0 - 6.0,
                             _bx + _w / 2.0, _by + _h / 2.0),
                })
        _worn_rects = [_wd["rect"] for _wd in _worn_draws]''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''                        _mx, _my = _clear_head(
                            (_mx, _my), _hc2,
                            float(getattr(chars[_nm2], "head_r",
                                          0.0)),
                            float(chars[_nm2].H))
                _tip = None''',
    '''                        _mx, _my = _clear_head(
                            (_mx, _my), _hc2,
                            float(getattr(chars[_nm2], "head_r",
                                          0.0)),
                            float(chars[_nm2].H))
                    # Round 20 (R19-D2): a held prop whose
                    # hand swings over the owner's worn bag
                    # hides behind the bag (the bag draws
                    # after the props). Push the DRAW position
                    # radially out of every worn-bag rect;
                    # the hand never moves. Same gating as
                    # the head clearance above.
                    if _worn_rects:
                        _mx, _my = _clear_worn_bags(
                            (_mx, _my), _worn_rects)
                _tip = None''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''                    wx, wy = _clear_head(
                        (wx, wy), _hc2,
                        float(getattr(chars[_nm2], "head_r", 0.0)),
                        float(chars[_nm2].H))
            _draw_prop(d, wx, wy,
                       kind=shot.get("prop_kind") or "wallet")''',
    '''                    wx, wy = _clear_head(
                        (wx, wy), _hc2,
                        float(getattr(chars[_nm2], "head_r", 0.0)),
                        float(chars[_nm2].H))
                # Round 20 (R19-D2): worn-bag clearance for
                # the legacy draw too (same rule as the
                # machine path).
                if _worn_rects:
                    wx, wy = _clear_worn_bags((wx, wy), _worn_rects)
            _draw_prop(d, wx, wy,
                       kind=shot.get("prop_kind") or "wallet")''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''        if _worn_bag_pids and _char_elev_deg < 45.0:
            _drawn_pids = {d[0] for d in _machine_draws}
            if _legacy_drew:
                _lp = (shot.get("props") or [None])[0]
                if _lp is not None:
                    _drawn_pids.add(str(_lp))
            for _pid in _worn_bag_pids:
                if _pid in _drawn_pids:
                    continue
                _owner = _worn_bag_owner(
                    _compiled_all, _pid, _t0 + t, _id_to_name)
                if _owner is None or _owner not in joints_now:
                    continue
                _jn = joints_now[_owner]
                _sc = float(chars[_owner].H) / 560.0
                _facing = chars[_owner].pose.get(
                    "facing", facings.get(_owner, 1))
                _shx, _shy = _jn["shoulder"]
                _hpx, _hpy = _jn["hip"]
                _bx = _hpx + _facing * 52.0 * _sc
                _by = _hpy + 26.0 * _sc
                _d2 = ImageDraw.Draw(img, "RGBA")
                _d2.line([(_shx, _shy), (_bx, _by - 20.0 * _sc)],
                         fill=INK_RGB, width=max(3, int(6 * _sc)))
                _fw, _fh = geometry_footprint("bag")
                _draw_prop(_d2, _bx, _by, kind="bag",
                           w=_fw * _sc, h=_fh * _sc)''',
    '''        if _worn_draws and _char_elev_deg < 45.0:
            _drawn_pids = {d[0] for d in _machine_draws}
            if _legacy_drew:
                _lp = (shot.get("props") or [None])[0]
                if _lp is not None:
                    _drawn_pids.add(str(_lp))
            for _wd in _worn_draws:
                if _wd["pid"] in _drawn_pids:
                    continue
                _d2 = ImageDraw.Draw(img, "RGBA")
                _d2.line([_wd["strap_from"], _wd["strap_to"]],
                         fill=INK_RGB, width=_wd["strap_w"])
                _draw_prop(_d2, _wd["bx"], _wd["by"], kind="bag",
                           w=_wd["w"], h=_wd["h"])''',
)
print("ALL EDITS APPLIED")
