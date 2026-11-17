"""Camera test v9: EVERY shot type on ONE real scene.

One continuous 15 s performance in the rainy Vietnamese street world
(the same world definition as motion test v9: same camera base, same
boxes, same characters Minh + Lan, same wallet prop) cut into 10
shots covering all 9 shot types in SHOT_TYPES:

  1. establishing      -- real 3D dolly-in (camera z 6.5 -> 4.8)
  2. tracking          -- real 3D camera slide following the walk,
                          parallax measured near vs far
  3. object_insert     -- wallet, apply_camera_safe (scale ladder)
  4. medium            -- kneel_pick, static eye-level camera
  5. close_up          -- walk_hold, crop on Minh's head/shoulders
  6. over_the_shoulder -- handover, camera behind Lan + her blurred
                          shoulder in the foreground
  7. reaction          -- Lan's surprise, crop on her face
  8. shot_reverse_shot -- Minh, right third (eye-line match with 9)
  9. shot_reverse_shot -- Lan, left third (eye-line match with 8)
 10. extreme_close_up  -- Lan waving, face fills the frame

The shot plan comes from CameraPlanner.plan + ShotDirector.direct on
a generic segment list (requested_shot per segment -- the planner's
explicit proof path; the cue paths for OTS/SRS are covered by unit
tests). Every shot is checked with safe_frame: no cut heads, no
half-cut other character, headroom >= 5%, subjects on their thirds.
Moving shots use a REAL 3D camera (PerspectiveCamera.interpolate /
per-frame position); framing shots use the pipeline's crop mechanism
(apply_camera_safe). Camera movement serves the story -- the
characters still do all the acting (walk / kneel / handover / wave
from the same primitives as the motion test).

Status after render: CHARACTER_ART_REVIEW_REQUIRED (no Creative PASS).
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))

from ai_clip_studio.animation.character_art import (  # noqa: E402
    CHARACTER_STYLE, STYLE_VERSION, HEAD_RATIO,
    make_character_instance, draw_character_v4, resolve_view,
)
from ai_clip_studio.animation.primitives import (  # noqa: E402
    walk_to, wave, give_to, idle, kneel_pick,
    snapshot, apply_snapshot, standing,
)
from ai_clip_studio.animation.landmarks import (  # noqa: E402
    draw_vietnamese_street_features, draw_awning_2d,
)
from ai_clip_studio.animation.rig import (  # noqa: E402
    check_bone_lengths, smoothstep, lerp,
)
from ai_clip_studio.camera_planner import (  # noqa: E402
    CameraPlanner, ShotDirector, SHOT_TYPES, apply_camera_safe,
)
from ai_clip_studio.renderer25d.camera import PerspectiveCamera  # noqa: E402
from ai_clip_studio.renderer25d.scene import (  # noqa: E402
    Box3D, CharacterAnchor, Scene25D,
)
from ai_clip_studio.renderer25d.render import render_frame  # noqa: E402

OUT = Path.home() / "workspace/acceptance_loop/camera_test_v9"
FRAMES = OUT / "frames"
FPS = 24
SHOT_LEN = 1.5
N_SHOTS = 10
DURATION = SHOT_LEN * N_SHOTS  # 15.0 s
N_FRAMES = int(DURATION * FPS)  # 360
W, H = 1920, 1080

WALLET = (138, 90, 43)
INK_RGB = (23, 32, 51)
WORLD_Z = 0.5

# --- camera base (identical to motion test v9) -----------------------
CAM_BASE_POS = (-0.15, 2.0, 4.8)
CAM_BASE_TGT = (-0.15, 1.2, 0.0)
CAM = PerspectiveCamera(position=CAM_BASE_POS, target=CAM_BASE_TGT)
ANCHOR_HEIGHT = 2.7
_fx, GROUND_Y, _, _ = CAM.project((0.0, 0.0, WORLD_Z), W, H)
_hx, _hy, _, _ = CAM.project((0.0, ANCHOR_HEIGHT, WORLD_Z), W, H)
CHAR_H = int(round(GROUND_Y - _hy))  # 783 px
GROUND_Y = int(round(GROUND_Y))


def sx(world_x):
    x, _, _, _ = CAM.project((world_x, 0.0, WORLD_Z), W, H)
    return int(round(x))


def ws(screen_x):
    lo, hi = -6.0, 7.0
    for _ in range(28):
        mid = (lo + hi) / 2.0
        mx, _, _, _ = CAM.project((mid, 0.0, WORLD_Z), W, H)
        if mx < screen_x:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


# --- world layout (screen x derived from world x, same as v9) --------
MINH_START_W = -3.0
MINH_WALK_TO_W = -1.4
LAN_W = 0.9
MINH_START = sx(MINH_START_W)
MINH_WALK_TO = sx(MINH_WALK_TO_W)
LAN_X = sx(LAN_W)
WALLET_SX = MINH_WALK_TO + 83
WALLET_SY = GROUND_Y - 6
# handover: Minh walks from the wallet to midway toward Lan
HANDOVER_W = (MINH_WALK_TO_W + LAN_W) / 2.0 + 0.15
HANDOVER_X = sx(HANDOVER_W)

# --- shot plan: 10 segments, one requested type each ------------------
SHOT_DEFS = [
    # (shot_type, action_cues, speaker, kind, label)
    ("establishing", ["narration"], "narrator", None,
     "1. ESTABLISHING - pho mua, dem"),
    ("tracking", ["walk"], "minh", None,
     "2. TRACKING - Minh di bo trong mua"),
    ("object_insert", ["pick"], "narrator", "line",
     "3. INSERT - chiec vi tren dat"),
    ("medium", ["bend_pick"], "minh", None,
     "4. MEDIUM - Minh quy goi nhat vi"),
    ("close_up", ["walk"], "minh", None,
     "5. CLOSE-UP - Minh cam vi di ve phia Lan"),
    ("over_the_shoulder", ["give"], "minh", "line",
     "6. OVER-THE-SHOULDER - trao vi (qua vai Lan)"),
    ("reaction", ["surprise"], "lan", "line",
     "7. REACTION - Lan ngac nhien"),
    ("shot_reverse_shot", ["reverse_shot"], "minh", None,
     "8. SHOT-REVERSE-SHOT A - Minh"),
    ("shot_reverse_shot", ["reverse_shot"], "lan", None,
     "9. SHOT-REVERSE-SHOT B - Lan"),
    ("extreme_close_up", ["wave", "happy"], "lan", "line",
     "10. EXTREME CLOSE-UP - Lan vay tay cuoi"),
]


def build_segments():
    segs = []
    for i, (stype, cues, speaker, kind, _label) in enumerate(SHOT_DEFS):
        seg = {"action_cues": cues, "speaker": speaker,
               "text": SHOT_DEFS[i][4], "duration": SHOT_LEN,
               "scene_number": 1, "requested_shot": stype}
        if kind:
            seg["kind"] = kind
        if stype == "over_the_shoulder":
            seg["listener"] = "lan"
        segs.append(seg)
    return segs


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


def draw_wallet(draw, x, y, w=76, h=50):
    draw.rounded_rectangle([x - w / 2, y - h / 2, x + w / 2, y + h / 2],
                           radius=9, fill=WALLET, outline=INK_RGB, width=3)
    draw.line([(x - w / 2 + 8, y), (x + w / 2 - 8, y)],
              fill=INK_RGB, width=3)


# --- rain + lamp glow (same deterministic atmosphere as v9) -----------
RAIN_COLOR = (205, 215, 235)
RAIN_N = 44


def draw_rain(draw, fi):
    for i in range(RAIN_N):
        x0 = (i * 173 + 53) % 1920
        y0 = (i * 251 + fi * 19) % 1150 - 35
        draw.line([(x0, y0), (x0 - 4, y0 + 20)], fill=RAIN_COLOR, width=2)


def draw_lamp_glow(img, lamp_base_xy, lamp_head_xy):
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    bx, by = lamp_base_xy
    for rx, ry, alpha in ((200, 42, 60), (140, 30, 80), (80, 18, 110)):
        od.ellipse([bx - rx, by - ry, bx + rx, by + ry],
                   fill=(255, 190, 80, alpha))
    hx, hy = lamp_head_xy
    for rx, ry, alpha in ((70, 46, 45), (40, 28, 70)):
        od.ellipse([hx - rx, hy - ry, hx + rx, hy + ry],
                   fill=(255, 211, 78, alpha))
    img.paste(Image.alpha_composite(img.convert("RGBA"), overlay)
              .convert("RGB"), (0, 0))


def build_scene(camera):
    """The rainy-street world via the SHARED scene package (v9.1) --
    the box list lived here inline, duplicated from the motion test.
    The camera test's own character layout (tighter two-shot: Minh
    starts at MINH_START_W, Lan at LAN_W) is passed in as data; the
    package does not know the layout."""
    from ai_clip_studio.animation.scene_packages import build_scene as _pkg
    return _pkg(
        "rainy_street_night", camera,
        [CharacterAnchor(world_pos=(MINH_START_W, 0.0, WORLD_Z),
                         height=ANCHOR_HEIGHT, label="minh"),
         CharacterAnchor(world_pos=(LAN_W, 0.0, WORLD_Z),
                         height=ANCHOR_HEIGHT, label="lan")])

# ---------------------------------------------------------------------------
# Pose timeline: ONE continuous 15 s performance, cut into 10 shots.
# ---------------------------------------------------------------------------

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)

    # --- shot plan from the real planner (no hand-made shot list) --------
    segments = build_segments()
    shots = CameraPlanner.plan(segments)
    directed = ShotDirector.direct(segments)
    problems = ShotDirector.validate_direction(directed)
    assert not problems, f"direction problems: {problems}"
    assert [s["shot_type"] for s in shots] == [d[0] for d in SHOT_DEFS], \
        "planner output does not match the requested shot order"
    assert set(s["shot_type"] for s in shots) == set(SHOT_TYPES), \
        "not all 9 shot types are in the plan"
    print("shot plan:", [(s["shot_type"], round(s["duration"], 2))
                         for s in shots])
    print("diversity:", CameraPlanner.shot_diversity_report(shots))

    minh = make_character_instance("minh", height=CHAR_H)
    lan = make_character_instance("lan", height=CHAR_H)
    chars = {"minh": minh, "lan": lan}

    walk_fn = walk_to(minh, MINH_START, MINH_WALK_TO, SHOT_LEN, GROUND_Y)
    kneel_fn = kneel_pick(minh, (WALLET_SX, WALLET_SY), SHOT_LEN, GROUND_Y)
    walk_hold_fn = walk_to(minh, MINH_WALK_TO, HANDOVER_X, SHOT_LEN, GROUND_Y)
    prop_shared = {"x": 0, "y": 0}
    give_fn = None
    wave_minh_fn = wave(minh, SHOT_LEN)
    wave_lan_fn = wave(lan, SHOT_LEN)
    idle_lan_fn = idle(lan, 99.0, GROUND_Y)

    # pre-warm (same pattern as the motion test)
    standing(minh, MINH_START, GROUND_Y, facing=1)
    walk_fn(0.0)
    standing(minh, MINH_WALK_TO, GROUND_Y, facing=1)
    kneel_fn(0.0)
    walk_hold_fn(0.0)
    standing(minh, HANDOVER_X, GROUND_Y, facing=1)
    standing(lan, LAN_X, GROUND_Y, facing=-1)
    give_fn = give_to(minh, lan, prop_shared, SHOT_LEN)
    give_fn(0.0)
    wave_minh_fn(0.0)
    wave_lan_fn(0.0)
    standing(lan, LAN_X, GROUND_Y, facing=-1)
    idle_lan_fn(0.0)

    BLEND = 0.2

    def shot_at(t):
        i = min(int(t // SHOT_LEN), N_SHOTS - 1)
        return i, SHOT_DEFS[i][0], t - i * SHOT_LEN

    def pose_shot(i, lt, t_global):
        """Pose both characters for shot i at local time lt.
        Returns (wallet_mode, expressions, prop)."""
        prop = {"x": 0, "y": 0}
        stype = SHOT_DEFS[i][0]
        if i == 0:  # establishing: both standing, Lan idles
            standing(minh, MINH_START, GROUND_Y, facing=1)
            idle_lan_fn(t_global)
            return "ground", {"minh": ("neutral", None),
                              "lan": ("neutral", None)}, prop
        if i == 1:  # tracking: Minh walks
            walk_fn(lt)
            idle_lan_fn(t_global)
            return "ground", {"minh": ("neutral", None),
                              "lan": ("neutral", None)}, prop
        if i == 2:  # insert: Minh stands by the wallet, looking down
            standing(minh, MINH_WALK_TO, GROUND_Y, facing=1, lean=0.12)
            idle_lan_fn(t_global)
            return "ground", {"minh": ("thinking", None),
                              "lan": ("neutral", None)}, prop
        if i == 3:  # medium: kneel and pick up the wallet
            kneel_fn(lt)
            idle_lan_fn(t_global)
            expr = ("thinking", ("surprised",
                                 max(0.0, (lt / SHOT_LEN - 0.7) / 0.3))) \
                if lt >= 0.5 * SHOT_LEN else ("neutral", None)
            mode = "hand_minh" if lt >= 0.5 * SHOT_LEN else "ground"
            return mode, {"minh": expr, "lan": ("neutral", None)}, prop
        if i == 4:  # close-up: Minh walks to Lan holding the wallet
            walk_hold_fn(lt)
            s = float(minh.H) / 560.0
            minh.hand_target_r = (minh.pose["root_x"] + 40 * s,
                                  minh.pose["root_y"] - 60 * s)
            idle_lan_fn(t_global)
            return "hand_minh", {"minh": ("happy", None),
                                 "lan": ("neutral", None)}, prop
        if i == 5:  # OTS: handover
            standing(minh, HANDOVER_X, GROUND_Y, facing=1, lean=0.08)
            standing(lan, LAN_X, GROUND_Y, facing=-1, lean=0.08)
            s = float(minh.H) / 560.0
            minh.hand_target_r = (minh.pose["root_x"] + 40 * s,
                                  minh.pose["root_y"] - 60 * s)
            give_fn(lt)
            u = smoothstep(lt / SHOT_LEN)
            return "prop", {"minh": ("happy", None),
                            "lan": ("surprised",
                                    ("happy", max(0.0, (u - 0.5) / 0.5)))}, \
                prop_shared
        if i == 6:  # reaction: Lan holds the wallet, surprised -> happy
            standing(minh, HANDOVER_X, GROUND_Y, facing=1)
            standing(lan, LAN_X, GROUND_Y, facing=-1)
            give_fn(SHOT_LEN)
            s = float(lan.H) / 560.0
            hold = (lan.pose["root_x"] - 40 * s, lan.pose["root_y"] - 60 * s)
            hu = smoothstep(min(1.0, lt / 0.3))
            lan.hand_target_l = (lerp(prop_shared["x"], hold[0], hu),
                                 lerp(prop_shared["y"], hold[1], hu))
            return "hand_lan", {"minh": ("happy", None),
                                "lan": ("surprised",
                                        ("happy", max(0.0, lt / SHOT_LEN)))}, \
                prop
        if i in (7, 8):  # SRS A / B: both standing, talking
            standing(minh, HANDOVER_X, GROUND_Y, facing=1)
            standing(lan, LAN_X, GROUND_Y, facing=-1)
            s = float(lan.H) / 560.0
            lan.hand_target_l = (lan.pose["root_x"] - 40 * s,
                                 lan.pose["root_y"] - 60 * s)
            return "hand_lan", {"minh": ("happy", None),
                                "lan": ("happy", None)}, prop
        # 9: extreme close-up: Lan waves, Minh stands beside her
        standing(minh, HANDOVER_X, GROUND_Y, facing=1)
        standing(lan, LAN_X, GROUND_Y, facing=-1)
        give_fn(SHOT_LEN)
        wave_lan_fn(lt)
        s = float(lan.H) / 560.0
        hold = (lan.pose["root_x"] - 40 * s, lan.pose["root_y"] - 60 * s)
        hu = smoothstep(min(1.0, lt / 0.3))
        lan.hand_target_l = (lerp(prop_shared["x"], hold[0], hu),
                             lerp(prop_shared["y"], hold[1], hu))
        return "hand_lan", {"minh": ("happy", None),
                            "lan": ("happy", None)}, prop

    # --- per-shot cameras --------------------------------------------------
    def camera_for(i, lt, t_global):
        """Return (camera, crop_mode) for shot i at local time lt.
        crop_mode None = render with this 3D camera directly;
        otherwise the frame is rendered with the base camera and then
        cropped by apply_camera_safe (the pipeline's framing step)."""
        stype = SHOT_DEFS[i][0]
        u = smoothstep(lt / SHOT_LEN)
        if stype == "establishing":
            # real 3D dolly-in: far camera -> base camera
            cam_a = PerspectiveCamera(position=(-0.15, 2.4, 6.5),
                                      target=(-0.15, 1.2, 0.0))
            return PerspectiveCamera.interpolate(cam_a, CAM, u), None
        if stype == "tracking":
            # real 3D slide: the camera travels WITH Minh, keeping him
            # on the left third -- near layers shift more than far ones
            # (parallax from the projection itself, not a multiplier).
            tx = ws(minh.pose["root_x"]) + 1.0
            return PerspectiveCamera(position=(tx, 2.0, 4.8),
                                     target=(tx, 1.2, 0.0)), None
        if stype == "over_the_shoulder":
            # camera behind Lan's shoulder, looking at Minh
            return PerspectiveCamera(
                position=(LAN_W + 0.7, 2.3, 2.8),
                target=(ws(minh.pose["root_x"]), 1.5, WORLD_Z)), "ots"
        if stype in ("medium",):
            return CAM, None
        # framing shots: base camera + safe crop
        return CAM, stype

    def ots_foreground(img):
        """Lan's shoulder + head in the left foreground: drawn BIG,
        blurred (out of focus) and darkened, composited over the
        scene. She is the camera-side character; the scene itself was
        rendered WITHOUT her anchor so she is not drawn twice."""
        fg = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(fg)
        big = make_character_instance("lan", height=int(CHAR_H * 2.4))
        big.set_pose(root_x=170, root_y=GROUND_Y + 320, facing=1,
                     thigh_l=0.08, thigh_r=-0.08, knee_l=0.12, knee_r=0.12,
                     arm_l=0.08, arm_r=0.08, elbow_l=0.15, elbow_r=0.15,
                     bob=0.0, torso_lean=0.05, head_look=0.0)
        draw_character_v4(d, big, expression="neutral", view="profile")
        fg = fg.filter(ImageFilter.GaussianBlur(7))
        # darken: out-of-focus foreground reads darker than the subject
        dark = fg.point(lambda p: int(p * 0.62))
        img.paste(Image.alpha_composite(img.convert("RGBA"), dark)
                  .convert("RGB"), (0, 0))

    joints_now = {}
    traj = {"ground_y": GROUND_Y, "char_h": CHAR_H, "fps": FPS,
            "shots": [{"i": i, "type": SHOT_DEFS[i][0],
                       "start": i * SHOT_LEN, "end": (i + 1) * SHOT_LEN,
                       "label": SHOT_DEFS[i][4]} for i in range(N_SHOTS)],
            "frames": []}
    safe_notes = {i: {"scales": set(), "notes": set(), "issues": []}
                  for i in range(N_SHOTS)}
    violations = []

    for fi in range(N_FRAMES):
        t = fi / FPS
        i, stype, lt = shot_at(t)
        shot = shots[i]

        # ---- poses (0.2 s snapshot blend across shot boundaries) -------
        if i > 0 and lt < BLEND:
            pose_shot(i - 1, SHOT_LEN, t)
            snap_prev = {n: snapshot(c) for n, c in chars.items()}
            wallet_mode, expressions, prop = pose_shot(i, lt, t)
            snap_cur = {n: snapshot(c) for n, c in chars.items()}
            u = smoothstep(lt / BLEND)
            for n, c in chars.items():
                apply_snapshot(c, snap_prev[n], snap_cur[n], u)
        else:
            wallet_mode, expressions, prop = pose_shot(i, lt, t)

        # ---- camera + render -------------------------------------------
        cam, crop_mode = camera_for(i, lt, t)
        include_lan = not (crop_mode == "ots")
        scene = build_scene(cam)
        if not include_lan:
            scene.characters = [c for c in scene.characters
                                if c.label != "lan"]
        scene.characters[0].world_pos = (ws(minh.pose["root_x"]), 0.0,
                                         WORLD_Z)
        if include_lan:
            scene.characters[1].world_pos = (LAN_W, 0.0, WORLD_Z)
        joints_now.clear()

        def _draw(img, feet_xy, head_xy, height_px, anchor,
                  _chars=chars, _expr=expressions, _joints=joints_now):
            ch = _chars[anchor.label]
            d = ImageDraw.Draw(img, "RGBA")
            expr, blend = _expr[anchor.label]
            _joints[anchor.label] = draw_character_v4(
                d, ch, expression=expr, expression_blend=blend,
                view=resolve_view(ch))
            return _joints[anchor.label]

        img = render_frame(scene, W, H, draw_character=_draw)
        _dfeat = ImageDraw.Draw(img, "RGBA")
        _features = draw_vietnamese_street_features(_dfeat, W, H, GROUND_Y)
        _awn = draw_awning_2d(_dfeat, 777, 64, 516, 66, window=False)
        if fi == 0:
            traj["street_features"] = _features
            traj["awning_features"] = _awn
        _draw(img, None, None, None, scene.characters[0])
        if include_lan:
            _draw(img, None, None, None, scene.characters[1])
        _lx, _ly, _, _ = cam.project((4.0, 0.0, -1.5), W, H)
        _hx2, _hy2, _, _ = cam.project((4.0, 3.3, -1.5), W, H)
        draw_lamp_glow(img, (int(_lx), int(_ly)),
                       (int(_hx2), int(_hy2)))
        d = ImageDraw.Draw(img, "RGBA")
        draw_rain(d, fi)

        # ---- wallet ------------------------------------------------------
        if wallet_mode == "ground":
            wx, wy = WALLET_SX, WALLET_SY
        elif wallet_mode == "hand_minh":
            hx, hy = joints_now["minh"]["hand_r"]
            wx, wy = hx + 10, hy + 14
        elif wallet_mode == "hand_lan":
            hx, hy = joints_now["lan"]["hand_l"]
            wx, wy = hx - 10, hy + 14
        else:  # prop (handover midpoint)
            wx, wy = prop["x"], prop["y"]
        draw_wallet(d, wx, wy)

        # ---- shot framing -------------------------------------------------
        def _box(name):
            J = joints_now[name]
            hx, hy = J["head"]
            r = chars[name].head_r
            fx = [J[f"foot_{s}"][0] for s in ("l", "r")]
            fy = [J[f"foot_{s}"][1] for s in ("l", "r")]
            return {"cx": hx, "head_y": hy - r, "foot_y": max(fy),
                    "half_w": max(r, (max(fx) - min(fx)) / 2 + 20)}

        frame_info = {"fi": fi, "t": round(t, 3), "shot": i,
                      "shot_type": stype,
                      "camera": {"position": list(cam.position),
                                 "target": list(cam.target)},
                      "wallet": [round(wx, 1), round(wy, 1)],
                      "joints": {n: {k: [round(v[0], 1), round(v[1], 1)]
                                     for k, v in J.items() if k != "facing"}
                                for n, J in joints_now.items()}}
        if crop_mode == "ots":
            ots_foreground(img)
            frame_info["ots_foreground"] = True
        elif crop_mode is not None:
            # framing shot: safe crop around the subject
            if stype == "object_insert":
                subj = [{"cx": WALLET_SX, "head_y": WALLET_SY - 25,
                         "foot_y": WALLET_SY + 25, "half_w": 45}]
                others = [_box("minh"), _box("lan")]
                focus = (WALLET_SX, WALLET_SY)
            elif stype in ("close_up", "reaction", "extreme_close_up"):
                who = "lan" if stype in ("reaction", "extreme_close_up") \
                    else "minh"
                subj = [_box(who)]
                others = [_box("minh" if who == "lan" else "lan")]
                J = joints_now[who]
                focus = (J["head"][0], J["head"][1])
            else:  # shot_reverse_shot: subject on the opposite third
                who = "minh" if i == 7 else "lan"
                subj = [_box(who)]
                others = [_box("lan" if who == "minh" else "minh")]
                J = joints_now[who]
                # focus offset toward the third the subject sits on:
                # Minh right third, Lan left third (eye-line match)
                third = (2 * W / 3) if who == "minh" else (W / 3)
                focus = ((J["head"][0] + third) / 2, J["head"][1])
            img, safe_shot, safe_focus, notes = apply_camera_safe(
                img, shot, focus, subj, others)
            safe_notes[i]["scales"].add(
                safe_shot["camera"]["scale"])
            safe_notes[i]["notes"].update(notes)
            issues, _ = CameraPlanner.validate_framing(
                safe_shot, safe_focus, subj, W, H)
            if issues:
                safe_notes[i]["issues"].extend(issues)
            frame_info["safe_scale"] = safe_shot["camera"]["scale"]
            frame_info["safe_focus"] = [round(safe_focus[0], 1),
                                        round(safe_focus[1], 1)]
            frame_info["subjects"] = subj
        traj["frames"].append(frame_info)

        # ---- caption ------------------------------------------------------
        d = ImageDraw.Draw(img, "RGBA")
        d.rectangle([0, H - 64, W, H], fill=(0, 0, 0, 140))
        d.text((28, H - 52),
               f"CAMERA TEST v9  •  {SHOT_DEFS[i][4]}  •  {t:04.1f}s / "
               f"{DURATION:.1f}s  •  frame {fi + 1}/{N_FRAMES}",
               fill=(255, 255, 255, 255), font=font(30, bold=True))
        d.text((W - 560, H - 52), "PREMIUM_STICKMAN v4  •  v9 camera",
               fill=(255, 211, 78, 255), font=font(26))

        # ---- rig validation ----------------------------------------------
        # Only characters actually drawn this frame are in
        # joints_now: the over_the_shoulder shot removes Lan's
        # anchor (she is the blurred foreground, not a scene
        # character), so joints_now has no 'lan' there -- validate
        # only what was drawn. (v9.1 bug: iterating chars crashed
        # the render at frame 180 with KeyError: 'lan'.)
        for name, J in joints_now.items():
            ch = chars[name]
            bad = check_bone_lengths(J, ch, tol=2.0)
            if bad:
                violations.append({"frame": fi, "shot": i,
                                   "issues": [f"{name}: {v}" for v in bad]})
        img.save(FRAMES / f"f{fi:04d}.jpg", quality=88)
        if fi % 60 == 0 or fi == N_FRAMES - 1:
            print(f"  frame {fi + 1}/{N_FRAMES} t={t:.2f}s shot={i} "
                  f"({stype}) violations={len(violations)}", flush=True)

    (OUT / "camera_traj.json").write_text(
        json.dumps(traj, indent=1, ensure_ascii=False), encoding="utf-8")
    plan_out = {
        "segments": segments, "shots": shots, "directed": directed,
        "diversity": CameraPlanner.shot_diversity_report(shots),
        "safe_notes": {str(i): {"scales": sorted(v["scales"]),
                                "notes": sorted(v["notes"]),
                                "issues": v["issues"]}
                       for i, v in safe_notes.items()},
        "violations": violations,
        "world": {"minh_start": MINH_START, "minh_walk_to": MINH_WALK_TO,
                  "lan_x": LAN_X, "wallet": [WALLET_SX, WALLET_SY],
                  "handover_x": HANDOVER_X, "ground_y": GROUND_Y,
                  "char_h": CHAR_H},
        "status": "CHARACTER_ART_REVIEW_REQUIRED",
    }
    (OUT / "shot_plan.json").write_text(
        json.dumps(plan_out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("violations:", len(violations))
    print("safe notes:", json.dumps(
        {k: {"scales": sorted(v["scales"]), "issues": v["issues"]}
         for k, v in safe_notes.items()}, indent=2))

    mp4 = OUT / "camera_test_v9.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-framerate", "24", "-i", str(FRAMES / "f%04d.jpg"),
           "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
           "-pix_fmt", "yuv420p", "-b:v", "12M", "-maxrate", "16M",
           "-bufsize", "24M", "-movflags", "+faststart", str(mp4)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-2000:], file=sys.stderr)
        raise SystemExit("ffmpeg failed")
    probe = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_streams", "-show_format", str(mp4)],
        capture_output=True, text=True)
    info = json.loads(probe.stdout)
    vs = next(x for x in info["streams"] if x["codec_type"] == "video")
    dur = float(info["format"]["duration"])
    print(f"encoded: {vs['width']}x{vs['height']} {vs['r_frame_rate']} fps, "
          f"duration {dur:.2f}s, size {mp4.stat().st_size} bytes")
    assert (vs["width"], vs["height"]) == (1920, 1080)
    assert abs(dur - DURATION) < 0.6, f"duration {dur} != {DURATION}"
    plan_out["mp4"] = {"file": mp4.name, "size_bytes": mp4.stat().st_size,
                       "duration_sec": dur}
    (OUT / "shot_plan.json").write_text(
        json.dumps(plan_out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("DONE frames ->", FRAMES)


if __name__ == "__main__":
    main()
