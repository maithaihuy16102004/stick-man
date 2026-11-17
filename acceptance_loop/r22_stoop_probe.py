"""Decide the stoop overlay form: do base primitives write
torso_lean/head_look ABSOLUTELY every frame (additive overlay is
safe), or do some read the incoming pose (need base-tracking)?

For each primitive: run fn(t) at 8 sample times with the pose
pre-seeded to garbage (lean=9.9, look=8.8) vs pre-seeded to zero.
Absolute-write <=> identical outputs.
"""
import sys
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.animation.rig import Stickman
from ai_clip_studio.animation import primitives as prim

GY = 500.0
NAMES = ["idle", "nod", "wave", "sit_down", "turn_to", "shield",
         "look_at", "walk_to", "kneel_pick", "hammer_strike",
         "carry_bag", "give_to"]


def _make(name):
    c = Stickman(height=560)
    c.pose.update({"root_x": 500.0, "root_y": GY, "ground_y": GY,
                   "facing": 1})
    if name == "idle":
        return c, prim.idle(c, 2.0, GY)
    if name == "nod":
        return c, prim.nod(c, 2.0)
    if name == "wave":
        return c, prim.wave(c, 2.0)
    if name == "sit_down":
        return c, prim.sit_down(c, 2.0, GY)
    if name == "turn_to":
        return c, prim.turn_to(c, -1, 2.0)
    if name == "shield":
        return c, prim.shield(c, 2.0)
    if name == "look_at":
        return c, prim.look_at(c, [(0.0, 0.0), (1.0, 0.2), (2.0, 0.0)], 2.0)
    if name == "walk_to":
        return c, prim.walk_to(c, 500.0, 700.0, 2.0, GY)
    if name == "kneel_pick":
        return c, prim.kneel_pick(c, (560.0, GY), 2.0, GY)
    if name == "hammer_strike":
        return c, prim.hammer_strike(c, (560.0, GY - 40), 2.0, GY)
    if name == "carry_bag":
        return c, prim.carry_bag(c, 2.0)
    if name == "give_to":
        r = Stickman(height=560)
        r.pose.update({"root_x": 700.0, "root_y": GY, "ground_y": GY,
                       "facing": -1})
        return c, prim.give_to(c, r, "key", 2.0)
    raise AssertionError(name)


for name in NAMES:
    outs = {}
    for seed in (0.0, 9.9):
        c, fn = _make(name)
        traj = []
        for i in range(9):
            t = i * 0.25
            c.pose["torso_lean"] = seed
            c.pose["head_look"] = seed
            fn(t)
            traj.append((round(c.pose["torso_lean"], 6),
                         round(c.pose["head_look"], 6)))
        outs[seed] = traj
    same = outs[0.0] == outs[9.9]
    print(f"{name:14s} absolute={same}"
          + ("" if same else f"  zero={outs[0.0][:3]} garbage={outs[9.9][:3]}"))
