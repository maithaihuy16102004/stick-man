"""R17-1 (L02-D11): FG clearance must cover the locomotion swept path.

Assert-guarded edits to product_renderer.py. All replacements are
applied in memory first; the file is written only if EVERY assert
passes.
"""
from pathlib import Path

p = Path.home() / "workspace" / "agent" / "ai_clip_studio" / "product_renderer.py"
t = p.read_text(encoding="utf-8")

# --- E1: shared step constant + swept-x helper after _walk_direction ---
old1 = '''    direction = ctx["direction"]
    params = (event.get("required_pose") or {}).get("params") or {}
    if params.get("retreat"):
        return -direction
    return direction
'''
new1 = '''    direction = ctx["direction"]
    params = (event.get("required_pose") or {}).get("params") or {}
    if params.get("retreat"):
        return -direction
    return direction


_LOCOMOTION_STEP_PX = {"walk_to": 320.0, "run_to": 380.0,
                       "walk_mud": 300.0}


def _swept_x_for_actor(windows, start_x, direction):
    """Min/max root x a character occupies during a shot.

    Replays the locomotion resolution of _event_fn in window
    order: each walk_to/run_to/walk_mud advances the root by its
    step size along the shot direction (flipped for retreat
    events, matching _walk_direction). Non-locomotion windows
    leave the root alone. The framing path (_walk_path_box,
    round 8) and the FG clearance (round 17, L02-D11) share
    this replay so neither can drift from the rendered path:
    a foreground cleared against the static staging box is
    re-covered the moment a runner leaves that box (Loop 02
    shot #3: An ran 380 px right, straight behind the FG
    trunk the clearer had parked beside her staging mark).
    """
    _pos = float(start_x)
    _lo = _hi = _pos
    for _s, _e, _ev in windows:
        _rp = _ev.get("required_pose") or {}
        _step = _LOCOMOTION_STEP_PX.get(_rp.get("primitive"))
        if _step is None:
            continue
        _d = direction
        if ((_rp.get("params") or {}).get("retreat")):
            _d = -_d
        _pos += _step * _d
        _lo = min(_lo, _pos)
        _hi = max(_hi, _pos)
    return _lo, _hi
'''
assert t.count(old1) == 1, t.count(old1)
t = t.replace(old1, new1)

# --- E2: _event_fn uses the shared constant (behavior-identical) ---
for _prim, _lit in (("walk_to", "320.0"), ("run_to", "380.0"),
                    ("walk_mud", "300.0")):
    old = f"to_x = from_x + {_lit} * _walk_direction(ctx, event)"
    new = (f"to_x = from_x + _LOCOMOTION_STEP_PX[\"{_prim}\"]"
           f" * _walk_direction(ctx, event)")
    assert t.count(old) == 1, (_prim, t.count(old))
    t = t.replace(old, new)

# --- E3: _walk_path_box uses the shared replay; drop the local dict ---
old3 = '''    # Step sizes match _event_fn (walk_to 320, run_to 380,
    # walk_mud 300); the retreat flip matches _walk_direction.
    # The cue fallback (no compiled events) keeps the old
    # full-body behaviour for legacy shots.
    _WALK_STEP_PX = {"walk_to": 320.0, "run_to": 380.0,
                     "walk_mud": 300.0}
    _shot_dir = 1
    if actor is not None and other is not None:
        _shot_dir = 1 if staging[other] > staging[actor] else -1

    def _walk_path_box(_box, _n):
        _pos = float(staging[_n])
        _lo = _hi = _pos
        for _s, _e, _ev in _per_actor.get(_n, []):
            _rp = _ev.get("required_pose") or {}
            _step = _WALK_STEP_PX.get(_rp.get("primitive"))
            if _step is None:
                continue
            _d = _shot_dir
            if ((_rp.get("params") or {}).get("retreat")):
                _d = -_d
            _pos += _step * _d
            _lo = min(_lo, _pos)
            _hi = max(_hi, _pos)
        if _hi <= _lo:
            return _box
'''
new3 = '''    # The swept-path replay is shared with the FG clearance
    # (_swept_x_for_actor): step sizes and the retreat flip live
    # in one place, matching _event_fn. The cue fallback (no
    # compiled events) keeps the old full-body behaviour for
    # legacy shots.
    _shot_dir = 1
    if actor is not None and other is not None:
        _shot_dir = 1 if staging[other] > staging[actor] else -1

    def _walk_path_box(_box, _n):
        _lo, _hi = _swept_x_for_actor(
            _per_actor.get(_n, []), staging[_n], _shot_dir)
        if _hi <= _lo:
            return _box
'''
assert t.count(old3) == 1, t.count(old3)
t = t.replace(old3, new3)

# --- E4: FG subject boxes cover the swept path (L02-D11) ---
old4 = '''        _subject_boxes = []
        _head_boxes = []
        for _n in names:
            _hr = float(getattr(chars[_n], "head_r", 133.0))
            _hw = max(_hr + 20.0,
                      0.15 * float(char_heights[_n]))
            _subject_boxes.append(
                (float(staging[_n]) - _hw,
                 float(ground_ys[_n] - char_heights[_n]),
                 float(staging[_n]) + _hw,
                 float(ground_ys[_n])))
'''
new4 = '''        _subject_boxes = []
        _head_boxes = []
        for _n in names:
            _hr = float(getattr(chars[_n], "head_r", 133.0))
            _hw = max(_hr + 20.0,
                      0.15 * float(char_heights[_n]))
            # Round 17 (L02-D11): the box covers the character's
            # whole swept path in the shot, not just the staging
            # mark -- clearing against the static mark parks the
            # FG trunk exactly where a runner ends up.
            _lo, _hi = _swept_x_for_actor(
                _per_actor.get(_n, []), staging[_n], _shot_dir)
            _subject_boxes.append(
                (_lo - _hw,
                 float(ground_ys[_n] - char_heights[_n]),
                 _hi + _hw,
                 float(ground_ys[_n])))
'''
assert t.count(old4) == 1, t.count(old4)
t = t.replace(old4, new4)

p.write_text(t, encoding="utf-8")
print("R17-1 edits applied: E1 helper, E2 x3 constants, E3 framing, E4 FG boxes")
