"""Analyze the v4 joint trajectory: foot slip, bob phase, arm swing,
run flight phase, bend geometry, handover, wave smoothness, idle freeze."""
import json, math
D = json.load(open("audit_v4_traj.json"))
GY = D["ground_y"]; T = D["traj"]
def seg_frames(name, char="minh"):
    return [(f["fi"], f) for f in T if f["seg"] == name]
def get(f, char, joint):
    return f[char][joint]

# ---------- 1. WALK: foot slip during stance ----------
walk = [f for f in T if f["seg"] == "walk"]
print("== WALK (0-1.8s, 43 frames) ==")
print("root_x travel: %.0f -> %.0f = %.0f px in 1.8s (%.0f px/s)" % (
    walk[0]["minh_pose"]["root_x"], walk[-1]["minh_pose"]["root_x"],
    walk[-1]["minh_pose"]["root_x"] - walk[0]["minh_pose"]["root_x"],
    (walk[-1]["minh_pose"]["root_x"] - walk[0]["minh_pose"]["root_x"]) / 1.8))
for side in ("l", "r"):
    # stance = foot y within 2px of ground
    stance = []
    for i, f in enumerate(walk):
        x, y = get(f, "minh", f"foot_{side}")
        if abs(y - GY) <= 2.0:
            stance.append((i, x))
    slips = [abs(stance[i+1][1] - stance[i][1]) for i in range(len(stance)-1)
             if stance[i+1][0] == stance[i][0] + 1]
    total = sum(abs(stance[i+1][1] - stance[i][1]) for i in range(len(stance)-1)
                if stance[i+1][0] == stance[i][0] + 1)
    print(f"foot_{side}: stance frames {len(stance)}/43, "
          f"slip/frame mean {sum(slips)/max(len(slips),1):.2f}px max {max(slips) if slips else 0:.2f}px, "
          f"total slip while planted {total:.1f}px")
    # lift height
    lift = max(GY - get(f, "minh", f"foot_{side}")[1] for f in walk)
    print(f"  max lift {lift:.1f}px; foot x range {min(x for _,x in stance):.0f}..{max(x for _,x in stance):.0f}")
# bob phase vs foot contact
print("hip_y over walk (bob):", [round(get(f,'minh','hip')[1],1) for f in walk[::4]])
print("bob pose values:", [round(f['minh_pose']['bob'],1) for f in walk[::4]])
# contact times: foot_l hits ground when y crosses GY
def contacts(frames, side):
    out=[]
    prev=None
    for f in frames:
        y=get(f,'minh',f'foot_{side}')[1]
        if prev is not None and prev > GY-2 and y <= GY-2+0.01 and abs(y-GY)<=2:
            pass
        prev=y
    return out
# simpler: frames where foot y is min (contact) vs hip y at those frames
for side in ("l","r"):
    ys=[(i, get(f,'minh',f'foot_{side}')[1]) for i,f in enumerate(walk)]
    contact_idx=[i for i,y in ys if abs(y-GY)<=1.0]
    hips=[round(get(walk[i],'minh','hip')[1],1) for i in contact_idx[:6]]
    print(f"foot_{side} contact frames {contact_idx[:8]} -> hip_y at contact {hips} (hip_y range {min(get(f,'minh','hip')[1] for f in walk):.1f}..{max(get(f,'minh','hip')[1] for f in walk):.1f})")
# thigh/arm amplitudes + phase
import statistics
th_l=[f['minh_pose']['thigh_l'] for f in walk]
arm_l=[f['minh_pose']['arm_l'] for f in walk]
print("thigh_l range %.2f..%.2f  arm_l range %.2f..%.2f  arm_r range %.2f..%.2f" % (
    min(th_l), max(th_l), min(arm_l), max(arm_l),
    min(f['minh_pose']['arm_r'] for f in walk), max(f['minh_pose']['arm_r'] for f in walk)))
