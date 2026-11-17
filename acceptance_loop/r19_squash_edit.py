"""R19 animation gap 4: squash/stretch.

A general impact squash/stretch mechanism: a ``squash`` pose
channel (0 = rigid, the default -- every existing drawing is
byte-identical), a drawn-space projection in draw_character_v4
(heights above the ground line scale by (1 - sq), widths by
(1 + 0.6*sq) around the hip -- the big round head stays a
rigid circle and rides the squash, preserving the 0.34 head
ratio at all times), and the first consumer: hammer_strike
(anticipation stretch on the downswing, squash peaking just
after contact, overshoot stretch, settle). Assert-guarded.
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
    "ai_clip_studio/animation/rig.py",
    '''        self.pose = {
            "root_x": 960.0, "root_y": 900.0, "facing": 1,
            "torso_lean": 0.0, "head_look": 0.0, "head_pitch": 0.0,''',
    '''        self.pose = {
            "root_x": 960.0, "root_y": 900.0, "facing": 1,
            "torso_lean": 0.0, "head_look": 0.0, "head_pitch": 0.0,
            # Round 19: impact squash/stretch. 0 = rigid (the
            # default -- joints() ignores it; draw_character_v4
            # projects the drawn figure). + = squash (shorter,
            # wider), - = stretch (taller, narrower).
            "squash": 0.0,''',
)

edit(
    "ai_clip_studio/animation/character_art.py",
    '''    def _project(pt):
        return _elev_pt(_squash(pt))''',
    '''    # Round 19 (squash/stretch): the drawn figure compresses
    # toward the ground line by (1 - sq) and widens around the
    # hip by (1 + 0.6*sq). The head stays a rigid circle and
    # rides the squash (its centre is a projected point), so
    # the 0.34 head ratio holds at every squash value. sq = 0
    # (the default) is the exact previous drawing.
    _sq = max(-0.25, min(0.35, float(
        char.pose.get("squash", 0.0) or 0.0)))

    def _impact_pt(pt):
        if _sq == 0.0:
            return pt
        return (hip[0] + (pt[0] - hip[0]) * (1.0 + 0.6 * _sq),
                _ground_ref + (pt[1] - _ground_ref) * (1.0 - _sq))

    def _project(pt):
        return _impact_pt(_elev_pt(_squash(pt)))''',
)

edit(
    "ai_clip_studio/animation/primitives.py",
    '''        if u < HAMMER_CYCLE_RAISE_U:
            v = u / HAMMER_CYCLE_RAISE_U
            e = 1.0 - (1.0 - v) ** 2  # ease-out: decelerate into hold
            pos = (lerp(rest[0], raised[0], e),
                   lerp(rest[1], raised[1], e))
            lean = _start["lean"] - 0.08 * e
            look = _start["look"] + 0.05 * e
        elif u < HAMMER_CYCLE_HOLD_U:
            v = ((u - HAMMER_CYCLE_RAISE_U)
                 / (HAMMER_CYCLE_HOLD_U - HAMMER_CYCLE_RAISE_U))
            dip = math.sin(v * math.pi) * 0.008 * H
            pos = (raised[0], raised[1] + dip)
            lean = _start["lean"] - 0.08
            look = _start["look"] + 0.10
        elif u < HAMMER_CYCLE_STRIKE_U:
            v = ((u - HAMMER_CYCLE_HOLD_U)
                 / (HAMMER_CYCLE_STRIKE_U - HAMMER_CYCLE_HOLD_U))
            e = v * v  # ease-in: accelerate into the strike
            pos = (lerp(raised[0], strike_hand[0], e),
                   lerp(raised[1], strike_hand[1], e))
            lean = _start["lean"] + lerp(-0.08, 0.18, e)
            look = _start["look"] + lerp(0.10, 0.30, e)
        else:
            v = (u - HAMMER_CYCLE_STRIKE_U) / (1.0 - HAMMER_CYCLE_STRIKE_U)
            e = smoothstep(v)
            base = (lerp(strike_hand[0], rest[0], e),
                    lerp(strike_hand[1], rest[1], e))
            rebound = math.sin(v * math.pi) * 0.18
            pos = (base[0] + rebound * (raised[0] - rest[0]),
                   base[1] + rebound * (raised[1] - rest[1]))
            lean = _start["lean"] + lerp(0.18, 0.0, e)
            look = _start["look"] + lerp(0.30, 0.05, e)''',
    '''        # Round 19 (squash/stretch): the body stretches
        # slightly on the accelerating downswing, squashes on
        # impact (peaking ~2 frames after contact), overshoots
        # into a stretch, and settles by the cycle end. The
        # envelope is continuous at every phase boundary.
        squash = 0.0
        if u < HAMMER_CYCLE_RAISE_U:
            v = u / HAMMER_CYCLE_RAISE_U
            e = 1.0 - (1.0 - v) ** 2  # ease-out: decelerate into hold
            pos = (lerp(rest[0], raised[0], e),
                   lerp(rest[1], raised[1], e))
            lean = _start["lean"] - 0.08 * e
            look = _start["look"] + 0.05 * e
        elif u < HAMMER_CYCLE_HOLD_U:
            v = ((u - HAMMER_CYCLE_RAISE_U)
                 / (HAMMER_CYCLE_HOLD_U - HAMMER_CYCLE_RAISE_U))
            dip = math.sin(v * math.pi) * 0.008 * H
            pos = (raised[0], raised[1] + dip)
            lean = _start["lean"] - 0.08
            look = _start["look"] + 0.10
        elif u < HAMMER_CYCLE_STRIKE_U:
            v = ((u - HAMMER_CYCLE_HOLD_U)
                 / (HAMMER_CYCLE_STRIKE_U - HAMMER_CYCLE_HOLD_U))
            e = v * v  # ease-in: accelerate into the strike
            pos = (lerp(raised[0], strike_hand[0], e),
                   lerp(raised[1], strike_hand[1], e))
            lean = _start["lean"] + lerp(-0.08, 0.18, e)
            look = _start["look"] + lerp(0.10, 0.30, e)
            squash = -0.3 * _HAMMER_SQUASH * math.sin(v * math.pi)
        else:
            v = (u - HAMMER_CYCLE_STRIKE_U) / (1.0 - HAMMER_CYCLE_STRIKE_U)
            e = smoothstep(v)
            base = (lerp(strike_hand[0], rest[0], e),
                    lerp(strike_hand[1], rest[1], e))
            rebound = math.sin(v * math.pi) * 0.18
            pos = (base[0] + rebound * (raised[0] - rest[0]),
                   base[1] + rebound * (raised[1] - rest[1]))
            lean = _start["lean"] + lerp(0.18, 0.0, e)
            look = _start["look"] + lerp(0.30, 0.05, e)
            if v < 0.25:
                squash = _HAMMER_SQUASH * math.sin(
                    math.pi / 2.0 * v / 0.25)
            elif v < 0.60:
                squash = _HAMMER_SQUASH * math.cos(
                    math.pi / 2.0 * (v - 0.25) / 0.35)
            else:
                squash = (-0.4 * _HAMMER_SQUASH * math.sin(
                    math.pi * (v - 0.60) / 0.40))''',
)

edit(
    "ai_clip_studio/animation/primitives.py",
    '''        _set_hand(char, hand, pos, _start)
        char.set_pose(torso_lean=lean, head_look=look)
        return char
    return fn


def walk_mud(''',
    '''        _set_hand(char, hand, pos, _start)
        char.set_pose(torso_lean=lean, head_look=look, squash=squash)
        return char
    return fn


def walk_mud(''',
)

edit(
    "ai_clip_studio/animation/primitives.py",
    '''HAMMER_CYCLE_STRIKE_U = 0.60  # hammer_strike: head contacts surface''',
    '''HAMMER_CYCLE_STRIKE_U = 0.60  # hammer_strike: head contacts surface
# Round 19: impact squash magnitude for hammer_strike (fraction
# of the figure height above the ground line).
_HAMMER_SQUASH = 0.08''',
)
print("ALL EDITS APPLIED")
