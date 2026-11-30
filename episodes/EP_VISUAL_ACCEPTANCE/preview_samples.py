"""Composite available diagnostic frames and make a four-shot contact sheet."""
from pathlib import Path
import json
import sys

from PIL import Image, ImageOps, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from engine.production_pipeline import _envelope
from engine.overlay_engine import compose

root = Path(__file__).resolve().parent
timeline = json.loads((root / "episode_timeline.json").read_text(encoding="utf-8"))
sprites = {}
for name, default_path in timeline["characters"].items():
    poses = {pose: Image.open(root / path).convert("RGBA")
             for pose, path in timeline.get("pose_library", {}).get(name, {}).items()}
    poses.setdefault("idle", Image.open(root / default_path).convert("RGBA"))
    sprites[name] = poses
envelope = _envelope(root, timeline)
samples = [50, 95, 150, 220]
panels = []
for frame in samples:
    source = root / "renders" / "scene_frames" / f"scene_{frame:04d}.png"
    if not source.is_file():
        continue
    metadata = json.loads((source.parent / f"meta_{frame:04d}.json").read_text(encoding="utf-8"))
    with Image.open(source) as background:
        image = compose(background, timeline, root, sprites, envelope, frame, metadata)
    image.save(root / "renders" / f"preview_{frame:04d}.png")
    panels.append(ImageOps.contain(image, (405, 720)))
if panels:
    sheet = Image.new("RGB", (405 * len(panels), 720), (5, 8, 16))
    for index, panel in enumerate(panels):
        sheet.paste(panel, (405 * index, 0))
    sheet.save(root / "renders" / "contact_sheet.png")
    print(root / "renders" / "contact_sheet.png")
