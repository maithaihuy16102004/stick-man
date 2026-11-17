"""Build the R11-5 gaze strip from the already-rendered #14 probe,
mapping staging head coords to delivered-frame coords via the
frozen crop anchor (the R8 test's mapping). No re-render."""
import json
from pathlib import Path
from PIL import Image, ImageDraw

out = Path("/home/hatch/workspace/acceptance_loop/r11_delivered_shot14")
res = json.loads((out / "result.json").read_text())
frames = sorted(out.rglob("f*.png"))
tele = {e["frame"]: e["hands"] for e in res["grip_telemetry"]}
cr = res["crop_anchor"]["crop_rect"]
sx = 1920.0 / (cr[2] - cr[0])
sy = 1080.0 / (cr[3] - cr[1])
print("crop_rect:", cr, "sx:", round(sx, 3), "sy:", round(sy, 3))
mid = len(frames) // 2
h = tele[mid]["Linh"]
cx = (h["head"][0] - cr[0]) * sx
cy = (h["head"][1] - cr[1]) * sy
r = h["head_r"] * sx
print("Linh delivered head:", round(cx, 1), round(cy, 1), "r:", round(r, 1))
box = (int(cx - 1.3 * r), int(cy - 1.3 * r), int(cx + 1.3 * r), int(cy + 1.3 * r))
picks = [5, 25, 45, 65, 80]
cells = [Image.open(frames[fi]).crop(box) for fi in picks]
W, H = cells[0].size
strip = Image.new("RGB", (W * 5 + 40, H + 30), (255, 255, 255))
d = ImageDraw.Draw(strip)
for i, c in enumerate(cells):
    strip.paste(c, (i * (W + 10), 30))
    d.text((i * (W + 10) + 5, 8), f"f{picks[i]}", fill=(0, 0, 0))
strip.save("/home/hatch/workspace/acceptance_loop/r11_gaze_s14_strip_1x.png")
strip2 = Image.new("RGB", (W * 2 * 5 + 40, H * 2 + 30), (255, 255, 255))
d2 = ImageDraw.Draw(strip2)
for i, c in enumerate(cells):
    strip2.paste(c.resize((W * 2, H * 2), Image.LANCZOS), (i * (W * 2 + 10), 30))
    d2.text((i * (W * 2 + 10) + 5, 8), f"f{picks[i]}", fill=(0, 0, 0))
strip2.save("/home/hatch/workspace/acceptance_loop/r11_gaze_s14_strip_2x.png")
print("DONE")
