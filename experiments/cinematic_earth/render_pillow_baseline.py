"""Render the legacy Pillow globe with the same source and timing as Test A."""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_clip_studio.map_renderer import render_map


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "assets/nasa_svs_3615_earth_clouds_8192.jpg"
OUTPUT = HERE / "output"
FRAMES = OUTPUT / "pillow_frames"
FPS = 60
SECONDS = 5
TOTAL = FPS * SECONDS
SIZE = (720, 1280)


def smoother(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value ** 3 * (value * (value * 6 - 15) + 10)


def mix(a: float, b: float, value: float) -> float:
    return a + (b - a) * value


def main() -> None:
    FRAMES.mkdir(parents=True, exist_ok=True)
    for old in FRAMES.glob("*.png"):
        old.unlink()
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    provenance = {
        "source_url": "https://svs.gsfc.nasa.gov/3615/",
        "credit_line": "NASA/GSFC Scientific Visualization Studio",
        "sha256": digest,
    }
    started = time.monotonic()
    for frame in range(TOTAL):
        t = smoother(frame / max(1, TOTAL - 1))
        image, _ = render_map({
            "mode": "nasa_raster",
            "raster_path": str(SOURCE),
            "provenance": provenance,
            "size": list(SIZE),
            "projection": "globe",
            "center_lon": mix(-47.0, -31.5, t),
            "center_lat": mix(17.0, 23.5, t),
            "globe_radius": mix(.43, .455, t),
            "globe_y": .5,
            "light_direction": [-.82, .26, .51],
            "draw_attribution": False,
        })
        image.save(FRAMES / f"frame_{frame:04d}.png")
        if frame == 0 or (frame + 1) % 30 == 0:
            print(f"PILLOW_FRAME {frame + 1}/{TOTAL}", flush=True)
    video = OUTPUT / "test_a_pillow_baseline_5s.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
        "-i", str(FRAMES / "frame_%04d.png"), "-c:v", "libx264", "-preset", "medium",
        "-crf", "15", "-pix_fmt", "yuv420p", "-r", str(FPS), "-movflags", "+faststart",
        str(video),
    ], check=True)
    contact = OUTPUT / "test_a_pillow_contact.jpg"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-vf",
        "fps=1,scale=216:384,tile=5x1", "-frames:v", "1", str(contact),
    ], check=True)
    report = {
        "schema": "vebay.cinematic-earth-benchmark.v1",
        "renderer": "legacy Pillow/numpy globe",
        "status": "BASELINE_RENDERED_NOT_APPROVED",
        "resolution": list(SIZE), "fps": FPS, "duration_seconds": SECONDS,
        "frame_count": TOTAL, "source_sha256": digest,
        "camera": {"model": "orthographic raster reprojection + radius scale",
                   "motion": "smootherstep center lon/lat + radius", "reset_count": 0},
        "render_seconds": round(time.monotonic() - started, 2),
        "outputs": {"video": video.relative_to(ROOT).as_posix(),
                    "contact_sheet": contact.relative_to(ROOT).as_posix()},
    }
    (OUTPUT / "test_a_pillow_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(video)


if __name__ == "__main__":
    main()
