
# --- Combat / action primitives (Round 22, Mai order 2026-11-16) -------
# General action + fight system: the engine had NO combat verbs before
# this section (shield was defensive-only, hammer_strike smithing-only),
# and Mai's stories about other characters include fight scenes (e.g.
# Zeus SC09, the ten-year Titan war). Every primitive here is a general
# reusable motion driven by the script's own target/actor data -- never
# per-script code (the universal-code boundary).
#
# Shared structure (the shield/wave lessons apply throughout):
#   * targets are fixed from the CAPTURED start pose (no drift),
#   * incoming lean/look are inherited (no snap at t=0),
#   * hands/feet move through IK targets, all offsets via _s (height
#     scaled), facing-aware via the target direction,
#   * every strike runs ANTICIPATE -> STRIKE -> CONTACT -> RECOVER,
#     with the contact instant at COMBAT_CONTACT_U[primitive] -- the
#     same fraction the compiler uses for hit-react pairing and the
#     renderer uses for the impact overlay. The three consumers must
#     agree; test_combat_round22 asserts the table is total over the
#     strike primitives and the prop machine's THROW_RELEASE_U equals
#     COMBAT_CONTACT_U["throw_prop"].
#   * a strike whose target sits on the far side of the attacker's
#     facing turns toward the target during anticipation (turn_u
#     animation, the turn_to mechanism -- the fighter squares up
#     through the front view instead of snapping).
# Phase 1 limits (honest, documented -- not silent gaps):
#   * no travelling knockback step (hit_react flinches in place),
#   * no grapple/clinch primitive (two-body sustained contact),
#   * thrown props travel hand -> rest on a straight RELEASED path
#     (no ballistic arc yet), and THROW/FIRE do not auto-pair a
#     hit-react (projectile flight is phase 2),
#   * no combat staging pass: a strike extends toward the target and
#     the IK clamp stops it honestly at reach (the hammer_strike
#     "misses honestly" precedent); opponents staged out of reach
#     read through the impact overlay + hit-react, not the fist.

COMBAT_CONTACT_U = {
    "punch": 0.45,
    "kick": 0.50,
    "slash": 0.50,
    "thrust": 0.50,
    "throw_prop": 0.55,
    "fire_ranged": 0.50,
}

# Contact strikes: the compiler auto-pairs a HIT_REACT on a resolved
# character target. THROW/FIRE excluded (projectile flight, phase 2).
COMBAT_STRIKE_PRIMITIVES = frozenset(
    ("punch", "kick", "slash", "thrust"))

GAIT_CHARGE = dict(GAIT_RUN, lean=0.50, arm_amp=0.70)
GAIT_DODGE = dict(GAIT_DEFAULT, lean=0.20, arm_amp=0.55,
                  step_length_frac=0.30, stride_frac=0.30,
                  stride_length_frac=0.60, overlap=0.05)


def _combat_track(keys, u):
    """Piecewise-smoothstep interpolation over [(u, value), ...] keys.

    Values are scalars or (x, y) tuples; adjacent keys share their
    boundary value, so the track is continuous by construction.
    Clamps outside the key range.
    """
    if u <= keys[0][0]:
        return keys[0][1]
    for i in range(len(keys) - 1):
        u0, v0 = keys[i]
        u1, v1 = keys[i + 1]
        if u <= u1:
            v = smoothstep((u - u0) / max(u1 - u0, 1e-6))
            if isinstance(v0, tuple):
                return (lerp(v0[0], v1[0], v), lerp(v0[1], v1[1], v))
            return lerp(v0, v1, v)
    return keys[-1][1]


def _combat_face(char, state, target_x, t, anticip):
    """(turn_u, facing, turn_lean) for a strike toward target_x.

    Captures the facing once; when the target sits on the far side,
    turn_u animates 0 -> 1 over the anticipation window and facing
    flips at the midpoint (the turn_to mechanism). Returns (0.0,
    current facing, 0.0) when already facing the target.
    """
    if "face" not in state:
        f0 = char.pose.get("facing", 1)
        dirn = 1 if target_x >= char.pose["root_x"] else -1
        state["face"] = (f0, dirn, dirn != f0)
    f0, dirn, flip = state["face"]
    if not flip:
        return 0.0, f0, 0.0
    tu = smoothstep(min(1.0, t / max(anticip, 0.01)))
    facing = dirn if tu >= 0.5 else f0
    turn_lean = 0.08 * math.sin(math.pi * tu) * (1 if dirn > f0 else -1)
    return tu, facing, turn_lean


