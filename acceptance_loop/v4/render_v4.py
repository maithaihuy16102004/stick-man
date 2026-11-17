"""Render v4: REAL frame-by-frame animation (not a slideshow, not AI clips).

Every frame (24 fps, 514 frames) is computed from code: the V51 12-joint
stickman rig (rig.py) with two-bone IK for hands and feet, walk cycles with
foot targets planted on the ground, reach/give/point/wave/shrug/face-cover
actions driven by keyframed hand targets, and procedural backgrounds
(backgrounds.py). Camera pan/zoom is NOT the motion source: a shot FAILS
motion if no joint moves in it (checked in motion_report.json).

Story: Victor Lustig sells the Eiffel Tower twice. Same 5 shots / timeline
as v3 (total 21.404 s, twist midpoint 70.2%), same real TTS narration
(~/workspace/acceptance_loop/v3/narration/line1-5.wav).
"""
import json
import math
import subprocess
import sys
import textwrap
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, "/home/hatch/workspace/video-16x9-v2")
from ai_clip_studio.animation.character_art import draw_character_v2  # noqa: E402
from ai_clip_studio.camera_planner import CameraPlanner  # noqa: E402
from ai_clip_studio.subtitles import split_subtitle  # noqa: E402

from rig import Stickman, walk_pose, interp_keys, smoothstep, lerp
from backgrounds import paris_street, hotel_interior, station, draw_train, W, H

BASE = Path(__file__).resolve().parent
NARR = Path("/home/hatch/workspace/acceptance_loop/v3/narration")
OUT = BASE / "out"
FRAMES = BASE / "frames"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FPS = 24
TOTAL = 21.404
GROUND_Y = 920

SHOTS = [
    # (start, dur, caption, purpose)
    (0.0, 4.752, "He sold the Eiffel Tower twice, and nobody stopped him.", "HOOK"),
    (4.752, 4.168, "One dealer believed him, paid the bribe, and handed over the money.", "ESCALATION"),
    (8.92, 4.0, "Lustig took the cash and left Paris on the very next train.", "ESCALATION"),
    (12.92, 4.192, "Nobody reported the crime, because the victim was too embarrassed.", "TWIST"),
    (17.112, 4.292, "So Lustig came back to Paris and tried to sell the tower a second time.", "PAYOFF"),
]


def make_lustig():
    return Stickman(height=560, suit="#172033", skin="#F3F0E8",
                    hat="bowler", moustache=True, name="lustig")


def make_dealer(suit="#5B6470"):
    return Stickman(height=540, suit=suit, skin="#F3F0E8",
                    hat="none", moustache=False, name="dealer")


def draw_limb(d, a, b, width, color):
    d.line([a, b], fill=color, width=width, joint="curve")
    r = width // 2
    d.ellipse([a[0] - r, a[1] - r, a[0] + r, a[1] + r], fill=color)
    d.ellipse([b[0] - r, b[1] - r, b[0] + r, b[1] + r], fill=color)


def draw_character(d, char, mood="neutral"):
    """Draw one character with the v2 structured art (jacket, face with
    mood expressions, bowler/moustache from the rig). Returns joints."""
    return draw_character_v2(d, char, mood=mood)


_VIG_CACHE = {}


def draw_vignette(img):
    """Soft vignette (screen-space, after the camera crop). The blurred
    mask is built once and cached — never per frame."""
    if "mask" not in _VIG_CACHE:
        vig = Image.new("L", img.size, 0)
        vd = ImageDraw.Draw(vig)
        vd.ellipse([-220, -160, 2140, 1240], fill=255)
        vig = vig.filter(ImageFilter.GaussianBlur(120))
        _VIG_CACHE["mask"] = Image.eval(vig, lambda v: 255 - v)
        _VIG_CACHE["dark"] = Image.new("RGBA", img.size, (0, 0, 0, 90))
    base = img.convert("RGBA")
    base.paste(_VIG_CACHE["dark"], (0, 0), _VIG_CACHE["mask"])
    return base.convert("RGB")


def draw_envelope(d, x, y, angle=0.0):
    w, hh = 64, 40
    d.rounded_rectangle([x - w / 2, y - hh / 2, x + w / 2, y + hh / 2],
                        radius=6, fill="#F3E6C8", outline="#8A6D3B", width=3)
    d.line([(x - w / 2, y - hh / 2), (x, y + 4), (x + w / 2, y - hh / 2)],
           fill="#8A6D3B", width=3)
    d.ellipse([x - 7, y - 2, x + 7, y + 12], fill="#FF6B5E")


