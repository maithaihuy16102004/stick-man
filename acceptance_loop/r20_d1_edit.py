"""R20-D1: dressing-aware head separation.

A separation push can park a head disc on a small dressing
element (the kitchen lamp in Loop 02 #17), hiding it for the
whole shot. After the pair-separation rounds converge, push
the head corridor off any small MG/BG element's centre while
the pair gaps and frame margins allow. Heads always win over
dressing: bounded pushes, unresolved elements recorded.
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
    '''def _swept_head_range(windows, start_x, direction, gh,
                      legacy_end=None):''',
    '''# Round 20 (R19-D1): dressing elements worth keeping visible
# when the head-separation pass moves a character. Small
# midground/background dressing (a lamp, a hanging pot, a
# stove pipe) can hide entirely behind one head disc; walls,
# floors and furniture are excluded by the width filter or by
# sitting below the head discs. Sky/atmosphere kinds are never
# protected: a head in front of a cloud is correct staging.
_DRESSING_LAYERS = frozenset({"MG", "BG"})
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
    return rects


def _swept_head_range(windows, start_x, direction, gh,
                      legacy_end=None):''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''        _hc_start = dict(world_xs)''',
    '''        _hc_start = dict(world_xs)
        # Round 20 (R19-D1): staging-time environment package
        # for the dressing-occlusion check below, mirroring
        # the furniture/anvil staging probes. A failed build
        # (or a shot without v1_location) skips the check and
        # leaves the pair separation exactly as before.
        _dress_pkg = None
        if isinstance(shot.get("v1_location"), dict):
            try:
                _dress_pkg = build_environment(
                    shot["v1_location"],
                    time_of_day=shot.get("time_of_day", "day"),
                    style={"mood": shot.get("mood", "warm")})
            except Exception:
                _dress_pkg = None''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''        _head_clearance["exempt"] = sorted(
            _hc_anchored | set(_hc_blocked))''',
    '''        # Round 20 (R19-D1): dressing occlusion. A pair
        # push can park a head disc on a small dressing
        # element (Loop 02 #17: Ba Tu moved left onto the
        # kitchen lamp, hiding it all 55 frames). Push the
        # swept head corridor off the element's centre, one
        # 0.1 m step per round, while the frame margin and
        # BOTH neighbour pair gaps allow; try away from the
        # element first, then through it. Bounded: 10 rounds
        # (1.0 m). Heads win over dressing -- an element that
        # cannot be cleared is recorded, never forced.
        _dressing_moves: dict = {}
        _unresolved_dressing: list = []
        _dress_rects = []
        if _dress_pkg is not None:
            try:
                _dress_rects = _dressing_rects(
                    _dress_pkg, shot_cam, W, H)
            except Exception:
                _dress_rects = []
        if _dress_rects:
            for _dround in range(10):
                _corridors = {}
                for _n in names:
                    _gx, _gy, _gh = char_metrics(
                        shot_cam, world_xs[_n], world_zs[_n],
                        base_scale=char_scales[_n])
                    if _gh <= 0:
                        continue
                    _legacy_end = None
                    if _n in _hc_legacy:
                        _kind, _val = _hc_legacy[_n]
                        _legacy_end = (_val if _kind == "abs"
                                       else _gx + _val)
                    _lo, _hi = _swept_head_range(
                        _per_actor.get(_n, []), _gx, _hc_dir,
                        _gh, _legacy_end)
                    _r = 0.17 * _gh
                    _corridors[_n] = (
                        _lo - _r, _hi + _r,
                        _gy - _gh, _gy - _gh + 2.0 * _r, _gh)
                _ordered_d = sorted(
                    _corridors,
                    key=lambda _n: (_corridors[_n][0]
                                    + _corridors[_n][1]) / 2.0)
                _covered = []
                for _n in _ordered_d:
                    _clo, _chi, _ctop, _cbot, _gh = \\
                        _corridors[_n]
                    for _rect in _dress_rects:
                        if (_clo <= _rect["cx"] <= _chi
                                and _ctop <= _rect["cy"] <= _cbot):
                            _covered.append((_n, _rect))
                            break
                if not _covered:
                    break
                _dpushed = False
                for _n, _rect in _covered:
                    if _n in _hc_anchored or _n in _hc_blocked:
                        continue
                    _clo, _chi, _ctop, _cbot, _gh = \\
                        _corridors[_n]
                    _mid = (_clo + _chi) / 2.0
                    _dirs = ((-1.0, 1.0) if _mid <= _rect["cx"]
                             else (1.0, -1.0))
                    for _dir in _dirs:
                        _cand = world_xs[_n] + _dir * 0.1
                        _cgx, _cgy, _cgh = char_metrics(
                            shot_cam, _cand, world_zs[_n],
                            base_scale=char_scales[_n])
                        _chw = max(0.34 * _cgh / 2.0 + 20.0,
                                   0.15 * _cgh)
                        if not (40.0 + _chw <= _cgx
                                <= W - 40.0 - _chw):
                            continue
                        _clegacy = None
                        if _n in _hc_legacy:
                            _kind, _val = _hc_legacy[_n]
                            _clegacy = (_val if _kind == "abs"
                                        else _cgx + _val)
                        _clo2, _chi2 = _swept_head_range(
                            _per_actor.get(_n, []), _cgx,
                            _hc_dir, _cgh, _clegacy)
                        _idx = _ordered_d.index(_n)
                        _neighbours = []
                        if _idx > 0:
                            _neighbours.append(
                                (_ordered_d[_idx - 1], -1))
                        if _idx + 1 < len(_ordered_d):
                            _neighbours.append(
                                (_ordered_d[_idx + 1], 1))
                        _ok = True
                        for _nb, _side in _neighbours:
                            if frozenset((_n, _nb)) \\
                                    in _interact_pairs:
                                continue
                            (_nlo, _nhi, _ntop, _nbot,
                             _ngh) = _corridors[_nb]
                            _nhw = max(0.34 * _ngh / 2.0 + 20.0,
                                       0.15 * _ngh)
                            _need = 0.2 * min(
                                0.34 * _cgh / 2.0,
                                0.34 * _ngh / 2.0)
                            _nr = 0.17 * _ngh
                            _nlo_s = _nlo + _nr
                            _nhi_s = _nhi - _nr
                            if _side < 0:
                                _gap = ((_clo2 - _chw)
                                        - (_nhi_s + _nhw))
                            else:
                                _gap = ((_nlo_s - _nhw)
                                        - (_chi2 + _chw))
                            if _gap < _need:
                                _ok = False
                                break
                        if not _ok:
                            continue
                        world_xs[_n] = _cand
                        _dpushed = True
                        _rec = _head_clearance["moved"].setdefault(
                            _n, {"steps": 0, "moved_world": 0.0})
                        _rec["steps"] += 1
                        _rec["moved_world"] = round(
                            world_xs[_n] - _hc_start[_n], 3)
                        _drec = _dressing_moves.setdefault(
                            _n, {"steps": 0, "moved_world": 0.0})
                        _drec["steps"] += 1
                        _drec["moved_world"] = round(
                            _drec["moved_world"] + _dir * 0.1, 3)
                        break
                if not _dpushed:
                    for _n, _rect in _covered:
                        if _rect["id"] not in _unresolved_dressing:
                            _unresolved_dressing.append(_rect["id"])
                    break
        _head_clearance["dressing_moves"] = _dressing_moves
        _head_clearance["unresolved_dressing"] = \\
            _unresolved_dressing
        _head_clearance["exempt"] = sorted(
            _hc_anchored | set(_hc_blocked))''',
)
print("ALL EDITS APPLIED")
