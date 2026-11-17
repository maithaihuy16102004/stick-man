"""Procedural 16:9 backgrounds for the Eiffel Tower story (PIL + numpy).

No photos, no keyframe images: every background is drawn from code so the
scene matches the script (Paris street / hotel interior / train station)
and stays consistent across shots that share a location.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SKY_TOP = (255, 211, 78)      # #FFD34E palette
SKY_MID = (243, 240, 232)     # #F3F0E8
DARK = (23, 32, 51)           # #172033
GREEN = (71, 189, 117)        # #47BD75
RED = (255, 107, 94)          # #FF6B5E
GROUND = (120, 96, 72)


def gradient(w, h, top, bottom):
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    t = np.linspace(0, 1, h)[:, None, None]
    top_a = np.array(top, dtype=float)[None, None, :]
    bot_a = np.array(bottom, dtype=float)[None, None, :]
    arr[:] = (top_a * (1 - t) + bot_a * t).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def eiffel(draw, cx, base_y, height, color=DARK, lw=10):
    """Stylised Eiffel Tower lattice, centred at cx, base at base_y."""
    top_y = base_y - height
    half_base = height * 0.24
    # legs as curved polylines
    for side in (-1, 1):
        pts = []
        for i in range(21):
            u = i / 20
            x = cx + side * half_base * (1 - u) ** 1.6
            y = base_y - u * height
            pts.append((x, y))
        draw.line(pts, fill=color, width=lw, joint="curve")
    # platforms
    for u, wfrac in ((0.32, 0.30), (0.62, 0.20), (0.88, 0.10)):
        y = base_y - u * height
        w = height * wfrac
        draw.rectangle([cx - w, y - 8, cx + w, y + 8], fill=color)
    # spire
    draw.line([(cx, top_y), (cx, top_y - height * 0.10)], fill=color, width=8)
    # lattice cross-bars between the legs
    for i in range(1, 9):
        u = i / 9
        y = base_y - u * height
        half = half_base * (1 - u) ** 1.6
        draw.line([(cx - half, y), (cx + half, y)], fill=color, width=5)
        draw.line([(cx - half, y), (cx + half * 0.55, y - height * 0.045)],
                  fill=color, width=4)
        draw.line([(cx + half, y), (cx - half * 0.55, y - height * 0.045)],
                  fill=color, width=4)


def paris_street(sunset=False):
    img = gradient(W, H, (255, 196, 90) if sunset else (168, 208, 235),
                   (250, 232, 190) if sunset else (243, 240, 232))
    d = ImageDraw.Draw(img, "RGBA")
    # sun
    d.ellipse([1560, 110, 1700, 250], fill=(255, 214, 110, 255))
    # clouds
    for (x, y, s) in [(300, 150, 90), (700, 110, 70), (1250, 190, 80)]:
        d.ellipse([x, y, x + s * 2, y + s], fill=(255, 255, 255, 200))
    # buildings
    for (x, bw, bh, col) in [(0, 260, 380, (196, 168, 132)),
                             (270, 220, 320, (176, 148, 118)),
                             (1500, 240, 360, (188, 160, 126)),
                             (1750, 170, 300, (170, 142, 112))]:
        d.rectangle([x, 780 - bh, x + bw, 780], fill=col)
        for wy in range(780 - bh + 30, 770, 70):
            for wx in range(x + 25, x + bw - 25, 60):
                d.rectangle([wx, wy, wx + 28, wy + 40], fill=(90, 100, 120))
    eiffel(d, 960, 780, 640)
    # street + cobbles
    d.rectangle([0, 780, W, H], fill=(146, 122, 94))
    for y in range(800, 1080, 34):
        for x in range(0, W, 70):
            d.line([(x, y), (x + 60, y)], fill=(120, 98, 74), width=2)
    return img


def hotel_interior():
    img = gradient(W, H, (232, 220, 200), (210, 190, 160))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 780, W, H], fill=(150, 118, 84))  # floor
    d.rectangle([0, 760, W, 790], fill=(120, 90, 60))  # wainscot
    # window with Paris view
    d.rectangle([140, 120, 560, 560], fill=(120, 90, 60))
    d.rectangle([160, 140, 540, 540], fill=(168, 208, 235))
    eiffel(d, 350, 540, 330, color=(60, 70, 90), lw=6)
    d.line([(350, 140), (350, 540)], fill=(120, 90, 60), width=8)
    d.line([(160, 340), (540, 340)], fill=(120, 90, 60), width=8)
    # door
    d.rectangle([1560, 180, 1800, 780], fill=(96, 66, 44))
    d.ellipse([1760, 480, 1780, 500], fill=(255, 211, 78))
    # table + lamp
    d.rectangle([700, 700, 1250, 730], fill=(96, 66, 44))
    d.rectangle([960, 730, 990, 780], fill=(96, 66, 44))
    d.ellipse([880, 560, 1070, 700], fill=(255, 211, 78, 60))  # glow
    d.polygon([(950, 620), (1020, 620), (1000, 560), (970, 560)], fill=(255, 107, 94))
    d.rectangle([980, 620, 990, 700], fill=DARK)
    return img


def station():
    img = gradient(W, H, (150, 190, 220), (220, 215, 200))
    d = ImageDraw.Draw(img, "RGBA")
    # roof beams
    for x in range(0, W, 240):
        d.line([(x, 0), (x + 120, 220)], fill=(90, 80, 70), width=14)
    d.rectangle([0, 220, W, 250], fill=(90, 80, 70))
    # sign
    f = ImageFont.truetype(FONT, 72)
    d.rectangle([700, 300, 1220, 400], fill=DARK)
    d.text((960, 350), "GARE · PARIS", font=f, fill=(255, 211, 78), anchor="mm")
    # tracks + platform
    d.rectangle([0, 780, W, H], fill=(140, 130, 120))
    d.rectangle([0, 700, W, 780], fill=(90, 84, 78))
    for x in range(0, W, 120):
        d.line([(x, 700), (x, 780)], fill=(120, 114, 106), width=3)
    return img


def draw_train(d, x, y, w=900, h=260, color=RED):
    """Train body at (x,y) top-left; returns wheel positions for animation."""
    d.rounded_rectangle([x, y, x + w, y + h], radius=30, fill=color)
    d.rectangle([x, y + h - 50, x + w, y + h], fill=DARK)
    for i in range(5):
        wx = x + 70 + i * 170
        d.rounded_rectangle([wx, y + 40, wx + 120, y + 130], radius=12,
                            fill=(220, 235, 245))
    wheels = [(x + 120 + i * 220, y + h + 18) for i in range(4)]
    for (wx, wy) in wheels:
        d.ellipse([wx - 26, wy - 26, wx + 26, wy + 26], fill=DARK)
        d.ellipse([wx - 10, wy - 10, wx + 10, wy + 10], fill=(160, 160, 160))
    return wheels
