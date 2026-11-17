"""R19 R18-D1: the R6-D4 head-clearance pass separated STATIC
standing boxes, but locomotion carries the head up to 380 px
from the staging mark. Separate the SWEPT head ranges instead:
compiled windows replay through _swept_x_for_actor, legacy cue
walks/runs travel their step toward the other character, and
both ends grow by the gait-lean allowance. Assert-guarded.
"""
from pathlib import Path

AGENT = Path("/home/hatch/workspace/agent")


def edit(path, old, new):
    p = AGENT / path
    text = p.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path, text.count(old), old[:70])
    p.write_text(text.replace(old, new), encoding="utf-8")
    print("edited", path)


P = "ai_clip_studio/product_renderer.py"

# --- E1: module-level swept-head-range helper, next to the
# locomotion replay it builds on. ---
edit(
    P,
    '''        _pos += _step * _d
        _lo = min(_lo, _pos)
        _hi = max(_hi, _pos)
    return _lo, _hi''',
    '''        _pos += _step * _d
        _lo = min(_lo, _pos)
        _hi = max(_hi, _pos)
    return _lo, _hi


_HEAD_LEAN_ALLOWANCE_FRAC = 0.09


def _swept_head_range(windows, start_x, direction, gh,
                      legacy_end=None):
    """Swept head-centre x-range (lo, hi) for one character.

    Round 19 (R18-D1): the R6-D4 head-clearance pass separated
    STATIC standing boxes, but locomotion carries the head up
    to 380 px from the staging mark (Loop 02 #17: a 320 px
    legacy walk; #19: a 380 px compiled run -- both into the
    neighbour's face). Compiled windows replay through
    _swept_x_for_actor; legacy_end is the absolute end x of a
    legacy cue walk/run (no compiled motion in the span).
    Whenever the character travels, both ends grow by the
    gait-lean allowance: the head leads the root by up to
    sin(0.40) x torso during a run.
    """
    lo, hi = _swept_x_for_actor(windows, start_x, direction)
    if legacy_end is not None:
        lo = min(lo, legacy_end)
        hi = max(hi, legacy_end)
    if hi > lo:
        allow = _HEAD_LEAN_ALLOWANCE_FRAC * gh
        lo -= allow
        hi += allow
    return lo, hi''',
)

