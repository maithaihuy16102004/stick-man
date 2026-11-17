"""Test F / B2 proofs (Subagent B2).

1. Material swatch sheet: every MATERIAL_CATALOG entry rendered
   from the catalog values (fill + ink outline + emissive halo).
2. Forge stills (establishing + medium) with controlled sparks.
3. Pulse clip v2: driven by a SYNTHETIC record in Agent A's EXACT
   producer shape (prop_id / state / holder / 2-element pixel
   position / intensity-scaled pixel radius), converted through
   lighting.pixel_glow_to_world_glow at the anvil-station depth
   plane, through a FIXED medium camera. Sparks frozen
   (spark_frame=0) so the measured deltas are attributable to
   the light alone.
4. Sparks clip: fixed camera, no glow, spark_frame varies — the
   spark field is the only moving thing.
5. Character-integrated STAGING composites: environment +
   Cyclops/Zeus figures posed with the shared rig + bolt/hammer
   drawn from engine geometry with catalog colors. STAGING ONLY:
   figures are composited in 2D (the product renderer owns true
   integration) and carry NO glow tint (ATLAS wiring).

All frames are code-rendered. Silent clips (no audio in scope).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "agent"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proofs"))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from ai_clip_studio.animation import primitives as P  # noqa: E402
from ai_clip_studio.animation.character_art import (  # noqa: E402
    draw_character_v4,
    make_character_from_data,
)
from ai_clip_studio.animation.primitives import (  # noqa: E402
    HAMMER_GRIP_ANGLE_RAD,
    HAMMER_HEAD_HALF_FRAC,
    hammer_head_position,
)
from ai_clip_studio.camera_planner import viewpoint_for_shot  # noqa: E402
from ai_clip_studio.environment_v2 import (  # noqa: E402
    build_environment,
    fit_foreground_to_frustum,
    frustum_cull,
    render_environment,
    validate_fg_composition,
)
from ai_clip_studio.lighting import (  # noqa: E402
    MATERIAL_CATALOG,
    get_material,
    measure_mean_luminance,
    pixel_glow_to_world_glow,
)
from ai_clip_studio.prop_system import (  # noqa: E402
    bolt_polygon_vertices,
    bolt_shape_spec,
)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from proof_common import contact_sheet, write_json  # noqa: E402

HERE = Path(__file__).resolve().parent
AGENT = HERE.parents[2] / "agent"
SIZE = (1920, 1080)
FPS = 24

# Pulse record (A's exact producer shape; synthetic values).
PULSE_COLOR = (120, 180, 255)
PULSE_RADIUS_PX = 260.0
PULSE_WORLD_ANCHOR = (0.6, 1.2, -2.5)  # anvil station glow centre
N_PULSE_FRAMES = 84
N_SPARK_FRAMES = 48

PATCHES = [
    ("anvil_top", (0.6, 0.86, -3.2), 30),
    ("floor_forge_pool", (-3.2, 0.0, -3.75), 30),
    ("floor_anvil", (0.6, 0.0, -2.0), 30),
]


def _envelope(frame: int) -> float:
    if frame < 24:
        return 0.0
    if frame < 36:
        return (frame - 24) / 12.0
    if frame < 60:
        return 1.0
    if frame < 72:
        return 1.0 - (frame - 60) / 12.0
    return 0.0


def _patch_means(img, cx, cy, half):
    crop = img.crop((int(cx) - half, int(cy) - half,
                     int(cx) + half, int(cy) + half))
    px = list(crop.getdata())
    n = len(px)
    means = tuple(sum(p[ch] for p in px) / n for ch in range(3))
    return {"mean_rgb": [round(v, 2) for v in means],
            "luminance": round(sum(means) / 3, 2),
            "blue_minus_red": round(means[2] - means[0], 2)}


def _font(size=28):
    try:
        return ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _swatch_sheet(path):
    names = list(MATERIAL_CATALOG)
    cols, rows = 4, 2
    sw, sh = 460, 300
    sheet = Image.new("RGB", (cols * sw, rows * sh), (24, 28, 34))
    draw = ImageDraw.Draw(sheet)
    font = _font(26)
    small = _font(20)
    for i, name in enumerate(names):
        entry = get_material(name)
        x0, y0 = (i % cols) * sw, (i // cols) * sh
        pad = 24
        # Emissive halo (rings) behind the swatch.
        if entry["emissive_intensity"] > 0:
            halo = Image.new("RGBA", sheet.size, (0, 0, 0, 0))
            hd = ImageDraw.Draw(halo)
            cx, cy = x0 + sw // 2, y0 + 120
            for r, a in ((150, 26), (110, 44), (75, 70)):
                hd.ellipse([cx - r, cy - r, cx + r, cy + r],
                           fill=entry["emissive_color"] + (a,))
            sheet.paste(Image.alpha_composite(sheet.convert("RGBA"),
                                              halo).convert("RGB"),
                        (0, 0))
            draw = ImageDraw.Draw(sheet)
        draw.rectangle([x0 + pad, y0 + pad, x0 + sw - pad, y0 + 190],
                       fill=entry["base_color"],
                       outline=entry["outline"], width=6)
        draw.text((x0 + pad, y0 + 204), name, fill=(240, 240, 240),
                  font=font)
        draw.text((x0 + pad, y0 + 238),
                  f"base {entry['base_color']}  emissive "
                  f"{entry['emissive_color']} "
                  f"I={entry['emissive_intensity']} "
                  f"r={entry['emissive_radius']}",
                  fill=(180, 180, 180), font=small)
    sheet.save(path)
    return path


def _standing_box(cam, width=1920, height=1080, x=0.6, z=-3.2):
    pts = [cam.project((cx, cy, z), width, height)[:2]
           for cx in (x - 0.4, x + 0.4) for cy in (0.0, 1.8)]
    return (min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts))


def _stage_character(cam, data, world_x, world_z, facing,
                     world_height_m):
    """A posed character grounded at a world point, scaled by depth.

    Returns (char, ground_y_px). STAGING: 2D composite math, not
    the product renderer's integration."""
    gx, ground_y, _, _ = cam.project((world_x, 0.0, world_z), *SIZE)
    h_px = int(round(cam.project_size(world_height_m,
                                      (world_x, 0.0, world_z),
                                      SIZE[1])))
    char = make_character_from_data(dict(data, height=h_px))
    P.standing(char, gx, ground_y, facing=facing)
    return char, ground_y