# correlation thigh_l vs arm_l (anti-phase => negative)
def corr(a,b):
    ma, mb = statistics.mean(a), statistics.mean(b)
    num=sum((x-ma)*(y-mb) for x,y in zip(a,b))
    den=math.sqrt(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b)) or 1
    return num/den
print("corr(thigh_l, arm_l) = %.2f (anti-phase => -1); corr(thigh_l, thigh_r) = %.2f" % (
    corr(th_l, arm_l), corr(th_l, [f['minh_pose']['thigh_r'] for f in walk])))
# step timing: phase advances 55px per half-cycle; count zero crossings of sin(phase)
# use foot lift peaks
lift_l=[GY-get(f,'minh','foot_l')[1] for f in walk]
peaks=[i for i in range(1,len(lift_l)-1) if lift_l[i]>lift_l[i-1] and lift_l[i]>=lift_l[i+1] and lift_l[i]>5]
print("foot_l lift peaks at walk frames:", peaks, "=> steps in 1.8s:", len(peaks))
# root velocity profile (smoothstep easing)
v=[walk[i+1]['minh_pose']['root_x']-walk[i]['minh_pose']['root_x'] for i in range(len(walk)-1)]
print("root dx/frame: start %.1f mid %.1f end %.1f (smoothstep => slow-fast-slow)" % (v[0], max(v), v[-1]))

# ---------- 2. RUN: flight phase? ----------
run=[f for f in T if f['seg']=='run']
both_air=sum(1 for f in run if get(f,'minh','foot_l')[1] < GY-3 and get(f,'minh','foot_r')[1] < GY-3)
print("\n== RUN (1.8-2.8s, 24 frames) ==")
print("frames with BOTH feet off ground (>3px):", both_air, "/", len(run))
print("torso_lean in run:", sorted(set(round(f['minh_pose']['torso_lean'],2) for f in run)))
print("root travel %.0f px in 1.0s" % (run[-1]['minh_pose']['root_x']-run[0]['minh_pose']['root_x']))
print("foot lift max L %.1f R %.1f" % (max(GY-get(f,'minh','foot_l')[1] for f in run),
      max(GY-get(f,'minh','foot_r')[1] for f in run)))

# ---------- 3. BEND_PICK ----------
bend=[f for f in T if f['seg']=='bend_pick']
print("\n== BEND_PICK (2.8-4.2s) ==")
print("torso_lean max %.2f rad (%.0f deg)" % (max(f['minh_pose']['torso_lean'] for f in bend), math.degrees(max(f['minh_pose']['torso_lean'] for f in bend))))
print("knee_l/r during deep bend:", sorted(set(round(f['minh_pose']['knee_l'],2) for f in bend if f['t']>=3.3)), sorted(set(round(f['minh_pose']['knee_r'],2) for f in bend if f['t']>=3.3)))
print("hip_y during deep bend:", round(min(get(f,'minh','hip')[1] for f in bend if f['t']>=3.3),1), "vs standing hip_y ~", round(get(T[0],'minh','hip')[1],1))
print("head_look during bend:", [round(f['minh_pose']['head_look'],2) for f in bend if f['t']>=3.3][:6])
# hand -> wallet distance over bend
for f in bend:
    if f['t']>=3.3:
        hx,hy=get(f,'minh','hand_r'); wx,wy=D['wallet']
        pass
last=bend[-1]; hx,hy=get(last,'minh','hand_r')
print("hand_r at end of bend: (%.0f,%.0f) wallet (%.0f,%.0f) dist %.1f" % (hx,hy,D['wallet'][0],D['wallet'][1], math.hypot(hx-D['wallet'][0],hy-D['wallet'][1])))
# how long is the hand within 15px of wallet?
near=sum(1 for f in bend if math.hypot(get(f,'minh','hand_r')[0]-D['wallet'][0], get(f,'minh','hand_r')[1]-D['wallet'][1])<15)
print("frames hand within 15px of wallet:", near)

