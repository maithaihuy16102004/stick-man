"""R17-4b (R16-O1): held-prop head clearance. Assert-guarded."""
from pathlib import Path

p = Path.home() / "workspace" / "agent" / "ai_clip_studio" / "product_renderer.py"
t = p.read_text(encoding="utf-8")

# E1: helper after the audit predicate.
old1 = '''    return (math.hypot(point[0] - head[0], point[1] - head[1])
            < head_r + 0.05 * float(H))
'''
new1 = old1 + '''

def _clear_head(prop_xy, head_xy, head_r: float, H: float,
                facing: int = 1):
    """Push a drawn prop point out of a head disc.

    Round 17 (R16-O1): the correction for the head-intrusion
    audit's predicate (_prop_intrudes_head). A point inside the
    disc + 0.05H margin moves radially outward to the disc edge
    + margin + 8px; a point already clear is untouched. A point
    exactly at the head centre pushes along ``facing``. The push
    is continuous in the prop position, so no pops.
    """
    if head_r <= 0:
        return prop_xy
    _dx, _dy = prop_xy[0] - head_xy[0], prop_xy[1] - head_xy[1]
    _dist = math.hypot(_dx, _dy)
    _target = head_r + 0.05 * float(H) + 8.0
    if _dist >= _target:
        return prop_xy
    if _dist <= 0.0:
        return (head_xy[0] + facing * _target, head_xy[1])
    _s = _target / _dist
    return (head_xy[0] + _dx * _s, head_xy[1] + _dy * _s)
'''
assert t.count(old1) == 1, t.count(old1)
t = t.replace(old1, new1)

# E2: machine-draw loop, after the bag hang, before the tip.
old2 = '''                if _machine_kinds[_pid] == "bag" and _mstate in (
                        "GRASPED", "ATTACHED_TO_HAND", "IN_USE") \\
                        and _holder_name in chars:
                    # A carried bag hangs below the holding hand.
                    _my += 68.0 * chars[_holder_name].H / 560.0
                _tip = None
'''
new2 = '''                if _machine_kinds[_pid] == "bag" and _mstate in (
                        "GRASPED", "ATTACHED_TO_HAND", "IN_USE") \\
                        and _holder_name in chars:
                    # A carried bag hangs below the holding hand.
                    _my += 68.0 * chars[_holder_name].H / 560.0
                # Round 17 (R16-O1): held-prop head clearance.
                # A small prop centred on a hand raised beside a
                # face draws across the eye/cheek (Loop 02: the
                # key over Ba Tu's eye, An's temple). Push the
                # DRAW position radially out of every head disc
                # it intrudes; the hand never moves. Shield /
                # hammer / bag keep their choreographed
                # presentations. Before the tip: tips follow the
                # cleared position.
                if _mstate in ("GRASPED", "ATTACHED_TO_HAND",
                               "IN_USE") \\
                        and _machine_kinds[_pid] not in (
                            "shield", "hammer", "bag"):
                    for _nm2, _jj2 in joints_pre.items():
                        if _nm2 not in chars:
                            continue
                        _hc2 = _jj2.get("head")
                        if _hc2 is None:
                            continue
                        _mx, _my = _clear_head(
                            (_mx, _my), _hc2,
                            float(getattr(chars[_nm2], "head_r",
                                          0.0)),
                            float(chars[_nm2].H))
                _tip = None
'''
assert t.count(old2) == 1, t.count(old2)
t = t.replace(old2, new2)

# E3: legacy branch, before the draw.
old3 = '''            _draw_prop(d, wx, wy,
                       kind=shot.get("prop_kind") or "wallet")
'''
new3 = '''            # Round 17 (R16-O1): head clearance for the
            # legacy draw too (same rule as the machine path;
            # the disc test gates it, so ground rests only move
            # when a head is at ground level beside them).
            if (shot.get("prop_kind") or "wallet") not in (
                    "shield", "hammer", "bag"):
                for _nm2, _jj2 in joints_now.items():
                    if _nm2 not in chars:
                        continue
                    _hc2 = _jj2.get("head")
                    if _hc2 is None:
                        continue
                    wx, wy = _clear_head(
                        (wx, wy), _hc2,
                        float(getattr(chars[_nm2], "head_r", 0.0)),
                        float(chars[_nm2].H))
            _draw_prop(d, wx, wy,
                       kind=shot.get("prop_kind") or "wallet")
'''
assert t.count(old3) == 1, t.count(old3)
t = t.replace(old3, new3)

p.write_text(t, encoding="utf-8")
print("R17-4b edits applied")