# ---------------------------------------------------------------- choreography
def shot1_pose(t):
    """Hook: Lustig walks across the Paris street, then points at the tower."""
    lustig = make_lustig()
    u = t / SHOTS[0][1]  # 0..1
    x = lerp(300, 1180, smoothstep(u)) if u < 0.72 else 1180
    phase = (x - 300) / 55.0 * math.pi
    walking = u < 0.72
    pose = dict(walk_pose(phase)) if walking else {
        "thigh_l": 0.1, "thigh_r": -0.1, "knee_l": 0.15, "knee_r": 0.15,
        "arm_l": 0.1, "arm_r": 0.1, "elbow_l": 0.2, "elbow_r": 0.2,
        "bob": 0.0, "torso_lean": 0.05}
    pose["root_x"] = x
    pose["root_y"] = GROUND_Y - 241
    pose["facing"] = 1
    lustig.set_pose(**pose)
    if walking:
        # feet planted on the ground via IK, swinging with the cycle
        ph = phase
        lustig.foot_target_l = (x + 65 * math.sin(ph), GROUND_Y - 45 * max(0, math.cos(ph)))
        lustig.foot_target_r = (x - 65 * math.sin(ph), GROUND_Y - 45 * max(0, -math.cos(ph)))
        lustig.hand_target_l = None
        lustig.hand_target_r = None
    else:
        # point at the tower: right arm up toward the tower, head looks up
        px = x + 150
        py = GROUND_Y - 241 - 320
        lustig.hand_target_r = (px, py)
        lustig.hand_target_l = None
        lustig.foot_target_l = (x - 40, GROUND_Y)
        lustig.foot_target_r = (x + 40, GROUND_Y)
        lustig.set_pose(head_look=-0.35, torso_lean=-0.06)
    return [(lustig, "neutral")], None


def shot2_pose(t):
    """Escalation: hotel. Lustig walks in, hands the envelope to the
    dealer, who counts the money and nods; Lustig gestures while talking.
    Continuous secondary motion (walk-in, counting, nodding, breathing)
    keeps every joint moving through the whole shot."""
    lustig = make_lustig()
    dealer = make_dealer()
    dur = SHOTS[1][1]
    breathe = 0.015 * math.sin(t * 2 * math.pi * 0.25)
    # Lustig walks in from the door (x 500 -> 760) during t 0..1.0
    walk_in = smoothstep(t / 1.0)
    lx = lerp(500, 760, walk_in)
    phase = (lx - 500) / 55.0 * math.pi
    walking = t < 1.0
    pose = dict(walk_pose(phase)) if walking else {
        "thigh_l": 0.08, "thigh_r": -0.08, "knee_l": 0.12, "knee_r": 0.12,
        "arm_l": 0.3, "arm_r": 0.15, "elbow_l": 0.25, "elbow_r": 0.25,
        "bob": 0.0, "torso_lean": 0.06 + breathe}
    pose["root_x"] = lx
    pose["root_y"] = GROUND_Y - 241
    pose["facing"] = 1
    lustig.set_pose(**pose)
    if walking:
        ph = phase
        lustig.foot_target_l = (lx + 65 * math.sin(ph), GROUND_Y - 45 * max(0, math.cos(ph)))
        lustig.foot_target_r = (lx - 65 * math.sin(ph), GROUND_Y - 45 * max(0, -math.cos(ph)))
    else:
        lustig.foot_target_l = (lx - 40, GROUND_Y)
        lustig.foot_target_r = (lx + 40, GROUND_Y)
    dealer.set_pose(root_x=1230, root_y=GROUND_Y - 232, facing=-1,
                    torso_lean=0.02 + breathe, thigh_l=0.05, thigh_r=-0.05,
                    knee_l=0.12, knee_r=0.12, arm_l=0.3, arm_r=0.15,
                    elbow_l=0.25, elbow_r=0.25)
    dealer.foot_target_l = (1230 - 40, GROUND_Y)
    dealer.foot_target_r = (1230 + 40, GROUND_Y)
    # envelope transfer: hand targets converge, envelope travels 1.15..2.35
    transfer = smoothstep((t - 1.15) / 1.2)
    lx0, ly = 760, GROUND_Y - 241 - 180
    dx, dy = 1230, GROUND_Y - 232 - 180
    hand_mid_x = lerp(lx0 + 170, dx - 150, transfer)
    hand_y = ly - 40 * math.sin(transfer * math.pi)
    lustig.hand_target_r = (lerp(lx0 + 60, hand_mid_x, transfer), hand_y)
    dealer.hand_target_l = (lerp(dx - 60, hand_mid_x, transfer), hand_y)
    dealer.hand_target_r = None
    lustig.hand_target_l = None
    env = (lerp(lx0 + 60, hand_mid_x, transfer),
           hand_y + 10) if transfer < 1 else (hand_mid_x, hand_y + 10)
    if t > 2.6:
        # dealer counts the money: right hand bobs, head nods, envelope tucked
        nod = 0.10 * math.sin((t - 2.6) * 2 * math.pi * 1.1)
        dealer.set_pose(head_look=nod, torso_lean=0.12 + breathe)
        dealer.hand_target_l = (dx - 60, GROUND_Y - 232 - 60)
        dealer.hand_target_r = (dx - 20, GROUND_Y - 232 - 120
                                + 25 * math.sin((t - 2.6) * 2 * math.pi * 1.1))
        # Lustig gestures with his free hand while talking
        lustig.hand_target_l = (lx0 - 60 + 30 * math.sin(t * 2 * math.pi * 0.8),
                                GROUND_Y - 241 - 140 + 20 * math.cos(t * 2 * math.pi * 0.8))
    return [(lustig, "neutral"), (dealer, "neutral")], ("envelope", env, "dealer" if transfer >= 1 else "lustig")


