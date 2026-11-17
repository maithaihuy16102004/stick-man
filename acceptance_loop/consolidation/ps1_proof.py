"""P-S1 before/after proof: render the REAL Ep1 Munich street
EnvironmentPackage (from the delivered v2 job's scene package) with
textures on/off, establishing + facade close-up, and build a
labelled comparison sheet. Evidence for the consolidation report.
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ai_clip_studio.environment_v2 import build_environment, render_environment
from ai_clip_studio.renderer25d.camera import PerspectiveCamera

OUT = Path.home() / "workspace" / "acceptance_loop" / "consolidation" / "ps1_proofs"
OUT.mkdir(parents=True, exist_ok=True)

sp = json.loads((Path.home() / "workspace" / "agent" / "jobs"
                 / "req_c4f037b79499" / "scene_package.json").read_text())
loc = sp["v1_locations"][0]
print("location:", loc["id"], "| period:", loc.get("period"))
pkg = build_environment(loc, period=loc.get("period", ""),
                        time_of_day="day")
print("archetype:", pkg["archetype"], "| elements:", len(pkg["elements"]))
mats = {}
for el in pkg["elements"]:
    mats[el.get("material", "?")] = mats.get(el.get("material", "?"), 0) + 1
print("materials:", mats)

W, H = 1920, 1080
est = PerspectiveCamera(position=(0.0, 2.0, 4.8), target=(0.0, 1.2, 0.0),
                        fov_deg=46.0, aspect=16 / 9)

# Facade close-up: aim at the first big wall element.
wall = next(el for el in pkg["elements"]
            if el.get("material") in ("plaster", "brick", "stone")
            and el["size"][0] >= 3.0 and el["size"][1] >= 3.0)
cx, cy, cz = (float(v) for v in wall["center"])
print("close-up wall:", wall["id"], wall["center"], wall["size"],
      wall["material"])
close = PerspectiveCamera(position=(cx, cy, cz + 7.0),
                          target=(cx, cy, cz), fov_deg=46.0, aspect=16 / 9)

frames = {}
for name, cam in (("establishing", est), ("closeup", close)):
    for tex in (False, True):
        img = render_environment(pkg, cam, (W, H), textures=tex)
        key = f"{name}_{'textured' if tex else 'flat'}"
        img.save(OUT / f"{key}.png")
        frames[key] = img
        print("rendered", key)

# Comparison sheet: 2x2 at half scale with labels.
def label(img, text):
    img = img.copy()
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
    except OSError:
        font = ImageFont.load_default()
    d.rectangle([0, 0, 620, 52], fill=(0, 0, 0))
    d.text((16, 8), text, font=font, fill=(255, 255, 255))
    return img

tw, th = 960, 540
sheet = Image.new("RGB", (tw * 2 + 12, th * 2 + 12), (30, 30, 30))
sheet.paste(label(frames["establishing_flat"].resize((tw, th)), "ESTABLISHING - FLAT (truoc P-S1)"), (0, 0))
sheet.paste(label(frames["establishing_textured"].resize((tw, th)), "ESTABLISHING - TEXTURED (P-S1)"), (tw + 12, 0))
sheet.paste(label(frames["closeup_flat"].resize((tw, th)), "FACADE CLOSE-UP - FLAT"), (0, th + 12))
sheet.paste(label(frames["closeup_textured"].resize((tw, th)), "FACADE CLOSE-UP - TEXTURED (P-S1)"), (tw + 12, th + 12))
sheet.save(OUT / "ps1_before_after_sheet.png")
print("sheet:", OUT / "ps1_before_after_sheet.png")