def _draw_bolt_catalog(draw, grip_x, grip_y, length, angle_deg=0.0):
    """Bolt from the engine shape spec, catalog colors."""
    mat = get_material("gold-emissive")
    spec = bolt_shape_spec(length)
    pts = bolt_polygon_vertices(spec, grip_x, grip_y, angle_deg)
    draw.polygon(pts, fill=mat["base_color"],
                 outline=mat["outline"], width=3)
    return pts, spec


def _draw_hammer_catalog(draw, hand, facing, height_px):
    """Hammer from engine grip geometry, catalog colors."""
    steel = get_material("steel")
    wood = get_material("wood")
    head = hammer_head_position(hand, facing, height_px)
    angle_rad = HAMMER_GRIP_ANGLE_RAD
    import math
    handle_w = max(4, int(0.012 * float(height_px)))
    draw.line([hand, head], fill=wood["base_color"], width=handle_w)
    ax = facing * math.cos(angle_rad)
    ay = math.sin(angle_rad)
    half = HAMMER_HEAD_HALF_FRAC * float(height_px)
    cx, cy = head[0] - ax * half, head[1] - ay * half
    px, py = -ay, ax
    w = half * 1.6
    corners = [
        (cx + ax * half + px * w, cy + ay * half + py * w),
        (cx + ax * half - px * w, cy + ay * half - py * w),
        (cx - ax * half - px * w, cy - ay * half - py * w),
        (cx - ax * half + px * w, cy - ay * half + py * w),
    ]
    draw.polygon(corners, fill=steel["base_color"],
                 outline=steel["outline"], width=3)
    return head


