"""R20-3a + 3c: strike variety / secondary burst / debris variety /
animated smoke (environment_v2).

3a: burst_positions gains secondary=True (slower, lower, wider
second spray, seeded separately); _draw_sparks derives per-streak
tail/width/head-dot variety from each burst's own velocity spread
(no tuple-shape change); debris fragments vary in size and cooling
rate by index. 3c: smoke_positions + _draw_smoke animate smoke
elements per frame (rising, expanding, fading puffs, per-puff
lifetimes so the pattern is aperiodic); _SMOKE_KINDS marks the
animated set. Assert-guarded.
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
    "ai_clip_studio/environment_v2.py",
    '''def burst_positions(el, age_frames: int, strike_index: int = 0):
    """Flying contact-burst sparks ``age_frames`` after a strike.

    Same ``(position, age_frac, velocity)`` shape as
    ``spark_positions``. All sparks are born at the element centre
    (the anvil contact point) at age 0 and fly outward on ballistic
    paths ~3x faster than the ambient field, cooling with age.
    Deterministic per (element, strike_index, age): each strike
    gets its own seeded spray, so repeated strikes do not replay
    the same pattern. Ages outside [0, _SPARK_BURST_LIFETIME)
    return [] (the burst is dead).
    """
    age = int(age_frames)
    if age < 0 or age >= _SPARK_BURST_LIFETIME:
        return []
    extra = el.get("extra", {}) or {}
    count = int(extra.get("burst_count", _SPARK_BURST_COUNT))
    seed = int(extra.get("spark_seed", 1))
    ox, oy, oz = (float(v) for v in el["center"])
    out = []
    for i in range(count):
        rng = random.Random(seed * 7919 + strike_index * 104729 + i)
        ang = rng.uniform(0.0, 2.0 * math.pi)
        speed = rng.uniform(0.5, 1.0) * _SPARK_BURST_SPEED
        vx = math.cos(ang) * _SPARK_VX_MAX * speed
        vz = math.sin(ang) * _SPARK_VZ_MAX * speed
        # Upward-biased: every burst spark rises (a strike throws
        # sparks UP off the anvil; none dive into the floor).
        vy = rng.uniform(_SPARK_VY_MIN, _SPARK_VY_MAX) * speed \\
            * rng.uniform(1.0, 1.6)
        t = float(age)
        pos = (ox + vx * t,
               oy + vy * t - 0.5 * _SPARK_GRAVITY * t * t,
               oz + vz * t)
        out.append((pos, age / _SPARK_BURST_LIFETIME, (vx, vy, vz)))
    return out''',
    '''_SECONDARY_BURST_DELAY = 6  # frames after contact: the second spray
_SECONDARY_BURST_COUNT = 6


def burst_positions(el, age_frames: int, strike_index: int = 0,
                    secondary: bool = False):
    """Flying contact-burst sparks ``age_frames`` after a strike.

    Same ``(position, age_frac, velocity)`` shape as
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
        return []
    extra = el.get("extra", {}) or {}
    seed = int(extra.get("spark_seed", 1))
    ox, oy, oz = (float(v) for v in el["center"])
    if secondary:
        count = int(extra.get("burst2_count",
                              _SECONDARY_BURST_COUNT))
        salt = seed * 31337 + strike_index * 104729 + 3
        speed_scale, spread, lift = 0.55, 1.3, 0.5
    else:
        count = int(extra.get("burst_count", _SPARK_BURST_COUNT))
        salt = seed * 7919 + strike_index * 104729
        speed_scale, spread, lift = 1.0, 1.0, 1.0
    out = []
    for i in range(count):
        # Primary keeps its historical stream exactly; the
        # secondary steps by 7 so it never replays it.
        rng = random.Random(salt + (i * 7 if secondary else i))
        ang = rng.uniform(0.0, 2.0 * math.pi)
        speed = rng.uniform(0.5, 1.0) * _SPARK_BURST_SPEED \\
            * speed_scale
        vx = math.cos(ang) * _SPARK_VX_MAX * speed * spread
        vz = math.sin(ang) * _SPARK_VZ_MAX * speed * spread
        # Upward-biased: every burst spark rises (a strike throws
        # sparks UP off the anvil; none dive into the floor).
        vy = rng.uniform(_SPARK_VY_MIN, _SPARK_VY_MAX) * speed \\
            * rng.uniform(1.0, 1.6) * lift
        t = float(age)
        pos = (ox + vx * t,
               oy + vy * t - 0.5 * _SPARK_GRAVITY * t * t,
               oz + vz * t)
        out.append((pos, age / _SPARK_BURST_LIFETIME, (vx, vy, vz)))
    return out''',
)

edit(
    "ai_clip_studio/environment_v2.py",
    '''def _draw_streak(draw, camera, pos, vel, tail_frames, age_frac,
                 width, height, line_w):
    """One emissive motion streak: ``tail_frames`` back along
    ``vel`` from ``pos``, cooling hot -> ember with ``age_frac``.
    Skipped when both endpoints fall outside the frame."""
    tail = (pos[0] - vel[0] * tail_frames,
            pos[1] - vel[1] * tail_frames,
            pos[2] - vel[2] * tail_frames)
    x0, y0, _, vis0 = camera.project(tail, width, height)
    x1, y1, _, vis1 = camera.project(pos, width, height)
    if not (vis0 or vis1):
        return
    colour = tuple(
        int(round(_SPARK_HOT[ch] * (1.0 - age_frac)
                  + _SPARK_EMBER[ch] * age_frac))
        for ch in range(3))
    draw.line([(x0, y0), (x1, y1)], fill=colour, width=line_w)''',
    '''def _burst_streak_styles(positions):
    """Per-streak draw styles for one burst, from its own
    velocity spread (round 20: no two streaks in a burst share
    a shape). Returns ``(tail_mult, width_boost, head_dot)`` per
    streak: faster sparks draw longer, thicker streaks, and the
    fastest third carries a bright head dot. Relative to the
    burst's own min/max speed, so every strike -- primary or
    secondary -- gets a spread. Deterministic: a pure function
    of the positions list."""
    speeds = [math.sqrt(vel[0] ** 2 + vel[1] ** 2 + vel[2] ** 2)
              for (_p, _a, vel) in positions]
    if not speeds:
        return []
    lo, hi = min(speeds), max(speeds)
    span = hi - lo if hi > lo else 1.0
    out = []
    for speed in speeds:
        frac = (speed - lo) / span
        out.append((0.7 + 0.6 * frac,
                    1 if frac > 0.66 else 0,
                    frac > 0.66))
    return out


