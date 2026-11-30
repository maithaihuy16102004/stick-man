"""Render short, visual acceptance clips for reusable VEBAY motion primitives."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_clip_studio.map_renderer import render_map
from engine.overlay_engine import (area_comparison, data_callout, kinetic_headline,
                                   reference_photo)


def encode(frames: Path, output: Path, fps: int) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-framerate", str(fps), "-i", str(frames / "frame_%04d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                    "-movflags", "+faststart", str(output)], check=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", type=Path, required=True)
    parser.add_argument("--country", required=True)
    parser.add_argument("--framing", required=True,
                        help="lon_min,lon_max,lat_min,lat_max")
    parser.add_argument("--measurement-label", required=True)
    parser.add_argument("--headline", required=True)
    parser.add_argument("--photo-caption", default="TƯ LIỆU")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--seconds", type=float, default=3.0)
    parser.add_argument("--only", choices=["geographic_measurement", "flag_reveal",
                        "documentary_image_transition", "data_comparison", "kinetic_typography"])
    args = parser.parse_args()
    episode = args.episode.resolve()
    timeline_path = episode / "episode_timeline.json"
    source_config = timeline_path if timeline_path.is_file() else episode / "episode_config.json"
    config = json.loads(source_config.read_text(encoding="utf-8"))
    map_layer = config["scene"]["map_layer"]
    manifest = json.loads((episode / map_layer["provenance"]).read_text(encoding="utf-8"))
    source_record = next(item for item in manifest["files"] if item["path"].endswith("21600x10800.jpg"))
    bounds = [float(value) for value in args.framing.split(",")]
    framing = dict(zip(("lon_min", "lon_max", "lat_min", "lat_max"), bounds))
    size = (540, 960)
    base_spec = {
        "mode": "nasa_raster", "projection": "equirectangular", "size": size,
        "raster_path": str(episode / map_layer["asset"]), "framing": framing,
        "provenance": {"source_url": source_record["source_url"],
                       "credit_line": manifest["credit_line"], "sha256": source_record["sha256"]},
        "boundary_dataset_path": str(episode / map_layer["boundary_dataset"]),
        "boundary_provenance": map_layer["boundary_provenance"],
        "draw_attribution": False,
        "grade": map_layer.get("grade", {}),
    }
    output_dir = episode / "renders" / "motion_tests_v73"
    output_dir.mkdir(parents=True, exist_ok=True)
    frame_count = round(args.fps * args.seconds)
    photo = next((episode / item["path"] for item in json.loads(
        (episode / "ai/research_report.json").read_text(encoding="utf-8"))["assets"]
                  if item.get("status") == "READY" and item.get("kind") != "flag"), None)
    flag = next((item for item in json.loads(
        (episode / "ai/research_report.json").read_text(encoding="utf-8"))["assets"]
                 if item.get("status") == "READY" and item.get("kind") == "flag"), None)

    tests = ["geographic_measurement", "flag_reveal", "documentary_image_transition",
             "data_comparison", "kinetic_typography"]
    if args.only:
        tests = [args.only]
    outputs = []
    for test in tests:
        scratch = output_dir / f"frames_{test}"
        if scratch.exists():
            shutil.rmtree(scratch)
        scratch.mkdir()
        for frame in range(frame_count):
            t = frame / max(1, frame_count - 1)
            spec = dict(base_spec)
            spec["countries"] = []
            if test == "geographic_measurement":
                spec["countries"] = [{"name": args.country, "color": [30, 155, 195], "alpha": 48,
                                      "border_color": [255, 240, 170], "border_width": 3}]
                spec["measurements"] = [{"country": args.country, "label": args.measurement_label,
                                         "progress_t": t, "color": [255, 210, 60]}]
            elif test == "flag_reveal" and flag:
                spec["countries"] = [{"name": args.country, "color": [45, 155, 190], "alpha": 58,
                                      "border_color": [255, 235, 160], "border_width": 4,
                                      "border_reveal_t": min(1, t * 1.7),
                                      "fill_reveal_t": max(0, min(1, t * 1.7 - .25)),
                                      "flag_reveal_t": max(0, min(1, t * 1.7 - .55)),
                                      "flag_path": str(episode / flag["path"]),
                                      "flag_sha256_verified": True, "flag_alpha": 175}]
            canvas, _ = render_map(spec)
            canvas = canvas.convert("RGBA")
            if test == "documentary_image_transition" and photo:
                relative = photo.relative_to(episode).as_posix()
                reference_photo(canvas, episode, {"path": relative, "presentation": "split_screen_top",
                                "width": 1.0, "height": .38, "x": .5, "y": .20,
                                "fit_mode": "cover", "caption": args.photo_caption,
                                "draw_credit": False}, min(1, t * 1.8), min(1, t * 2.2))
            elif test == "data_comparison":
                area_comparison(canvas, {"title": "SO SÁNH QUY MÔ", "ratio_label": "GẤP 2,4 LẦN",
                                "items": [{"label": "KHU VỰC A", "value": 1, "display": "100"},
                                          {"label": "KHU VỰC B", "value": 2.4, "display": "240"}]},
                                t, 1.0)
            elif test == "kinetic_typography":
                kinetic_headline(canvas, {"text": args.headline,
                                         "accent_words": [3, 4]}, t, 1.0)
                data_callout(canvas, {"text": args.measurement_label, "top": .38,
                                     "contrast_boost": True}, max(0, t * 1.5 - .35), 1.0)
            canvas.convert("RGB").save(scratch / f"frame_{frame:04d}.png", quality=94)
        output = output_dir / f"{test}.mp4"
        encode(scratch, output, args.fps)
        outputs.append(str(output))
        shutil.rmtree(scratch, ignore_errors=True)
    manifest_path = output_dir / "manifest.json"
    existing = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    known = {Path(path).stem: path for path in existing.get("outputs", [])}
    known.update({Path(path).stem: path for path in outputs})
    manifest_path.write_text(json.dumps({"outputs": list(known.values()), "fps": args.fps,
        "seconds": args.seconds, "country": args.country}, indent=2), encoding="utf-8")
    print(json.dumps({"outputs": outputs}, indent=2))


if __name__ == "__main__":
    main()
