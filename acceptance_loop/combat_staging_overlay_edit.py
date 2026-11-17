"""Combat staging pass + live-chest overlay anchor (Round 22).

Fix A: the combat probe's first render showed the fist stopping
~400 px short of the target -- default staging slots are too far
apart for contact strikes. The attacker now stages 0.9 units from
a character target (the anvil-staging precedent), anchored and
facing the target like a striker.

Fix B: the impact beat anchored on the target's STANDING chest, so
it floated at the chin/neck of a crouching target and never
followed a dodging one. Combat moments now carry the target NAME
and the overlay resolves the LIVE chest from joints_now each
frame, falling back to the stored point.
"""
import pathlib

p = pathlib.Path("/home/hatch/workspace/agent/ai_clip_studio/product_renderer.py")
src = p.read_text(encoding="utf-8")
edits = []

# --- A1: combat staging pass after the anvil block.
old = '''                    _anvil_staging[_n] = (_sx, float(_az), _side)
    # ---- pick staging (round 8, R2-A3 lift half) --------------------'''
new = '''                    _anvil_staging[_n] = (_sx, float(_az), _side)
    # ---- combat staging (Round 22) ----------------------------------
    # Same defect family as the striker staging: a fighter whose
    # strike targets another character must stand WITHIN REACH of
    # that character, or the fist/foot extends to the IK clamp and
    # stops in mid-air while the impact beat fires on the target
    # (the combat probe's first render: the fist stopped ~400 px
    # short of Nam). For every contact-strike event (punch/kick/
    # slash/thrust) whose target resolves to a staged character,
    # the ATTACKER stages 0.9 units from the target on their
    # current side -- the anvil offset, shorter than arm reach, so
    # the strike lands on the target point instead of clamping.
    # Ranged strikes (throw/fire) stage nothing: they fight at
    # distance. The target holds ground; the attacker closes in.
    # Combat-staged attackers are anchored like strikers, and
    # face the target (the anvil facing geometry). _id_to_name is
    # bound later in this function, so the pass builds its own
    # id->name map from _char_by_name (the same construction).
    _combat_staging: dict[str, tuple] = {}
    _cb_id_to_name = {str(_c.get("id")): _nm
                      for _nm, (_i, _c) in _char_by_name.items()
                      if _c.get("id")}
    for _n in names:
        for _s, _e, _ev in _per_actor.get(_n, []):
            _pose = _ev.get("required_pose") or {}
            if _pose.get("primitive") not in ("punch", "kick",
                                              "slash", "thrust"):
                continue
            _tid = _ev.get("target_id")
            if _tid is None or str(_tid) not in _cb_id_to_name:
                continue
            _tnm = _cb_id_to_name[str(_tid)]
            if _tnm not in world_xs or _tnm == _n:
                continue
            _side = -1.0 if world_xs[_n] <= world_xs[_tnm] else 1.0
            _sx = world_xs[_tnm] + _side * 0.9
            world_xs[_n] = _sx
            _combat_staging[_n] = (_sx, world_zs[_n], _side)
    # ---- pick staging (round 8, R2-A3 lift half) --------------------'''
edits.append((old, new))

# --- A2-A5: anchor combat-staged attackers in every staging pass.
old = '''            _exempt = (set(_anvil_staging)
                       | set(_furniture_staging)
                       | set(_shield_staging)
                       | set(_pick_staging)
                       | set(_place_staging))'''
new = '''            _exempt = (set(_anvil_staging)
                       | set(_furniture_staging)
                       | set(_shield_staging)
                       | set(_pick_staging)
                       | set(_place_staging)
                       | set(_combat_staging))'''
edits.append((old, new))

old = '''    _anchored = (set(_anvil_staging) | set(_furniture_staging)
                 | set(_shield_staging) | set(_pick_staging)
                 | set(_place_staging) | set(_sightline_moved))'''
new = '''    _anchored = (set(_anvil_staging) | set(_furniture_staging)
                 | set(_shield_staging) | set(_pick_staging)
                 | set(_place_staging) | set(_sightline_moved)
                 | set(_combat_staging))'''
edits.append((old, new))

old = '''        _clear_anchored = (set(_anvil_staging)
                           | set(_furniture_staging)
                           | set(_shield_staging)
                           | set(_pick_staging)
                           | set(_place_staging)
                           | set(_sightline_moved))'''
new = '''        _clear_anchored = (set(_anvil_staging)
                           | set(_furniture_staging)
                           | set(_shield_staging)
                           | set(_pick_staging)
                           | set(_place_staging)
                           | set(_sightline_moved)
                           | set(_combat_staging))'''
edits.append((old, new))

