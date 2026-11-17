"""Landmark showcase (v9, animation audit 2026-11-11).

One 1920x1080 still per landmark (Great Wall, Eiffel Tower, Vietnamese
rainy street), each recognisable on its own, rendered by real code
(the landmark library's draw_2d + the shared character engine, PIL).
A character stands in each still for scale -- the still must read as
a PLACE, not a diagram.

Run: python3 render_landmark_showcase_v9.py
Writes showcase_great_wall.png / showcase_eiffel_tower.png /
showcase_rainy_street.png + showcase.json into this directory.
"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))

from ai_clip_studio.animation.character_art import (  # noqa: E402
    make_character_instance, draw_character_v4)
from ai_clip_studio.animation.landmarks import (  # noqa: E402
    LANDMARKS, draw_awning_2d)
from ai_clip_studio.animation.primitives import standing  # noqa: E402

OUT = Path(__file__).parent
W, H = 1920, 1080


def _gradient(w, h, top, bottom):
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(h - 1, 1)
        d.line([(0, y), (w, y)], fill=tuple(
            int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return img


def _font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


def _draw_character(img, name, root_x, ground_y, height=560):
    ch = make_character_instance(name, height=height)
    standing(ch, root_x, ground_y, facing=1)
    d = ImageDraw.Draw(img, "RGBA")
    draw_character_v4(d, ch, expression="neutral", view="profile")
    return ch


def _caption(img, title):
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, H - 64, W, H], fill=(0, 0, 0, 140))
    d.text((28, H - 52), f"LANDMARK SHOWCASE v9  •  {title}",
           fill=(255, 255, 255, 255), font=_font(30, bold=True))
    d.text((W - 420, H - 52), "PREMIUM_STICKMAN v4",
           fill=(255, 211, 78, 255), font=_font(26))


def main():
    results = {}
    # ---- Great Wall (day, mountains) ----------------------------------
    lm = LANDMARKS["great_wall"]
    ground_y = int(H * 0.88)
    img = _gradient(W, H, lm["sky_top"], lm["sky_bottom"])
    d = ImageDraw.Draw(img, "RGBA")
    info = lm["draw_2d"](d, W, H, ground_y)
    # Minh stands left of centre (0.35W) so he does not cover the
    # middle watchtower (0.50W).
    _draw_character(img, "minh", int(W * 0.35), ground_y, height=560)
    _caption(img, lm["title"])
    img.save(OUT / "showcase_great_wall.png")
    results["great_wall"] = {"file": "showcase_great_wall.png",
                             "features": lm["features"],
                             "wall_segments": len(
                                 [b for b in lm["boxes"]()
                                  if b["name"].startswith("wall_")]),
                             "watchtowers": len(
                                 [b for b in lm["boxes"]()
                                  if b["name"].startswith("watchtower_")
                                  and "roof" not in b["name"]]),
                             "wall_top_y": info.get("wall_top_y", [])}
    print("great_wall ->", OUT / "showcase_great_wall.png")

    # ---- Eiffel Tower (dusk, Paris) ------------------------------------
    lm = LANDMARKS["eiffel_tower"]
    ground_y = int(H * 0.88)
    img = _gradient(W, H, lm["sky_top"], lm["sky_bottom"])
    d = ImageDraw.Draw(img, "RGBA")
    info = lm["draw_2d"](d, W, H, ground_y)
    _draw_character(img, "lan", int(W * 0.72), ground_y, height=560)
    _caption(img, lm["title"])
    img.save(OUT / "showcase_eiffel_tower.png")
    results["eiffel_tower"] = {"file": "showcase_eiffel_tower.png",
                               "features": lm["features"],
                               "boxes": len(lm["boxes"]()),
                               "base_half_px": info["base_half_px"],
                               "top_half_px": info["top_half_px"],
                               "tower_top_y": info["tower_top_y"],
                               "tower_base_y": info["tower_base_y"]}
    print("eiffel_tower ->", OUT / "showcase_eiffel_tower.png")

    # ---- Vietnamese rainy street (night) -------------------------------
    lm = LANDMARKS["rainy_street"]
    ground_y = int(H * 0.85)
    img = _gradient(W, H, lm["sky_top"], lm["sky_bottom"])
    d = ImageDraw.Draw(img, "RGBA")
    # distant buildings (simple dark facades) so the street has a back
    horizon_y = int(H * 0.52)
    for bx, bw, bh, col in ((60, 300, 260, (74, 88, 118)),
                            (420, 380, 330, (66, 80, 110)),
                            (880, 320, 280, (80, 94, 124)),
                            (1260, 340, 310, (66, 80, 110)),
                            (1660, 260, 240, (74, 88, 118))):
        d.rectangle([bx, horizon_y - bh, bx + bw, horizon_y], fill=col)
        for wx in range(bx + 30, bx + bw - 30, 70):
            for wy in range(horizon_y - bh + 30, horizon_y - 40, 70):
                d.rectangle([wx, wy, wx + 26, wy + 34], fill=(255, 200, 90))
    d.rectangle([0, horizon_y, W, H], fill=lm["ground_color"])
    d.rectangle([0, horizon_y, W, horizon_y + 20], fill=(52, 70, 100))
    # bus-stop sign (the motion-test scene's sign)
    d.rectangle([1020, 300, 1060, ground_y], fill=(30, 32, 40))
    d.rectangle([900, 330, 1180, 410], fill=(23, 32, 51))
    d.text((930, 352), "TRẠM XE BUÝT", fill=(255, 211, 78),
           font=_font(34, bold=True))
    feats = lm["draw_2d"](d, W, H, ground_y)
    # v9: the real striped awning (window=True -- the showcase has
    # room; anchored x0=700, w=420, clear of the CA PHE sign at 1152).
    # (Wet-ground reflections already come from the street features'
    # wet_ground -- drawing them twice would double-count the list.)
    awn = draw_awning_2d(d, 700, 120, 420, 66, window=True)
    feats = feats + awn
    # deterministic rain
    for i in range(44):
        x0 = (i * 173 + 53) % 1920
        y0 = (i * 251 + 7 * 19) % 1150 - 35
        d.line([(x0, y0), (x0 - 4, y0 + 20)], fill=(205, 215, 235), width=2)
    # Minh stands at 0.38W so he does not cover the bus-stop sign
    # (0.47-0.61W).
    _draw_character(img, "minh", int(W * 0.38), ground_y, height=560)
    _caption(img, lm["title"])
    img.save(OUT / "showcase_rainy_street.png")
    results["rainy_street"] = {"file": "showcase_rainy_street.png",
                               "features": lm["features"] + feats,
                               "features_drawn": feats,
                               "awning": awn}
    print("rainy_street ->", OUT / "showcase_rainy_street.png")

    (OUT / "showcase.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("showcase.json ->", OUT / "showcase.json")


if __name__ == "__main__":
    main()
