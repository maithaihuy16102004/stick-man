"""One-frame checks for the two scene templates outside the acceptance film."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from engine.scene_3d_factory import build, update_frame
import bpy

for kind, config in (
    ("urban_street_parallax", {"buildings": [
        {"id": "block_a", "center": [-2, 2, 1], "size": [1, 2, 2], "color": [.2, .3, .4]}]}),
    ("planetary_cutaway", {"layers": [
        {"id": "shell", "radius": 2.4, "color": [.1, .3, .5]},
        {"id": "middle", "radius": 1.5, "color": [.5, .3, .1]},
        {"id": "center", "radius": .6, "color": [.8, .7, .3], "emission": 1}],
        "tunnel_radius": .1}),
    ("indoor_room", {"props": [{"id": "table", "center": [0, 0, .5], "size": [2, 1, 1]}]}),
    ("historical_set", {"buildings": [{"id": "facade", "center": [2, 3, 2], "size": [2, 2, 4]}]}),
    ("battlefield", {"barriers": [{"id": "berm", "center": [0, 2, .4], "size": [3, 1, .8]}]}),
    ("space_station", {"props": [{"id": "module", "center": [0, 2, 1], "size": [2, 1, 2]}]}),
):
    timeline = {"width": 360, "height": 640, "fps": 30, "scene": {"type": kind, **config},
                "shots": [{"start_frame": 0, "end_frame": 1, "scene_type": kind, "camera": {}}]}
    scene, collections = build(timeline)
    update_frame(scene, collections, timeline, 0)
    scene.render.resolution_percentage = 100
    output = root / "episodes" / "EP_TEST_GENERIC" / "renders" / f"smoke_{kind}.png"
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)
    print(kind, output)
