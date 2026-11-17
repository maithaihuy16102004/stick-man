"""Test F environment proofs (Subagent B).

Builds the Cyclops forge from the REAL Zeus location traits Mai
supplied (LOC_DIVINE_FORGE via the V1 parser — no invented
traits), renders establishing + medium stills, and renders one
3.5 s / 24 fps clip in which ONLY the synthetic energy_glow
intensity varies (before / ramp-up / hold / ramp-down / after)
through a FIXED camera — the glow response is the only moving
thing, so the measured deltas are attributable to the light.

Synthetic energy_glow record (documented assumption: Agent A
had not delivered the producer when this consumer was written;
the shape is the agreed contract):
    color (120, 180, 255) — cool blue, lightning pulse
    radius 6.0 world units
    source_position (0.6, 1.2, -2.5) — the anvil station, where
    the bolt handover happens (Agent A owns the true per-frame
    source; ATLAS wires it at integration)
    intensity envelope: 0.0 (1.0 s) -> ramp to 1.0 (0.5 s) ->
    hold 1.0 (1.0 s) -> ramp to 0.0 (0.5 s) -> 0.0 (0.5 s)

Measurements: mean RGB + luminance on three world-anchored
patches (anvil top, forge floor pool, anvil floor) per frame,
plus P-S12 composition validation and package facts.

Outputs under acceptance_loop/cinematic_upgrade/testf_b/:
stills, clip MP4, marked frame, contact sheet, measurements.json.
Code-rendered frames only — never AI video.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "agent"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proofs"))

from PIL import Image, ImageDraw  # noqa: E402

from ai_clip_studio.camera_planner import viewpoint_for_shot  # noqa: E402
from ai_clip_studio.environment_v2 import (  # noqa: E402
    build_environment,
    fit_foreground_to_frustum,
    frustum_cull,
    render_environment,
    validate_fg_composition,
)
from ai_clip_studio.lighting import measure_mean_luminance  # noqa: E402
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from proof_common import contact_sheet, write_json  # noqa: E402

HERE = Path(__file__).resolve().parent
AGENT = HERE.parents[2] / "agent"
SIZE = (1920, 1080)
FPS = 24
N_FRAMES = 84  # 3.5 s

PULSE_COLOR = (120, 180, 255)
PULSE_RADIUS = 6.0
PULSE_SOURCE = (0.6, 1.2, -2.5)

# World-anchored measurement patches: (name, world point, half-size px).
PATCHES = [
    ("anvil_top", (0.6, 0.86, -3.2), 30),
    ("floor_forge_pool", (-3.2, 0.0, -3.75), 30),
    ("floor_anvil", (0.6, 0.0, -2.0), 30),
]


def _envelope(frame: int) -> float:
    """Pulse intensity for a frame index (see module docstring)."""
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
    lum = sum(means) / 3
    return {"mean_rgb": [round(v, 2) for v in means],
            "luminance": round(lum, 2),
            "blue_minus_red": round(means[2] - means[0], 2)}


def main():
    HERE.mkdir(parents=True, exist_ok=True)
    text = (AGENT / "examples/zeus_ep01_fall_of_cronus.studio.md").read_text(
        encoding="utf-8")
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
        "energy_glow_contract": {
            "color": list(PULSE_COLOR), "radius": PULSE_RADIUS,
            "source_position": list(PULSE_SOURCE),
            "envelope": ("0.0 frames 0-23, ramp 24-35, hold 1.0 "
                         "frames 36-59, ramp down 60-71, 0.0 "
                         "frames 72-83"),
            "producer_status": ("SYNTHETIC — Agent A had not "
                                "delivered the producer; shape is "
                                "the agreed {intensity, color, "
                                "radius, source_position} contract"),
        },
        "viewpoints": {},
    }

    # --- Stills: establishing + medium, fitted FG, fixed cameras.
    still_paths, still_labels = [], []
    for name, shot_type in (("establishing", "establishing"),
                            ("medium", "medium")):
        cam = viewpoint_for_shot(shot_type, None, (0, 1.5, 0))
        fit = fit_foreground_to_frustum(pkg, cam, size=SIZE)
        kept, culled, _ = frustum_cull(fit, cam, size=SIZE)
        box = _standing_box(cam)
        fg = validate_fg_composition(fit, cam, size=SIZE,
                                     subject_boxes=[box])
        img = render_environment(fit, cam, size=SIZE)
        path = HERE / f"forge_{name}.png"
        img.save(path)
        still_paths.append(str(path))
        still_labels.append(f"Forge {name} (forge light on)")
        measurements["viewpoints"][name] = {
            "camera_position": [round(v, 3) for v in cam.position],
            "camera_target": [round(v, 3) for v in cam.target],
            "frustum_kept": len(kept), "frustum_culled": len(culled),
            "fg_ok": fg["ok"], "fg_errors": fg["errors"],
            "fg_elements": fg["elements"],
            "standing_box": [round(v, 1) for v in box],
            "mean_luminance": round(measure_mean_luminance(img), 2),
        }
        print(f"{name}: fg_ok={fg['ok']} lum="
              f"{measurements['viewpoints'][name]['mean_luminance']}")

    # --- Pulse clip: FIXED medium camera, only intensity varies.
    cam = viewpoint_for_shot("medium", None, (0, 1.5, 0))
    fit = fit_foreground_to_frustum(pkg, cam, size=SIZE)
    patch_centers = {}
    for patch_name, world, half in PATCHES:
        px, py, _, vis = cam.project(world, *SIZE)
        assert vis, f"patch {patch_name} not visible"
        patch_centers[patch_name] = (px, py, half)
    frames_dir = HERE / "pulse_frames"
    frames_dir.mkdir(exist_ok=True)
    frame_measurements = []
    key_frames = {}
    for i in range(N_FRAMES):
        intensity = _envelope(i)
        img = render_environment(
            fit, cam, size=SIZE,
            energy_glow={"intensity": intensity, "color": PULSE_COLOR,
                         "radius": PULSE_RADIUS,
                         "source_position": PULSE_SOURCE})
        img.save(frames_dir / f"f{i:03d}.png")
        entry = {"frame": i, "intensity": round(intensity, 4),
                 "mean_luminance": round(measure_mean_luminance(img), 2),
                 "patches": {}}
        for patch_name, (px, py, half) in patch_centers.items():
            entry["patches"][patch_name] = _patch_means(img, px, py, half)
        frame_measurements.append(entry)
        if i in (0, 47, 83):
            key_frames[i] = img
        if i % 24 == 0:
            print(f"frame {i}: intensity={intensity:.2f} "
                  f"lum={entry['mean_luminance']}")
    measurements["clip"] = {
        "frames": N_FRAMES, "fps": FPS,
        "duration_s": round(N_FRAMES / FPS, 3),
        "camera": "fixed medium viewpoint (0, 1.5, 0 subject), "
                  "no camera movement",
        "patch_centers_px": {k: [round(v[0], 1), round(v[1], 1)]
                             for k, v in patch_centers.items()},
        "frames_measured": frame_measurements,
    }

    # Summary deltas: before (mean of frames 0-23) vs peak
    # (mean of frames 36-59) vs after (mean of frames 72-83).
    def _phase_mean(a, b, patch, field):
        vals = [frame_measurements[i]["patches"][patch][field]
                for i in range(a, b)]
        return round(sum(vals) / len(vals), 2)

    measurements["clip"]["phase_summary"] = {}
    for patch, _, _ in PATCHES:
        before_lum = _phase_mean(0, 24, patch, "luminance")
        peak_lum = _phase_mean(36, 60, patch, "luminance")
        after_lum = _phase_mean(72, 84, patch, "luminance")
        before_br = _phase_mean(0, 24, patch, "blue_minus_red")
        peak_br = _phase_mean(36, 60, patch, "blue_minus_red")
        after_br = _phase_mean(72, 84, patch, "blue_minus_red")
        measurements["clip"]["phase_summary"][patch] = {
            "luminance": {"before": before_lum, "peak": peak_lum,
                          "after": after_lum,
                          "peak_minus_before": round(peak_lum - before_lum, 2),
                          "after_minus_before": round(after_lum - before_lum, 2)},
            "blue_minus_red": {"before": before_br, "peak": peak_br,
                               "after": after_br,
                               "peak_minus_before": round(peak_br - before_br, 2),
                               "after_minus_before": round(after_br - before_br, 2)},
        }

    # Marked peak frame: patch rectangles drawn on frame 47.
    marked = key_frames[47].copy()
    draw = ImageDraw.Draw(marked)
    for patch_name, (px, py, half) in patch_centers.items():
        draw.rectangle([px - half, py - half, px + half, py + half],
                       outline=(255, 255, 0), width=3)
        draw.text((px - half, py - half - 22), patch_name,
                  fill=(255, 255, 0))
    marked_path = HERE / "forge_pulse_marked.png"
    marked.save(marked_path)

    # Key frames + contact sheet.
    key_paths, key_labels = [], []
    for i, label in ((0, "before (intensity 0.0)"),
                     (47, "peak (intensity 1.0)"),
                     (83, "after (intensity 0.0)")):
        path = HERE / f"forge_pulse_f{i:03d}.png"
        key_frames[i].save(path)
        key_paths.append(str(path))
        key_labels.append(label)
    contact_sheet(key_paths, key_labels,
                  HERE / "forge_pulse_contact_sheet.png", cols=3)
    contact_sheet(still_paths, still_labels,
                  HERE / "forge_stills_contact_sheet.png", cols=2)

    # Encode the clip (silent: no audio in this environment proof).
    clip_path = HERE / "forge_pulse_clip.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-framerate", str(FPS), "-i",
         str(frames_dir / "f%03d.png"), "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-crf", "18", str(clip_path)],
        check=True, capture_output=True, text=True)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate,"
         "nb_frames,codec_name", "-show_entries",
         "format=duration", "-of", "json", str(clip_path)],
        check=True, capture_output=True, text=True)
    measurements["clip"]["ffprobe"] = json.loads(probe.stdout)
    write_json(HERE / "measurements.json", measurements)
    print("clip:", clip_path)
    print("phase summary:",
          json.dumps(measurements["clip"]["phase_summary"], indent=1))
    print("DONE")


def _standing_box(cam, width=1920, height=1080, x=0.6, z=-3.2):
    pts = [cam.project((cx, cy, z), width, height)[:2]
           for cx in (x - 0.4, x + 0.4) for cy in (0.0, 1.8)]
    return (min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts))


if __name__ == "__main__":
    main()
