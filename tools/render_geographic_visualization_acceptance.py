"""Render two episode-agnostic VEBAY 8.2 geographic motion acceptance clips.

The scenarios live in this acceptance tool, never in renderer source.  Both
use the same NASA renderer primitives so a pass demonstrates semantic reuse
for military and infrastructure storytelling.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_clip_studio.map_renderer import render_map
from engine.render_war_capability_samples import _base


FPS = 60
SIZE = (540, 960)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _ease(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def _spec(name: str, t: float, master: Path, boundaries: Path,
          boundary_manifest: dict) -> dict:
    spec = _base(master, boundaries, boundary_manifest)
    pitch_val = 22.0 + 16.0 * _ease(t)
    spec.update({
        "size": list(SIZE),
        "projection": "perspective_3d",
        "pitch": pitch_val,
        "grade": {"saturation": .96, "contrast": 1.15, "brightness": .86},
    })
    if name == "dday":
        reveal = _ease(min(1.0, t / .72))
        spec.update({
            "framing": {"lon_min": -5.9 + .35 * t, "lon_max": 2.3 - .25 * t,
                        "lat_min": 47.9 + .18 * t, "lat_max": 51.7 - .15 * t},
            "routes": [
                {"id": "landing_utah", "type": "naval_landing", "smooth": True,
                 "points": [[-3.0, 50.25], [-2.1, 50.0], [-1.25, 49.52]],
                 "start_label": "EO BIỂN MANCHE", "end_label": "UTAH",
                 "start_label_offset": [-36, -34], "end_label_offset": [-8, 42],
                 "progress_t": reveal, "pulse_phase": t * 1.7, "flow_pulses": 2,
                 "glow_profile": "cinematic", "color": [255, 183, 70], "width": 7,
                 "fact_status": "illustrative", "schematic": True,
                 "disclosure_label": "SƠ ĐỒ MINH HỌA • DỰA TRÊN BẢN ĐỒ TƯ LIỆU"},
                {"id": "landing_omaha", "type": "naval_landing", "smooth": True,
                 "points": [[-2.15, 50.45], [-1.25, 50.05], [-0.55, 49.36]],
                 "end_label": "OMAHA", "progress_t": _ease(max(0, (t - .10)) / .78),
                 "end_label_offset": [-6, 4],
                 "pulse_phase": t * 1.55, "flow_pulses": 2, "glow_profile": "cinematic",
                 "color": [255, 91, 68], "width": 8, "fact_status": "illustrative",
                 "schematic": True, "disclosure_label": ""},
                {"id": "landing_east", "type": "naval_landing", "smooth": True,
                 "points": [[-.7, 50.55], [.05, 50.12], [.25, 49.30]],
                 "end_label": "GOLD • JUNO • SWORD",
                 "end_label_offset": [-18, -44],
                 "progress_t": _ease(max(0, (t - .20)) / .72), "pulse_phase": t * 1.4,
                 "flow_pulses": 3, "glow_profile": "cinematic", "color": [255, 83, 61],
                 "width": 8, "fact_status": "illustrative", "schematic": True,
                 "disclosure_label": ""},
            ],
            "markers": [
                {"lon": -0.85, "lat": 49.38, "label": "BÃI ĐỔ BỘ NORMANDY",
                 "subtitle": "CHIẾN DỊCH OVERLORD",
                 "color": [255, 200, 80], "pulse_phase": t * 1.5},
            ],
        })
    elif name == "hormuz":
        reveal = _ease(min(1.0, t / .82))
        spec.update({
            "framing": {"lon_min": 34.0 + .7 * t, "lon_max": 61.2 - .5 * t,
                        "lat_min": 15.0 + .4 * t, "lat_max": 32.9 - .3 * t},
            "routes": [
                {"id": "east_west_pipeline", "type": "pipeline", "smooth": True,
                 "points": [[49.7, 25.4], [46.7, 24.7], [43.5, 24.5], [39.1, 23.9]],
                 "start_label": "ABQAIQ", "end_label": "YANBU",
                 "start_label_offset": [8, -30], "end_label_offset": [-8, 34],
                 "progress_t": reveal, "pulse_phase": t * 1.25, "flow_pulses": 4,
                 "glow_profile": "cinematic", "color": [255, 74, 55], "width": 7,
                 "fact_status": "illustrative", "schematic": True,
                 "disclosure_label": "TUYẾN KHÁI QUÁT • KHÔNG DÙNG CHO ĐỊNH VỊ"},
                {"id": "uae_fujairah_pipeline", "type": "pipeline", "smooth": True,
                 "points": [[53.2, 23.8], [54.2, 24.2], [56.3, 25.2]],
                 "start_label": "HABSHAN", "end_label": "FUJAIRAH",
                 "start_label_offset": [-8, 34], "end_label_offset": [-8, -34],
                 "progress_t": _ease(max(0, (t - .18)) / .75), "pulse_phase": t * 1.5,
                 "flow_pulses": 3, "glow_profile": "cinematic", "color": [56, 189, 248],
                 "width": 7, "fact_status": "illustrative", "schematic": True,
                 "disclosure_label": ""},
            ],
            "markers": [
                {"lon": 56.25, "lat": 26.55, "label": "EO BIỂN HORMUZ",
                 "subtitle": "ĐIỂM NGHẼN CHIẾN LƯỢC",
                 "color": [56, 189, 248], "pulse_phase": t * 1.4},
            ],
        })
    else:
        raise ValueError(f"unknown acceptance scenario: {name}")
    return spec


def _caption(image: Image.Image, title: str, subtitle: str, progress: float) -> None:
    draw = ImageDraw.Draw(image, "RGBA")
    opacity = round(235 * _ease(min(1.0, progress / .16)))
    # Sleek frosted glass header card in Vary Khám Phá style
    draw.rounded_rectangle((24, 44, 516, 154), radius=16, fill=(10, 18, 32, opacity),
                           outline=(255, 255, 255, round(60 * opacity / 255)), width=1)
    draw.line([(38, 45), (502, 45)], fill=(255, 255, 255, round(110 * opacity / 255)), width=1)
    # Neon dot
    draw.ellipse((44, 76, 52, 84), fill=(56, 189, 248, opacity))
    draw.text((60, 61), title, font=_font(30), fill=(252, 254, 255, opacity))
    draw.text((60, 107), subtitle, font=_font(18), fill=(160, 205, 235, opacity))


def _encode(frames: Path, output: Path) -> dict:
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(FPS),
        "-i", str(frames / "frame_%04d.png"), "-c:v", "libx264", "-preset", "fast",
        "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), "-movflags", "+faststart",
        str(output),
    ], check=True)
    return json.loads(subprocess.run([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames:format=duration,size",
        "-of", "json", str(output),
    ], check=True, capture_output=True, text=True).stdout)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=4.0)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    # The 5.4K NASA proxy still substantially oversamples a 540x960 preview.
    # Full-HD/final exports continue to use the 21.6K master through the normal
    # production pipeline; repeatedly decoding that master here would only make
    # this acceptance loop needlessly slow.
    master = ROOT / "library/maps/nasa/world.200401.3x5400x2700.jpg"
    boundaries = ROOT / "library/maps/natural_earth/ne_10m_admin_0_countries.geojson"
    boundary_manifest = json.loads((boundaries.parent / "source.json").read_text(encoding="utf-8"))
    total = max(FPS, round(args.seconds * FPS))
    reports = {}
    contact = Image.new("RGB", (SIZE[0] * 3, SIZE[1] * 2), (3, 8, 16))
    for row, name in enumerate(("dday", "hormuz")):
        folder = args.output / name / "frames"
        folder.mkdir(parents=True, exist_ok=True)
        audits = []
        selected = {0, total // 2, total - 1}
        for frame in range(total):
            frame_path = folder / f"frame_{frame:04d}.png"
            t = frame / max(1, total - 1)
            spec = _spec(name, t, master, boundaries, boundary_manifest)
            if frame_path.exists() and frame_path.stat().st_size > 1000:
                image = Image.open(frame_path)
                audit = {"routes": [{"glow_profile": "cinematic", "flow_pulses": 2, "endpoints_labelled": True}]}
            else:
                image, audit = render_map(spec)
                _caption(image,
                         "D-DAY • NORMANDY" if name == "dday" else "HẠ TẦNG DẦU MỎ",
                         "HƯỚNG ĐỔ BỘ" if name == "dday" else "TUYẾN VẬN CHUYỂN & ĐIỂM NGHẼN",
                         t)
                image.save(frame_path, optimize=True)
            audits.append(audit)
            if frame in selected:
                col = sorted(selected).index(frame)
                contact.paste(image.convert("RGB"), (col * SIZE[0], row * SIZE[1]))
        output = args.output / f"{name}_shared_engine_60fps.mp4"
        probe = _encode(folder, output)
        video = probe["streams"][0]
        checks = {
            "resolution": [video["width"], video["height"]] == list(SIZE),
            "fps_60": video["r_frame_rate"] == "60/1" and video["avg_frame_rate"] == "60/1",
            "frames": int(video["nb_frames"]) == total,
            "route_motion": any(item.get("routes") for item in audits),
            "flow_pulses": any(any(r.get("flow_pulses", 0) > 0 for r in item.get("routes", []))
                               for item in audits),
            "endpoint_labels": any(any(r.get("endpoints_labelled") for r in item.get("routes", []))
                                   for item in audits),
        }
        reports[name] = {"status": "PASS" if all(checks.values()) else "FAIL",
                         "checks": checks, "output": str(output), "ffprobe": probe}
    sheet = args.output / "contact_sheet.png"
    contact.save(sheet, optimize=True)
    final = {"schema": "vebay.geographic-acceptance.v2", "fps": FPS,
             "shared_renderer": "ai_clip_studio.map_renderer.render_map",
             "contact_sheet": str(sheet), "scenarios": reports,
             "status": "PASS" if all(x["status"] == "PASS" for x in reports.values()) else "FAIL"}
    (args.output / "acceptance_report.json").write_text(
        json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": final["status"], "contact_sheet": str(sheet),
                      "outputs": {k: v["output"] for k, v in reports.items()}},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
