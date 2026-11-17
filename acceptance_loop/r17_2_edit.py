"""R17-2 (L02-D7): the legacy prop path respects the holder in EVERY
shot kind. Assert-guarded; writes only if every assert passes."""
from pathlib import Path

p = Path.home() / "workspace" / "agent" / "ai_clip_studio" / "product_renderer.py"
t = p.read_text(encoding="utf-8")

old = '''            elif shot["kind"] != "action":
                holder = shot.get("prop_holder")
                if holder in joints_now:
                    hx, hy = joints_now[holder]["hand_r"]
                    wx, wy = hx + 10, hy + 14
                else:
                    wx, wy = prop["x"] or _home_x, _prop_ground_y - 6
            else:
                wx, wy = prop["x"] or _home_x, _prop_ground_y - 6
'''
new = '''            else:
                # Round 17 (L02-D7): a held prop stays in the
                # holder's hand in EVERY shot kind. The old
                # action-kind branch dropped the prop on the
                # ground even when the shot declared a holder
                # and the event history said it was held (Loop
                # 02 #11/#17: the key on the ground / at the
                # frame corner while An held it). Event history
                # wins over the plan_shots holder: the handover
                # event, not the shot plan, decides who holds
                # the prop at this instant.
                _holder = None
                _pids0 = shot.get("props") or []
                if _pids0:
                    _hid = _incoming_holder(
                        _compiled_all, str(_pids0[0]), _t0)
                    if _hid is not None:
                        _holder = _id_to_name.get(str(_hid))
                if _holder is None:
                    _holder = shot.get("prop_holder")
                if _holder in joints_now:
                    hx, hy = joints_now[_holder]["hand_r"]
                    wx, wy = hx + 10, hy + 14
                else:
                    wx, wy = prop["x"] or _home_x, _prop_ground_y - 6
'''
assert t.count(old) == 1, t.count(old)
t = t.replace(old, new)
p.write_text(t, encoding="utf-8")
print("R17-2 edit applied")