def _draw_streak(draw, camera, pos, vel, tail_frames, age_frac,
                 width, height, line_w, head_dot: bool = False):
    """One emissive motion streak: ``tail_frames`` back along
    ``vel`` from ``pos``, cooling hot -> ember with ``age_frac``.
    Skipped when both endpoints fall outside the frame. With
    ``head_dot`` the fastest sparks carry a bright head dot."""
    tail = (pos[0] - vel[0] * tail_frames,
            pos[1] - vel[1] * tail_frames,
            pos[2] - vel[2] * tail_frames)
    x0, y0, _, vis0 = camera.project(tail, width, height)
    x1, y1, _, vis1 = camera.project(pos, width, height)
    if not (vis0 or vis1):
        return
    colour = tuple(
        int(round(_SPARK_HOT[ch] * (1.0 - age_frac)
                  + _SPARK_EMBER[ch] * age_frac))
        for ch in range(3))
    draw.line([(x0, y0), (x1, y1)], fill=colour, width=line_w)
    if head_dot:
        r = 2 if width >= 1280 else 1
        draw.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=colour)''',
)

edit(
    "ai_clip_studio/environment_v2.py",
    '''def _draw_debris(img, draw, camera, pos, cool_frac, landed,
                 width, height):
    """One debris fragment: a bright dot, cooling hot -> ember ->
    dark with ``cool_frac``. Landed fragments still hot paint a
    small squashed glow on the floor beneath them (nested discs
    blended toward the floor tone sampled beside the ember), so
    the light lives on the floor the characters stand on. Skipped
    outside the frame or fully cooled."""
    if cool_frac >= 1.0:
        return''',
    '''def _draw_debris(img, draw, camera, pos, cool_frac, landed,
                 width, height, radius_boost: int = 0,
                 cool_scale: float = 1.0):
    """One debris fragment: a bright dot, cooling hot -> ember ->
    dark with ``cool_frac``. Landed fragments still hot paint a
    small squashed glow on the floor beneath them (nested discs
    blended toward the floor tone sampled beside the ember), so
    the light lives on the floor the characters stand on. Skipped
    outside the frame or fully cooled. Round 20: ``radius_boost``
    / ``cool_scale`` vary fragment size and cooling rate within
    a strike, so the debris is not six identical dots."""
    cool_frac = max(0.0, min(1.0, cool_frac * cool_scale))
    if cool_frac >= 1.0:
        return''',
)

edit(
    "ai_clip_studio/environment_v2.py",
    '''    r = 4 if width >= 1280 else 3
    if landed and cool_frac < 0.6:''',
    '''    r = (4 if width >= 1280 else 3) + radius_boost
    if landed and cool_frac < 0.6:''',
)

edit(
    "ai_clip_studio/environment_v2.py",
    '''    extra = el.get("extra", {}) or {}
    burst_age = extra.get("burst_age_frames")
    if burst_age is not None:
        strike_index = int(extra.get("burst_strike_index", 0))
        for pos, age_frac, vel in burst_positions(
                el, int(burst_age), strike_index):
            # Fast sparks draw long streaks; the streak shrinks as
            # the burst cools, so the burst fades instead of
            # vanishing mid-flight at the lifetime cut.
            _draw_streak(draw, camera, pos, vel,
                         3.5 - 2.5 * age_frac, age_frac,
                         width, height, line_w)
    # Round 11: debris outlives the burst (44 frames vs 12), so it
    # has its own age window. Without the extra keys there is no
    # debris and static renders are unchanged.
    debris_age = extra.get("debris_age_frames")
    if debris_age is not None:
        strike_index = int(extra.get("debris_strike_index", 0))
        for pos, cool_frac, landed in debris_positions(
                el, int(debris_age), strike_index):
            _draw_debris(img, draw, camera, pos, cool_frac, landed,
                         width, height)''',
    '''    extra = el.get("extra", {}) or {}
    burst_age = extra.get("burst_age_frames")
    if burst_age is not None:
        strike_index = int(extra.get("burst_strike_index", 0))
        # Round 20: the primary burst plus, a beat later, the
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
                             line_w + _boost, head_dot=_dot)
    # Round 11: debris outlives the burst (44 frames vs 12), so it
    # has its own age window. Without the extra keys there is no
    # debris and static renders are unchanged.
    debris_age = extra.get("debris_age_frames")
    if debris_age is not None:
        strike_index = int(extra.get("debris_strike_index", 0))
        for _di, (pos, cool_frac, landed) in enumerate(
                debris_positions(el, int(debris_age), strike_index)):
            # Round 20: fragment size + cooling vary by index.
            _draw_debris(img, draw, camera, pos, cool_frac, landed,
                         width, height, radius_boost=_di % 3,
                         cool_scale=0.7 + 0.1 * (_di % 4))''',
)

edit(
    "ai_clip_studio/environment_v2.py",
    '''_FLICKER_KINDS = frozenset(("fire", "flame"))''',
    '''_FLICKER_KINDS = frozenset(("fire", "flame"))
