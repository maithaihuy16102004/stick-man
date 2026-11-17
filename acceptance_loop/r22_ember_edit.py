"""Round 22-1: ember persistence -- drag + slower cooling.

Diagnosis: secondary dots do NOT fall (gravity is far too weak
vs vy); they RISE and DRIFT out of the burst neighbourhood and
cool dark, so the tester's air-window diff reads 0 from ~f35
while the mechanism still draws them through f48. Fix:
(a) drag on the secondary trajectory only (effective time
saturates, dots hover near the contact); the primary stream
is byte-untouched. (b) quadratic ember cooling (hold hot
longer) + bright core to age_frac 0.6.
"""
import re
import sys
from pathlib import Path

P = Path("/home/hatch/workspace/agent/ai_clip_studio/environment_v2.py")
src = P.read_text(encoding="utf-8")
orig = src


def rep(old, new, count=1):
    global src
    assert src.count(old) == count, (old[:60], src.count(old))
    src = src.replace(old, new)


# (1) Drag constant next to the secondary lifetime.
rep("_SECONDARY_BURST_LIFETIME = 24  # frames\n",
    "_SECONDARY_BURST_LIFETIME = 24  # frames\n"
    "_EMBER_DRAG_TAU = 8.0  # frames; secondary flight saturates "
    "(round 22)\n")

# (2) Drag in burst_positions, secondary branch only. The anchor
# includes the lift-scaled vy + the _life append: unique to
# burst_positions (spark/debris paths share the pos shape).
rep("""        vy = rng.uniform(_SPARK_VY_MIN, _SPARK_VY_MAX) * speed \\
            * rng.uniform(1.0, 1.6) * lift
        t = float(age)
        pos = (ox + vx * t,
               oy + vy * t - 0.5 * _SPARK_GRAVITY * t * t,
               oz + vz * t)
        out.append((pos, age / _life, (vx, vy, vz)))""",
    """        vy = rng.uniform(_SPARK_VY_MIN, _SPARK_VY_MAX) * speed \\
            * rng.uniform(1.0, 1.6) * lift
        t = float(age)
        if secondary:
            # Round 22: embers drag. Air resistance + buoyancy
            # saturate the flight (effective time -> tau), so
            # the dots hover near the contact instead of rising
            # and drifting out of the burst neighbourhood. The
            # primary keeps the exact ballistic path.
            t = _EMBER_DRAG_TAU * (
                1.0 - math.exp(-t / _EMBER_DRAG_TAU))
        pos = (ox + vx * t,
               oy + vy * t - 0.5 * _SPARK_GRAVITY * t * t,
               oz + vz * t)
        out.append((pos, age / _life, (vx, vy, vz)))""")

# (3) Quadratic cooling + longer bright core in _draw_ember.
rep("""    colour = tuple(
        int(round(_EMBER_HOT[ch] * (1.0 - age_frac)
                  + _EMBER_COOL[ch] * age_frac))
        for ch in range(3))""",
    """    # Round 22: quadratic cooling -- the dot holds its hot
    # colour through most of its life and cools late, so late
    # embers stay visible against the forge instead of going
    # dark while still airborne.
    _cool = age_frac * age_frac
    colour = tuple(
        int(round(_EMBER_HOT[ch] * (1.0 - _cool)
                  + _EMBER_COOL[ch] * _cool))
        for ch in range(3))""")
rep("""    if age_frac < 0.5:
        draw.ellipse([x - 1, y - 1, x + 1, y + 1],
                     fill=(255, 240, 200))""",
    """    if age_frac < 0.6:
        draw.ellipse([x - 1, y - 1, x + 1, y + 1],
                     fill=(255, 240, 200))""")

assert src != orig
P.write_text(src, encoding="utf-8")
print("r22 ember edit applied")
