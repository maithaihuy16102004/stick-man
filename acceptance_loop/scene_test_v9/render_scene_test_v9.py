"""Five-moment scene test v9 -- the Chiec Vi story beats as EVIDENCE
through the universal engine (overnight 2026-11-11).

One continuous 11 s performance in the shared rainy-street world
(scene package ``rainy_street_night`` + a 2D bus at the stop), one
fixed wide camera, so all five moments are visible in a single frame:

  1. Minh avoids splashing water  -- detour_walk around a puddle
  2. Minh bends to pick up the wallet -- kneel_pick
  3. Lan runs over -- run_to
  4. The two exchange the wallet -- give_to (handover)
  5. Lan boards the bus -- board_vehicle + draw_bus_2d (door open)

The bus is a tall 2D overlay at the stop (roof above the characters'
heads) so that, during the boarding, drawing it AFTER the characters
occludes Lan as she steps inside -- the occlusion contract of
board_vehicle. A short wave coda (Minh waves as the bus leaves)
closes the story.

Everything is generic engine work: detour_walk / board_vehicle are
universal primitives (obstacle and door are data), the scene is the
shared package, the bus is landmarks.draw_bus_2d. No story names in
the engine; this script is only the evidence that runs through it.

Outputs: scene_test_v9.mp4 (1920x1080 24fps) + scene_traj.json
(per-frame joints + wallet + measurements) + scene_report.json.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from ai_clip_studio.animation.character_art import (  # noqa: E402
    draw_character_v4, make_character_instance, resolve_view)
from ai_clip_studio.animation.landmarks import (  # noqa: E402
    draw_awning_2d, draw_bus_2d, draw_vietnamese_street_features,
    draw_wet_ground_reflections)
from ai_clip_studio.animation.primitives import (  # noqa: E402
    board_vehicle, detour_walk, give_to, idle, kneel_pick, run_to,
    standing, walk_to, wave)
from ai_clip_studio.animation.rig import check_bone_lengths  # noqa: E402
from ai_clip_studio.animation.scene_packages import build_scene  # noqa: E402
from ai_clip_studio.renderer25d.camera import PerspectiveCamera  # noqa: E402
from ai_clip_studio.renderer25d.render import render_frame  # noqa: E402
from ai_clip_studio.renderer25d.scene import (  # noqa: E402
    CharacterAnchor)

OUT = Path(__file__).resolve().parent
FRAMES = OUT / "frames"
W, H = 1920, 1080
INK_RGB = (23, 32, 51)
WALLET = (138, 90, 43)
WORLD_Z = 0.5
FPS = 24

# --- camera + world (identical to motion test v9) ---------------------
CAM = PerspectiveCamera(position=(-0.15, 2.0, 4.8), target=(-0.15, 1.2, 0.0))
ANCHOR_HEIGHT = 2.7
_fx, GROUND_Y, _, _ = CAM.project((0.0, 0.0, WORLD_Z), W, H)
_hx, _hy, _, _ = CAM.project((0.0, ANCHOR_HEIGHT, WORLD_Z), W, H)
CHAR_H = int(round(GROUND_Y - _hy))
GROUND_Y = int(round(GROUND_Y))


def sx(world_x):
    x, _, _, _ = CAM.project((world_x, 0.0, WORLD_Z), W, H)
    return int(round(x))


def ws(screen_x):
    """Screen x -> world x at the character plane (inverse of sx,
    bisection -- drives the contact shadow from the real root_x)."""
    lo, hi = -6.0, 7.0
    for _ in range(28):
        mid = (lo + hi) / 2.0
        mx, _, _, _ = CAM.project((mid, 0.0, WORLD_Z), W, H)
        if mx < screen_x:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


# Layout (screen x, same world as the motion test):
#   Minh walks 167 -> 620 (detouring around the puddle at 400),
#   wallet at 700, kneel-pick at 620, handover at ~850,
#   Lan runs 1503 -> 980, then boards the bus (door centre ~1560).
# NOTE (v9.1): the v9 camera shift (dx=-0.15) moved sx(-3.0) from 125
# to 167, so Minh's starting front foot (167+98=265) sat ON the
# puddle's left edge when the puddle was at x=350 (M1 measured 0.95
# at frame 0 -- the ONLY failing frame; the crossing itself was clean
# at 1.98). The puddle is at x=400 now (start foot 45px clear, min
# 1.36 verified traj-only) and is drawn VISIBLY on the ground line so
# the avoidance reads on screen (the old puddle was a logical
# obstacle only -- the wet-ground reflections draw different puddles
# in the foreground).
MINH_START = sx(-3.0)          # 167 (v9 camera)
PUDDLE = {"x": 400, "y": GROUND_Y, "rx": 90, "ry": 13}
MINH_DETOUR_TO = sx(-1.35)     # ~620
WALLET_SX = 700
WALLET_SY = GROUND_Y - 6
HANDOVER_X = 850
LAN_START = sx(1.95)           # 1503
LAN_RUN_TO = 980
# The bus: tall 2D overlay at the stop (roof above the characters'
# heads, floor on the ground line), facing right (front to the
# right). Its door is the boarding target (door centre ~1500).
BUS = {"x": 952, "y": 90, "w": 700, "h": 790}
BUS_DOOR = None  # filled in main() from draw_bus_2d's return

SEGMENTS = [
    ("detour", 0.0, 3.0, "1. TRANH VUNG NUOC"),
    ("kneel_pick", 3.0, 4.4, "2. CUI XUONG - NHAT VI"),
    ("lan_run", 4.4, 5.8, "3. LAN CHAY DEN"),
    ("handover", 5.8, 7.0, "4. TRAO VI"),
    ("board", 7.0, 11.0, "5. LAN LEN XE BUYT"),
    ("wave", 11.0, 12.0, "6. MINH VAY TAY CHAO"),
]
DURATION = 12.0
N_FRAMES = int(DURATION * FPS)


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


RAIN_COLOR = (205, 215, 235)
RAIN_N = 44


def draw_rain(draw, fi):
    for i in range(RAIN_N):
        x0 = (i * 173 + 53) % 1920
        y0 = (i * 251 + fi * 19) % 1150 - 35
        draw.line([(x0, y0), (x0 - 4, y0 + 20)], fill=RAIN_COLOR, width=2)


def draw_detour_puddle(draw, puddle):
    """The detour obstacle, drawn VISIBLY on the ground line so the
    avoidance reads on screen: a dark water ellipse with a pale sky
    glint and a rain ripple, exactly the obstacle rect the detour
    primitive walks around."""
    x, y, rx, ry = puddle["x"], puddle["y"], puddle["rx"], puddle["ry"]
    draw.ellipse([x - rx, y - ry, x + rx, y + ry],
                 fill=(28, 34, 52), outline=(90, 96, 110), width=2)
    draw.ellipse([x - rx + 25, y - 5, x + rx - 25, y + 2],
                 fill=(140, 160, 190))
    draw.ellipse([x - 12, y - 8, x + 12, y + 2],
                 outline=(200, 210, 225), width=2)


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


def segment_at(t):
    for i, (name, a, b, label) in enumerate(SEGMENTS):
        if a <= t < b or (i == len(SEGMENTS) - 1 and t >= b):
            return i, name, a, b, label
    return len(SEGMENTS) - 1, *SEGMENTS[-1]


def main():
    global BUS_DOOR
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    print(f"CHAR_H={CHAR_H}px ground_y={GROUND_Y} "
          f"puddle={PUDDLE} wallet=({WALLET_SX},{WALLET_SY})")
    minh = make_character_instance("minh", height=CHAR_H)
    lan = make_character_instance("lan", height=CHAR_H)
    chars = {"minh": minh, "lan": lan}

    # --- primitives (generic; positions are data) --------------------
    detour_fn = detour_walk(minh, MINH_START, MINH_DETOUR_TO, 3.0,
                            GROUND_Y, PUDDLE)
    bend_fn = kneel_pick(minh, (WALLET_SX, WALLET_SY), 1.4, GROUND_Y)
    lan_run_fn = run_to(lan, LAN_START, LAN_RUN_TO, 1.4, GROUND_Y)
    idle_minh_fn = idle(minh, 99.0, GROUND_Y)
    idle_lan_fn = idle(lan, 99.0, GROUND_Y)
    prop_shared = {"x": 0, "y": 0}
    give_fn = give_to(minh, lan, prop_shared, 1.2)
    wave_minh_fn = wave(minh, 1.0)

    # The bus door rect (from the 2D bus) is the boarding target; the
    # board primitive is built once the door is known.
    _probe = Image.new("RGB", (W, H), (0, 0, 0))
    BUS_DOOR = draw_bus_2d(ImageDraw.Draw(_probe), BUS["x"], BUS["y"],
                           BUS["w"], BUS["h"], route="01",
                           door_open=True)["door"]
    door = {"x": BUS_DOOR[0], "y": BUS_DOOR[1],
            "width": BUS_DOOR[2] - BUS_DOOR[0],
            "height": BUS_DOOR[3] - BUS_DOOR[1]}
    board_fn = board_vehicle(lan, LAN_RUN_TO, door, 4.0, GROUND_Y)
    print(f"bus door={BUS_DOOR} centre_x={board_fn.door_centre_x:.0f} "
          f"inside_x={board_fn.inside_x:.0f}")

    # Pre-warm every primitive (captures start poses from the real
    # start, not the pre-warm pose -- the v7 lesson).
    standing(minh, MINH_START, GROUND_Y, facing=1)
    standing(lan, LAN_START, GROUND_Y, facing=-1)
    detour_fn(0.0)
    bend_fn(0.0)
    lan_run_fn(0.0)
    idle_minh_fn(0.0)
    idle_lan_fn(0.0)
    give_fn(0.0)
    board_fn(0.0)
    wave_minh_fn(0.0)

    scene = build_scene(
        "rainy_street_night", CAM,
        [CharacterAnchor(world_pos=(-3.0, 0.0, WORLD_Z),
                         height=ANCHOR_HEIGHT, label="minh"),
         CharacterAnchor(world_pos=(1.95, 0.0, WORLD_Z),
                         height=ANCHOR_HEIGHT, label="lan")])

    traj = {"segments": SEGMENTS, "puddle": PUDDLE,
            "wallet": [WALLET_SX, WALLET_SY],
            "bus": BUS, "bus_door": list(BUS_DOOR),
            "frames": []}
    violations = []
    # measurement accumulators
    m1_min_nd = 1e9
    m2_hand_holds = 0
    m5_step_foot_ys = []

    def pose_segment(seg, lt, t_global):
        """Pose both characters for segment `seg` at local time `lt`.
        Returns (wallet_mode, exprs, prop)."""
        prop = {"x": 0, "y": 0}
        if seg == "detour":
            detour_fn(lt)
            idle_lan_fn(t_global)
            return "ground", {"minh": ("neutral", None),
                              "lan": ("neutral", None)}, prop
        if seg == "kneel_pick":
            bend_fn(lt)
            idle_lan_fn(t_global)
            mode = "hand_minh" if lt >= 0.5 * 1.4 else "ground"
            expr = ("thinking", ("surprised",
                                 max(0.0, (lt / 1.4 - 0.7) / 0.3))) \
                if lt >= 0.5 else ("neutral", None)
            return mode, {"minh": expr,
                          "lan": ("neutral", None)}, prop
        if seg == "lan_run":
            standing(minh, MINH_DETOUR_TO, GROUND_Y, facing=1)
            minh.hand_target_r = (WALLET_SX, WALLET_SY - 40)
            lan_run_fn(lt)
            return "hand_minh", {"minh": ("neutral", None),
                                 "lan": ("neutral", None)}, prop
        if seg == "handover":
            standing(minh, MINH_DETOUR_TO, GROUND_Y, facing=1)
            standing(lan, LAN_RUN_TO, GROUND_Y, facing=-1)
            give_fn(lt)
            return "prop", {"minh": ("happy", None),
                            "lan": ("happy", None)}, prop_shared
        if seg == "board":
            # The wallet is with Lan now (Minh's hands are empty).
            # Once the entry starts (lt >= 2.8) she is inside the
            # bus, so the wallet is hidden -- it must not float on
            # the bus body (the bus is drawn over her then).
            standing(minh, MINH_DETOUR_TO, GROUND_Y, facing=1)
            board_fn(lt)
            mode = "hidden" if lt >= 2.8 else "hand_lan"
            return mode, {"minh": ("happy", None),
                          "lan": ("neutral", None)}, prop
        # wave coda: Lan is inside the bus (occluded) with the
        # wallet, so the wallet is hidden -- it must not float on
        # the bus body.
        standing(minh, MINH_DETOUR_TO, GROUND_Y, facing=1)
        wave_minh_fn(lt)
        return "hidden", {"minh": ("happy", None),
                          "lan": ("neutral", None)}, prop

    for fi in range(N_FRAMES):
        t = fi / FPS
        si, seg, a, b, label = segment_at(t)
        lt = t - a
        wallet_mode, expressions, prop = pose_segment(seg, lt, t)
        joints_now = {}

        def _draw(img, feet_xy, head_xy, height_px, anchor,
                  _chars=chars, _expr=expressions, _joints=joints_now):
            ch = _chars[anchor.label]
            d = ImageDraw.Draw(img, "RGBA")
            expr, blend = _expr[anchor.label]
            _joints[anchor.label] = draw_character_v4(
                d, ch, expression=expr, expression_blend=blend,
                view=resolve_view(ch))
            return _joints[anchor.label]

        # The character anchors follow the roots (via ws(), the
        # screen->world inverse) so the contact shadows stay under
        # the characters -- the pose itself comes from the primitives.
        scene.characters[0].world_pos = (ws(minh.pose["root_x"]), 0.0,
                                         WORLD_Z)
        scene.characters[1].world_pos = (ws(lan.pose["root_x"]), 0.0,
                                         WORLD_Z)
        img = render_frame(scene, W, H, draw_character=_draw)
        dfeat = ImageDraw.Draw(img, "RGBA")
        # Layering (back to front): 3D scene -> street features
        # (shopfronts/signs, behind the bus) -> awning -> bus ->
        # characters -> bus again only while Lan is entering/inside
        # (occlusion). The bus must NOT be drawn before the street
        # features (the CÀ PHÊ sign would float on the bus body) and
        # must NOT occlude Lan during the approach/step -- she is in
        # front of the bus until the entry starts (lt >= 2.8).
        draw_vietnamese_street_features(dfeat, W, H, GROUND_Y)
        draw_wet_ground_reflections(dfeat, W, H, GROUND_Y, 1767)
        draw_detour_puddle(dfeat, PUDDLE)
        draw_awning_2d(dfeat, 777, 64, 516, 66, window=False)
        bus_after = (seg == "wave") or (seg == "board" and lt >= 2.8)
        if not bus_after:
            draw_bus_2d(dfeat, BUS["x"], BUS["y"], BUS["w"], BUS["h"],
                        route="01", door_open=True)
        _draw(img, None, None, None, scene.characters[0])
        _draw(img, None, None, None, scene.characters[1])
        if bus_after:
            # Occlusion: the bus (tall, roof above the heads) is
            # drawn over Lan as she enters the doorway, and stays
            # over her during the wave coda (she is inside the bus).
            # Minh is left of the bus and unaffected.
            draw_bus_2d(ImageDraw.Draw(img, "RGBA"), BUS["x"], BUS["y"],
                        BUS["w"], BUS["h"], route="01", door_open=True)
        _lx, _ly, _, _ = CAM.project((4.0, 0.0, -1.5), W, H)
        _hx2, _hy2, _, _ = CAM.project((4.0, 3.3, -1.5), W, H)
        draw_lamp_glow(img, (int(_lx), int(_ly)),
                       (int(_hx2), int(_hy2)))
        d = ImageDraw.Draw(img, "RGBA")
        draw_rain(d, fi)

        # ---- wallet --------------------------------------------------
        if wallet_mode == "hidden":
            wx, wy = None, None
        elif wallet_mode == "ground":
            wx, wy = WALLET_SX, WALLET_SY
        elif wallet_mode == "hand_minh":
            hx, hy = joints_now["minh"]["hand_r"]
            wx, wy = hx + 10, hy + 14
        elif wallet_mode == "hand_lan":
            hx, hy = joints_now["lan"]["hand_l"]
            wx, wy = hx - 10, hy + 14
        else:  # prop (handover midpoint)
            wx, wy = prop["x"], prop["y"]
        if wx is not None:
            draw_wallet(d, wx, wy)

        # ---- measurements -------------------------------------------
        if seg == "detour":
            for name in ("minh",):
                for key in ("foot_l", "foot_r"):
                    x, y = joints_now[name][key]
                    nd = math.hypot((x - PUDDLE["x"]) / PUDDLE["rx"],
                                    (y - PUDDLE["y"]) / PUDDLE["ry"])
                    m1_min_nd = min(m1_min_nd, nd)
        if seg == "kneel_pick" and wallet_mode == "hand_minh":
            m2_hand_holds += 1
        if seg == "board":
            # step phase is 2.0..2.8 s into the 4 s board (walk 50%,
            # step 20%): feet must be on the step.
            if 2.0 <= lt < 2.8:
                for key in ("foot_l", "foot_r"):
                    m5_step_foot_ys.append(
                        joints_now["lan"][key][1])

        frame_info = {"fi": fi, "t": round(t, 3), "segment": seg,
                      "wallet": ([round(wx, 1), round(wy, 1)]
                                 if wx is not None else None),
                      "joints": {n: {k: [round(v[0], 1), round(v[1], 1)]
                                     for k, v in J.items() if k != "facing"}
                                for n, J in joints_now.items()}}
        traj["frames"].append(frame_info)

        # ---- caption --------------------------------------------------
        d = ImageDraw.Draw(img, "RGBA")
        d.rectangle([0, H - 64, W, H], fill=(0, 0, 0, 140))
        d.text((28, H - 52),
               f"SCENE TEST v9  •  {label}  •  {t:04.1f}s / "
               f"{DURATION:.1f}s  •  frame {fi + 1}/{N_FRAMES}",
               fill=(255, 255, 255, 255), font=font(30, bold=True))
        d.text((W - 560, H - 52), "PREMIUM_STICKMAN v4  •  v9 scene",
               fill=(255, 211, 78, 255), font=font(26))

        for name, ch in chars.items():
            J = joints_now[name]
            bad = check_bone_lengths(J, ch, tol=2.0)
            if bad:
                violations.append({"frame": fi, "segment": seg,
                                   "issues": [f"{name}: {v}" for v in bad]})
        img.save(FRAMES / f"f{fi:04d}.jpg", quality=88)
        if fi % 60 == 0 or fi == N_FRAMES - 1:
            print(f"  frame {fi + 1}/{N_FRAMES} t={t:.2f}s seg={seg} "
                  f"violations={len(violations)}", flush=True)

    (OUT / "scene_traj.json").write_text(
        json.dumps(traj, indent=1, ensure_ascii=False), encoding="utf-8")
    lan_final = joints_now["lan"]
    report = {
        "duration": DURATION, "frames": N_FRAMES,
        "violations": violations,
        "m1_min_foot_puddle_distance": round(m1_min_nd, 2),
        "m1_pass": m1_min_nd > 1.0,
        "m2_hand_hold_frames": m2_hand_holds,
        "m2_pass": m2_hand_holds >= 9,
        "m5_step_foot_y_min": (round(min(m5_step_foot_ys), 1)
                               if m5_step_foot_ys else None),
        "m5_step_target_y": GROUND_Y - board_fn.step_height,
        "m5_pass": bool(m5_step_foot_ys) and abs(
            min(m5_step_foot_ys) - (GROUND_Y - board_fn.step_height)) <= 3.0,
        "m5_lan_final_root_x": round(lan.pose["root_x"], 1),
        "m5_door": list(BUS_DOOR),
        "m5_inside": (BUS_DOOR[0] <= lan.pose["root_x"] <= BUS_DOOR[2]),
    }
    (OUT / "scene_report.json").write_text(
        json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print("REPORT:", json.dumps(report, ensure_ascii=False))
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-framerate", "24", "-i", str(FRAMES / "f%04d.jpg"),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           str(OUT / "scene_test_v9.mp4")]
    subprocess.run(cmd, check=True)
    print("DONE frames ->", FRAMES)
    print("DONE mp4 ->", OUT / "scene_test_v9.mp4")


if __name__ == "__main__":
    main()
