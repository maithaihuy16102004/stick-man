import json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
D = json.load(open("audit_v4_traj.json"))
GY = D["ground_y"]; T = D["traj"]
def get(f, ch, j): return f[ch][j]
# --- boundary snaps: hand/pose jumps between consecutive frames ---
print("== BOUNDARY SNAPS (max joint displacement per frame, Minh) ==")
prev = None
for f in T:
    if prev is not None:
        d = max(math.hypot(get(f,'minh',k)[0]-get(prev,'minh',k)[0],
                            get(f,'minh',k)[1]-get(prev,'minh',k)[1])
                for k in f['minh'])
        if d > 25:
            # which joint moved most
            jm = max(f['minh'], key=lambda k: math.hypot(
                get(f,'minh',k)[0]-get(prev,'minh',k)[0],
                get(f,'minh',k)[1]-get(prev,'minh',k)[1]))
            print(f" frame {prev['fi']}->{f['fi']} t={f['t']:.2f}s {prev['seg']}->{f['seg']}: "
                  f"max joint jump {d:.1f}px ({jm})")
    prev = f
# hand_r y at handover start
for fi in (132,133,134,135,136):
    f=T[fi]; print(f" frame {fi} t={f['t']:.2f} seg={f['seg']} minh hand_r={get(f,'minh','hand_r')} hand_l={get(f,'minh','hand_l')}")
# walk->run boundary
for fi in (42,43,44):
    f=T[fi]; print(f" frame {fi} t={f['t']:.2f} seg={f['seg']} thigh_l={f['minh_pose']['thigh_l']:.2f} knee_r={f['minh_pose']['knee_r']:.2f} root_x={f['minh_pose']['root_x']:.0f}")
# --- bone lengths ---
from ai_clip_studio.animation.rig import bone_lengths, expected_bone_lengths
from ai_clip_studio.animation.character_art import make_character_instance
m = make_character_instance("minh", height=D['char_h']); l = make_character_instance("lan", height=D['char_h'])
worst=0; wi=None
for f in T:
    for ch, c in (("minh", m), ("lan", l)):
        got=bone_lengths({k: tuple(v) for k,v in f[ch].items()})
        want=expected_bone_lengths(c)
        for k in got:
            dev=abs(got[k]-want[k])
            if dev>worst: worst, wi=dev,(f['fi'],ch,k,round(got[k],1),round(want[k],1))
print("max bone deviation: %.2f px at %s" % (worst, wi))
# --- walk cadence / step length ---
walk=[f for f in T if f['seg']=='walk']
print("walk: root travel %.0f px, steps: foot_l peaks 4 + foot_r ~4 => ~8 steps => step length ~%.0f px (%.1f%% of H=%d), cadence ~%.0f steps/min" % (
    walk[-1]['minh_pose']['root_x']-walk[0]['minh_pose']['root_x'],
    445/8, 445/8/D['char_h']*100, D['char_h'], 8/1.8*60))
print("natural reference: step length ~0.35-0.45 x leg (leg=%.0fpx => %.0f-%.0fpx), cadence 100-120 steps/min" % (
    0.429*D['char_h'], 0.35*0.429*D['char_h'], 0.45*0.429*D['char_h']))
# --- wave freq ---
wv=[f for f in T if f['seg']=='wave']
ys=[get(f,'minh','hand_r')[1] for f in wv]
# count y peaks
peaks=[i for i in range(1,len(ys)-1) if ys[i]<ys[i-1] and ys[i]<=ys[i+1]]
print("wave: hand y min-peaks at wave frames", peaks, "=> %.1f cycles in 1.2s = %.1f Hz (friendly wave ~1.5-2 Hz)" % (len(peaks), len(peaks)/1.2))
print("wave hand x constant:", len(set(round(get(f,'minh','hand_r')[0],1) for f in wv))==1, "| y amp: %.1f px" % ((max(ys)-min(ys))/2))