old = '''        _hc_anchored = (set(_anvil_staging)
                        | set(_furniture_staging)
                        | set(_shield_staging)
                        | set(_pick_staging)
                        | set(_place_staging)
                        | set(_sightline_moved))'''
new = '''        _hc_anchored = (set(_anvil_staging)
                        | set(_furniture_staging)
                        | set(_shield_staging)
                        | set(_pick_staging)
                        | set(_place_staging)
                        | set(_sightline_moved)
                        | set(_combat_staging))'''
edits.append((old, new))

# --- A6: face the target.
old = '''        if n in _pick_staging:
            # Round 8: the picker faces the support, same geometry.
            facing = -int(_pick_staging[n][2])'''
new = '''        if n in _pick_staging:
            # Round 8: the picker faces the support, same geometry.
            facing = -int(_pick_staging[n][2])
        if n in _combat_staging:
            # Round 22: the attacker faces the target, staged at
            # target_x + side*0.9 -- the target is in the -side
            # direction, the anvil facing geometry.
            facing = -int(_combat_staging[n][2])'''
edits.append((old, new))

# --- A7: report key (anvil precedent).
old = '''        "anvil_staging": dict(_anvil_staging),'''
new = '''        "anvil_staging": dict(_anvil_staging),
        "combat_staging": dict(_combat_staging),'''
edits.append((old, new))

# --- B1: moments carry the target name (4-tuples).
old = '''    _impact_moments: list[tuple] = [
        (_sm, "hammer", None) for _sm in _strike_moments]'''
new = '''    _impact_moments: list[tuple] = [
        (_sm, "hammer", None, None) for _sm in _strike_moments]'''
edits.append((old, new))

old = '''        _pt = None
        _tid = _ev.get("target_id")
        if _tid is not None and str(_tid) in _id_to_name:
            _tnm = _id_to_name[str(_tid)]
            if _tnm in joints0:
                _hj = joints0[_tnm]
                _pt = ((_hj["head"][0] + _hj["hip"][0]) / 2.0,
                       (_hj["head"][1] + _hj["hip"][1]) / 2.0)
        _impact_moments.append((
            float(_ev.get("start_time", 0.0)) + _cu * _dur,
            "combat", _pt))'''
new = '''        _pt = None
        _tnm = None
        _tid = _ev.get("target_id")
        if _tid is not None and str(_tid) in _id_to_name:
            _tnm = _id_to_name[str(_tid)]
            if _tnm in joints0:
                _hj = joints0[_tnm]
                _pt = ((_hj["head"][0] + _hj["hip"][0]) / 2.0,
                       (_hj["head"][1] + _hj["hip"][1]) / 2.0)
        _impact_moments.append((
            float(_ev.get("start_time", 0.0)) + _cu * _dur,
            "combat", _pt, _tnm))'''
edits.append((old, new))

old = '''    _impact_has_combat_point = any(
        _mk == "combat" and _mp is not None
        for (_mt, _mk, _mp) in _impact_moments)'''
new = '''    _impact_has_combat_point = any(
        _mk == "combat" and _mp is not None
        for (_mt, _mk, _mp, _mn) in _impact_moments)'''
edits.append((old, new))

# --- B2: overlay resolves the LIVE chest, stored point as fallback.
old = '''            _age_f = None
            for (_mt, _mkind, _mpt) in _impact_moments:
                _a = (_now - _mt) * FPS
                if not 0 <= _a < 10:
                    continue
                if _mkind == "hammer":
                    if _sparks_xy is None:
                        continue
                    _sx, _sy = _sparks_xy
                elif _mpt is not None:
                    _sx, _sy = _mpt
                else:
                    continue'''
new = '''            _age_f = None
            for (_mt, _mkind, _mpt, _mnm) in _impact_moments:
                _a = (_now - _mt) * FPS
                if not 0 <= _a < 10:
                    continue
                if _mkind == "hammer":
                    if _sparks_xy is None:
                        continue
                    _sx, _sy = _sparks_xy
                elif _mnm is not None and _mnm in joints_now:
                    # Round 22: the beat tracks the LIVE chest, so
                    # it follows a crouching or dodging target
                    # instead of floating at the standing position.
                    _jj = joints_now[_mnm]
                    _sx = (_jj["head"][0] + _jj["hip"][0]) / 2.0
                    _sy = (_jj["head"][1] + _jj["hip"][1]) / 2.0
                elif _mpt is not None:
                    _sx, _sy = _mpt
                else:
                    continue'''
edits.append((old, new))

for old, new in edits:
    assert src.count(old) == 1, f"anchor not unique: {old[:60]!r} count={src.count(old)}"
    src = src.replace(old, new, 1)
p.write_text(src, encoding="utf-8")
print("staging+overlay edits applied:", len(edits))
