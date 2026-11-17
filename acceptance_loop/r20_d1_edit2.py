"""R20-D1 revision: narrow the dressing set + anti-oscillation.

Diagnosis (spy): the first version protected wall trim
(pilasters, windows), so Ba Tu ping-ponged between two wall
elements and the lamp was never the chased rect; the loop ran
all 10 rounds with net-zero movement and recorded nothing.
Fix: (1) skip wall-trim elements (self or any attachment
ancestor is a wall/window/pilaster/mullion/facade kind);
(2) projected-area floor (1000 px^2) so specks like cabinet
papers don't move staging; (3) oscillation detection via
seen states; (4) immovable characters' elements recorded
unresolved at once; (5) exhausted rounds record unresolved.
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
    '''_DRESSING_LAYERS = frozenset({"MG", "BG"})
_DRESSING_SKIP_KINDS = frozenset({"cloud", "smoke", "steam"})
_DRESSING_MAX_WIDTH_FRAC = 0.15
_DRESSING_RECT_MARGIN = 1.2


def _dressing_rects(pkg, camera, W, H):
    """Projected rects of small dressing elements, in staging
    pixels: {"id", "cx", "cy", "left", "right", "top",
    "bottom"}. Elements outside the frame or wider than 15%
    of the frame are skipped."""
    rects = []
    for el in (pkg.get("elements") or []):
        if el.get("layer") not in _DRESSING_LAYERS:
            continue
        if el.get("kind") in _DRESSING_SKIP_KINDS:
            continue
        try:
            x, y, scale, vis = camera.project(el["center"], W, H)
        except Exception:
            continue
        if not vis:
            continue
        size = el.get("size") or (0.0, 0.0, 0.0)
        hw = (float(size[0]) * scale / 2.0
              * _DRESSING_RECT_MARGIN)
        hh = (float(size[1]) * scale / 2.0
              * _DRESSING_RECT_MARGIN)
        if hw * 2.0 >= _DRESSING_MAX_WIDTH_FRAC * W:
            continue
        rects.append({"id": el.get("id", ""), "cx": x, "cy": y,
                      "left": x - hw, "right": x + hw,
                      "top": y - hh, "bottom": y + hh})
    return rects''',
    '''_DRESSING_LAYERS = frozenset({"MG", "BG"})
_DRESSING_SKIP_KINDS = frozenset({"cloud", "smoke", "steam"})
# Wall trim is architecture, not dressing: characters SHOULD
# stand in front of it. An element is trim when it or any
# attachment ancestor is one of these kinds (a window's
# mullions inherit trim-ness from the window, the hanging
# pots from the wall -- the pots are a known follow-up for a
# builder-set keep_visible flag).
_DRESSING_TRIM_KINDS = frozenset(
    {"room_wall", "wall", "window", "pilaster", "mullion",
     "facade"})
_DRESSING_MAX_WIDTH_FRAC = 0.15
_DRESSING_MIN_AREA_PX2 = 1000.0
_DRESSING_RECT_MARGIN = 1.2


def _dressing_rects(pkg, camera, W, H):
    """Projected rects of small dressing elements, in staging
    pixels: {"id", "cx", "cy", "left", "right", "top",
    "bottom"}. Skipped: other layers, sky kinds, wall trim
    (self or any attachment ancestor), off-frame elements,
    elements wider than 15% of the frame, and specks under
    1000 px^2 of projected area."""
    elements = pkg.get("elements") or []
    by_id = {el.get("id"): el for el in elements}

    def _is_trim(el):
        seen = set()
        cur = el
        for _ in range(6):
            if cur is None or id(cur) in seen:
                return False
            seen.add(id(cur))
            if cur.get("kind") in _DRESSING_TRIM_KINDS:
                return True
            att = cur.get("attachment") or {}
            parent = att.get("parent")
            cur = by_id.get(parent) if parent else None
        return False

    rects = []
    for el in elements:
        if el.get("layer") not in _DRESSING_LAYERS:
            continue
        if el.get("kind") in _DRESSING_SKIP_KINDS:
            continue
        if _is_trim(el):
            continue
        try:
            x, y, scale, vis = camera.project(el["center"], W, H)
        except Exception:
            continue
        if not vis:
            continue
        size = el.get("size") or (0.0, 0.0, 0.0)
        w_px = float(size[0]) * scale
        h_px = float(size[1]) * scale
        if w_px >= _DRESSING_MAX_WIDTH_FRAC * W:
            continue
        if w_px * h_px < _DRESSING_MIN_AREA_PX2:
            continue
        hw = w_px / 2.0 * _DRESSING_RECT_MARGIN
        hh = h_px / 2.0 * _DRESSING_RECT_MARGIN
        rects.append({"id": el.get("id", ""), "cx": x, "cy": y,
                      "left": x - hw, "right": x + hw,
                      "top": y - hh, "bottom": y + hh})
    return rects''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''                print("DRESS-DBG round", _dround,
                      "world_xs", {k: round(v, 2) for k, v in world_xs.items()},
                      "covered", [(_n, _r["id"], round(_r["cx"]), round(_r["cy"])) for _n, _r in _covered],
                      "corridors", {k: tuple(round(v) for v in val[:4]) for k, val in _corridors.items()})
''',
    '''''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''        if _dress_rects:
            for _dround in range(10):''',
    '''        if _dress_rects:
            _dress_seen: set = set()
            _dress_last_movable: list = []
            for _dround in range(10):''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''                if not _covered:
                    break
                _dpushed = False
                for _n, _rect in _covered:
                    if _n in _hc_anchored or _n in _hc_blocked:
                        continue''',
    '''                # Oscillation guard: a corridor wedged
                # between two elements ping-pongs forever
                # (Ba Tu, rounds 0-9 of the first version).
                # A repeated state ends the loop with the
                # elements recorded unresolved.
                _state = (
                    tuple(round(world_xs[_n], 3)
                          for _n in names),
                    tuple(sorted((_n, _r["id"])
                                 for _n, _r in _covered)))
                if _state in _dress_seen:
                    for _n, _rect in _covered:
                        if _rect["id"] not in _unresolved_dressing:
                            _unresolved_dressing.append(_rect["id"])
                    break
                _dress_seen.add(_state)
                _movable_covered = [
                    (_n, _r) for _n, _r in _covered
                    if _n not in _hc_anchored
                    and _n not in _hc_blocked]
                for _n, _rect in _covered:
                    if (_n, _rect) not in _movable_covered \\
                            and _rect["id"] not in _unresolved_dressing:
                        _unresolved_dressing.append(_rect["id"])
                if not _movable_covered:
                    break
                _dress_last_movable = _movable_covered
                _dpushed = False
                for _n, _rect in _movable_covered:''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''                if not _dpushed:
                    for _n, _rect in _covered:
                        if _rect["id"] not in _unresolved_dressing:
                            _unresolved_dressing.append(_rect["id"])
                    break
        _head_clearance["dressing_moves"] = _dressing_moves''',
    '''                if not _dpushed:
                    for _n, _rect in _movable_covered:
                        if _rect["id"] not in _unresolved_dressing:
                            _unresolved_dressing.append(_rect["id"])
                    break
            else:
                # Rounds exhausted with elements still
                # covered: record, never silently drop.
                for _n, _rect in _dress_last_movable:
                    if _rect["id"] not in _unresolved_dressing:
                        _unresolved_dressing.append(_rect["id"])
        _head_clearance["dressing_moves"] = _dressing_moves''',
)
print("ALL EDITS APPLIED")
