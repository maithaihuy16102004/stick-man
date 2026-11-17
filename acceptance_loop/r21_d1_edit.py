"""R21-D1: skip the dressing loop for deferred-insert shots.

Root cause (probe r21_d1_probe.py): in Loop 02 #21 (ECU on the
key going into the lock) the dressing loop pushed An +0.3 m
chasing roadside dressing (bare_tree_2, treeline crown, fence)
that sits OUTSIDE the 3.4x insert crop. The lock is
world-static, so the staging move decoupled An's hands from
the lock: the insert anchor shifted +76 px, the crop followed,
and the head left the delivered frame (face px 48,372 -> 13).
The counterfactual (dressing disabled) restores the R19 crop.

Fix: a module-level predicate for deferred-insert shots
(object_insert, or ECU on a prop-manipulation event -- the
exact shots whose anchor branches leave subjects unset and
whose crop defers to telemetry). The dressing guard skips
those shots, and the R16 _ecu_prop_action definition is
rewritten through the same predicate (identical semantics:
_ECU-only at every use site).
"""
from pathlib import Path

p = Path("ai_clip_studio/product_renderer.py")
t = p.read_text()

# 1. Module helper before _insert_anchor_subjects.
old1 = '''    return [_x0, _y0, _x1, _y1], _record


def _insert_anchor_subjects(telemetry: list[dict],'''
new1 = '''    return [_x0, _y0, _x1, _y1], _record


def _deferred_insert_shot(shot, shot_events):
    """True when the shot's crop defers to the prop + hands.

    Round 21 (R20-D1): object_insert shots and extreme
    close-ups on a prop-manipulation event frame the PROP +
    HANDS (telemetry pass 2 / frame-0 insert box), never the
    room -- the anchor branches leave subjects unset for
    exactly these shots (see _defer_framing). Staging moves
    in such a shot decouple the holder's hands from a
    world-static prop, so the dressing loop must not run
    here. The ECU branch below is the single definition of
    the prop-action test; _ecu_prop_action calls this helper.
    """
    st = shot.get("shot_type")
    if st == "object_insert":
        return True
    if st != "extreme_close_up":
        return False
    return any(
        ((_ev.get("required_pose") or {}).get("primitive")
         in _PROP_ACTION_PRIMITIVES)
        and _ev.get("prop_id")
        for _ev in shot_events)


def _insert_anchor_subjects(telemetry: list[dict],'''
assert t.count(old1) == 1, t.count(old1)
t = t.replace(old1, new1)

# 2. Dressing-loop guard: skip deferred-insert shots.
old2 = '''    _dressing_moves: dict = {}
    _unresolved_dressing: list = []
    if (shot.get("shot_type") != "over_the_shoulder"
            and _dress_pkg is not None):'''
new2 = '''    _dressing_moves: dict = {}
    _unresolved_dressing: list = []
    # Round 21 (R20-D1): deferred-insert shots frame the prop
    # + hands, not the room -- staging moves decouple the
    # hands from a world-static prop and break the insert
    # anchor, while the dressing the loop chases sits outside
    # the insert crop anyway. Skip the loop for those shots.
    if (shot.get("shot_type") != "over_the_shoulder"
            and _dress_pkg is not None
            and not _deferred_insert_shot(shot, _shot_events)):'''
assert t.count(old2) == 1, t.count(old2)
t = t.replace(old2, new2)

# 3. _ecu_prop_action through the shared predicate (identical
# semantics: the conjunction keeps it ECU-only, as before).
old3 = '''    _ecu_prop_action = (
        _anchor_st == "extreme_close_up"
        and any(
            ((_ev.get("required_pose") or {}).get("primitive")
             in _PROP_ACTION_PRIMITIVES)
            and _ev.get("prop_id")
            for _ev in _shot_events))'''
new3 = '''    # Round 21 (R20-D1): the prop-action test lives in
    # _deferred_insert_shot (single definition); the ECU
    # conjunction keeps this flag ECU-only, as before.
    _ecu_prop_action = (
        _anchor_st == "extreme_close_up"
        and _deferred_insert_shot(shot, _shot_events))'''
assert t.count(old3) == 1, t.count(old3)
t = t.replace(old3, new3)

p.write_text(t)
print("R21-D1 edits applied")
