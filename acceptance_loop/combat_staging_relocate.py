"""Relocate the combat staging pass after shot_cam (Round 22).

The first placement (after the anvil block) runs BEFORE shot_cam /
char_scales exist, so it used a fixed 0.9-unit offset -- which
overlapped the fighters' heads in the probe's medium shot. The pass
moves to just before shield staging, where the shot camera is bound,
and computes a camera-aware gap from drawn heights.
"""
import pathlib

p = pathlib.Path("/home/hatch/workspace/agent/ai_clip_studio/product_renderer.py")
src = p.read_text(encoding="utf-8")

# --- Remove the anvil-position pass (restore original adjacency).
old = '''                    _anvil_staging[_n] = (_sx, float(_az), _side)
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
new = '''                    _anvil_staging[_n] = (_sx, float(_az), _side)
    # ---- pick staging (round 8, R2-A3 lift half) --------------------'''
assert src.count(old) == 1, f"removal anchor: {src.count(old)}"
src = src.replace(old, new, 1)

# --- Insert the camera-aware pass before shield staging.
old = '''    # ---- Round-7 shield staging: the protected character hides'''
new = '''    # ---- combat staging (Round 22) ----------------------------------
    # Same defect family as the striker staging: a fighter whose
    # strike targets another character must stand WITHIN REACH of
    # that character, or the fist/foot extends to the IK clamp and
    # stops in mid-air while the impact beat fires on the target
    # (the combat probe's first render: the fist stopped ~400 px
    # short of Nam). For every contact-strike event (punch/kick/
    # slash/thrust) whose target resolves to a staged character,
    # the ATTACKER stages at a computed gap from the target on
    # their current side: 0.9 x arm reach + target head radius +
    # 30 px margin, measured in staging px at the target's depth
    # through the shot camera (a fixed world offset cannot do
    # this -- px-per-unit varies with the shot camera, and a
    # 0.9-unit offset overlapped the heads in a medium shot). The
    # gap lets the strike reach the target's near surface with a
    # nearly-straight limb while the head discs stay clear.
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
            _tcx, _tgy, _th = char_metrics(
                shot_cam, world_xs[_tnm], world_zs[_tnm],
                base_scale=char_scales[_tnm])
            _acx, _agy, _ah = char_metrics(
                shot_cam, world_xs[_tnm], world_zs[_tnm],
                base_scale=char_scales[_n])
            _ux, _uy, _uh = char_metrics(
                shot_cam, world_xs[_tnm] + 1.0, world_zs[_tnm],
                base_scale=char_scales[_tnm])
            _px_per_unit = abs(_ux - _tcx) or 1.0
            _cd_att = _char_by_name.get(_n)
            _cd_tgt = _char_by_name.get(_tnm)
            _drawn_att = _ah * (
                _drawn_height_factor(_cd_att[1]) if _cd_att else 1.0)
            _drawn_tgt = _th * (
                _drawn_height_factor(_cd_tgt[1]) if _cd_tgt else 1.0)
            _gap_px = (0.9 * 0.283 * _drawn_att
                       + 0.17 * _drawn_tgt + 30.0)
            _sx = world_xs[_tnm] + _side * _gap_px / _px_per_unit
            world_xs[_n] = _sx
            _combat_staging[_n] = (_sx, world_zs[_n], _side)
    # ---- Round-7 shield staging: the protected character hides'''
assert src.count(old) == 1, f"insert anchor: {src.count(old)}"
src = src.replace(old, new, 1)
p.write_text(src, encoding="utf-8")
print("combat staging relocated with camera-aware gap")
