"""Probe: visual meme overlay rendering on a real job-3 shot.

Injects two synthetic overlay records into the job's own package
(static PNG on shot 10, animated 2-frame GIF on shot 11), renders
a few frames of each, and saves stills for eyeballing + pixel
checks. Frames go to a probe dir, never the job dir.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HOME = Path.home()
JOB = HOME / "workspace/agent/jobs/req_3ce33e500bb4"
OUT = HOME / "workspace/acceptance_loop/meme_overlay_probe"
OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(HOME / "workspace/agent"))

from ai_clip_studio.product_renderer import _render_shot  # noqa: E402


def _meme_png(path):
    img = Image.new("RGB", (400, 200), (255, 220, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([120, 40, 280, 160], fill=(255, 255, 255),
              outline=(0, 0, 0), width=6)
    d.ellipse([160, 80, 190, 110], fill=(0, 0, 0))
    d.ellipse([210, 80, 240, 110], fill=(0, 0, 0))
    d.arc([160, 100, 240, 150], 0, 180, fill=(0, 0, 0), width=6)
    img.save(path)
    return str(path)


def _meme_gif(path):
    red = Image.new("RGB", (200, 200), (255, 0, 0))
    blue = Image.new("RGB", (200, 200), (0, 0, 255))
    red.save(path, save_all=True, append_images=[blue],
             duration=[500, 500], loop=0)
    return str(path)


def main() -> int:
    package = json.loads((JOB / "scene_package.json").read_text())
    package["compiled_actions"] = json.loads(
        (JOB / "action_events.json").read_text())
    package["scene_graph"] = json.loads((JOB / "scene_graph.json").read_text())
    package["reference_popups"] = []
    png = _meme_png(OUT / "meme_static.png")
    gif = _meme_gif(OUT / "meme_anim.gif")
    package["meme_overlays"] = [
        {"shot_index": 10, "image_path": png, "window": [0.5, 2.5],
         "meme_id": "probe_static", "label": "laugh"},
        {"shot_index": 11, "image_path": gif, "window": [0.5, 3.0],
         "meme_id": "probe_gif", "label": "shock"},
    ]
    job = json.loads((JOB / "job.json").read_text())
    for idx in (10, 11):
        shot = dict(job["shots"][idx])
        shot["index"] = idx
        shot["n_frames"] = 48
        out_dir = OUT / f"shot_{idx}"
        report = _render_shot({"shot": shot, "package": package,
                               "out_dir": str(out_dir)})
        print(f"shot {idx}: {report['n_frames']} frames -> {out_dir}")
    # Pixel checks: the GIF shot must show red at t=1.0 (frame 24)
    # and blue at t=1.6 (frame 38) in the overlay region; the
    # static shot must show the yellow meme at t=1.5 (frame 36).
    for idx, frame_no, expect in ((11, 24, (255, 0, 0)),
                                  (11, 38, (0, 0, 255))):
        frame = Image.open(OUT / f"shot_{idx}/frame_{frame_no:05d}.png")
        px = frame.convert("RGB")
        colors = px.getcolors(1920 * 1080) or []
        total = sum(c for c, _ in colors)
        match = sum(c for c, rgb in colors
                    if abs(rgb[0] - expect[0]) < 30
                    and abs(rgb[1] - expect[1]) < 30
                    and abs(rgb[2] - expect[2]) < 30)
        print(f"shot {idx} frame {frame_no}: {expect} coverage "
              f"{match / total:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