# ---------- 4. HANDOVER ----------
ho=[f for f in T if f['seg']=='handover']
print("\n== HANDOVER (5.6-6.8s) ==")
for f in ho[::7]:
    print(" t=%.2f minh hand_r (%.0f,%.0f) lan hand_l (%.0f,%.0f) prop (%.0f,%.0f)" % (
        f['t'], *get(f,'minh','hand_r'), *get(f,'lan','hand_l'), f['prop']['x'], f['prop']['y']))
last=ho[-1]
print("end: minh hand_r (%.0f,%.0f) lan hand_l (%.0f,%.0f) wallet rect 76x50 around (%.0f,%.0f)" % (
    *get(last,'minh','hand_r'), *get(last,'lan','hand_l'), last['prop']['x'], last['prop']['y']))

# ---------- 5. WAVE ----------
wv=[f for f in T if f['seg']=='wave']
print("\n== WAVE (6.8-8.0s) ==")
for who in ('minh','lan'):
    xs=[get(f,who,'hand_r')[0] for f in wv]; ys=[get(f,who,'hand_r')[1] for f in wv]
    vel=[abs(xs[i+1]-xs[i]) for i in range(len(xs)-1)]
    acc=[abs(vel[i+1]-vel[i]) for i in range(len(vel)-1)]
    print(f"{who}: hand_r x range {min(xs):.0f}..{max(xs):.0f} (amp {(max(xs)-min(xs))/2:.1f}px), "
          f"y range {min(ys):.0f}..{max(ys):.0f}, max vel {max(vel):.1f}px/f, max accel {max(acc):.1f}px/f^2")
    el=[f[f'{who}_pose']['elbow_r'] for f in wv]
    print(f"  elbow_r range {min(el):.2f}..{max(el):.2f} (IK-driven, not a pose value)")

# ---------- 6. LAN FROZEN while Minh walks/runs ----------
print("\n== LAN IDLE during walk+run (frames 0-66) ==")
lan_disp=[]
for i in range(1,67):
    d=0
    for k in T[i]['lan']:
        x,y=T[i]['lan'][k]; px,py=T[i-1]['lan'][k]
        d+=math.hypot(x-px,y-py)
    lan_disp.append(d)
print("Lan total joint displacement per frame: max %.3f mean %.4f (0 = perfect statue)" % (max(lan_disp), sum(lan_disp)/len(lan_disp)))
# Lan standing pose values
print("Lan pose during walk:", {k: T[5]['lan_pose'][k] for k in ('thigh_l','arm_l','torso_lean','bob')})

# ---------- 7. BONE LENGTHS ----------
print("\n== BONE LENGTHS (all frames, both chars) ==")
from ai_clip_studio.animation.rig import bone_lengths, expected_bone_lengths
from ai_clip_studio.animation.character_art import make_character_instance
m=make_character_instance("minh", height=D['char_h']); l=make_character_instance("lan", height=D['char_h'])
worst=0; worst_info=None
for f in T:
    for ch, c in (("minh", m), ("lan", l)):
        got=bone_lengths({k: tuple(v) for k,v in f[ch].items()})
        want=expected_bone_lengths(c)
        for k in got:
            dev=abs(got[k]-want[k])
            if dev>worst: worst, worst_info=dev,(f['fi'],ch,k,round(got[k],1),round(want[k],1))
print("max bone deviation: %.2f px at %s" % (worst, worst_info))
# foot float/sink in walk+run (stance foot should be ON ground; swing foot above)
floats=0; sinks=0
for f in T:
    if f['seg'] in ('walk','run'):
        for ch in ('minh',):
            for s in ('l','r'):
                fy=get(f,ch,f'foot_{s}')[1]
                if fy < GY-3: floats+=1
                if fy > GY+3: sinks+=1
print("walk+run foot frames above ground(>3px, incl. swing):", floats, "below ground:", sinks)
