"""R21 effects completion (environment_v2): ember secondary burst +
debris variety that survives measurement.

Why (tester R20): the secondary burst drew identical streaks in
identical colours on the primary's tail, so it read as "denser
primary" (no wider/lower signature); the debris radius/cool
steps (1 px, 0.1) were swamped by the uniform landed glow, so
ground-window size distributions overlapped.

Changes:
1. The secondary burst gets its OWN lifetime (24 frames vs the
   primary's 12) and renders as EMBERS -- round cooling dots
   with a bright core -- via a new _draw_ember path, so the
   second spray is visible as its own event and persists 12
   frames after the primary dies. The primary stream is
   untouched (same salt, same positions, same age_frac).
2. Debris fragments get wider per-fragment steps from a pure
   _debris_style(di, strike_index): radius boost {0,2,4}
   (r 4/6/8 px) and cool scale {0.5,0.75,1.0,1.25}, shifted
   per strike so strikes do not repeat the assignment. The
   landed floor glow scales with the fragment radius, so the
   variety survives in the ground window instead of being
   swamped by uniform glows.
"""
from pathlib import Path

p = Path("ai_clip_studio/environment_v2.py")
t = p.read_text()

# 1. Secondary lifetime constant beside the delay/count.
old1 = '''_SECONDARY_BURST_DELAY = 6  # frames after contact: the second spray
_SECONDARY_BURST_COUNT = 6'''
new1 = '''_SECONDARY_BURST_DELAY = 6  # frames after contact: the second spray
_SECONDARY_BURST_COUNT = 6
# Round 21: embers outlive the 12-frame primary by 12 frames,
# so the second spray has a persistence window (burst ages
# 13-29) where it is the only burst left in the frame.
_SECONDARY_BURST_LIFETIME = 24  # frames'''
assert t.count(old1) == 1, t.count(old1)
t = t.replace(old1, new1)

# 2. burst_positions: per-kind lifetime + age_frac.
old2 = '''    Same ``(position, age_frac, velocity)`` shape as
    ``spark_positions``. All sparks are born at the element centre
    (the anvil contact point) at age 0 and fly outward on ballistic
    paths ~3x faster than the ambient field, cooling with age.
    Deterministic per (element, strike_index, age): each strike
    gets its own seeded spray, so repeated strikes do not replay
    the same pattern. Ages outside [0, _SPARK_BURST_LIFETIME)
    return [] (the burst is dead).

    Round 20: ``secondary=True`` is the second spray -- the
    ricochet burst a strike throws a beat later: slower, lower
    and wider than the primary, seeded separately so it never
    replays the primary's pattern.
    """
    age = int(age_frames)
    if age < 0 or age >= _SPARK_BURST_LIFETIME:
        return []'''
new2 = '''    Same ``(position, age_frac, velocity)`` shape as
    ``spark_positions``. All sparks are born at the element centre
    (the anvil contact point) at age 0 and fly outward on ballistic
    paths ~3x faster than the ambient field, cooling with age.
    Deterministic per (element, strike_index, age): each strike
    gets its own seeded spray, so repeated strikes do not replay
    the same pattern. Ages outside the burst's own lifetime
    return [] (the burst is dead): 12 frames for the primary,
    24 for the secondary (round 21).

    Round 20: ``secondary=True`` is the second spray -- the
    ricochet burst a strike throws a beat later: slower, lower
    and wider than the primary, seeded separately so it never
    replays the primary's pattern. Round 21: it renders as
    embers (see _draw_ember), not streaks.
    """
    age = int(age_frames)
    _life = (_SECONDARY_BURST_LIFETIME if secondary
             else _SPARK_BURST_LIFETIME)
    if age < 0 or age >= _life:
        return []'''
assert t.count(old2) == 1, t.count(old2)
t = t.replace(old2, new2)

old3 = '''        out.append((pos, age / _SPARK_BURST_LIFETIME, (vx, vy, vz)))'''
new3 = '''        out.append((pos, age / _life, (vx, vy, vz)))'''
assert t.count(old3) == 1, t.count(old3)
t = t.replace(old3, new3)

# 3. _draw_ember + _ember_radii after _draw_streak.
old4 = '''    draw.line([(x0, y0), (x1, y1)], fill=colour, width=line_w)
    if head_dot:
        r = 2 if width >= 1280 else 1
        draw.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=colour)'''
