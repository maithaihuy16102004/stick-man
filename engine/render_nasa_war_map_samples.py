"""Render NASA raster map-only evidence frames without Blender."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .overlay_engine import compose
from .production_pipeline import _envelope


def _verify_nasa_manifest(episode: Path, relative: str) -> list[dict]:
    manifest_path = (episode / relative).resolve()
    if not manifest_path.is_relative_to(episode) or not manifest_path.is_file():
        raise FileNotFoundError(f"NASA provenance manifest missing: {relative}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    verified = []
    for record in manifest.get("files", []):
        path = (manifest_path.parent / record["path"]).resolve()
        if not path.is_relative_to(episode) or not path.is_file():
            raise FileNotFoundError(f"NASA manifest asset missing: {record['path']}")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual.lower() != str(record.get("sha256", "")).lower():
            raise ValueError(f"NASA manifest checksum mismatch: {record['path']}")
        verified.append({"path": str(path), "role": record.get("role"),
                         "bytes": path.stat().st_size, "sha256": actual})
    if not verified:
        raise ValueError("NASA provenance manifest contains no files")
    return verified


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", type=Path)
    parser.add_argument("--frames", required=True)
    args = parser.parse_args()
    episode = args.episode.resolve()
    timeline_path = episode / "episode_timeline.json"
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    frames = sorted({int(value) for value in args.frames.split(",") if value.strip()})
    if not frames or any(frame < 0 or frame >= timeline["total_frames"] for frame in frames):
        raise ValueError("sample frames must be inside the episode timeline")
    renderer_mode = str(timeline.get("scene", {}).get("map_layer", {}).get("renderer", "")).upper()
    if renderer_mode not in {"NASA_RASTER_WAR_MAP", "SATELLITE_TILE_MAP"}:
        raise ValueError("sample requires NASA_RASTER_WAR_MAP or SATELLITE_TILE_MAP")
    sampled_shots = [next(shot for shot in timeline["shots"]
                          if shot["start_frame"] <= frame < shot["end_frame"])
                     for frame in frames]
    invalid = [shot["id"] for shot in sampled_shots if shot["scene_type"] != "map_studio_stage"]
    if invalid:
        raise ValueError(f"NASA map samples must fall inside map_studio_stage shots: {invalid}")
    verified_assets = _verify_nasa_manifest(
        episode, timeline["scene"]["map_layer"]["provenance"],
    )

    output = episode / "renders" / "nasa_war_map_review"
    composed = output / "composed"
    composed.mkdir(parents=True, exist_ok=True)

    audits = []
    thumbs = []
    sprites = {}
    envelope = [0.0] * timeline["total_frames"]
    for frame in frames:
        background = Image.new("RGBA", (timeline["width"], timeline["height"]), (2, 6, 15, 255))
        meta = {
            "render_path": str(timeline.get("scene", {}).get("render_pipeline", "SATELLITE_MAP_ONLY")).upper(),
            "anchors": {},
            "lighting": {},
        }
        image = compose(background, timeline, episode, sprites, envelope, frame, meta)
        audit = dict(meta.get("map_layer_audit") or {})
        if not audit:
            raise ValueError(f"missing map layer audit at frame {frame}")
        audits.append({"frame": frame, **audit})
        target = composed / f"frame_{frame:04d}.png"
        image.save(target)
        thumb = image.copy()
        thumb.thumbnail((338, 600), Image.Resampling.LANCZOS)
        thumbs.append((frame, thumb))

    columns = min(3, len(thumbs))
    rows = math.ceil(len(thumbs) / columns)
    sheet = Image.new("RGB", (columns * 360, rows * 640), (10, 14, 22))
    draw = ImageDraw.Draw(sheet)
    face = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 21)
    for index, (frame, thumb) in enumerate(thumbs):
        x0 = index % columns * 360
        y0 = index // columns * 640
        sheet.paste(thumb, (x0 + (360 - thumb.width) // 2, y0))
        draw.text((x0 + 12, y0 + 606), f"FRAME {frame:03d}", font=face, fill="white")
    contact_sheet = output / "contact_sheet.png"
    sheet.save(contact_sheet)

    route_ids = sorted({item["id"] for audit in audits for item in audit.get("routes", [])})
    route_progress = {identifier: [next((item["progress_t"] for item in audit.get("routes", [])
                                         if item["id"] == identifier), 0.0) for audit in audits]
                      for identifier in route_ids}
    route_monotonic = all(all(right + 1e-4 >= left for left, right in zip(values, values[1:]))
                          for values in route_progress.values())
    source_locked = bool(verified_assets) and all(audit.get("asset_sha256_verified") is True for audit in audits)
    no_blender_map = all(audit.get("blender_map_geometry") is False for audit in audits)
    panel_visible = all(audit.get("panel_in_frame") for audit in audits)
    lon_spans = [audit["framing"]["lon_max"] - audit["framing"]["lon_min"] for audit in audits]
    globe_radii = [float(audit["globe_radius"]) for audit in audits
                   if audit.get("projection") == "globe" and audit.get("globe_radius")]
    flat_spans = [span for span, audit in zip(lon_spans, audits)
                  if audit.get("projection") == "equirectangular"]
    globe_zoom_in = (len(globe_radii) >= 2
                     and max(globe_radii) > min(globe_radii) * 1.8)
    flat_zoom_out = (len(flat_spans) >= 2
                     and max(flat_spans) > min(flat_spans) * 1.8)
    zoom_in_out = globe_zoom_in and flat_zoom_out
    map_config = timeline["scene"]["map_layer"]
    war_symbols_seen = {
        "control_zone": (not map_config.get("control_zones")
                         or any(audit.get("control_zones") for audit in audits)),
        "front_line": (not map_config.get("front_lines")
                       or any(audit.get("front_lines") for audit in audits)),
        "event": (not map_config.get("events")
                  or any(audit.get("events") for audit in audits)),
    }
    passed = (source_locked and no_blender_map and panel_visible and route_monotonic
              and zoom_in_out and all(war_symbols_seen.values()))
    report = {
        "status": "TECHNICAL_PASS_ARTISTIC_REVIEW_REQUIRED" if passed else "FAIL_NASA_WAR_MAP_AUDIT",
        "render_path": "NASA raster/Pillow war-map layer -> 2D overlays -> composite PNG",
        "frames": frames,
        "checks": {
            "nasa_source_hash_present": source_locked,
            "blender_map_geometry_disabled": no_blender_map,
            "panel_visible_each_sample": panel_visible,
            "route_reveal_monotonic": route_monotonic,
            "zoom_in_and_zoom_out": zoom_in_out,
            **war_symbols_seen,
        },
        "longitude_spans": lon_spans,
        "globe_radii": globe_radii,
        "route_progress": route_progress,
        "verified_nasa_assets": verified_assets,
        "contact_sheet": str(contact_sheet),
        "composed_dir": str(composed),
        "audits": audits,
    }
    (output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
