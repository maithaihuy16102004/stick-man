"""Smoke probe: combat primitive trajectories (pre-compiler wiring)."""
import math, sys
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.animation.rig import Stickman, plant_feet
from ai_clip_studio.animation import primitives as prim

def mk(x=500, facing=1, h=560):
    c = Stickman(height=h, name="t")
    c.set_pose(root_x=x, root_y=679, facing=facing)
    plant_feet(c, 679)
    return c

def sample(fn, dur, us):
    out = {}
    for u in us:
        fn(u * dur)
        out[u] = None
    return out

fails = []
def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name, detail)
    if not cond: fails.append(name)

# --- punch: fist reaches target at contact, lean peaks forward ---
c = mk(); J0 = c.joints(); tgt = (J0["shoulder"][0] + 150, J0["shoulder"][1] + 60)
fn = prim.punch(c, tgt, 0.9)
fn(0.45 * 0.9); J = c.joints()
d = math.hypot(J["hand_r"][0]-tgt[0], J["hand_r"][1]-tgt[1])
check("punch contact hand~target", d < 12, f"d={d:.1f}")
check("punch lean forward at contact", c.pose["torso_lean"] > 0.10, f"lean={c.pose['torso_lean']:.2f}")
fn(0.9); check("punch recovers to guard", c.joints()["hand_r"][0] < tgt[0] - 30, "")
# --- punch facing flip: target behind ---
c = mk(); J0 = c.joints(); tgt_b = (J0["shoulder"][0] - 150, J0["shoulder"][1] + 60)
fn = prim.punch(c, tgt_b, 0.9)
fn(0.10); mid_turn = c.pose["turn_u"]; fn(0.9)
check("punch flip turns then faces -1", 0 < mid_turn < 1 and c.pose["facing"] == -1,
      f"turn_u@0.10={mid_turn:.2f} facing={c.pose['facing']}")
# --- kick: foot chambers up, reaches target, support planted ---
c = mk(); J0 = c.joints(); sup0 = J0["foot_l"]
tgt = (J0["hip"][0] + 170, J0["hip"][1] - 40)
fn = prim.kick(c, tgt, 1.0, leg="r")
fn(0.30); J = c.joints(); chamber_y = J["foot_r"][1]
fn(0.50); J = c.joints()
d = math.hypot(J["foot_r"][0]-tgt[0], J["foot_r"][1]-tgt[1])
check("kick chamber lifts foot", chamber_y < J0["foot_r"][1] - 30, f"lift={J0['foot_r'][1]-chamber_y:.0f}")
check("kick contact foot~target", d < 15, f"d={d:.1f}")
check("kick support planted", math.hypot(J["foot_l"][0]-sup0[0], J["foot_l"][1]-sup0[1]) < 3, "")
fn(1.0); check("kick foot replants", abs(c.joints()["foot_r"][1]-J0["foot_r"][1]) < 3, "")
# --- slash: hand passes target at u .5, windup goes high-back ---
c = mk(); J0 = c.joints(); tgt = (J0["shoulder"][0] + 160, J0["shoulder"][1] + 80)
fn = prim.slash(c, tgt, 1.0)
fn(0.30); J = c.joints(); wu = J["hand_r"]
fn(0.50); J = c.joints()
d = math.hypot(J["hand_r"][0]-tgt[0], J["hand_r"][1]-tgt[1])
check("slash windup high-back", wu[1] < J0["shoulder"][1] - 60 and wu[0] < J0["shoulder"][0] + 40, f"wu={wu}")
check("slash contact hand~target", d < 12, f"d={d:.1f}")
# --- thrust: root lunges, rear foot planted ---
c = mk(); J0 = c.joints(); rear0 = J0["foot_l"] if J0["foot_l"][0] < J0["foot_r"][0] else J0["foot_r"]
tgt = (J0["shoulder"][0] + 170, J0["shoulder"][1] + 60)
fn = prim.thrust(c, tgt, 1.0)
fn(0.50); J = c.joints()
check("thrust lunges", c.pose["root_x"] > 500 + 25, f"root_x={c.pose['root_x']:.0f}")
rear = J["foot_l"] if rear0 == J0["foot_l"] else J["foot_r"]
check("thrust rear planted", math.hypot(rear[0]-rear0[0], rear[1]-rear0[1]) < 3, "")
fn(1.0); check("thrust root returns", abs(c.pose["root_x"]-500) < 3, "")
# --- throw: windup back, release forward-up ---
c = mk(); J0 = c.joints(); tgt = (J0["shoulder"][0] + 300, J0["shoulder"][1] - 100)
fn = prim.throw_prop(c, tgt, 1.1)
fn(0.40*1.1); wu = c.joints()["hand_r"]
fn(0.55*1.1); rel = c.joints()["hand_r"]
check("throw windup back", wu[0] < J0["shoulder"][0] - 20, f"wu_x={wu[0]:.0f} sh={J0['shoulder'][0]:.0f}")
check("throw release fwd-up", rel[0] > J0["shoulder"][0] + 40 and rel[1] < J0["shoulder"][1] - 60, f"rel={rel}")
# --- block: hands hold at face height ---
c = mk(); fn = prim.block(c, 1.0)
fn(0.5); h1 = c.joints()["hand_r"]; fn(0.9); h2 = c.joints()["hand_r"]
check("block holds", math.hypot(h1[0]-h2[0], h1[1]-h2[1]) < 2, "")
check("block crouches", c.pose["root_y"] > 679 + 30, f"root_y={c.pose['root_y']:.0f}")
# --- dodge / charge: root travels ---
c = mk(); fn = prim.dodge(c, 500, 590, 0.7, 679); fn(0.7)
check("dodge travels", abs(c.pose["root_x"]-590) < 8, f"root_x={c.pose['root_x']:.0f}")
c = mk(); fn = prim.charge(c, 500, 820, 1.2, 679); fn(0.6)
check("charge leans deep", c.pose["torso_lean"] > 0.35, f"lean={c.pose['torso_lean']:.2f}")
fn(1.2); check("charge travels", abs(c.pose["root_x"]-820) < 8, f"root_x={c.pose['root_x']:.0f}")
# --- fire: hand aims at target, recoil squash at release ---
c = mk(); J0 = c.joints(); tgt = (J0["shoulder"][0] + 180, J0["shoulder"][1])
fn = prim.fire_ranged(c, tgt, 1.0)
fn(0.35); J = c.joints(); d = math.hypot(J["hand_r"][0]-tgt[0], J["hand_r"][1]-tgt[1])
check("fire aims", d < 12, f"d={d:.1f}")
fn(0.50); check("fire recoil squash", c.pose["squash"] > 0.01, f"squash={c.pose['squash']:.3f}")
# --- hit_react: squash peaks early, head snaps, returns in place ---
c = mk(); fn = prim.hit_react(c, 0.6, from_x=700)
fn(0.15*0.6); sq = c.pose["squash"]; look = c.pose["head_look"]
check("hit squash peaks", sq > 0.05, f"squash={sq:.3f}")
check("hit head snaps back", look < -0.15, f"look={look:.2f}")
fn(0.6); check("hit returns in place", abs(c.pose["root_x"]-500) < 3 and abs(c.pose["squash"]) < 0.01, "")
print("FAILURES:", fails or "none")
