"""Render auditable NASA map-only sample frames (legacy module name)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .overlay_engine import compose
from .production_pipeline import _envelope


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", type=Path)
    parser.add_argument("--frames", required=True)
    args = parser.parse_args()
    episode = args.episode.resolve()
    timeline = json.loads((episode / "episode_timeline.json").read_text(encoding="utf-8"))
    frames = sorted({int(value) for value in args.frames.split(",") if value.strip()})
    if not frames or any(frame < 0 or frame >= timeline["total_frames"] for frame in frames):
        raise ValueError("sample frames must be inside the episode timeline")
    render_pipeline = str(timeline.get("scene", {}).get("render_pipeline", "SATELLITE_MAP_ONLY")).upper()
    if render_pipeline not in {"SATELLITE_MAP_ONLY", "NASA_MAP_ONLY"}:
        raise ValueError("sample renderer requires SATELLITE_MAP_ONLY or NASA_MAP_ONLY")

    output = episode / "renders" / "map_library_review"
    composed = output / "composed"
    composed.mkdir(parents=True, exist_ok=True)
    sprites = {}
    envelope = [0.0] * timeline["total_frames"]
    thumbs = []
    audits = []
    for frame in frames:
        background = Image.new("RGBA", (timeline["width"], timeline["height"]), (2, 6, 15, 255))
        meta = {"render_path": render_pipeline, "anchors": {}, "lighting": {}}
        image = compose(background, timeline, episode, sprites, envelope, frame, meta)
        audits.append({"frame": frame, "map": meta.get("map_layer_audit", {})})
        target = composed / f"frame_{frame:04d}.png"
        image.save(target)
        thumb = image.copy()
        thumb.thumbnail((270, 480), Image.Resampling.LANCZOS)
        thumbs.append((frame, thumb))

    columns = min(4, len(thumbs))
    rows = (len(thumbs) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * 270, rows * 520), (8, 12, 18))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 22)
    for index, (frame, thumb) in enumerate(thumbs):
        x, y = index % columns * 270, index // columns * 520
        sheet.paste(thumb, (x + (270 - thumb.width) // 2, y))
        draw.text((x + 8, y + 486), f"frame {frame}", fill="white", font=font)
    sheet_path = output / "contact_sheet.png"
    sheet.save(sheet_path)
    panel_visible = all(row["map"].get("panel_in_frame") for row in audits)
    nasa_verified = all(row["map"].get("asset_sha256_verified") for row in audits)
    report = {
        "status": ("TECHNICAL_PASS_ARTISTIC_REVIEW_REQUIRED"
                   if panel_visible and nasa_verified else "FAIL_MAP_PIPELINE_AUDIT"),
        "render_path": render_pipeline,
        "frames": frames, "panel_visible": panel_visible,
        "nasa_source_verified": nasa_verified, "audits": audits,
        "contact_sheet": str(sheet_path), "composed_dir": str(composed),
    }
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