def _combat_capture(char, state, t, hand):
    """Shared strike capture: root/lean/look + guard spots + joints.

    Guard spots are fixed from the start pose (the shield lesson):
    upper/lower stacked guards in front of the chest. Returns the
    captured joints dict.
    """
    if "joints" not in state:
        state["root"] = (char.pose["root_x"], char.pose["root_y"])
        state["lean"] = char.pose.get("torso_lean", 0.0)
        state["look"] = char.pose.get("head_look", 0.0)
        joints = char.joints()
        state["joints"] = joints
        f = char.pose.get("facing", 1)
        head_x, head_y = joints["head"]
        hip_x, hip_y = joints["hip"]
        chest_x = head_x + (hip_x - head_x) * 0.55
        chest_y = head_y + (hip_y - head_y) * 0.55
        state["guard_up"] = (chest_x + f * _s(char, 55),
                             chest_y + _s(char, 40))
        state["guard_lo"] = (chest_x + f * _s(char, 55),
                             chest_y + _s(char, 100))
        state["chest"] = (chest_x, chest_y)
        state["facing0"] = f
    _hand_start(char, hand, state, t)
    _hand_start(char, "l" if hand == "r" else "r", state, t)
    return state["joints"]


def punch(char, target, duration, hand="r"):
    """Straight punch: coil back, drive the fist to the target, hold
    one beat at contact, recover to guard. The off hand guards the
    chest throughout. Contact at u 0.45."""
    state = {}
    other = "l" if hand == "r" else "r"

    def fn(t):
        u = min(1.0, max(0.0, t / max(duration, 0.01)))
        _combat_capture(char, state, t, hand)
        f = state["facing0"]
        turn_u, facing, turn_lean = _combat_face(
            char, state, target[0], t, 0.25 * duration)
        start = state["hand_" + hand]
        pullback = (start[0] - f * _s(char, 45), start[1] + _s(char, 10))
        hand_pos = _combat_track(
            [(0.0, start), (0.25, pullback), (0.45, target),
             (0.60, target), (1.0, state["guard_up"])], u)
        other_pos = _combat_track(
            [(0.0, state["hand_" + other]), (0.25, state["guard_lo"]),
             (1.0, state["guard_lo"])], u)
        _set_hand(char, hand, hand_pos, state)
        _set_hand(char, other, other_pos, state)
        lean = _combat_track(
            [(0.0, state["lean"]), (0.25, state["lean"] - 0.08),
             (0.45, state["lean"] + 0.18), (0.60, state["lean"] + 0.18),
             (1.0, state["lean"] + 0.05)], u) + turn_lean
        elbow = _combat_track(
            [(0.0, 0.6), (0.25, 0.9), (0.45, 0.05), (0.60, 0.05),
             (1.0, 0.5)], u)
        char.set_pose(
            root_x=state["root"][0], root_y=state["root"][1],
            torso_lean=lean, head_look=state["look"] - 0.05,
            facing=facing, turn_u=turn_u,
            **{"elbow_" + hand: elbow, "elbow_" + other: 0.7})
        return char
    return fn