new4 = '''    draw.line([(x0, y0), (x1, y1)], fill=colour, width=line_w)
    if head_dot:
        r = 2 if width >= 1280 else 1
        draw.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=colour)


_EMBER_HOT = (255, 205, 130)
_EMBER_COOL = (190, 60, 15)


def _ember_radii(positions, width):
    """Per-ember dot radius from the burst's own speed spread.

    Round 21: the fastest ember draws the biggest dot. Relative
    to the burst's own min/max speed (the _burst_streak_styles
    precedent), so every secondary spray gets a spread.
    Deterministic: a pure function of the positions list."""
    speeds = [math.sqrt(vel[0] ** 2 + vel[1] ** 2 + vel[2] ** 2)
              for (_p, _a, vel) in positions]
    if not speeds:
        return []
    lo, hi = min(speeds), max(speeds)
    span = hi - lo if hi > lo else 1.0
    r_lo, r_hi = (2.0, 5.0) if width >= 1280 else (1.0, 3.0)
    return [r_lo + (r_hi - r_lo) * (s - lo) / span for s in speeds]


def _draw_ember(draw, camera, pos, age_frac, width, height, radius):
    """One secondary-burst ember: a round cooling dot.

    Round 21: embers are DOTS, not streaks -- the second spray
    must read as its own event, not as a denser primary. The
    dot cools hot amber -> deep ember with ``age_frac`` and
    carries a bright core while young. Skipped off-frame."""
    x, y, _, vis = camera.project(pos, width, height)
    if not vis:
        return
    colour = tuple(
        int(round(_EMBER_HOT[ch] * (1.0 - age_frac)
                  + _EMBER_COOL[ch] * age_frac))
        for ch in range(3))
    r = max(1.0, float(radius))
    draw.ellipse([x - r, y - r, x + r, y + r], fill=colour)
    if age_frac < 0.5:
        draw.ellipse([x - 1, y - 1, x + 1, y + 1],
                     fill=(255, 240, 200))'''
assert t.count(old4) == 1, t.count(old4)
t = t.replace(old4, new4)

# 4. _draw_sparks: secondary draws embers; debris uses _debris_style.
old5 = '''        # Round 20: the primary burst plus, a beat later, the
        # secondary ricochet spray (derived from the primary's
        # age/index -- no new renderer keys). Each burst draws
        # with per-streak styles from its own velocity spread.
        _bursts = [(burst_positions(el, int(burst_age),
                                    strike_index), 3.5, 2.5)]
        _age2 = int(burst_age) - _SECONDARY_BURST_DELAY
        if _age2 >= 0:
            _bursts.append((burst_positions(
                el, _age2, strike_index, secondary=True),
                2.5, 1.5))
        for _positions, _tail0, _tail1 in _bursts:
            _styles = _burst_streak_styles(_positions)
            for (_pos, _age_frac, _vel), (_mult, _boost, _dot) \\
                    in zip(_positions, _styles):
                # Fast sparks draw long streaks; the streak
                # shrinks as the burst cools, so the burst
                # fades instead of vanishing mid-flight at
                # the lifetime cut.
                _draw_streak(draw, camera, _pos, _vel,
                             (_tail0 - _tail1 * _age_frac) * _mult,
                             _age_frac, width, height,
                             line_w + _boost, head_dot=_dot)'''
new5 = '''        # Round 20: the primary burst, drawn with per-streak
        # styles from its own velocity spread. Fast sparks draw
        # long streaks; the streak shrinks as the burst cools,
        # so the burst fades instead of vanishing mid-flight
        # at the lifetime cut.
        _primary = burst_positions(el, int(burst_age), strike_index)
        _styles = _burst_streak_styles(_primary)
        for (_pos, _age_frac, _vel), (_mult, _boost, _dot) \\
                in zip(_primary, _styles):
            _draw_streak(draw, camera, _pos, _vel,
                         (3.5 - 2.5 * _age_frac) * _mult,
                         _age_frac, width, height,
                         line_w + _boost, head_dot=_dot)
        # Round 21: the secondary ricochet spray (derived from
        # the primary's age/index -- no new renderer keys)
        # draws as EMBERS -- round cooling dots, not streaks --
        # so it reads as its own event and persists 12 frames
        # past the primary's death.
        _age2 = int(burst_age) - _SECONDARY_BURST_DELAY
        if _age2 >= 0:
            _secondary = burst_positions(
                el, _age2, strike_index, secondary=True)
            for (_pos, _age_frac, _vel), _r in zip(
                    _secondary, _ember_radii(_secondary, width)):
                _draw_ember(draw, camera, _pos, _age_frac,
                            width, height, _r)'''