def shot3_pose(t):
    """Escalation: station. Train slides in, Lustig boards and waves."""
    lustig = make_lustig()
    dur = SHOTS[2][1]
    u = t / dur
    # train arrives 0..1.6s, waits, departs 3.0..4.0s
    train_x = interp_keys([(0.0, 2100), (1.6, 880), (3.0, 880), (4.0, -1100)], t)
    # Lustig walks to the train door, boards at ~2.6s
    walk_u = smoothstep(t / 2.6)
    x = lerp(420, 1080, walk_u)
    phase = (x - 420) / 55.0 * math.pi
    boarding = t > 2.6
    pose = dict(walk_pose(phase))
    pose["root_x"] = x
    pose["root_y"] = GROUND_Y - 241 - (30 * smoothstep((t - 2.6) / 0.5) if boarding else 0)
    pose["facing"] = 1
    lustig.set_pose(**pose)
    if not boarding:
        ph = phase
        lustig.foot_target_l = (x + 65 * math.sin(ph), GROUND_Y - 45 * max(0, math.cos(ph)))
        lustig.foot_target_r = (x - 65 * math.sin(ph), GROUND_Y - 45 * max(0, -math.cos(ph)))
    else:
        lustig.foot_target_l = (x - 30, GROUND_Y - 30)
        lustig.foot_target_r = (x + 30, GROUND_Y - 30)
    # after boarding, Lustig waves from the train window
    waving = t > 3.1
    return [(lustig, "neutral")], ("train", train_x, waving)


def shot4_pose(t):
    """Twist: dealer alone, embarrassed — looks around, shrugs, covers face.
    Dealer stands right of the table (clear of the lamp) so the whole
    body and both arms stay visible."""
    dealer = make_dealer()
    dur = SHOTS[3][1]
    dealer.set_pose(root_x=1300, root_y=GROUND_Y - 232, facing=-1,
                    torso_lean=0.05, thigh_l=0.05, thigh_r=-0.05,
                    knee_l=0.12, knee_r=0.12, arm_l=0.3, arm_r=0.15,
                    elbow_l=0.25, elbow_r=0.25)
    dealer.foot_target_l = (1260, GROUND_Y)
    dealer.foot_target_r = (1340, GROUND_Y)
    # head looks left, right, down (nervous); shrug; hands cover face
    look = interp_keys([(0.0, 0.0), (0.9, 0.55), (1.8, -0.55), (2.7, 0.0),
                        (3.2, 0.0), (4.19, 0.0)], t)
    dealer.set_pose(head_look=look)
    if 1.8 <= t < 2.7:  # shrug: both arms up, palms out
        dealer.set_pose(arm_l=-2.0, arm_r=-2.0, elbow_l=0.4, elbow_r=0.4)
        dealer.hand_target_l = None
        dealer.hand_target_r = None
    elif t >= 2.7:  # hands cover face
        hx, hy = 1300, GROUND_Y - 232 - 180 - 60
        dealer.hand_target_l = (hx - 30, hy - 40)
        dealer.hand_target_r = (hx + 30, hy - 40)
        dealer.set_pose(head_look=0.15, torso_lean=0.18)
    else:
        dealer.hand_target_l = None
        dealer.hand_target_r = None
        dealer.set_pose(arm_l=0.3, arm_r=0.15, elbow_l=0.25, elbow_r=0.25)
    return [(dealer, "worried")], None