def kick(char, target, duration, leg="r"):
    """Front kick: chamber the knee, drive the foot to the target,
    hold, plant. The support foot stays planted (IK); the arms
    spread for balance; the torso counter-leans back. Contact at
    u 0.50."""
    state = {}
    support = "l" if leg == "r" else "r"

    def fn(t):
        u = min(1.0, max(0.0, t / max(duration, 0.01)))
        if "joints" not in state:
            state["root"] = (char.pose["root_x"], char.pose["root_y"])
            state["lean"] = char.pose.get("torso_lean", 0.0)
            state["look"] = char.pose.get("head_look", 0.0)
            joints = char.joints()
            state["joints"] = joints
            f = char.pose.get("facing", 1)
            state["facing0"] = f
            state["foot_start"] = joints["foot_" + leg]
            state["foot_ground"] = joints["foot_" + leg]
            # Plant the support foot where it stands; the striking
            # foot is driven by its own target below.
            if support == "l":
                char.foot_target_l = joints["foot_l"]
            else:
                char.foot_target_r = joints["foot_r"]
            hip_x, hip_y = joints["hip"]
            state["chamber"] = (hip_x + f * _s(char, 30),
                                hip_y - _s(char, 40))
            sh_x, sh_y = joints["shoulder"]
            state["arm_l"] = (sh_x - _s(char, 110), sh_y + _s(char, 120))
            state["arm_r"] = (sh_x + _s(char, 110), sh_y + _s(char, 120))
            _hand_start(char, "l", state, t)
            _hand_start(char, "r", state, t)
        turn_u, facing, turn_lean = _combat_face(
            char, state, target[0], t, 0.30 * duration)
        foot_pos = _combat_track(
            [(0.0, state["foot_start"]), (0.30, state["chamber"]),
             (0.50, target), (0.62, target),
             (1.0, state["foot_ground"])], u)
        if leg == "r":
            char.foot_target_r = foot_pos
        else:
            char.foot_target_l = foot_pos
        for side in ("l", "r"):
            arm_pos = _combat_track(
                [(0.0, state["hand_" + side]),
                 (0.30, state["arm_" + side]),
                 (0.62, state["arm_" + side]),
                 (1.0, state["hand_" + side])], u)
            _set_hand(char, side, arm_pos, state)
        lean = _combat_track(
            [(0.0, state["lean"]), (0.30, state["lean"] - 0.06),
             (0.50, state["lean"] - 0.10), (0.62, state["lean"] - 0.10),
             (1.0, state["lean"])], u) + turn_lean
        root_y = state["root"][1] + _s(char, 18) * _combat_track(
            [(0.0, 0.0), (0.30, 1.0), (0.62, 1.0), (1.0, 0.0)], u)
        char.set_pose(
            root_x=state["root"][0], root_y=root_y,
            torso_lean=lean, head_look=state["look"] - 0.05,
            facing=facing, turn_u=turn_u)
        return char
    return fn


def slash(char, target, duration, hand="r"):
    """Arcing slash: wind the arm up behind the shoulder, sweep down
    across through the target, follow through low. A held weapon
    prop rides the hand (machine IN_USE) so the blade draws the arc.
    Contact (hand passes the target) at u 0.50."""
    state = {}
    other = "l" if hand == "r" else "r"

    def fn(t):
        u = min(1.0, max(0.0, t / max(duration, 0.01)))
        joints = _combat_capture(char, state, t, hand)
        if "windup" not in state:
            f = state["facing0"]
            sh_x, sh_y = joints["shoulder"]
            state["windup"] = (sh_x - f * _s(char, 40),
                               sh_y - _s(char, 150))
            state["follow"] = (target[0] + f * _s(char, 90),
                               target[1] + _s(char, 110))
        f = state["facing0"]
        turn_u, facing, turn_lean = _combat_face(
            char, state, target[0], t, 0.30 * duration)
        hand_pos = _combat_track(
            [(0.0, state["hand_" + hand]), (0.30, state["windup"]),
             (0.50, target), (0.70, state["follow"]),
             (1.0, state["guard_up"])], u)
        other_pos = _combat_track(
            [(0.0, state["hand_" + other]), (0.30, state["guard_lo"]),
             (1.0, state["guard_lo"])], u)
        _set_hand(char, hand, hand_pos, state)
        _set_hand(char, other, other_pos, state)
        lean = _combat_track(
            [(0.0, state["lean"]), (0.30, state["lean"] - 0.12),
             (0.50, state["lean"] + 0.18), (0.70, state["lean"] + 0.12),
             (1.0, state["lean"] + 0.05)], u) + turn_lean
        char.set_pose(
            root_x=state["root"][0], root_y=state["root"][1],
            torso_lean=lean, head_look=state["look"] - 0.05,
            facing=facing, turn_u=turn_u,
            **{"elbow_" + hand: 0.25, "elbow_" + other: 0.7})
        return char
    return fn