def _label(img, text):
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, SIZE[0], 44], fill=(0, 0, 0))
    draw.text((16, 8), text, fill=(255, 220, 120), font=_font(24))


def _encode(frames_dir, out_path, pattern="f%03d.png"):
    subprocess.run(
        ["ffmpeg", "-y", "-framerate", str(FPS), "-i",
         str(frames_dir / pattern), "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-crf", "18", str(out_path)],
        check=True, capture_output=True, text=True)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate,"
         "nb_frames,codec_name", "-show_entries",
         "format=duration", "-of", "json", str(out_path)],
        check=True, capture_output=True, text=True)
    return json.loads(probe.stdout)


def main():
    HERE.mkdir(parents=True, exist_ok=True)
    text = (AGENT / "examples/zeus_ep01_fall_of_cronus.studio.md"
            ).read_text(encoding="utf-8")
    doc = parse_studio_script_v1(text)
    loc = next(l for l in doc.locations
               if (l.get("id") if isinstance(l, dict) else l.id)
               == "LOC_DIVINE_FORGE")
    traits = dict(loc) if isinstance(loc, dict) else vars(loc)
    pkg = build_environment(traits, time_of_day="day")
    assert pkg["archetype"] == "FORGE", pkg["archetype"]
    assert pkg["validation"] == [], pkg["validation"]

    measurements = {
        "location": "LOC_DIVINE_FORGE",
        "archetype": pkg["archetype"],
        "n_elements": len(pkg["elements"]),
        "layers": {k: len(v) for k, v in pkg["layers"].items()},
        "element_kinds": sorted({e["kind"] for e in pkg["elements"]}),
        "point_lights": pkg["point_lights"],
        "validation": pkg["validation"],
    }

    # --- Distinctness vs the street archetypes.
    street = build_environment(
        {"features": ["Đường lát đá.", "Cột đèn đường.",
                      "Mặt tiền trát vữa.", "Biển hiệu cửa hàng."],
         "period": "1914"}, time_of_day="day")
    shophouse = build_environment(
        {"features": ["Nhà ống.", "Biển hiệu.", "Mái hiên.",
                      "Vỉa hè."], "period": "2024"},
        time_of_day="day")
    forge_kinds = {e["kind"] for e in pkg["elements"]}
    street_kinds = {e["kind"] for e in street["elements"]}
    shop_kinds = {e["kind"] for e in shophouse["elements"]}
    measurements["distinctness"] = {
        "forge_only_kinds": sorted(forge_kinds - street_kinds
                                   - shop_kinds),
        "street_kinds_absent_from_forge": sorted(
            (street_kinds | shop_kinds) - forge_kinds),
        "shared_kinds": sorted(forge_kinds & (street_kinds
                                              | shop_kinds)),
        "forge_n_kinds": len(forge_kinds),
    }

    # --- Swatch sheet.
    _swatch_sheet(HERE / "material_swatch_sheet.png")

    # --- Stills with sparks.
    still_paths, still_labels = [], []
    measurements["viewpoints"] = {}
    for name, shot_type in (("establishing", "establishing"),
                            ("medium", "medium")):
        cam = viewpoint_for_shot(shot_type, None, (0, 1.5, 0))
        fit = fit_foreground_to_frustum(pkg, cam, size=SIZE)
        kept, culled, _ = frustum_cull(fit, cam, size=SIZE)
        box = _standing_box(cam)
        fg = validate_fg_composition(fit, cam, size=SIZE,
                                     subject_boxes=[box])
        img = render_environment(fit, cam, size=SIZE, spark_frame=9)
        path = HERE / f"forge_{name}_sparks.png"
        img.save(path)
        still_paths.append(str(path))
        still_labels.append(f"Forge {name} + sparks (frame 9)")
        measurements["viewpoints"][name] = {
            "camera_position": [round(v, 3) for v in cam.position],
            "camera_target": [round(v, 3) for v in cam.target],
            "frustum_kept": len(kept), "frustum_culled": len(culled),
            "fg_ok": fg["ok"], "fg_errors": fg["errors"],
            "mean_luminance": round(measure_mean_luminance(img), 2),
        }
        print(f"{name}: fg_ok={fg['ok']} culled={len(culled)}")

    # --- Pulse clip v2: A-shaped record -> bridge -> render.
    cam = viewpoint_for_shot("medium", None, (0, 1.5, 0))
    fit = fit_foreground_to_frustum(pkg, cam, size=SIZE)
    glow_px, glow_py, _, _ = cam.project(PULSE_WORLD_ANCHOR, *SIZE)
    plane_depth = cam.depth_of(PULSE_WORLD_ANCHOR)
    patch_centers = {}
    for patch_name, world, half in PATCHES:
        px, py, _, vis = cam.project(world, *SIZE)
        assert vis, patch_name
        patch_centers[patch_name] = (px, py, half)
    frames_dir = HERE / "pulse2_frames"
    frames_dir.mkdir(exist_ok=True)
    frame_measurements = []
    key_frames = {}
    bridge_sample = None
    for i in range(N_PULSE_FRAMES):
        intensity = _envelope(i)
        record = {
            "prop_id": "PROP_LIGHTNING", "intensity": intensity,
            "color": PULSE_COLOR,
            "radius": PULSE_RADIUS_PX * intensity,
            "source_position": (glow_px, glow_py),
            "state": "GRASPED", "holder": "CHAR_ZEUS",
        }
        world_glow = pixel_glow_to_world_glow(
            record, cam, SIZE, plane_depth)
        if i == 47:
            bridge_sample = {
                "pixel_record": {**record,
                                 "source_position": [glow_px, glow_py]},
                "world_record": {
                    **world_glow,
                    "source_position": list(
                        world_glow["source_position"]),
                    "color": list(world_glow["color"])},
                "plane_depth": plane_depth,
            }
        img = render_environment(fit, cam, size=SIZE,
                                 energy_glow=world_glow,
                                 spark_frame=0)
        img.save(frames_dir / f"f{i:03d}.png")
        entry = {"frame": i, "intensity": round(intensity, 4),
                 "world_radius": round(world_glow["radius"], 4),
                 "mean_luminance": round(
                     measure_mean_luminance(img), 2),
                 "patches": {}}
        for patch_name, (px, py, half) in patch_centers.items():
            entry["patches"][patch_name] = _patch_means(img, px, py,
                                                        half)
        frame_measurements.append(entry)
        if i in (0, 47, 83):
            key_frames[i] = img
        if i % 24 == 0:
            print(f"pulse frame {i}: I={intensity:.2f} "
                  f"r_world={entry['world_radius']:.3f}")

    def _phase_mean(a, b, patch, field):
        vals = [frame_measurements[i]["patches"][patch][field]
                for i in range(a, b)]
        return round(sum(vals) / len(vals), 2)

    phase_summary = {}
    for patch, _, _ in PATCHES:
        phase_summary[patch] = {
            "luminance": {
                "before": _phase_mean(0, 24, patch, "luminance"),
                "peak": _phase_mean(36, 60, patch, "luminance"),
                "after": _phase_mean(72, 84, patch, "luminance")},
            "blue_minus_red": {
                "before": _phase_mean(0, 24, patch,
                                      "blue_minus_red"),
                "peak": _phase_mean(36, 60, patch, "blue_minus_red"),
                "after": _phase_mean(72, 84, patch,
                                     "blue_minus_red")},
        }
        for field in ("luminance", "blue_minus_red"):
            s = phase_summary[patch][field]
            s["peak_minus_before"] = round(s["peak"] - s["before"], 2)
            s["after_minus_before"] = round(s["after"] - s["before"],
                                            2)
    measurements["pulse_clip_v2"] = {
        "frames": N_PULSE_FRAMES, "fps": FPS,
        "duration_s": round(N_PULSE_FRAMES / FPS, 3),
        "camera": "fixed medium viewpoint, no camera movement",
        "record_shape": "Agent A exact producer shape "
                        "(prop_id/state/holder, pixel position, "
                        "intensity-scaled pixel radius)",
        "bridge": bridge_sample,
        "patch_centers_px": {k: [round(v[0], 1), round(v[1], 1)]
                             for k, v in patch_centers.items()},
        "phase_summary": phase_summary,
        "frames_measured": frame_measurements,
    }
    key_paths, key_labels = [], []
    for i, label in ((0, "before (I 0.0)"), (47, "peak (I 1.0)"),
                     (83, "after (I 0.0)")):
        path = HERE / f"forge_pulse2_f{i:03d}.png"
        key_frames[i].save(path)
        key_paths.append(str(path))
        key_labels.append(label)
    contact_sheet(key_paths, key_labels,
                  HERE / "forge_pulse2_contact_sheet.png", cols=3)
    marked = key_frames[47].copy()
    draw = ImageDraw.Draw(marked)
    for patch_name, (px, py, half) in patch_centers.items():
        draw.rectangle([px - half, py - half, px + half, py + half],
                       outline=(255, 255, 0), width=3)
        draw.text((px - half, py - half - 22), patch_name,
                  fill=(255, 255, 0))
    marked.save(HERE / "forge_pulse2_marked.png")
    measurements["pulse_clip_v2"]["ffprobe"] = _encode(
        frames_dir, HERE / "forge_pulse2_clip.mp4")

    # --- Sparks clip: only spark_frame varies.
    spark_dir = HERE / "spark_frames"
    spark_dir.mkdir(exist_ok=True)
    first = None
    activity = []
    for i in range(N_SPARK_FRAMES):
        img = render_environment(fit, cam, size=SIZE,
                                 spark_frame=i)
        img.save(spark_dir / f"f{i:03d}.png")
        if first is None:
            first = img
            activity.append(0)
        else:
            diff = sum(1 for a, b in zip(first.getdata(),
                                         img.getdata()) if a != b)
            activity.append(diff)
        if i % 12 == 0:
            print(f"spark frame {i}: differing px vs f0 = "
                  f"{activity[-1]}")
    # Determinism: re-render frame 9 and compare bytes.
    re9 = render_environment(fit, cam, size=SIZE, spark_frame=9)
    saved9 = Image.open(spark_dir / "f009.png")
    measurements["sparks_clip"] = {
        "frames": N_SPARK_FRAMES, "fps": FPS,
        "duration_s": round(N_SPARK_FRAMES / FPS, 3),
        "differing_px_vs_frame0": activity,
        "determinism_frame9_bytes_equal":
            re9.tobytes() == saved9.convert("RGB").tobytes(),
        "ffprobe": _encode(spark_dir, HERE / "forge_sparks_clip.mp4"),
    }
    contact_sheet(
        [str(spark_dir / f"f{i:03d}.png") for i in (0, 12, 24, 36)],
        ["spark frame 0", "spark frame 12", "spark frame 24",
         "spark frame 36"],
        HERE / "forge_sparks_contact_sheet.png", cols=4)

    # --- Staging composite (a): Cyclops at the anvil.
    base = render_environment(fit, cam, size=SIZE, spark_frame=9)
    comp = base.convert("RGB")
    draw = ImageDraw.Draw(comp, "RGBA")
    cyclops, _gy = _stage_character(
        cam, {"template": "male", "name": "cyclops",
              "body_variant": "massive", "eye_count": 1,
              "hair_style": "short", "moustache_style": "full",
              "hat": "none", "suit": "#5A4632"},
        1.7, -3.2, facing=-1, world_height_m=1.8 * 1.35)
    draw_character_v4(draw, cyclops, expression="neutral",
                      view="profile", hand_grips={"r": "grip"})
    joints = cyclops.joints()
    _draw_hammer_catalog(draw, joints["hand_r"], -1,
                         float(cyclops.H))
    _label(comp, "STAGING COMPOSITE (a): Cyclops at anvil — 2D "
                 "composite, staging scale 1.35x (A's staging, not "
                 "canonical); true integration is the product "
                 "renderer's job")
    comp.save(HERE / "staging_cyclops_anvil.png")

    # --- Staging composite (b): handover + glow.
    cyclops2, _ = _stage_character(
        cam, {"template": "male", "name": "cyclops",
              "body_variant": "massive", "eye_count": 1,
              "hair_style": "short", "moustache_style": "full",
              "hat": "none", "suit": "#5A4632"},
        1.6, -3.0, facing=-1, world_height_m=1.8 * 1.35)
    zeus, _ = _stage_character(
        cam, {"template": "male", "name": "zeus",
              "body_variant": "standard", "eye_count": 2,
              "hair_style": "short", "moustache_style": "none",
              "hat": "none", "suit": "#2E4A6B"},
        -0.5, -2.8, facing=1, world_height_m=1.8)
    jc, jz = cyclops2.joints(), zeus.joints()
    grip = ((jc["hand_r"][0] + jz["hand_l"][0]) / 2.0,
            (jc["hand_r"][1] + jz["hand_l"][1]) / 2.0)
    bolt_len = 180.0
    spec = bolt_shape_spec(bolt_len)
    glow_center = (grip[0] + spec["center"][0],
                   grip[1] + spec["center"][1])
    mid_world = (0.55, 1.2, -2.9)
    depth = cam.depth_of(mid_world)
    glow_world = pixel_glow_to_world_glow(
        {"prop_id": "PROP_LIGHTNING", "intensity": 1.0,
         "color": (120, 180, 255), "radius": 260.0,
         "source_position": glow_center, "state": "GRASPED",
         "holder": "CHAR_ZEUS"},
        cam, SIZE, depth)
    base2 = render_environment(fit, cam, size=SIZE,
                               energy_glow=glow_world,
                               spark_frame=9)
    comp2 = base2.convert("RGB")
    draw2 = ImageDraw.Draw(comp2, "RGBA")
    draw_character_v4(draw2, cyclops2, expression="neutral",
                      view="profile", hand_grips={"r": "grip"})
    draw_character_v4(draw2, zeus, expression="neutral",
                      view="profile", hand_grips={"l": "grip"})
    _draw_bolt_catalog(draw2, grip[0], grip[1], bolt_len)
    _label(comp2, "STAGING COMPOSITE (b): handover + glow — "
                  "environment carries the converted glow; "
                  "characters are NOT glow-tinted (ATLAS wiring "
                  "pending); staging only")
    comp2.save(HERE / "staging_handover_glow.png")
    measurements["staging_composites"] = {
        "cyclops_world_pos": [1.7, 0.0, -3.2],
        "handover_world_pos": {"cyclops": [1.6, 0.0, -3.0],
                               "zeus": [-0.5, 0.0, -2.8]},
        "cyclops_scale_note": "1.35x staging (A's staging value; "
                              "no canonical Cyclops scale declared)",
        "bolt_grip_px": [round(grip[0], 1), round(grip[1], 1)],
        "glow_center_px": [round(glow_center[0], 1),
                           round(glow_center[1], 1)],
        "glow_world_position": [round(v, 3) for v in
                                glow_world["source_position"]],
        "glow_world_radius": round(glow_world["radius"], 3),
        "character_glow_tint": "NOT APPLIED (ATLAS product_renderer "
                               "wiring pending)",
    }
    contact_sheet(still_paths, still_labels,
                  HERE / "forge_stills_contact_sheet.png", cols=2)

    write_json(HERE / "measurements.json", measurements)
    print("phase summary:",
          json.dumps(phase_summary, indent=1))
    print("DONE")


if __name__ == "__main__":
    main()
