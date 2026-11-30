"""Render and ffprobe a real 60fps local war-map animation clip."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from ai_clip_studio.map_renderer import render_map
from .render_war_capability_samples import ROOT, _base


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=2.0)
    args = parser.parse_args()
    fps = 60
    total = max(60, round(args.seconds * fps))
    frames = args.output / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    master = ROOT / "library/maps/nasa/world.200401.3x21600x10800.jpg"
    boundaries = ROOT / "library/maps/natural_earth/ne_10m_admin_0_countries.geojson"
    boundary_manifest = json.loads((boundaries.parent / "source.json").read_text(encoding="utf-8"))
    for frame in range(total):
        t = frame / max(1, total - 1)
        base = _base(master, boundaries, boundary_manifest)
        base.update({
            "size": [720, 1280],
            "framing": {"lon_min": 121.5 + t * .6, "lon_max": 134 - t * .6,
                        "lat_min": 32.2 + t * .35, "lat_max": 44.3 - t * .35},
            "countries": [
                {"iso_a3": "PRK", "color": [216, 66, 58], "alpha": 52,
                 "border_color": [255, 186, 145], "border_width": 3},
                {"iso_a3": "KOR", "color": [45, 135, 226], "alpha": 45,
                 "border_color": [145, 218, 255], "border_width": 3},
            ],
            "front_lines": [{"id": "illustrative_line",
                             "points": [[124.7, 38.1], [126.0, 38.0], [127.2, 38.3],
                                        [128.4, 38.55], [129.4, 38.62]],
                             "progress_t": min(1, t * 2.3), "color": [255, 226, 102], "width": 6}],
            "routes": [{"id": "hypothetical_route", "type": "advance", "smooth": True,
                        "points": [[125.9, 40.3], [126.1, 39.7], [126.35, 39.05], [126.7, 38.3]],
                        "progress_t": t, "color": [255, 86, 50], "width": 10,
                        "schematic": True}],
            "territory_spreads": [{"id": "hypothetical_spread", "fact_status": "hypothetical",
                                   "polygon": [[125.5, 38.0], [127.3, 37.9], [127.7, 39.2],
                                               [126.9, 40.3], [125.7, 40.1]],
                                   "origin": [126.2, 39.8], "progress_t": t,
                                   "color": [232, 66, 48], "alpha": 82}],
            "military_assets": [
                {"id": "tank", "kind": "tank", "fact_status": "hypothetical",
                 "path": [[125.7, 40.3], [125.8, 39.5], [126.0, 38.8]],
                 "progress_t": t, "lod": "topdown", "asset_width": 118,
                 "body_color": [70, 91, 62], "accent_color": [255, 202, 96]},
                {"id": "rocket", "kind": "rocket_artillery", "fact_status": "hypothetical",
                 "path": [[127.0, 41.1], [126.8, 40.2], [126.6, 39.25]],
                 "progress_t": max(0, min(1, t * 1.12)), "lod": "topdown", "asset_width": 110,
                 "body_color": [66, 86, 62], "accent_color": [255, 180, 68]},
                {"id": "aircraft", "kind": "aircraft", "fact_status": "hypothetical",
                 "path": [[132.0, 42.2], [129.8, 41.0], [128.2, 39.5], [127.65, 38.35]],
                 "drop_target": [127.45, 38.05], "release_at": .58,
                 "progress_t": max(0, min(1, (t - .35) / .65)),
                 "lod": "topdown", "asset_width": 125,
                 "body_color": [61, 83, 92], "accent_color": [94, 210, 255]},
                {"id": "helicopter", "kind": "helicopter", "fact_status": "hypothetical",
                 "path": [[123.2, 41.6], [124.7, 40.8], [125.4, 39.7]],
                 "progress_t": max(0, min(1, (t - .12) / .78)),
                 "lod": "topdown", "asset_width": 126, "animation_phase": t * 5,
                 "body_color": [65, 88, 67], "accent_color": [252, 210, 92]},
            ],
            "events": [{"id": "hypothetical_event", "lon": 127.45, "lat": 38.05,
                        "progress_t": max(0, min(1, (t - .82) / .18)),
                        "color": [255, 174, 54], "radius": .028}],
        })
        image, _ = render_map(base)
        image.save(frames / f"frame_{frame:04d}.png", optimize=True)
    output = args.output / "war_map_60fps.mp4"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-framerate", str(fps), "-i", str(frames / "frame_%04d.png"),
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-r", str(fps), "-movflags", "+faststart", str(output),
    ], check=True)
    probe = json.loads(subprocess.run([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames:format=duration,size",
        "-of", "json", str(output),
    ], check=True, capture_output=True, text=True).stdout)
    video = probe["streams"][0]
    checks = {
        "fps_60": video.get("r_frame_rate") == "60/1" and video.get("avg_frame_rate") == "60/1",
        "frame_count": int(video.get("nb_frames") or 0) == total,
        "resolution": [video.get("width"), video.get("height")] == [720, 1280],
        "duration": abs(float(probe["format"]["duration"]) - total / fps) < .03,
    }
    report = {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
              "output": str(output), "fps": fps, "frames": total, "ffprobe": probe,
              "fact_note": "All military movement in this clip is hypothetical acceptance data."}
    (args.output / "motion_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("status", "checks", "output", "fps", "frames")}, indent=2))


if __name__ == "__main__":
    main()

