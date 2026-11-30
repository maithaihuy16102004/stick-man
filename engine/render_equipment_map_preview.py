"""Render a neutral 60 fps acceptance clip for 3D equipment over NASA imagery."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ai_clip_studio.map_renderer import render_map
from engine.equipment_sprite_assets import sha256


ROOT = Path(__file__).resolve().parents[1]


def _font(size: int, bold=False):
    candidates = [
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"),
    ]
    for path in candidates:
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=2.0)
    args = parser.parse_args()
    episode = args.episode.resolve()
    equipment = episode / "assets/equipment_3d"
    manifest = json.loads((equipment / "manifest.json").read_text(encoding="utf-8"))
    by_kind = {item["kind"]: item for item in manifest["assets"]}
    nasa = ROOT / "library/maps/nasa/world.200401.3x21600x10800.jpg"
    nasa_source = json.loads((nasa.parent / "source.json").read_text(encoding="utf-8"))
    nasa_record = next(item for item in nasa_source["files"] if item["path"] == nasa.name)
    boundaries = ROOT / "library/maps/natural_earth/ne_10m_admin_0_countries.geojson"
    boundary_source = json.loads((boundaries.parent / "source.json").read_text(encoding="utf-8"))
    boundary_record = next(item for item in boundary_source["files"] if item["path"] == boundaries.name)
    output = episode / "renders/equipment_3d_acceptance"
    frames = output / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    fps = 60
    total = max(fps, round(args.seconds * fps))
    audits = []
    for frame in range(total):
        t = frame / max(1, total - 1)
        ease = t * t * (3 - 2 * t)
        assets = []
        definitions = [
            ("tank", [[125.6, 40.8], [126.0, 39.7], [126.35, 38.65]], .02, 132),
            ("aircraft", [[131.0, 42.0], [130.25, 40.5], [129.45, 39.15]], .16, 150),
            ("ship", [[131.2, 35.1], [130.7, 36.3], [130.25, 37.35]], .28, 150),
        ]
        for kind, path, delay, width in definitions:
            record = by_kind[kind]
            sprite = equipment / record["path"]
            assets.append({
                "id": f"preview_{kind}", "kind": kind, "fact_status": "illustrative",
                "path": path, "progress_t": max(0, min(1, (ease - delay) / (1 - delay))),
                "lod": "3d_sprite", "asset_width": width,
                "sprite_path": str(sprite), "sprite_sha256_verified": sha256(sprite) == record["sha256"],
            })
        spec = {
            "mode": "nasa_raster", "raster_path": str(nasa),
            "provenance": {"source_url": nasa_record["source_url"],
                           "credit_line": nasa_source["credit_line"],
                           "sha256": nasa_record["sha256"], "source_page": nasa_source["source_page"]},
            "size": [720, 1280],
            "framing": {"lon_min": 123.1 + ease * .5, "lon_max": 132.2 - ease * .5,
                        "lat_min": 33.0 + ease * .3, "lat_max": 43.2 - ease * .3},
            "grade": {"saturation": .92, "contrast": 1.16, "brightness": .78},
            "boundary_dataset_path": str(boundaries),
            "boundary_provenance": {"dataset": boundary_source["dataset"],
                                    "source_url": boundary_source["source_url"],
                                    "license": boundary_source["license"],
                                    "sha256": boundary_record["sha256"]},
            "draw_all_boundaries": True,
            "countries": [
                {"iso_a3": "PRK", "color": [222, 72, 58], "alpha": 40,
                 "border_color": [255, 151, 119], "border_width": 3},
                {"iso_a3": "KOR", "color": [48, 134, 224], "alpha": 38,
                 "border_color": [111, 207, 255], "border_width": 3},
            ],
            "routes": [
                {"id": "illustrative_air_route", "type": "movement", "smooth": True,
                 "points": [[131.0, 42.0], [130.25, 40.5], [129.45, 39.15]],
                 "progress_t": max(0, min(1, (ease - .16) / .84)),
                 "color": [92, 211, 255], "width": 5, "schematic": True},
                {"id": "illustrative_sea_route", "type": "movement", "smooth": True,
                 "points": [[131.2, 35.1], [130.7, 36.3], [130.25, 37.35]],
                 "progress_t": max(0, min(1, (ease - .28) / .72)),
                 "color": [255, 211, 95], "width": 5, "schematic": True},
            ],
            "military_assets": assets,
        }
        image, report = render_map(spec)
        draw = ImageDraw.Draw(image, "RGBA")
        draw.rounded_rectangle((34, 42, 686, 154), radius=22, fill=(3, 10, 19, 195),
                               outline=(255, 255, 255, 55), width=2)
        draw.text((62, 60), "3D EQUIPMENT · SATELLITE MAP", font=_font(30, True),
                  fill=(255, 255, 255, 255))
        draw.text((62, 107), "MINH HỌA GIẢ ĐỊNH · KHÔNG PHẢI DỮ LIỆU LỊCH SỬ",
                  font=_font(17, True), fill=(255, 210, 88, 255))
        image.save(frames / f"frame_{frame:04d}.png")
        if frame in {0, total // 2, total - 1}:
            audits.append({"frame": frame, "military_assets": report["military_assets"],
                           "framing": report["framing"]})
    video = output / "equipment_3d_satellite_60fps.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-framerate", str(fps), "-i", str(frames / "frame_%04d.png"),
                    "-c:v", "libx264", "-crf", "17", "-preset", "medium",
                    "-pix_fmt", "yuv420p", "-r", str(fps), "-movflags", "+faststart", str(video)], check=True)
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                      "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames:format=duration,size",
                                      "-of", "json", str(video)], capture_output=True, text=True, check=True).stdout)
    report = {"status": "PASS", "video": str(video), "fps": fps, "frames": total,
              "equipment_manifest": str(equipment / "manifest.json"), "audits": audits,
              "ffprobe": probe, "terrain_3d": False, "allowed_3d": ["tank", "aircraft", "ship"]}
    (output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": report["status"], "video": report["video"],
                      "fps": fps, "frames": total}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