def thrust(char, target, duration, hand="r"):
    """Straight thrust + lunge: the hand drives through the target
    while the body lunges (root steps toward the target, front knee
    bends). The rear foot stays planted (push-off anchor); the front
    foot travels with the root (the step). Contact at u 0.50."""
    state = {}
    other = "l" if hand == "r" else "r"

    def fn(t):
        u = min(1.0, max(0.0, t / max(duration, 0.01)))
        joints = _combat_capture(char, state, t, hand)
        if "lunge" not in state:
            f = state["facing0"]
            state["lunge"] = f * _s(char, 45)
            # Rear foot = the foot further BEHIND along the facing
            # direction at capture (stance, not a fixed side).
            _off_l = (joints["foot_l"][0] - state["root"][0]) * f
            _off_r = (joints["foot_r"][0] - state["root"][0]) * f
            rear = "l" if _off_l < _off_r else "r"
            state["rear"] = rear
            if rear == "l":
                char.foot_target_l = joints["foot_l"]
            else:
                char.foot_target_r = joints["foot_r"]
        f = state["facing0"]
        turn_u, facing, turn_lean = _combat_face(
            char, state, target[0], t, 0.25 * duration)
        start = state["hand_" + hand]
        pullback = (start[0] - f * _s(char, 55), start[1] + _s(char, 25))
        hand_pos = _combat_track(
            [(0.0, start), (0.25, pullback), (0.50, target),
             (0.65, target), (1.0, state["guard_up"])], u)
        other_pos = _combat_track(
            [(0.0, state["hand_" + other]), (0.25, state["guard_lo"]),
             (1.0, state["guard_lo"])], u)
        _set_hand(char, hand, hand_pos, state)
        _set_hand(char, other, other_pos, state)
        lunge_u = _combat_track(
            [(0.0, 0.0), (0.25, 0.0), (0.50, 1.0), (0.65, 1.0),
             (1.0, 0.0)], u)
        lean = _combat_track(
            [(0.0, state["lean"]), (0.25, state["lean"] - 0.06),
             (0.50, state["lean"] + 0.22), (0.65, state["lean"] + 0.22),
             (1.0, state["lean"] + 0.05)], u) + turn_lean
        char.set_pose(
            root_x=state["root"][0] + state["lunge"] * lunge_u,
            root_y=state["root"][1] + _s(char, 20) * lunge_u,
            torso_lean=lean, head_look=state["look"] - 0.05,
            facing=facing, turn_u=turn_u,
            **{"elbow_" + hand: 0.1, "elbow_" + other: 0.7})
        return char
    return fn


def throw_prop(char, target, duration, hand="r"):
    """Overhand throw: wind the arm back behind the shoulder while
    the off arm aims at the target, whip forward, release at u 0.55
    (the prop machine's RELEASED marker fires at the same fraction),
    follow through across the body. ``target`` is the aim point."""
    state = {}
    other = "l" if hand == "r" else "r"

    def fn(t):
        u = min(1.0, max(0.0, t / max(duration, 0.01)))
        joints = _combat_capture(char, state, t, hand)
        if "windup" not in state:
            f = state["facing0"]
            sh_x, sh_y = joints["shoulder"]
            state["windup"] = (sh_x - f * _s(char, 70),
                               sh_y - _s(char, 130))
            state["release"] = (sh_x + f * _s(char, 90),
                                sh_y - _s(char, 140))
            state["follow"] = (sh_x - f * _s(char, 40),
                               sh_y + _s(char, 130))
            state["aim"] = (sh_x + f * _s(char, 150), sh_y + _s(char, 10))
        f = state["facing0"]
        turn_u, facing, turn_lean = _combat_face(
            char, state, target[0], t, 0.40 * duration)
        hand_pos = _combat_track(
            [(0.0, state["hand_" + hand]), (0.40, state["windup"]),
             (0.55, state["release"]), (0.75, state["follow"]),
             (1.0, state["guard_up"])], u)
        other_pos = _combat_track(
            [(0.0, state["hand_" + other]), (0.40, state["aim"]),
             (0.55, state["aim"]), (1.0, state["guard_lo"])], u)
        _set_hand(char, hand, hand_pos, state)
        _set_hand(char, other, other_pos, state)
        lean = _combat_track(
            [(0.0, state["lean"]), (0.40, state["lean"] - 0.14),
             (0.55, state["lean"] + 0.16), (0.75, state["lean"] + 0.10),
             (1.0, state["lean"] + 0.05)], u) + turn_lean
        root_x = state["root"][0] + _combat_track(
            [(0.0, 0.0), (0.40, -f * _s(char, 15)),
             (0.55, f * _s(char, 25)), (1.0, 0.0)], u)
        char.set_pose(
            root_x=root_x, root_y=state["root"][1],
            torso_lean=lean, head_look=state["look"] - 0.05,
            facing=facing, turn_u=turn_u,
            **{"elbow_" + hand: 0.35, "elbow_" + other: 0.15})
        return char
    return fn


