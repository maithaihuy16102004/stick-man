"""B2 isolation proofs (Semantic Engine Upgrade §6 + redirect §3).

1. Material swatch sheet, REGENERATED with a fixed label layout
   (the proof_b2.py sheet's single-line labels overlapped between
   columns; this version uses three short lines per swatch).
2. Scene sequence through ONE shared ScopedState, real script
   traits: Munich street (dry, trait Overcast) -> Ypres trench
   (SCENE rain) -> Munich again under a new scene id (must be
   byte-identical to the first Munich render) -> forge (glow) ->
   Olympus (no forge light, no glow, no rain).
3. Integrated STAGING previews: Munich + figure (dry), trench +
   figure (rain). 2D composites, labeled as staging.
4. Sequence clip: 4 hard-cut 1 s segments (96 frames, 24 fps):
   Munich / trench rain / forge sparks / Olympus. Per-segment
   motion measured (rain + sparks move; dry scenes static).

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
from ai_clip_studio.environment_v2 import (  # noqa: E402
    ScopedState,
    build_environment_scoped,
    render_environment,
)
from ai_clip_studio.lighting import (  # noqa: E402
    MATERIAL_CATALOG,
    get_material,
    measure_mean_luminance,
    pixel_glow_to_world_glow,
)
from ai_clip_studio.renderer25d.camera import PerspectiveCamera  # noqa: E402
from ai_clip_studio.semantic_contracts import StateScope  # noqa: E402
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from proof_common import contact_sheet, write_json  # noqa: E402

HERE = Path(__file__).resolve().parent
AGENT = HERE.parents[2] / "agent"
SIZE = (1920, 1080)
FPS = 24

CAM = PerspectiveCamera(position=(0.0, 2.3, 4.8), target=(0.0, 1.5, 0.0),
                        fov_deg=50.0, aspect=SIZE[0] / SIZE[1])


def _font(size=28):
    try:
        return ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _location_traits(script, location_id):
    text = (AGENT / "examples" / script).read_text(encoding="utf-8")
    doc = parse_studio_script_v1(text)
    for loc in doc.locations:
        data = dict(loc) if isinstance(loc, dict) else vars(loc)
        if data.get("id") == location_id:
            return data
    raise AssertionError(location_id)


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


def _diff_px(a, b):
    return sum(1 for x, y in zip(a.getdata(), b.getdata()) if x != y)


def _swatch_sheet():
    """Fixed-layout swatch sheet: 4 columns, 3 short label lines."""
    cols, rows = 4, 2
    margin, gap = 40, 24
    cell_w = (SIZE[0] - 2 * margin - (cols - 1) * gap) // cols
    cell_h = 460
    sheet = Image.new("RGB", (SIZE[0], 2 * cell_h + 120), (16, 24, 32))
    draw = ImageDraw.Draw(sheet)
    names = sorted(MATERIAL_CATALOG)
    for idx, name in enumerate(names):
        entry = get_material(name)
        col, row = idx % cols, idx // cols
        x0 = margin + col * (cell_w + gap)
        y0 = 40 + row * (cell_h + 40)
        x1, y1 = x0 + cell_w, y0 + 300
        if entry["emissive_intensity"] > 0:
            cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            draw.ellipse([cx - 190, cy - 190, cx + 190, cy + 190],
                         fill=(60, 48, 20))
            draw.ellipse([cx - 120, cy - 120, cx + 120, cy + 120],
                         fill=(80, 64, 26))
        draw.rectangle([x0, y0, x1, y1],
                       fill=entry["base_color"],
                       outline=entry["outline"], width=6)
        draw.text((x0, y1 + 16), name, fill=(255, 255, 255),
                  font=_font(30))
        draw.text((x0, y1 + 56), f"base {entry['base_color']}",
                  fill=(180, 190, 200), font=_font(22))
        draw.text((x0, y1 + 86),
                  f"emissive {entry['emissive_color']} "
                  f"I={entry['emissive_intensity']} "
                  f"r={entry['emissive_radius']}",
                  fill=(180, 190, 200), font=_font(22))
    sheet.save(HERE / "material_swatch_sheet.png")
    return names


def _stage_character(world_x, world_z, facing, data, height_m):
    gx, ground_y, _, _ = CAM.project((world_x, 0.0, world_z), *SIZE)
    h_px = int(round(CAM.project_size(height_m, (world_x, 0.0, world_z),
                                      SIZE[1])))
    char = make_character_from_data(dict(data, height=h_px))
    P.standing(char, gx, ground_y, facing=facing)
    return char


def main():
    HERE.mkdir(parents=True, exist_ok=True)
    measurements = {"swatch_entries": _swatch_sheet()}

    store = ScopedState()
    store.begin_project("HITLER_EP01_MUNICH_1914")

    # --- SC01: Munich street, store silent -> trait Overcast, dry.
    store.begin_scene("SC01")
    munich_traits = _location_traits(
        "hitler_ep01_munich_1914.studio.md", "LOC_MUNICH_STREET")
    munich = build_environment_scoped(store, munich_traits)
    assert munich["archetype"] == "EUROPEAN_STREET_1900"
    munich_img = render_environment(munich, CAM, size=SIZE,
                                    scoped_state=store, rain_frame=9)
    munich_img.save(HERE / "isolation_munich_dry.png")

    # --- SC06: Ypres trench, SCENE rain.
    store.begin_scene("SC06")
    store.set(StateScope.SCENE, "weather", "Cold rain")
    trench_traits = _location_traits(
        "hitler_ep01_munich_1914.studio.md", "LOC_YPRES_TRENCH")
    trench = build_environment_scoped(store, trench_traits)
    assert trench["archetype"] == "TRENCH"
    trench_dry = render_environment(trench, CAM, size=SIZE)
    trench_img = render_environment(trench, CAM, size=SIZE,
                                    scoped_state=store, rain_frame=9)
    trench_img.save(HERE / "isolation_trench_rain.png")
    rain_px = _diff_px(trench_dry, trench_img)

    # --- SC07: Munich again, new scene id, store silent. The leak
    # regression at render level: byte-identical to SC01.
    store.begin_scene("SC07")
    munich2 = build_environment_scoped(store, munich_traits)
    munich2_img = render_environment(munich2, CAM, size=SIZE,
                                     scoped_state=store, rain_frame=9)
    munich2_img.save(HERE / "isolation_munich_again.png")
    munich_identical = (munich2_img.tobytes() == munich_img.tobytes())
    assert munich_identical, "rain leaked into the second Munich render"

    # --- Zeus project: forge with bolt glow, then Olympus.
    store.begin_project("ZEUS_EP01_FALL_OF_CRONUS")
    store.begin_scene("SC08")
    forge_traits = _location_traits(
        "zeus_ep01_fall_of_cronus.studio.md", "LOC_DIVINE_FORGE")
    forge = build_environment_scoped(store, forge_traits)
    assert forge["archetype"] == "FORGE"
    anchor = (0.6, 1.2, -2.5)
    ax, ay, _, _ = CAM.project(anchor, *SIZE)
    glow_world = pixel_glow_to_world_glow(
        {"prop_id": "PROP_LIGHTNING", "intensity": 1.0,
         "color": (120, 180, 255), "radius": 260.0,
         "source_position": (ax, ay), "state": "GRASPED",
         "holder": "CHAR_ZEUS"},
        CAM, SIZE, CAM.depth_of(anchor))
    forge_img = render_environment(forge, CAM, size=SIZE,
                                   energy_glow=glow_world,
                                   spark_frame=9, scoped_state=store,
                                   rain_frame=9)
    forge_img.save(HERE / "isolation_forge_glow.png")
    forge_noglow = render_environment(forge, CAM, size=SIZE,
                                      spark_frame=9)
    glow_px = _diff_px(forge_noglow, forge_img)

    store.begin_scene("SC09")
    olympus_traits = _location_traits(
        "zeus_ep01_fall_of_cronus.studio.md", "LOC_OLYMPUS")
    olympus = build_environment_scoped(store, olympus_traits)
    assert olympus["archetype"] == "GREEK_PALACE"
    olympus_img = render_environment(olympus, CAM, size=SIZE,
                                     scoped_state=store, rain_frame=9)
    olympus_img.save(HERE / "isolation_olympus.png")

    measurements["scenes"] = {
        "SC01_munich": {
            "archetype": munich["archetype"],
            "mood": munich["light"]["mood"],
            "point_lights": [p["id"] for p in munich["point_lights"]],
            "scoped_resolution": munich["provenance"]
            ["scoped_resolution"],
            "mean_luminance": round(
                measure_mean_luminance(munich_img), 2)},
        "SC06_trench": {
            "archetype": trench["archetype"],
            "mood": trench["light"]["mood"],
            "point_lights": [p["id"] for p in trench["point_lights"]],
            "scoped_resolution": trench["provenance"]
            ["scoped_resolution"],
            "rain_streak_pixels_vs_dry": rain_px,
            "mean_luminance": round(
                measure_mean_luminance(trench_img), 2)},
        "SC07_munich_again": {
            "byte_identical_to_SC01": munich_identical,
            "scoped_resolution": munich2["provenance"]
            ["scoped_resolution"]},
        "SC08_forge": {
            "archetype": forge["archetype"],
            "point_lights": [p["id"] for p in forge["point_lights"]],
            "glow_pixels_vs_noglow": glow_px,
            "mean_luminance": round(
                measure_mean_luminance(forge_img), 2)},
        "SC09_olympus": {
            "archetype": olympus["archetype"],
            "point_lights": [p["id"] for p in olympus["point_lights"]],
            "mean_luminance": round(
                measure_mean_luminance(olympus_img), 2)},
    }
    measurements["store_snapshot"] = store.snapshot()

    # --- Integrated STAGING previews (2D composites, labeled).
    # Re-position the store on Munich first: the staging renders
    # must run under the scene they depict.
    store.begin_project("HITLER_EP01_MUNICH_1914")
    store.begin_scene("SC01")
    munich = build_environment_scoped(store, munich_traits)
    base = render_environment(munich, CAM, size=SIZE,
                              scoped_state=store, rain_frame=9)
    comp = base.convert("RGB")
    draw = ImageDraw.Draw(comp, "RGBA")
    hitler = _stage_character(
        0.8, -2.6, -1,
        {"template": "male", "name": "hitler",
         "body_variant": "standard", "eye_count": 2,
         "hair_style": "short", "moustache_style": "full",
         "hat": "none", "suit": "#3A3F45"}, 1.8)
    draw_character_v4(draw, hitler, expression="neutral",
                      view="profile")
    _label(comp, "STAGING: Munich street, dry (Overcast, no rain "
                 "streaks) — 2D composite, staging only")
    comp.save(HERE / "isolation_staging_munich.png")

    store.begin_scene("SC06")
    store.set(StateScope.SCENE, "weather", "Cold rain")
    trench = build_environment_scoped(store, trench_traits)
    base2 = render_environment(trench, CAM, size=SIZE,
                               scoped_state=store, rain_frame=9)
    comp2 = base2.convert("RGB")
    draw2 = ImageDraw.Draw(comp2, "RGBA")
    soldier = _stage_character(
        0.8, -2.6, -1,
        {"template": "male", "name": "soldier",
         "body_variant": "standard", "eye_count": 2,
         "hair_style": "short", "moustache_style": "none",
         "hat": "none", "suit": "#4A5240"}, 1.8)
    draw_character_v4(draw2, soldier, expression="neutral",
                      view="profile")
    _label(comp2, "STAGING: Ypres trench, rain (SCENE weather) — "
                  "2D composite, staging only")
    comp2.save(HERE / "isolation_staging_trench.png")

    # --- Sequence clip: 4 hard-cut 1 s segments.
    store.begin_project("HITLER_EP01_MUNICH_1914")
    store.begin_scene("SC01")
    munich = build_environment_scoped(store, munich_traits)
    store.begin_scene("SC06")
    store.set(StateScope.SCENE, "weather", "Cold rain")
    trench = build_environment_scoped(store, trench_traits)
    store.begin_project("ZEUS_EP01_FALL_OF_CRONUS")
    store.begin_scene("SC08")
    forge = build_environment_scoped(store, forge_traits)
    store.begin_scene("SC09")
    olympus = build_environment_scoped(store, olympus_traits)

    frames_dir = HERE / "isolation_seq_frames"
    frames_dir.mkdir(exist_ok=True)
    segments = []
    # Rebuild per-segment stores so each segment renders under its
    # own scene position (the store is single-position by design).
    seg_specs = [
        ("munich_dry", "HITLER_EP01_MUNICH_1914", "SC01", munich,
         None, 0),
        ("trench_rain", "HITLER_EP01_MUNICH_1914", "SC06", trench,
         "Cold rain", 0),
        ("forge_sparks", "ZEUS_EP01_FALL_OF_CRONUS", "SC08", forge,
         None, 1),
        ("olympus", "ZEUS_EP01_FALL_OF_CRONUS", "SC09", olympus,
         None, 0),
    ]
    frame_no = 0
    for name, project, scene, pkg, weather, sparks in seg_specs:
        seg_store = ScopedState()
        seg_store.begin_project(project)
        seg_store.begin_scene(scene)
        if weather is not None:
            seg_store.set(StateScope.SCENE, "weather", weather)
        seg_first = None
        seg_diffs = []
        for i in range(24):
            img = render_environment(
                pkg, CAM, size=SIZE, scoped_state=seg_store,
                rain_frame=i, spark_frame=i if sparks else 0)
            img.save(frames_dir / f"f{frame_no:03d}.png")
            if seg_first is None:
                seg_first = img
            else:
                seg_diffs.append(_diff_px(seg_first, img))
            frame_no += 1
        segments.append({"name": name, "frames": 24,
                         "max_diff_px_vs_first": max(seg_diffs),
                         "mean_diff_px_vs_first": round(
                             sum(seg_diffs) / len(seg_diffs), 1)})
    measurements["sequence_clip"] = {
        "frames": frame_no, "fps": FPS, "duration_s": frame_no / FPS,
        "cuts": "hard cuts at frames 24/48/72 (no crossfade)",
        "segments": segments,
        "ffprobe": _encode(frames_dir, HERE / "isolation_sequence.mp4"),
    }

    contact_sheet(
        [str(HERE / "isolation_munich_dry.png"),
         str(HERE / "isolation_trench_rain.png"),
         str(HERE / "isolation_forge_glow.png"),
         str(HERE / "isolation_olympus.png")],
        ["SC01 Munich dry (Overcast)", "SC06 trench rain (SCENE)",
         "SC08 forge + bolt glow", "SC09 Olympus (no forge light)"],
        HERE / "isolation_contact_sheet.png", cols=2)
    write_json(HERE / "isolation_measurements.json", measurements)
    print(json.dumps(measurements, indent=1, default=str))


if __name__ == "__main__":
    main()