def shot5_pose(t):
    """Payoff: sunset Paris. Lustig returns, points at the tower again."""
    lustig = make_lustig()
    dealer2 = make_dealer(suit="#7A4A3A")
    dur = SHOTS[4][1]
    u = t / dur
    x = lerp(320, 1050, smoothstep(min(1.0, t / 2.4)))
    phase = (x - 320) / 55.0 * math.pi
    walking = t < 2.4
    pose = dict(walk_pose(phase)) if walking else {
        "thigh_l": 0.1, "thigh_r": -0.1, "knee_l": 0.15, "knee_r": 0.15,
        "arm_l": 0.1, "arm_r": 0.1, "elbow_l": 0.2, "elbow_r": 0.2,
        "bob": 0.0, "torso_lean": 0.05}
    pose["root_x"] = x
    pose["root_y"] = GROUND_Y - 241
    pose["facing"] = 1
    lustig.set_pose(**pose)
    if walking:
        ph = phase
        lustig.foot_target_l = (x + 65 * math.sin(ph), GROUND_Y - 45 * max(0, math.cos(ph)))
        lustig.foot_target_r = (x - 65 * math.sin(ph), GROUND_Y - 45 * max(0, -math.cos(ph)))
    else:
        lustig.hand_target_r = (x + 150, GROUND_Y - 241 - 320)
        lustig.foot_target_l = (x - 40, GROUND_Y)
        lustig.foot_target_r = (x + 40, GROUND_Y)
        lustig.set_pose(head_look=-0.35, torso_lean=-0.06)
    # second dealer appears right, throws hands up in surprise at ~3.0s
    dealer2.set_pose(root_x=1500, root_y=GROUND_Y - 232, facing=-1,
                     torso_lean=0.05, thigh_l=0.05, thigh_r=-0.05,
                     knee_l=0.12, knee_r=0.12)
    dealer2.foot_target_l = (1460, GROUND_Y)
    dealer2.foot_target_r = (1540, GROUND_Y)
    if t >= 3.0:
        dealer2.set_pose(arm_l=-2.35, arm_r=-1.85, elbow_l=0.5, elbow_r=0.2,
                         head_look=0.2)
    mood_d2 = "worried" if t >= 3.0 else "neutral"
    return [(lustig, "smile"), (dealer2, mood_d2)], None


POSE_FNS = [shot1_pose, shot2_pose, shot3_pose, shot4_pose, shot5_pose]
BG_FNS = [lambda: paris_street(False), hotel_interior, station,
          hotel_interior, lambda: paris_street(True)]


def wrap_caption(text):
    lines = textwrap.wrap(text, width=42)
    assert len(lines) <= 2
    return "\n".join(lines)


# v5 camera segments: (shot_idx, start_in_shot, duration, cues, speaker,
# focus_char). The planner turns cues into real shot types (tracking,
# handoff chain, reaction, ...); focus_char resolves subject_head/full.
V5_SEGMENTS = [
    (0, 0.0, 3.42, ["walk"], "lustig", "lustig"),
    (0, 3.42, 1.332, ["point"], "lustig", "lustig"),
    (1, 0.0, 1.0, ["walk"], "lustig", "lustig"),
    (1, 1.0, 1.2, ["give"], "lustig", "lustig"),
    (1, 2.2, 1.968, ["nod"], "dealer", "dealer"),
    (2, 0.0, 2.6, ["walk"], "lustig", "lustig"),
    (2, 2.6, 1.4, ["board"], "lustig", "lustig"),
    (3, 0.0, 4.192, ["look", "emotion"], "dealer", "dealer"),
    (4, 0.0, 2.4, ["walk"], "lustig", "lustig"),
    (4, 2.4, 1.892, ["surprise"], "dealer", "dealer2"),
]