def block(char, duration):
    """Combat block: both hands snap to a tight face-height guard,
    elbows in, crouch + lean back, HOLD to the end (a block is a
    held pose, like shield -- but higher and tighter: the guard
    interposes in front of the FACE, not the chest)."""
    state = {}

    def fn(t):
        u = min(1.0, max(0.0, t / max(duration, 0.01)))
        if "root" not in state:
            state["root"] = (char.pose["root_x"], char.pose["root_y"])
            state["lean"] = char.pose.get("torso_lean", 0.0)
            state["look"] = char.pose.get("head_look", 0.0)
            joints = char.joints()
            f = char.pose.get("facing", 1)
            head_x, head_y = joints["head"]
            hip_x, hip_y = joints["hip"]
            chest_x = head_x + (hip_x - head_x) * 0.55
            chest_y = head_y + (hip_y - head_y) * 0.55
            guard_x = chest_x + f * _s(char, 95)
            state["upper"] = (guard_x, head_y + _s(char, 60))
            state["lower"] = (guard_x, chest_y + _s(char, 30))
            _hand_start(char, "l", state, t)
            _hand_start(char, "r", state, t)
        intensity = smoothstep(min(1.0, u / 0.25))
        for side, key in (("l", "lower"), ("r", "upper")):
            sx, sy = state["hand_" + side]
            target = state[key]
            _set_hand(char, side,
                      (lerp(sx, target[0], intensity),
                       lerp(sy, target[1], intensity)), state)
        char.set_pose(
            root_x=state["root"][0],
            root_y=state["root"][1] + _s(char, 45) * intensity,
            torso_lean=state["lean"] - 0.12 * intensity,
            head_look=state["look"] + 0.10 * intensity,
            elbow_l=0.8, elbow_r=0.8)
        return char
    return fn


def dodge(char, from_x, to_x, duration, ground_y):
    """Quick sidestep away from a threat: the planted-foot locomotion
    core with a dodge gait, plus a duck overlay (the body drops and
    leans into the move mid-step, then settles at the new spot)."""
    inner = _locomote(char, from_x, to_x, duration, ground_y,
                      dict(GAIT_DODGE), phase_name="dodge")
    dirn = 1 if to_x >= from_x else -1

    def fn(t):
        inner(t)
        u = min(1.0, max(0.0, t / max(duration, 0.01)))
        duck = math.sin(math.pi * u)
        char.set_pose(
            root_y=char.pose["root_y"] + _s(char, 28) * duck,
            torso_lean=char.pose.get("torso_lean", 0.0)
            + 0.06 * duck * dirn)
        return char
    return fn


def charge(char, from_x, to_x, duration, ground_y):
    """Battle charge: the planted-foot core with a charge gait --
    deeper forward lean and harder arm pump than a run, same stride
    (the smoothness bound from the run audit)."""
    return _locomote(char, from_x, to_x, duration, ground_y,
                     dict(GAIT_CHARGE), phase_name="charge")