# --- E2: the head-clearance pass separates swept ranges. ---
edit(
    P,
    '''    # ---- head-clearance separation (round 7 / R6-D4) ----
    # Adjacent standing boxes must not overlap: a neighbour's
    # hat brim (which extends to 1.15r, inside the standing
    # box) crossing a head edge reads as a layering defect.
    # Pairs are pushed apart in 0.1 world steps until the gap
    # reaches 0.2x the smaller head radius. Anchored characters
    # (anvil/furniture/shield staging) and the OTS foreground
    # listener never move; interaction pairs (one character's
    # event targets the other: give/hand-over/shield) are
    # supposed to stand close and are exempt. A push blocked
    # by the 40 px frame margin reverts and the pair is
    # recorded unresolved -- never silently left overlapping.''',
    '''    # ---- head-clearance separation (round 7 / R6-D4) ----
    # Adjacent standing boxes must not overlap: a neighbour's
    # hat brim (which extends to 1.15r, inside the standing
    # box) crossing a head edge reads as a layering defect.
    # Pairs are pushed apart in 0.1 world steps until the gap
    # reaches 0.2x the smaller head radius. Anchored characters
    # (anvil/furniture/shield staging) and the OTS foreground
    # listener never move; interaction pairs (one character's
    # event targets the other: give/hand-over/shield) are
    # supposed to stand close and are exempt. A push blocked
    # by the 40 px frame margin reverts and the pair is
    # recorded unresolved -- never silently left overlapping.
    # Round 19 (R18-D1): the boxes above are STATIC, but
    # locomotion carries the head up to 380 px from the staging
    # mark, so a pair that clears standing still collides
    # mid-shot. The gap below is computed on SWEPT head ranges
    # (compiled replay + legacy cue travel + lean allowance),
    # re-projected every round like the static boxes were.''',
)
edit(
    P,
    '''        _hc_blocked: set = set()
        _hc_start = dict(world_xs)
        for _round in range(40):
            _boxes = {}
            for _n in names:
                _gx, _gy, _gh = char_metrics(
                    shot_cam, world_xs[_n], world_zs[_n],
                    base_scale=char_scales[_n])
                if _gh > 0:
                    _hw = max(0.34 * _gh / 2.0 + 20.0, 0.15 * _gh)
                    _boxes[_n] = (_gx, _gh, _hw)
            _ordered = sorted(_boxes, key=lambda _n: _boxes[_n][0])
            _pushed = False
            for _a, _b in zip(_ordered, _ordered[1:]):
                if frozenset((_a, _b)) in _interact_pairs:
                    continue
                _ax, _ah, _ahw = _boxes[_a]
                _bx, _bh, _bhw = _boxes[_b]
                _gap = (_bx - _bhw) - (_ax + _ahw)
                _need = 0.2 * min(0.34 * _ah / 2.0,
                                  0.34 * _bh / 2.0)''',
    '''        _hc_blocked: set = set()
        _hc_start = dict(world_xs)
        # Round 19 (R18-D1): locomotion replay inputs, mirroring
        # the pose section below. The shot direction runs toward
        # the other character; legacy cue travel fires only for
        # the actor, only when no compiled event covers the
        # span, with the pose section's own steps (walk 320 /
        # run 380 / board to the bus door).
        _hc_dir = 1
        if actor is not None and other is not None:
            _hc_dir = 1 if world_xs[other] > world_xs[actor] \\
                else -1
        _hc_legacy: dict = {}
        if shot.get("kind") == "action" and actor is not None \\
                and not _shot_events:
            _hc_cues = _effective_cues(shot, package)
            if "board" in _hc_cues:
                _hc_legacy[actor] = ("abs", float(sx(
                    BUS_DOOR_X, shot_cam)))
            elif "run" in _hc_cues:
                _hc_legacy[actor] = (
                    "dx", 380.0 * _hc_dir)
            elif any(c in _hc_cues
                     for c in ("walk", "walk_fast")):
                _hc_legacy[actor] = (
                    "dx", 320.0 * _hc_dir)
        for _round in range(40):
            _boxes = {}
            for _n in names:
                _gx, _gy, _gh = char_metrics(
                    shot_cam, world_xs[_n], world_zs[_n],
                    base_scale=char_scales[_n])
                if _gh > 0:
                    _hw = max(0.34 * _gh / 2.0 + 20.0, 0.15 * _gh)
                    _legacy_end = None
                    if _n in _hc_legacy:
                        _kind, _val = _hc_legacy[_n]
                        _legacy_end = _val if _kind == "abs" \\
                            else _gx + _val
                    _lo, _hi = _swept_head_range(
                        _per_actor.get(_n, []), _gx, _hc_dir,
                        _gh, _legacy_end)
                    _boxes[_n] = (_lo, _hi, _gh, _hw)
            _ordered = sorted(
                _boxes,
                key=lambda _n: (_boxes[_n][0] + _boxes[_n][1]) / 2.0)
            _pushed = False
            for _a, _b in zip(_ordered, _ordered[1:]):
                if frozenset((_a, _b)) in _interact_pairs:
                    continue
                _alo, _ahi, _ah, _ahw = _boxes[_a]
                _blo, _bhi, _bh, _bhw = _boxes[_b]
                _gap = (_blo - _bhw) - (_ahi + _ahw)
                _need = 0.2 * min(0.34 * _ah / 2.0,
                                  0.34 * _bh / 2.0)''',
)
print("ALL EDITS APPLIED")