def v5_shot_windows():
    """Plan camera shots for v5 from V5_SEGMENTS and assign absolute
    windows. Returns (shots, diversity)."""
    segs = []
    for si, off, dur, cues, speaker, focus_char in V5_SEGMENTS:
        s0 = SHOTS[si][0]
        segs.append({"action_cues": cues, "speaker": speaker,
                     "duration": dur, "scene_number": si + 1,
                     "start": s0 + off, "focus_char": focus_char})
    shots = CameraPlanner.plan(segs)
    windows = []
    seg_idx, seg_offset = 0, 0.0
    for sh in shots:
        seg = segs[seg_idx]
        sh = dict(sh)
        sh["start"] = round(seg["start"] + seg_offset, 3)
        sh["end"] = round(seg["start"] + seg_offset + sh["duration"], 3)
        sh["scene_number"] = seg["scene_number"]
        sh["focus_char"] = seg["focus_char"]
        sh["frame_mid"] = int(((sh["start"] + sh["end"]) / 2) * FPS)
        windows.append(sh)
        seg_offset += sh["duration"]
        if seg_offset >= seg["duration"] - 0.001:
            seg_idx += 1
            seg_offset = 0.0
    return windows, CameraPlanner.shot_diversity_report(shots)


def render_frames(max_frames=None, v5=False):
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    bgs = [fn() for fn in BG_FNS]
    font = ImageFont.truetype(FONT, 64)
    joint_log = []   # per frame: {shot, t, joints}
    frame_diffs = []
    prev_small = None
    n_frames = int(round(TOTAL * FPS))
    if max_frames:
        n_frames = min(n_frames, max_frames)
    shot_windows = None
    if v5:
        shot_windows, diversity = v5_shot_windows()
        print("shot plan:", json.dumps(diversity, ensure_ascii=False))
        for sh in shot_windows:
            print(f"  shot SH{sh['scene_number']:02d} {sh['shot_type']:>17} "
                  f"{sh['start']:6.2f}-{sh['end']:6.2f}s "
                  f"x{sh['camera']['scale']:.1f} {sh['narrative_purpose'][:60]}")
    for idx in range(n_frames):
        t = idx / FPS
        # find shot
        si = 0
        for i, (s, d, _, _) in enumerate(SHOTS):
            if s <= t < s + d:
                si = i
                break
        else:
            si = 4
        s0, dur, caption, _ = SHOTS[si]
        lt = t - s0
        img = bgs[si].copy()
        d = ImageDraw.Draw(img, "RGBA")
        chars, prop = POSE_FNS[si](lt)
        frame_joints = {}
        joints_by_name = {}  # name -> (char, joints), in draw order
        # train (shot 3) is drawn behind the character
        if prop and prop[0] == "train":
            train_x, waving = prop[1], prop[2]
            draw_train(d, train_x, 560)
            # steam puffs
            for k in range(3):
                age = ((t * 1.5 + k * 0.33) % 1.0)
                sx = train_x + 120 + k * 40
                sy = 560 - 40 - age * 160
                r = 18 + age * 46
                d.ellipse([sx - r, sy - r, sx + r, sy + r],
                          fill=(255, 255, 255, int(150 * (1 - age))))
        for char, mood in chars:
            J = draw_character(d, char, mood=mood or "neutral")
            frame_joints[char.name] = {k: v for k, v in J.items()
                                       if isinstance(v, tuple)}
            joints_by_name.setdefault(char.name, []).append((char, J))
        if prop and prop[0] == "envelope":
            _, (ex, ey), _ = prop
            draw_envelope(d, ex, ey)
        if prop and prop[0] == "train" and prop[2]:
            # Lustig waves from the train window (head + arm)
            wx, wy = prop[1] + 140, 600
            d.ellipse([wx - 40, wy - 40, wx + 40, wy + 40], fill="#F3F0E8",
                      outline="#172033", width=3)
            wave = math.sin(t * 6) * 25
            d.line([(wx + 30, wy + 10), (wx + 70, wy - 60 + wave)],
                   fill="#172033", width=12)
            d.ellipse([wx + 62, wy - 68 + wave, wx + 78, wy - 52 + wave],
                      fill="#F3F0E8")
        if v5:
            # --- camera: apply the planned shot, then vignette + caption
            shot = shot_windows[-1]
            for sh in shot_windows:
                if sh["start"] <= t < sh["end"]:
                    shot = sh
                    break
            ft = shot.get("focus_target") or "two_shot_center"
            fc = shot.get("focus_char") or "lustig"

            def head_of(name, idx=0):
                entries = joints_by_name.get(name) or []
                if not entries:
                    return (960, 540)
                return entries[min(idx, len(entries) - 1)][1]["head"]

            def shoulder_of(name, idx=0):
                entries = joints_by_name.get(name) or []
                if not entries:
                    return (960, 600)
                return entries[min(idx, len(entries) - 1)][1]["shoulder"]

            if ft == "object":
                if prop and prop[0] == "envelope":
                    focus = (prop[1][0], prop[1][1])
                else:
                    focus = (960, 540)
            elif ft == "subject_head":
                if shot.get("subject") == "receiver":
                    focus = head_of("dealer")
                elif fc == "dealer2":
                    # second dealer is the 2nd char drawn in shot 5
                    entries = joints_by_name.get("dealer") or []
                    focus = entries[1][1]["head"] if len(entries) > 1 \
                        else head_of("dealer")
                else:
                    focus = head_of(fc)
            elif ft == "subject_full":
                focus = shoulder_of(fc if fc != "dealer2" else "dealer")
            else:  # two_shot_center
                lh = head_of("lustig")
                dh = head_of("dealer")
                focus = ((lh[0] + dh[0]) / 2, (lh[1] + dh[1]) / 2)
            img = CameraPlanner.apply_camera(img, shot, focus_xy=focus)
            img = draw_vignette(img)
            d = ImageDraw.Draw(img, "RGBA")
        # caption, lower third, inside 80% safe title (fixed 64 px,
        # drawn AFTER the camera crop so close-ups never enlarge it)
        lines = wrap_caption(caption).split("\n")
        y = H - 220
        for line in lines:
            d.text((W / 2, y), line, font=font, fill="white",
                   anchor="ma", stroke_width=4, stroke_fill="black")
            y += 76
        img.convert("RGB").save(FRAMES / f"f{idx:04d}.png")
        # motion measurement: downscaled frame diff
        small = np.asarray(img.resize((320, 180)).convert("L"), dtype=np.float32)
        if prev_small is not None:
            frame_diffs.append(float(np.mean(np.abs(small - prev_small))))
        prev_small = small
        joint_log.append({"frame": idx, "t": round(t, 3), "shot": si + 1,
                          "joints": frame_joints})
        if idx % 100 == 0:
            print(f"frame {idx}/{n_frames} t={t:.2f}s", flush=True)
    return joint_log, frame_diffs