def fire_ranged(char, target, duration, hand="r"):
    """Ranged release (bow, staff, lightning): extend the arm toward
    the target and aim, snap-release at u 0.50 with a recoil lean,
    hold the aim one beat, recover. The projectile/bolt itself is a
    phase-2 effect; the impact overlay fires at the target point in
    phase 1."""
    state = {}
    other = "l" if hand == "r" else "r"

    def fn(t):
        u = min(1.0, max(0.0, t / max(duration, 0.01)))
        _combat_capture(char, state, t, hand)
        f = state["facing0"]
        turn_u, facing, turn_lean = _combat_face(
            char, state, target[0], t, 0.35 * duration)
        release_pt = (target[0] + f * _s(char, 20), target[1])
        hand_pos = _combat_track(
            [(0.0, state["hand_" + hand]), (0.35, target),
             (0.50, release_pt), (0.65, target),
             (1.0, state["guard_up"])], u)
        other_pos = _combat_track(
            [(0.0, state["hand_" + other]), (0.35, state["guard_lo"]),
             (1.0, state["guard_lo"])], u)
        _set_hand(char, hand, hand_pos, state)
        _set_hand(char, other, other_pos, state)
        lean = _combat_track(
            [(0.0, state["lean"]), (0.35, state["lean"] + 0.06),
             (0.50, state["lean"] - 0.06), (0.65, state["lean"] + 0.02),
             (1.0, state["lean"])], u) + turn_lean
        squash = 0.02 * _combat_track(
            [(0.0, 0.0), (0.50, 1.0), (0.65, 0.0), (1.0, 0.0)], u)
        char.set_pose(
            root_x=state["root"][0], root_y=state["root"][1],
            torso_lean=lean, head_look=state["look"] - 0.05,
            facing=facing, turn_u=turn_u, squash=squash,
            **{"elbow_" + hand: 0.1, "elbow_" + other: 0.7})
        return char
    return fn


def hit_react(char, duration, from_x=None):
    """Hit reaction (auto-paired by the compiler on the target of a
    contact strike): the head snaps back, the torso recoils over
    PLANTED feet (no slide), impact squash peaks at the hit, then
    the body settles. In place -- the travelling knockback step is
    phase 2. ``from_x`` is the attacker's x (knockback leans away
    from it); None assumes the threat is in front (facing side)."""
    state = {}

    def fn(t):
        u = min(1.0, max(0.0, t / max(duration, 0.01)))
        if "root" not in state:
            state["root"] = (char.pose["root_x"], char.pose["root_y"])
            state["lean"] = char.pose.get("torso_lean", 0.0)
            state["look"] = char.pose.get("head_look", 0.0)
            joints = char.joints()
            char.foot_target_l = joints["foot_l"]
            char.foot_target_r = joints["foot_r"]
            f = char.pose.get("facing", 1)
            if from_x is None:
                state["away"] = -f
            else:
                state["away"] = 1 if state["root"][0] >= from_x else -1
            _hand_start(char, "l", state, t)
            _hand_start(char, "r", state, t)
            sh_x, sh_y = joints["shoulder"]
            state["flail_l"] = (sh_x - _s(char, 90), sh_y + _s(char, 60))
            state["flail_r"] = (sh_x + _s(char, 90), sh_y + _s(char, 60))
        away = state["away"]
        # Excursion envelope: 0 -> 1 by u 0.15 (the hit), hold to
        # 0.50, ease back to 0 by u 1 (in place -- see docstring).
        env = _combat_track(
            [(0.0, 0.0), (0.15, 1.0), (0.50, 1.0), (1.0, 0.0)], u)
        squash = 0.08 * _combat_track(
            [(0.0, 0.0), (0.15, 1.0), (0.40, 0.3), (1.0, 0.0)], u)
        for side in ("l", "r"):
            arm_pos = _combat_track(
                [(0.0, state["hand_" + side]),
                 (0.15, state["flail_" + side]),
                 (0.50, state["flail_" + side]),
                 (1.0, state["hand_" + side])], u)
            _set_hand(char, side, arm_pos, state)
        char.set_pose(
            root_x=state["root"][0] + away * _s(char, 30) * env,
            root_y=state["root"][1] + _s(char, 12) * env,
            torso_lean=state["lean"] + 0.20 * away
            * char.pose.get("facing", 1) * env,
            head_look=state["look"] - 0.25 * env,
            squash=squash)
        return char
    return fn

