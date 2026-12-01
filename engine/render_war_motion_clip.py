"""Render and ffprobe a real 60fps local war-map animation clip."""
from __future__ import annotations

import argparse
import hashlib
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
    # VEBAY 8.4 (TEST F): flag_territory — the official flag painted on the
    # territory. Flag is a sourced public-domain asset (Wikimedia Commons,
    # "File:Flag of North Korea.svg", 1280px PNG thumb). The sha256 is
    # verified here the same way nasa_war_map_layer verifies episode flags;
    # the renderer refuses an unverified flag_path.
    flag_prk = ROOT / "library/flags/Flag of North Korea.png"
    flag_prk_sha256 = "f52ad401e10e506f294119f83e5d8a64599b6ace4c1c203acfe7ee1f2633f232"
    if not flag_prk.is_file():
        raise FileNotFoundError(f"country flag asset missing: {flag_prk}")
    if hashlib.sha256(flag_prk.read_bytes()).hexdigest() != flag_prk_sha256:
        raise ValueError(f"flag checksum mismatch: {flag_prk}")
    for frame in range(total):
        t = frame / max(1, total - 1)
        base = _base(master, boundaries, boundary_manifest)
        base.update({
            "size": [720, 1280],
            # VEBAY 8.4: oblique satellite view (pitch 2-55 deg). Clip-art
            # military vehicles removed (tank/rocket/aircraft/helicopter) —
            # use routes/arrows/pulses instead.
            "pitch": 40,
            "framing": {"lon_min": 121.5 + t * .6, "lon_max": 134 - t * .6,
                        "lat_min": 32.2 + t * .35, "lat_max": 44.3 - t * .35},
            "countries": [
                {"iso_a3": "PRK", "color": [216, 66, 58], "alpha": 52,
                 "border_color": [255, 186, 145], "border_width": 3,
                 "flag_path": str(flag_prk), "flag_sha256": flag_prk_sha256,
                 "flag_sha256_verified": True, "flag_alpha": 176,
                 "flag_reveal_t": 1.0, "flag_scale_mode": "contain"},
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
                        "schematic": True, "glow_profile": "cinematic",
                        "flow_pulses": 2, "pulse_phase": t}],
            "territory_spreads": [{"id": "hypothetical_spread", "fact_status": "hypothetical",
                                   "polygon": [[125.5, 38.0], [127.3, 37.9], [127.7, 39.2],
                                               [126.9, 40.3], [125.7, 40.1]],
                                   "origin": [126.2, 39.8], "progress_t": t,
                                   "color": [232, 66, 48], "alpha": 82}],
            "markers": [{"lon": 125.75, "lat": 39.03, "label": "BÌNH NHƯỠNG",
                         "subtitle": "Thủ đô Triều Tiên", "card": True,
                         "color": [56, 189, 248], "reveal_t": 1.0,
                         "pulse_phase": t}],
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
              "fact_note": "Front line, route and territory spread in this clip are hypothetical acceptance data."}
    (args.output / "motion_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("status", "checks", "output", "fps", "frames")}, indent=2))


if __name__ == "__main__":
    main()