def motion_report(joint_log, frame_diffs):
    """Per-shot joint displacement + frame-diff evidence. A shot with no
    joint movement FAILS motion (camera pan/zoom alone never counts)."""
    report = {"fps": FPS, "total_frames": len(joint_log), "shots": {}}
    for si in range(1, 6):
        frames = [f for f in joint_log if f["shot"] == si]
        disp = {}
        for name in ("head", "hand_l", "hand_r", "foot_l", "foot_r"):
            ds = []
            for a, b in zip(frames, frames[1:]):
                for char in a["joints"]:
                    if char in b["joints"] and name in a["joints"][char] \
                            and name in b["joints"][char]:
                        ax, ay = a["joints"][char][name]
                        bx, by = b["joints"][char][name]
                        ds.append(math.hypot(bx - ax, by - ay))
            disp[name] = round(float(np.mean(ds)) if ds else 0.0, 2)
        mean_disp = round(float(np.mean(list(disp.values()))) if disp else 0.0, 2)
        diffs = frame_diffs[frames[0]["frame"]:frames[-1]["frame"]] \
            if frames else []
        report["shots"][f"SH0{si}"] = {
            "mean_joint_displacement_px_per_frame": mean_disp,
            "per_joint": disp,
            "mean_frame_diff": round(float(np.mean(diffs)) if diffs else 0.0, 2),
            "motion_pass": mean_disp > 1.5,
        }
    report["overall_mean_frame_diff"] = round(float(np.mean(frame_diffs)), 2)
    return report


def main():
    import sys
    max_frames = int(sys.argv[sys.argv.index("--max-frames") + 1]) \
        if "--max-frames" in sys.argv else None
    v5 = "--v5" in sys.argv
    if v5:
        global OUT, FRAMES
        OUT = BASE / "v5" / "out"
        FRAMES = BASE / "v5" / "frames"
    joint_log, frame_diffs = render_frames(max_frames, v5=v5)
    report = motion_report(joint_log, frame_diffs)
    (OUT / "motion_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    if v5:
        shots, diversity = v5_shot_windows()
        (OUT / "shot_report.json").write_text(
            json.dumps({"diversity": diversity, "shots": shots,
                        "font_px": 64, "font_uniform": True},
                       indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2))
    fails = [k for k, v in report["shots"].items() if not v["motion_pass"]]
    if fails:
        print(f"MOTION FAIL in shots: {fails} — fix before encoding",
              flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
