"""R17-3 (L02-D3): worn-bag presentation. Assert-guarded; writes
only if every assert passes."""
from pathlib import Path

p = Path.home() / "workspace" / "agent" / "ai_clip_studio" / "product_renderer.py"
t = p.read_text(encoding="utf-8")

# E1: possession helper after _incoming_holder.
old1 = '''        elif action in ("PUT_AWAY", "RELEASE"):
            holder = None
    return holder
'''
new1 = '''        elif action in ("PUT_AWAY", "RELEASE"):
            holder = None
    return holder


def _worn_bag_owner(all_events, pid, t, id_to_name):
    """Owner NAME possessing a bag at time ``t``, or None.

    Round 17 (L02-D3): possession for the worn-bag presentation.
    Like _incoming_holder, but CARRY counts: carrying/wearing a
    bag IS possessing it, while the grasp-hold tracking behind
    the state machine only follows hand grasps. A bag the owner
    puts down (PUT_AWAY/RELEASE/PLACE) stops being worn; a
    handover transfers possession to the receiver. When the
    earliest event for the bag is a CARRY/HOLD (an ongoing state
    the script describes, not an acquisition), the carrier owns
    it from the start -- before any event has ended, the default
    governs; once events have ended, the walk governs. A bag
    first acquired by PICK_UP/TAKE_OUT has no default owner.
    """
    evs = sorted(
        (e for e in all_events if isinstance(e, dict)
         and e.get("prop_id") == pid and _event_time_trusted(e)),
        key=lambda e: float(e.get("start_time", 0.0)))
    if not evs:
        return None
    default = None
    if evs[0].get("action_type") in ("CARRY", "HOLD", "HOLD_PEN"):
        default = id_to_name.get(str(evs[0].get("actor_id")))
    owner = None
    any_ended = False
    for event in sorted(
            evs, key=lambda e: float(e.get("end_time", 0.0))):
        if float(event.get("end_time", 0.0)) > t + 1e-9:
            break
        any_ended = True
        action = event.get("action_type")
        if action == "HAND_OVER":
            owner = event.get("target_id")
        elif action in ("PICK_UP", "TAKE_OUT", "HOLD", "HOLD_PEN",
                        "CARRY"):
            owner = event.get("actor_id")
        elif action in ("PUT_AWAY", "RELEASE", "PLACE"):
            owner = None
    if any_ended:
        return id_to_name.get(str(owner)) if owner is not None \
            else None
    return default
'''
assert t.count(old1) == 1, t.count(old1)
t = t.replace(old1, new1)

# E2: worn-bag pid list in _render_shot.
old2 = '''    _prop_dicts = {str(p["id"]): p for p in package.get("props") or []
                   if isinstance(p, dict) and p.get("id")}
'''
new2 = '''    _prop_dicts = {str(p["id"]): p for p in package.get("props") or []
                   if isinstance(p, dict) and p.get("id")}
    # Round 17 (L02-D3): bag-kind props get the worn presentation
    # when no event stages them this frame (see _build_frame).
    _worn_bag_pids = [str(_pid) for _pid, _pd in _prop_dicts.items()
                      if infer_prop_kind(_pd) == "bag"]
'''
assert t.count(old2) == 1, t.count(old2)
t = t.replace(old2, new2)

# E3a: legacy-drawn flag init.
old3a = '''        wx, wy = None, None
        _home_x = staging[actor] + 220 if actor in staging else W // 2
        if _prop_machine is not None:
'''
new3a = '''        wx, wy = None, None
        _legacy_drew = False
        _home_x = staging[actor] + 220 if actor in staging else W // 2
        if _prop_machine is not None:
'''
assert t.count(old3a) == 1, t.count(old3a)
t = t.replace(old3a, new3a)

# E3b: flag set in the legacy branch.
old3b = '''        elif has_prop and joints_now:
            d = ImageDraw.Draw(img, "RGBA")
'''
new3b = '''        elif has_prop and joints_now:
            _legacy_drew = True
            d = ImageDraw.Draw(img, "RGBA")
'''
assert t.count(old3b) == 1, t.count(old3b)
t = t.replace(old3b, new3b)

# E4: the worn-bag draw block.
old4 = '''            _draw_prop(d, wx, wy,
                       kind=shot.get("prop_kind") or "wallet")
        # Grip telemetry draws (sprint section 10): every prop draw
'''
new4 = '''            _draw_prop(d, wx, wy,
                       kind=shot.get("prop_kind") or "wallet")
        # Round 17 (L02-D3): worn bags. A bag the owner possesses
        # but no event stages this frame is pocket-hidden by the
        # machine -- invisible for whole shots (Loop 02: An's
        # letter bag). Draw it worn: a diagonal strap over the
        # torso + the bag at the hip, following the owner's live
        # joints. Skipped when the machine or the legacy path
        # drew the prop this frame (an actively staged bag keeps
        # its staged presentation), and at top-view elevations
        # (rig joints do not project there -- the R16-2a gap).
        if _worn_bag_pids and _char_elev_deg < 45.0:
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
                           w=_fw * _sc, h=_fh * _sc)
        # Grip telemetry draws (sprint section 10): every prop draw
'''
assert t.count(old4) == 1, t.count(old4)
t = t.replace(old4, new4)

p.write_text(t, encoding="utf-8")
print("R17-3 edits applied: E1 helper, E2 pids, E3 flag, E4 draw block")