assert t.count(old5) == 1, t.count(old5)
t = t.replace(old5, new5)

old6 = '''        for _di, (pos, cool_frac, landed) in enumerate(
                debris_positions(el, int(debris_age), strike_index)):
            # Round 20: fragment size + cooling vary by index.
            _draw_debris(img, draw, camera, pos, cool_frac, landed,
                         width, height, radius_boost=_di % 3,
                         cool_scale=0.7 + 0.1 * (_di % 4))'''
new6 = '''        for _di, (pos, cool_frac, landed) in enumerate(
                debris_positions(el, int(debris_age), strike_index)):
            # Round 21: fragment size + cooling vary WIDELY per
            # fragment (see _debris_style) -- the round-20 steps
            # (1 px, 0.1) were swamped by the uniform landed glow.
            _boost, _cool = _debris_style(_di, strike_index)
            _draw_debris(img, draw, camera, pos, cool_frac, landed,
                         width, height, radius_boost=_boost,
                         cool_scale=_cool)'''
assert t.count(old6) == 1, t.count(old6)
t = t.replace(old6, new6)

# 5. _debris_style helper + glow scaling in _draw_debris.
old7 = '''def _draw_debris(img, draw, camera, pos, cool_frac, landed,
                 width, height, radius_boost: int = 0,
                 cool_scale: float = 1.0):'''
new7 = '''def _debris_style(di, strike_index):
    """(radius_boost, cool_scale) for debris fragment ``di``.

    Round 21: WIDE steps -- radius boost {0, 2, 4} (dot radius
    4/6/8 px at full frame) and cool scale {0.5, 0.75, 1.0,
    1.25} (the fastest-cooling fragments go dark early) --
    shifted per strike so repeated strikes do not repeat the
    same assignment. Deterministic: a pure function of the
    fragment ordinal and strike index."""
    _boosts = (0, 2, 4)
    _cools = (0.5, 0.75, 1.0, 1.25)
    return (_boosts[(di + strike_index) % 3],
            _cools[(di + 2 * strike_index) % 4])


def _draw_debris(img, draw, camera, pos, cool_frac, landed,
                 width, height, radius_boost: int = 0,
                 cool_scale: float = 1.0):'''
assert t.count(old7) == 1, t.count(old7)
t = t.replace(old7, new7)

old8 = '''    r = (4 if width >= 1280 else 3) + radius_boost
    if landed and cool_frac < 0.6:'''
new8 = '''    r = (4 if width >= 1280 else 3) + radius_boost
    if landed and cool_frac < 0.6:
        # Round 21: the floor glow scales with the fragment
        # radius -- a uniform glow swamped the size variety.
        _glow_scale = r / (4.0 if width >= 1280 else 3.0)'''
assert t.count(old8) == 1, t.count(old8)
t = t.replace(old8, new8)

old9 = '''        for ring, frac in ((12, 0.25), (8, 0.45), (5, 0.70)):
            glow = tuple(
                int(round(colour[ch] * frac + floor[ch] * (1.0 - frac)))
                for ch in range(3))
            draw.ellipse([x - ring, y - ring * 0.45,
                          x + ring, y + ring * 0.45], fill=glow)'''
new9 = '''        for ring, frac in ((12, 0.25), (8, 0.45), (5, 0.70)):
            glow = tuple(
                int(round(colour[ch] * frac + floor[ch] * (1.0 - frac)))
                for ch in range(3))
            _ring = ring * _glow_scale
            draw.ellipse([x - _ring, y - _ring * 0.45,
                          x + _ring, y + _ring * 0.45], fill=glow)'''
assert t.count(old9) == 1, t.count(old9)
t = t.replace(old9, new9)

p.write_text(t)
print("R21 effects env edits applied")