# Round 20: smoke elements animate per frame like flames (see
# _draw_smoke); the renderer excludes them from the baked
# background and draws them in _build_frame.
_SMOKE_KINDS = frozenset(("smoke",))


def smoke_positions(el, frame: int):
    """World positions + ages of a smoke element's puffs.

    Returns ``(position, age_frac, radius, alpha)`` per puff:
    puffs rise from the element centre, drift downwind (+x),
    expand and fade. Each puff has its OWN lifetime in
    [lifetime-6, lifetime+6] (the R9 sparks precedent), so the
    combined pattern is aperiodic in any shot. Deterministic:
    same (element, frame) -> same list. ``frame`` must be >= 0.
    ``extra`` carries ``smoke_count`` (default 5),
    ``smoke_lifetime`` (frames, default 48) and ``smoke_seed``
    (default: a stable hash of the element id, so different
    chimneys smoke differently).
    """
    extra = el.get("extra", {}) or {}
    count = int(extra.get("smoke_count", 5))
    lifetime = int(extra.get("smoke_lifetime", 48))
    seed = int(extra.get(
        "smoke_seed", _stable_seed(str(el.get("id", "")))))
    if count < 0 or lifetime <= 0:
        raise ValueError(
            f"smoke element {el.get('id')!r}: smoke_count must be "
            f">= 0 and smoke_lifetime > 0, got {count}/{lifetime}")
    frame_f = float(frame)
    if not math.isfinite(frame_f) or frame_f < 0:
        raise ValueError(f"smoke frame must be >= 0, got {frame!r}")
    frame_i = int(math.floor(frame_f))
    cx, cy, cz = (float(v) for v in el["center"])
    out = []
    for i in range(count):
        rng = random.Random(seed * 100003 + i * 31 + 7)
        life_i = max(1, lifetime + ((i * 5) % 13) - 6)
        birth = rng.randrange(life_i)
        ox = cx + rng.uniform(-0.15, 0.15)
        oz = cz + rng.uniform(-0.15, 0.15)
        vy = rng.uniform(0.020, 0.035)
        vx = rng.uniform(0.004, 0.012)
        vz = rng.uniform(-0.003, 0.003)
        wobble = rng.uniform(0.0, 2.0 * math.pi)
        radius0 = rng.uniform(0.25, 0.40)
        growth = rng.uniform(0.008, 0.014)
        alpha0 = rng.uniform(0.30, 0.45)
        age = (frame_i - birth) % life_i
        t = float(age)
        pos = (ox + vx * t + 0.08 * math.sin(wobble + t * 0.15),
               cy + vy * t,
               oz + vz * t)
        out.append((pos, age / life_i, radius0 + growth * t,
                    alpha0))
    return out


