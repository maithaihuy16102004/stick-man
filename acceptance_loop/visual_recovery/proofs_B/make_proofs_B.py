"""Visual proofs for Subagent B (Environment V2 / map / lighting / camera).

Generates every frame + measurement under
acceptance_loop/visual_recovery/proofs_B/. Read-only with respect to
the pipeline: it calls build_scene (legacy keyword path) and the new
modules directly, and never runs a full pipeline render or touches
the :8788 server. Run from ~/workspace/video-16x9-v2:

    python3 ../acceptance_loop/visual_recovery/proofs_B/make_proofs_B.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.abspath("."))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

OUT = os.path.join(os.path.expanduser("~"), "workspace",
                   "acceptance_loop", "visual_recovery", "proofs_B")
os.makedirs(OUT, exist_ok=True)

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except (OSError, IOError):
        return ImageFont.load_default()


def _label_sheet(top_img, bottom_img, top_text, bottom_text, out_path):
    w = max(top_img.size[0], bottom_img.size[0])
    bar = 56
    sheet = Image.new("RGB", (w, top_img.size[1] + bottom_img.size[1]
                              + bar * 2), (20, 20, 20))
    draw = ImageDraw.Draw(sheet)
    font = _font(30)
    draw.text((16, 12), top_text, font=font, fill=(255, 210, 0))
    sheet.paste(top_img, (0, bar))
    draw.text((16, bar + top_img.size[1] + 12), bottom_text, font=font,
              fill=(255, 210, 0))
    sheet.paste(bottom_img, (0, bar * 2 + top_img.size[1]))
    sheet.save(out_path)
    return out_path


def main():
    from ai_clip_studio.camera_planner import (
        frame_mad, head_width_stability, plan_coverage, sky_band_mad,
        viewpoint_for_shot,
    )
    from ai_clip_studio.environment_v2 import (
        build_environment, render_environment,
    )
    from ai_clip_studio.lighting import (
        check_day_brightness, measure_mean_luminance, rig_for,
        shadow_ellipse_spec, sky_band_luminance,
    )
    from ai_clip_studio.map_renderer import (
        MissingHistoricalMapData, render_map,
    )
    from ai_clip_studio.renderer25d.camera import PerspectiveCamera
    from ai_clip_studio.renderer25d.lighting import DirectionalLight
    from ai_clip_studio.renderer25d.render import render_frame
    from ai_clip_studio.renderer25d.scene import Scene25D

    measurements = {}
    cam = PerspectiveCamera(position=(0.0, 2.0, 4.8),
                            target=(0.0, 1.2, 0.0), fov_deg=46.0,
                            aspect=16 / 9)

    with open("jobs/req_c4f037b79499/scene_package.json",
              encoding="utf-8") as fh:
        package = json.load(fh)
    trait_locations = {
        loc["location_id"]: loc
        for loc in package["trait_blocks"]["locations"]
    }
    sc01_traits = trait_locations["LOC_MUNICH_STREET"]
    trench_traits = trait_locations["LOC_YPRES_TRENCH"]

    # -- (a) BEFORE: legacy generic street -------------------------------
    from ai_clip_studio import product_renderer
    boxes, sky_top, sky_bottom, rainy, ground = (
        product_renderer.build_scene_ex(
            "street", "Munich, Bavaria, Đức", "warm", "day"))
    scene = Scene25D(boxes=list(boxes), camera=cam, sky_top=sky_top,
                     sky_bottom=sky_bottom, ground_color=ground)
    before = render_frame(scene, width=960, height=540)
    before.save(os.path.join(OUT, "before_street.png"))

    # -- (a) AFTER: Environment V2 from the same trait block ------------
    pkg = build_environment(sc01_traits, period="1914", time_of_day="day")
    after = render_environment(pkg, cam, size=(960, 540))
    after.save(os.path.join(OUT, "after_street.png"))
    _label_sheet(before, after,
                 "TRƯỚC — generic boxes (legacy keyword path)",
                 "SAU — Environment V2 (facades + roofs + windows)",
                 os.path.join(OUT, "sheet_street_before_after.png"))
    measurements["street"] = {
        "archetype": pkg["archetype"], "elements": len(pkg["elements"]),
        "validation_errors": pkg["validation"],
        "period_errors": pkg["period_errors"],
        "before_luminance": round(measure_mean_luminance(before), 2),
        "after_luminance": round(measure_mean_luminance(after), 2),
        "after_sky_band": round(sky_band_luminance(after), 2),
        "after_day_check": check_day_brightness(after),
    }

    # -- (b) Generalization: Greek palace + trench -----------------------
    palace_traits = {"features": ["Cung điện Hy Lạp.",
                                  "Cột đá cẩm thạch.", "Đầu hồi.",
                                  "Đền thờ.", "Sân trong lát đá."],
                     "period": "Ancient Greece"}
    palace_pkg = build_environment(palace_traits,
                                   period="Ancient Greece",
                                   time_of_day="day")
    # The palace is an establishing subject: wide eye-level pose so
    # the colonnade + pediment read whole (the default medium camera
    # crops the pediment — a framing fact, not an engine defect).
    palace_cam = viewpoint_for_shot("establishing", None,
                                    subject_pos=(0.0, 1.2, 0.0))
    palace = render_environment(palace_pkg, palace_cam, size=(960, 540))
    palace.save(os.path.join(OUT, "palace.png"))
    trench_pkg = build_environment(trench_traits, period="Late 1914",
                                   time_of_day="night")
    trench = render_environment(trench_pkg, cam, size=(960, 540))
    trench.save(os.path.join(OUT, "trench.png"))
    measurements["palace"] = {
        "archetype": palace_pkg["archetype"],
        "elements": len(palace_pkg["elements"]),
        "validation_errors": palace_pkg["validation"],
        "luminance": round(measure_mean_luminance(palace), 2)}
    measurements["trench"] = {
        "archetype": trench_pkg["archetype"],
        "elements": len(trench_pkg["elements"]),
        "validation_errors": trench_pkg["validation"],
        "period_errors": trench_pkg["period_errors"],
        "luminance": round(measure_mean_luminance(trench), 2)}

    # -- (c) Map: modern mode + route strip + historical failure --------
    framing = {"lon_min": -12, "lon_max": 45,
               "lat_min": 34, "lat_max": 72}
    highlights = [
        {"region": "Germany", "color": (232, 180, 90)},
        {"region": "France", "color": (150, 180, 220)},
        {"region": "Austria", "color": (200, 160, 140)},
        {"region": "Russia", "color": (170, 190, 170)},
        {"region": "United Kingdom", "color": (190, 170, 200)},
        {"region": "Belgium", "color": (220, 200, 120)},
        {"region": "Serbia", "color": (200, 140, 120)},
    ]
    labels = [{"text": "Đức", "region": "Germany"},
              {"text": "Pháp", "region": "France"},
              {"text": "Áo", "region": "Austria"},
              {"text": "Nga", "region": "Russia"},
              {"text": "Anh", "region": "United Kingdom"},
              {"text": "Bỉ", "region": "Belgium"},
              {"text": "Serbia", "region": "Serbia"}]
    route_pts = [[11.58, 48.14], [2.88, 50.85]]  # Munich -> Ypres
    strip = []
    for t in (0.0, 0.5, 1.0):
        img, rep = render_map({
            "mode": "modern", "size": (960, 540), "framing": framing,
            "highlight": highlights, "labels": labels,
            "route": {"points": route_pts, "progress_t": t}})
        strip.append(img)
        if t == 0.5:
            img.save(os.path.join(OUT, "map_modern_route.png"))
            measurements["map"] = {
                "mode": rep["mode"],
                "regions_count": rep["regions_count"],
                "labels_drawn": rep["labels_drawn"],
                "boundary_note": rep["boundary_note"],
                "dataset": rep["dataset"],
                "route": rep["route"],
                "rectangular_cards": rep["rectangular_cards"]}
    strip_img = Image.new("RGB", (960, 540 * 3 + 112), (20, 20, 20))
    draw = ImageDraw.Draw(strip_img)
    font = _font(28)
    for i, (t, img) in enumerate(zip((0.0, 0.5, 1.0), strip)):
        y = i * (540 + 56)
        draw.text((16, y + 12), f"Route progress t={t}",
                  font=font, fill=(255, 210, 0))
        strip_img.paste(img, (0, y + 56))
    strip_img.save(os.path.join(OUT, "map_route_strip.png"))
    try:
        render_map({"mode": "historical", "year": 1914})
        failure_text = "NO ERROR (unexpected)"
    except MissingHistoricalMapData as exc:
        failure_text = str(exc)
    with open(os.path.join(OUT, "map_historical_failure.txt"),
              "w", encoding="utf-8") as fh:
        fh.write("Historical mode without a verified dataset fails "
                 "loudly, as designed:\n\n" + failure_text + "\n")

    # -- (d) Lighting: shadow-cap specs ----------------------------------
    # Footprint sizes are real element sizes; half-width/depth in px
    # come from the camera projection, exactly as render_environment
    # measures them. The wall row proves the depth cap: without it
    # the single-radius geometry makes a giant radial blob.
    light = DirectionalLight((0.35, -1.0, -0.3), 1.0)
    shadow_rows = []
    for name, size_x, size_z in (
            ("small crate", 0.6, 0.6),
            ("facade wall", 3.2, 0.8),
            ("palace back wall", 10.6, 0.6)):
        _, _, pscale, _ = cam.project((0.0, 0.0, -5.0), 1920, 1080)
        spec = shadow_ellipse_spec(
            (0.0, 0.0, -5.0), 0.0, max(size_x, size_z) * 0.55, light,
            cam, (1920, 1080),
            footprint_half_width_px=size_x / 2 * pscale,
            footprint_half_depth_px=size_z / 2 * pscale)
        shadow_rows.append({"object": name, "size": [size_x, size_z],
                            "spec": spec})
    measurements["shadow_cap"] = shadow_rows
    measurements["shadow_contract"] = {
        "width_ratio_max": 1.3, "height_ratio": 0.31,
        "alpha_max": 0.55,
        "old_defect": "product_renderer shadow_tile: fixed 320x48 px "
                      "for every box + full-frame blur (ATLAS wiring "
                      "target, not fixed by this module alone)"}

    # -- (e) Camera: accounting for the real 17 directives ---------------
    directives = package["shot_directives"]
    staging = {"character_positions": {"Adolf Hitler": (-0.8, 0.0, 0.0),
                                       "Soldier": (0.8, 0.0, 0.0)}}
    coverage = plan_coverage(directives, scene=staging)
    with open(os.path.join(OUT, "camera_accounting.json"),
              "w", encoding="utf-8") as fh:
        json.dump(coverage, fh, ensure_ascii=False, indent=2,
                  default=str)
    lines = ["# Camera accounting — 17 shot directives (Ep1 v2)",
             "",
             "Staging for OTS/SRS: Hitler x=-0.8, soldier x=+0.8 "
             "(proof staging, documented — directives carry no "
             "positions). Frame ranges are filled by ATLAS at render.",
             "",
             "| shot_id | type | angle | azimuth | elev | radius | "
             "move requested -> executed | notes |",
             "|---|---|---|---|---|---|---|---|"]
    for entry in coverage["entries"]:
        pose = entry["pose"]
        move = entry["movement_decision"]
        notes = "; ".join(entry["continuity_notes"] + entry["errors"])
        lines.append(
            f"| {entry['shot_id']} | {entry['shot_type_resolved']} | "
            f"{pose['angle']} | {pose['azimuth_deg']} | "
            f"{pose['elevation_deg']} | {pose['radius']} | "
            f"{move['requested']} -> {move['executed']} | {notes} |")
    lines += ["",
              f"Accounting: {coverage['accounting']}"]
    with open(os.path.join(OUT, "camera_accounting.md"),
              "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")

    # Viewpoint proof pairs: same environment, different poses.
    # "establishing" uses the resolved default (eye-level, wide
    # radius — the R3 rule); "establishing_high" shows what the
    # explicit high_angle directive actually produces (ground-heavy,
    # a directive/planner concern, recorded honestly).
    poses = {}
    for label, directive in (
            ("establishing", {"shot_id": "P1",
                              "shot_type": "establishing",
                              "camera_angle": None}),
            ("establishing_high", {"shot_id": "P1b",
                                   "shot_type": "establishing",
                                   "camera_angle": "high_angle"}),
            ("medium", {"shot_id": "P2", "shot_type": "medium",
                        "camera_angle": "eye_level"}),
            ("ots", {"shot_id": "P3",
                     "shot_type": "over_the_shoulder",
                     "camera_angle": "over_shoulder",
                     "subject": "Adolf Hitler"})):
        camera = viewpoint_for_shot(
            directive["shot_type"], directive["camera_angle"],
            subject_pos=(0.0, 1.2, 0.0), counterpart_x=0.8,
            srs_side=0)
        poses[label] = camera
        img = render_environment(pkg, camera, size=(960, 540))
        img.save(os.path.join(OUT, f"viewpoint_{label}.png"))
    cut_mads = {}
    labels_list = list(poses)
    for i in range(len(labels_list)):
        for j in range(i + 1, len(labels_list)):
            a = Image.open(os.path.join(
                OUT, f"viewpoint_{labels_list[i]}.png"))
            b = Image.open(os.path.join(
                OUT, f"viewpoint_{labels_list[j]}.png"))
            cut_mads[f"{labels_list[i]}_vs_{labels_list[j]}"] = round(
                frame_mad(a, b), 2)
    measurements["viewpoint_cut_mad"] = cut_mads

    # Within-shot: same pose, marker moved -> sky band ~0, lower moves.
    pkg_moved = json.loads(json.dumps(pkg, default=list))
    marker_a = {"id": "marker", "kind": "crate", "layer": "MG",
                "geometry": "box", "center": (-1.5, 0.3, -1.0),
                "size": (0.6, 0.6, 0.6), "color": (200, 40, 40),
                "material": "wood", "attachment": None, "label": "",
                "extra": {}}
    marker_b = dict(marker_a, center=(1.5, 0.3, -1.0))
    pkg_a = dict(pkg, elements=list(pkg["elements"]) + [marker_a])
    pkg_b = dict(pkg, elements=list(pkg["elements"]) + [marker_b])
    med_cam = poses["medium"]
    frame_a = render_environment(pkg_a, med_cam, size=(960, 540))
    frame_b = render_environment(pkg_b, med_cam, size=(960, 540))
    frame_a.save(os.path.join(OUT, "within_shot_a.png"))
    frame_b.save(os.path.join(OUT, "within_shot_b.png"))
    measurements["within_shot"] = {
        "sky_band_mad": round(sky_band_mad(frame_a, frame_b), 3),
        "lower_frame_mad": round(
            frame_mad(frame_a, frame_b, region=(0, 150, 960, 540)), 2),
        "full_frame_mad": round(frame_mad(frame_a, frame_b), 2)}

    # Head-width stability across non-establishing poses.
    head_size = 0.34 * 1.7  # head_ratio x character height, world units
    widths = []
    for entry in coverage["entries"]:
        if entry["shot_type_resolved"] == "establishing":
            continue
        camera = viewpoint_for_shot(
            entry["shot_type_resolved"],
            entry["directive"]["camera_angle"],
            subject_pos=(0.0, 1.2, 0.0), counterpart_x=0.8,
            srs_side=0)
        w_px = camera.project_size(head_size, (0.0, 1.2, 0.0), 1080)
        widths.append((0.0, w_px))
    measurements["head_width_stability"] = head_width_stability(widths)

    with open(os.path.join(OUT, "measurements.json"),
              "w", encoding="utf-8") as fh:
        json.dump(measurements, fh, ensure_ascii=False, indent=2,
                  default=str)
    print("proofs written to", OUT)
    print(json.dumps(measurements, ensure_ascii=False, indent=2,
                     default=str)[:2000])


if __name__ == "__main__":
    main()