def _draw_smoke(img, draw, el, camera, width, height,
                frame: int = 0):
    """Draw one smoke element for ``frame``: soft grey puffs
    rising from the element centre, expanding and fading with
    age. Puffs draw on one shared layer, blurred once, so the
    smoke reads as a single soft plume rather than hard discs.
    The projection matches _draw_blob (centre + scale)."""
    puffs = smoke_positions(el, frame)
    if not puffs:
        return
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ldraw = ImageDraw.Draw(layer)
    colour = tuple(el["color"])[:3]
    drawn = False
    for pos, age_frac, radius, alpha0 in puffs:
        x, y, scale, vis = camera.project(pos, width, height)
        if not vis or scale <= 0:
            continue
        r = radius * scale
        if r < 2.0:
            continue
        # Fade in at birth, out at death; the middle of life
        # is the most opaque.
        alpha = alpha0 * min(1.0, age_frac * 4.0) \\
            * (1.0 - age_frac)
        if alpha <= 0.02:
            continue
        ldraw.ellipse([x - r, y - r * 0.75, x + r, y + r * 0.75],
                      fill=colour + (int(255 * alpha),))
        drawn = True
    if not drawn:
        return
    layer = layer.filter(ImageFilter.GaussianBlur(8))
    img.paste(layer, (0, 0), layer)''',
)
print("ALL EDITS APPLIED")
