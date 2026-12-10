"""Generate original CC0 texture atlases for the VEBAY diorama / infrastructure / military / FX kit.

Each atlas is 1024x1024, split into a 4x4 grid of 256px cells.  Cell (cx, cy) is
addressed with cy counted from the TOP of the image; the Blender builder converts
that to UV space.  Everything is drawn procedurally (no third-party art, no logos,
no trademarked emblems such as the Red Cross).

Usage:  python tools/build_blocky_kit_textures.py [--out assets/3d/textures/blocky_kit]
"""
from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

CELL = 256
SIZE = CELL * 4
ROOT = Path(__file__).resolve().parents[1]


# ----------------------------------------------------------------- helpers
def new_atlas(bg=(200, 200, 200)) -> Image.Image:
    return Image.new("RGBA", (SIZE, SIZE), bg + (255,))


def box(cx: int, cy: int, w: int = 1, h: int = 1) -> tuple[int, int, int, int]:
    return (cx * CELL, cy * CELL, (cx + w) * CELL, (cy + h) * CELL)


def fill(img, cell, rgb):
    ImageDraw.Draw(img).rectangle(box(*cell), fill=rgb)


def shade(rgb, k):
    return tuple(max(0, min(255, int(c * k))) for c in rgb)


def brighten_albedo(img: Image.Image, gain: float = 1.15) -> Image.Image:
    """Apply a soft-knee sRGB albedo brightness lift without clipping whites or altering alpha."""
    if gain <= 1.0:
        return img
    knee = 190.0
    k0 = min(255.0, knee * gain)
    lut = []
    for v in range(256):
        if v < knee:
            lut.append(int(round(min(255.0, v * gain))))
        else:
            t = (v - knee) / (255.0 - knee)
            lut.append(int(round(k0 + (255.0 - k0) * t)))
    r, g, b, a = img.convert("RGBA").split()
    return Image.merge("RGBA", (r.point(lut), g.point(lut), b.point(lut), a))


def noise_fill(img, cell, rgb, amp=10, seed=1):
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box(*cell)
    px = img.load()
    for y in range(y0, y1):
        for x in range(x0, x1):
            d = rnd.randint(-amp, amp)
            px[x, y] = tuple(max(0, min(255, c + d)) for c in rgb) + (255,)


def checker(img, cell, a, b, n=6):
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    s = (x1 - x0) / n
    for i in range(n):
        for j in range(n):
            d.rectangle((x0 + i * s, y0 + j * s, x0 + (i + 1) * s, y0 + (j + 1) * s), fill=a if (i + j) % 2 == 0 else b)
    # plaid cross-lines for a flannel look
    for i in range(n):
        xm = x0 + (i + 0.5) * s
        d.line((xm, y0, xm, y1), fill=shade(b, 0.7), width=3)


def stripes(img, cell, a, b, n=8, vertical=False):
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    s = ((x1 - x0) if vertical else (y1 - y0)) / n
    for i in range(n):
        c = a if i % 2 == 0 else b
        if vertical:
            d.rectangle((x0 + i * s, y0, x0 + (i + 1) * s, y1), fill=c)
        else:
            d.rectangle((x0, y0 + i * s, x1, y0 + (i + 1) * s), fill=c)


def dots(img, cell, bg, dot, n=5, r=11):
    fill(img, cell, bg)
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    s = (x1 - x0) / n
    for i in range(n):
        for j in range(n):
            ox = s * 0.5 if j % 2 else 0
            cx_ = x0 + (i + 0.5) * s + ox
            cy_ = y0 + (j + 0.5) * s
            if cx_ < x1 - 4:
                d.ellipse((cx_ - r, cy_ - r, cx_ + r, cy_ + r), fill=dot)


def camo(img, cell, base, blobs, seed=3):
    fill(img, cell, base)
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    for _ in range(26):
        c = rnd.choice(blobs)
        cx_, cy_ = rnd.randint(x0, x1), rnd.randint(y0, y1)
        rw, rh = rnd.randint(18, 46), rnd.randint(12, 34)
        d.ellipse((cx_ - rw, cy_ - rh, cx_ + rw, cy_ + rh), fill=c)


def face(img, cell, skin, style="happy", brow=(40, 26, 20)):
    """Expressive blocky-avatar face: big glossy eyes, bold brows, readable mouth."""
    fill(img, cell, skin)
    x0, y0, _, _ = box(*cell)
    d = ImageDraw.Draw(img)
    ex = (x0 + 82, x0 + 174)
    ey = y0 + 118
    for cx_ in ex:
        d.ellipse((cx_ - 17, ey - 22, cx_ + 17, ey + 22), fill=(20, 18, 22))
        d.ellipse((cx_ - 8, ey - 15, cx_ + 2, ey - 3), fill=(255, 255, 255))
    if style == "lashes":
        for cx_ in ex:
            for k in (-14, -4, 6):
                d.line((cx_ + k, ey - 22, cx_ + k - 6, ey - 32), fill=(20, 18, 22), width=4)
    if style == "elder":
        for cx_ in ex:
            d.rectangle((cx_ - 30, ey - 30, cx_ + 30, ey + 28), outline=(60, 60, 70), width=5)
        d.line((ex[0] + 30, ey - 6, ex[1] - 30, ey - 6), fill=(60, 60, 70), width=5)
    # eyebrows
    if style in ("smirk", "happy", "kid"):
        d.line((ex[0] - 26, ey - 46, ex[0] + 20, ey - 38), fill=brow, width=11)
        d.line((ex[1] - 20, ey - 34 if style == "smirk" else ey - 38, ex[1] + 26, ey - 48), fill=brow, width=11)
    elif style == "serious":
        d.line((ex[0] - 26, ey - 46, ex[0] + 22, ey - 34), fill=brow, width=12)
        d.line((ex[1] - 22, ey - 34, ex[1] + 26, ey - 46), fill=brow, width=12)
    elif style == "elder":
        d.line((ex[0] - 24, ey - 44, ex[0] + 20, ey - 44), fill=(225, 225, 225), width=10)
        d.line((ex[1] - 20, ey - 44, ex[1] + 24, ey - 44), fill=(225, 225, 225), width=10)
    else:
        d.line((ex[0] - 22, ey - 42, ex[0] + 20, ey - 40), fill=brow, width=8)
        d.line((ex[1] - 20, ey - 40, ex[1] + 22, ey - 42), fill=brow, width=8)
    # mouth
    my = y0 + 182
    if style == "smirk":
        d.arc((x0 + 92, my - 34, x0 + 186, my + 20), 15, 120, fill=(70, 30, 30), width=9)
    elif style == "serious":
        d.line((x0 + 100, my, x0 + 156, my - 2), fill=(70, 30, 30), width=9)
    elif style in ("happy", "kid", "lashes", "elder"):
        d.chord((x0 + 88, my - 30, x0 + 168, my + 26), 0, 180, fill=(90, 26, 30))
        d.chord((x0 + 100, my - 4, x0 + 156, my + 22), 0, 180, fill=(230, 110, 120))
    if style in ("kid", "lashes"):
        for cx_ in ex:
            d.ellipse((cx_ - 22, ey + 34, cx_ + 10, ey + 50), fill=shade(skin, 0.86) + (255,))


def window_grid(img, cell, wall, cols, rows, lit=(255, 222, 92), dark=(36, 52, 92), seed=7,
                lit_ratio=0.62, frame=None, margin=10):
    fill(img, cell, wall)
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    cw = (x1 - x0 - 2 * margin) / cols
    rh = (y1 - y0 - 2 * margin) / rows
    for r in range(rows):
        for c in range(cols):
            wx0 = x0 + margin + c * cw + cw * 0.16
            wy0 = y0 + margin + r * rh + rh * 0.18
            wx1 = wx0 + cw * 0.68
            wy1 = wy0 + rh * 0.62
            col = lit if rnd.random() < lit_ratio else dark
            d.rectangle((wx0, wy0, wx1, wy1), fill=col)
            if frame:
                d.rectangle((wx0, wy0, wx1, wy1), outline=frame, width=2)


def bricks(img, cell, brick=(168, 74, 52), mortar=(214, 196, 170), seed=5):
    fill(img, cell, mortar)
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    bh, bw = 16, 40
    for r, y in enumerate(range(y0, y1, bh)):
        off = (bw // 2) if r % 2 else 0
        for x in range(x0 - off, x1, bw):
            c = shade(brick, rnd.uniform(0.86, 1.1))
            d.rectangle((max(x0, x + 2), y + 2, min(x1, x + bw - 2), y + bh - 2), fill=c)


def roof_tiles(img, cell, base=(206, 92, 52)):
    fill(img, cell, base)
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    for y in range(y0, y1, 22):
        d.line((x0, y, x1, y), fill=shade(base, 0.72), width=4)
        for x in range(x0 + (11 if (y // 22) % 2 else 0), x1, 22):
            d.line((x, y, x, y + 22), fill=shade(base, 0.82), width=2)


def facade_house(img, cell, wall, shutter, door=(120, 72, 40)):
    """Townhouse front: 2 floors x 2 windows with shutters + door."""
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    for r, wy in enumerate((y0 + 30, y0 + 140)):
        for wx in (x0 + 40, x0 + 150):
            if r == 1 and wx == x0 + 150:
                d.rectangle((wx + 6, wy - 10, wx + 62, y1 - 4), fill=door)
                d.ellipse((wx + 48, wy + 40, wx + 56, wy + 48), fill=(220, 190, 80))
                continue
            d.rectangle((wx - 16, wy, wx - 2, wy + 70), fill=shutter)
            d.rectangle((wx + 62, wy, wx + 76, wy + 70), fill=shutter)
            d.rectangle((wx, wy, wx + 60, wy + 70), fill=(250, 246, 232))
            d.rectangle((wx + 5, wy + 5, wx + 55, wy + 65), fill=(70, 110, 160))
            d.line((wx + 30, wy, wx + 30, wy + 70), fill=(250, 246, 232), width=5)
            d.line((wx, wy + 35, wx + 60, wy + 35), fill=(250, 246, 232), width=5)


def glow(img, cell, inner, outer):
    x0, y0, x1, y1 = box(*cell)
    layer = Image.new("RGBA", (CELL, CELL), outer + (255,))
    d = ImageDraw.Draw(layer)
    for k in range(12, 0, -1):
        t = k / 12
        c = tuple(int(outer[i] * t + inner[i] * (1 - t)) for i in range(3))
        r = int(CELL * 0.5 * t)
        d.ellipse((CELL // 2 - r, CELL // 2 - r, CELL // 2 + r, CELL // 2 + r), fill=c + (255,))
    img.paste(layer.filter(ImageFilter.GaussianBlur(6)), (x0, y0))


def text_sign(img, cell, bg, fg, label):
    fill(img, cell, bg)
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    d.rectangle((x0 + 8, y0 + 8, x1 - 8, y1 - 8), outline=fg, width=6)
    # simple block letters via default font scaled
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(str(ROOT / "assets" / "fonts" / "be_vietnam_pro" / "BeVietnamPro-Bold.ttf"), 64)
    except Exception:
        font = None
    tw = d.textlength(label, font=font) if font else len(label) * 8
    d.text((x0 + (CELL - tw) / 2, y0 + CELL / 2 - 40), label, fill=fg, font=font)


# ----------------------------------------------------------- infrastructure
def build_infra_atlases() -> dict[str, Image.Image]:
    out: dict[str, Image.Image] = {}

    a = new_atlas()  # apartment tower 14 floors (Begich-style)
    window_grid(a, (0, 0), (236, 228, 200), cols=6, rows=14, frame=(150, 120, 80))
    window_grid(a, (1, 0), (226, 218, 190), cols=4, rows=14, seed=9, frame=(150, 120, 80))
    fill(a, (2, 0), (150, 112, 74))        # roof / parapet
    fill(a, (3, 0), (196, 40, 36))         # entrance canopy red
    fill(a, (0, 1), (110, 84, 60))         # podium base
    fill(a, (1, 1), (255, 236, 150))       # door glow
    fill(a, (2, 1), (60, 64, 72))          # rooftop machinery
    fill(a, (3, 1), (240, 240, 240))
    out["vebay_infra_apartment_tower"] = a

    t = new_atlas()  # brick townhouses
    bricks(t, (0, 0))
    facade_house(t, (0, 0), None, (40, 110, 70))
    bricks(t, (1, 0), brick=(196, 160, 96), seed=8)
    facade_house(t, (1, 0), None, (52, 82, 150))
    bricks(t, (2, 0), brick=(150, 64, 48), seed=9)
    facade_house(t, (2, 0), None, (220, 200, 90))
    bricks(t, (3, 0), seed=10)
    roof_tiles(t, (0, 1))
    fill(t, (1, 1), (236, 230, 214))       # trim
    fill(t, (2, 1), (120, 72, 40))         # wood
    roof_tiles(t, (3, 1), base=(120, 120, 130))
    out["vebay_infra_brick_townhouses"] = t

    p = new_atlas()  # tunnel portal + road + traffic light + clock
    noise_fill(p, (0, 0), (176, 176, 170), amp=12, seed=21)  # concrete
    fill(p, (1, 0), (16, 16, 20))           # tunnel void
    x0, y0, x1, y1 = box(1, 0)
    dd = ImageDraw.Draw(p)
    dd.rectangle((x0 + 110, y0 + 150, x0 + 146, y0 + 170), fill=(255, 200, 80))  # inner light
    text_sign(p, (2, 0), (40, 76, 160), (255, 255, 255), "TUNNEL")
    fill(p, (3, 0), (58, 60, 66))           # asphalt
    x0, y0, x1, y1 = box(3, 0)
    for yy in range(y0 + 10, y1, 60):
        dd.rectangle((x0 + 122, yy, x0 + 134, yy + 32), fill=(250, 210, 40))
    dd.rectangle((x0 + 6, y0, x0 + 14, y1), fill=(240, 240, 240))
    dd.rectangle((x1 - 14, y0, x1 - 6, y1), fill=(240, 240, 240))
    fill(p, (0, 1), (34, 34, 38))           # signal housing
    glow(p, (1, 1), (180, 255, 190), (30, 200, 90))   # green lamp
    glow(p, (2, 1), (255, 200, 190), (230, 40, 40))   # red lamp
    fill(p, (3, 1), (250, 250, 250))        # clock face
    x0, y0, x1, y1 = box(3, 1)
    for k in range(12):
        ang = k * math.pi / 6
        cx_, cy_ = x0 + 128 + 100 * math.sin(ang), y0 + 128 - 100 * math.cos(ang)
        dd.rectangle((cx_ - 6, cy_ - 6, cx_ + 6, cy_ + 6), fill=(30, 30, 34))
    dd.line((x0 + 128, y0 + 128, x0 + 128, y0 + 48), fill=(30, 30, 34), width=8)
    dd.line((x0 + 128, y0 + 128, x0 + 176, y0 + 160), fill=(200, 30, 30), width=8)
    noise_fill(p, (0, 2), (238, 240, 246), amp=6, seed=22)  # snow
    fill(p, (1, 2), (90, 92, 98))           # metal pole
    out["vebay_infra_tunnel_portal"] = p

    b = new_atlas()  # bridge
    noise_fill(b, (0, 0), (186, 184, 178), amp=10, seed=31)
    fill(b, (1, 0), (58, 60, 66))
    x0, y0, x1, y1 = box(1, 0)
    dd = ImageDraw.Draw(b)
    for xx in range(x0 + 10, x1, 60):
        dd.rectangle((xx, y0 + 122, xx + 32, y0 + 134), fill=(250, 250, 250))
    fill(b, (2, 0), (210, 60, 40))          # railing
    fill(b, (3, 0), (120, 120, 126))
    out["vebay_infra_bridge_span"] = b

    c = new_atlas()  # port crane + containers
    fill(c, (0, 0), (232, 84, 40))          # crane orange
    fill(c, (1, 0), (40, 40, 46))
    for i, col in enumerate([(30, 110, 170), (200, 50, 40), (30, 140, 90), (230, 170, 40)]):
        cell = (i, 1)
        fill(c, cell, col)
        x0, y0, x1, y1 = box(*cell)
        dd = ImageDraw.Draw(c)
        for xx in range(x0 + 6, x1, 16):
            dd.line((xx, y0, xx, y1), fill=shade(col, 0.72), width=4)
    fill(c, (2, 0), (186, 186, 190))
    out["vebay_infra_port_crane"] = c

    ap = new_atlas()  # airport tower + runway
    fill(ap, (0, 0), (226, 228, 232))
    window_grid(ap, (1, 0), (226, 228, 232), cols=8, rows=1, lit=(90, 170, 220), dark=(60, 120, 170), lit_ratio=1.0, margin=4)
    fill(ap, (2, 0), (56, 58, 64))          # runway asphalt
    x0, y0, x1, y1 = box(2, 0)
    dd = ImageDraw.Draw(ap)
    for yy in range(y0 + 8, y1, 48):
        dd.rectangle((x0 + 120, yy, x0 + 136, yy + 26), fill=(250, 250, 250))
    for xx in range(x0 + 30, x1 - 20, 26):
        dd.rectangle((xx, y0 + 6, xx + 12, y0 + 46), fill=(250, 250, 250))
    fill(ap, (3, 0), (200, 60, 40))
    out["vebay_infra_airport_tower"] = ap

    f = new_atlas()  # factory
    window_grid(f, (0, 0), (176, 182, 188), cols=8, rows=2, lit=(220, 230, 240), dark=(110, 130, 150), lit_ratio=0.5)
    fill(f, (1, 0), (120, 130, 140))
    stripes(f, (2, 0), (230, 230, 230), (210, 50, 40), n=8)  # chimney bands
    fill(f, (3, 0), (90, 96, 104))
    out["vebay_infra_factory"] = f

    pg = new_atlas()  # Vietnamese pagoda
    fill(pg, (0, 0), (186, 52, 40))         # lacquer red pillars
    roof_tiles(pg, (1, 0), base=(56, 92, 74))  # green glazed tiles
    fill(pg, (2, 0), (230, 190, 70))        # gold trim
    noise_fill(pg, (3, 0), (200, 192, 176), amp=8, seed=41)  # stone base
    fill(pg, (0, 1), (240, 226, 196))       # plaster wall
    out["vebay_infra_pagoda"] = pg

    lh = new_atlas()  # lighthouse
    stripes(lh, (0, 0), (250, 250, 250), (210, 40, 40), n=6)
    glow(lh, (1, 0), (255, 255, 220), (255, 200, 60))
    fill(lh, (2, 0), (40, 40, 46))
    noise_fill(lh, (3, 0), (150, 146, 140), amp=10, seed=51)
    out["vebay_infra_lighthouse"] = lh

    h = new_atlas()  # hospital (blue H sign, NO red-cross emblem)
    window_grid(h, (0, 0), (244, 246, 250), cols=6, rows=5, lit=(170, 210, 236), dark=(110, 150, 190), lit_ratio=0.7)
    text_sign(h, (1, 0), (30, 110, 200), (255, 255, 255), "H")
    fill(h, (2, 0), (200, 206, 214))
    fill(h, (3, 0), (120, 180, 220))
    out["vebay_infra_hospital"] = h

    lb = new_atlas()  # library / school
    noise_fill(lb, (0, 0), (232, 222, 196), amp=6, seed=61)
    fill(lb, (1, 0), (246, 242, 230))       # columns
    roof_tiles(lb, (2, 0), base=(150, 70, 48))
    window_grid(lb, (3, 0), (232, 222, 196), cols=4, rows=2, lit=(250, 220, 140), dark=(90, 110, 140), lit_ratio=0.6)
    out["vebay_infra_library"] = lb

    wt = new_atlas()  # wind turbine
    fill(wt, (0, 0), (240, 242, 246))
    fill(wt, (1, 0), (210, 60, 40))
    out["vebay_infra_wind_turbine"] = wt

    mb = new_atlas()  # military base (hangar + radar dome)
    noise_fill(mb, (0, 0), (120, 128, 108), amp=8, seed=71)
    fill(mb, (1, 0), (236, 238, 240))
    fill(mb, (2, 0), (40, 44, 40))
    fill(mb, (3, 0), (80, 86, 72))
    out["vebay_infra_military_base"] = mb

    fl = new_atlas()  # flagpole with VN flag (red field, yellow star)
    fill(fl, (0, 0), (200, 200, 206))
    fill(fl, (1, 0), (218, 37, 29))
    x0, y0, x1, y1 = box(1, 0)
    dd = ImageDraw.Draw(fl)
    cx_, cy_, R = x0 + 128, y0 + 128, 70
    star = []
    for k in range(10):
        r = R if k % 2 == 0 else R * 0.4
        ang = -math.pi / 2 + k * math.pi / 5
        star.append((cx_ + r * math.cos(ang), cy_ + r * math.sin(ang)))
    dd.polygon(star, fill=(255, 221, 0))
    out["vebay_infra_flagpole_vn"] = fl
    return out


# ------------------------------------------------------------ military / FX
def build_fx_atlases() -> dict[str, Image.Image]:
    out: dict[str, Image.Image] = {}
    j = new_atlas()  # fighter jet (generic, no national markings)
    noise_fill(j, (0, 0), (150, 158, 166), amp=5, seed=81)
    x0, y0, x1, y1 = box(0, 0)
    dd = ImageDraw.Draw(j)
    for yy in range(y0 + 20, y1, 46):
        dd.line((x0, yy, x1, yy), fill=(120, 128, 136), width=2)
    noise_fill(j, (1, 0), (126, 134, 142), amp=5, seed=82)
    fill(j, (2, 0), (30, 40, 56))           # canopy glass
    x0, y0, x1, y1 = box(2, 0)
    dd.ellipse((x0 + 40, y0 + 40, x0 + 120, y0 + 90), fill=(120, 150, 190))
    fill(j, (3, 0), (46, 46, 50))           # nozzle
    glow(j, (0, 1), (255, 250, 220), (255, 120, 30))  # afterburner
    out["vebay_mil_fighter_jet"] = j

    m = new_atlas()  # cruise missile
    fill(m, (0, 0), (240, 240, 242))
    fill(m, (1, 0), (200, 40, 36))
    fill(m, (2, 0), (60, 62, 68))
    glow(m, (3, 0), (255, 250, 220), (255, 130, 40))
    out["vebay_mil_cruise_missile"] = m

    cv = new_atlas()  # aircraft carrier
    fill(cv, (0, 0), (118, 124, 132))       # hull gray
    fill(cv, (1, 0), (70, 74, 80))          # flight deck
    x0, y0, x1, y1 = box(1, 0)
    dd = ImageDraw.Draw(cv)
    for yy in range(y0 + 10, y1, 40):
        dd.rectangle((x0 + 124, yy, x0 + 132, yy + 22), fill=(250, 250, 250))
    dd.line((x0 + 20, y1 - 10, x1 - 40, y0 + 30), fill=(240, 210, 40), width=4)
    window_grid(cv, (2, 0), (150, 156, 162), cols=4, rows=4, lit=(40, 50, 60), dark=(40, 50, 60), lit_ratio=1.0)
    fill(cv, (3, 0), (130, 40, 36))         # boot topping
    out["vebay_mil_aircraft_carrier"] = cv

    ex = new_atlas((0, 0, 0))  # explosion
    glow(ex, (0, 0), (255, 252, 220), (255, 196, 40))   # core
    glow(ex, (1, 0), (255, 200, 80), (240, 96, 20))     # flame
    glow(ex, (2, 0), (240, 120, 40), (150, 40, 16))     # outer flame
    noise_fill(ex, (3, 0), (56, 52, 50), amp=12, seed=91)  # smoke
    noise_fill(ex, (0, 1), (96, 90, 86), amp=12, seed=92)  # light smoke
    out["vebay_fx_explosion_fireball"] = ex

    pin = new_atlas()  # map pin with star
    glow(pin, (0, 0), (255, 246, 190), (255, 196, 40))
    fill(pin, (1, 0), (255, 255, 255))
    out["vebay_fx_map_pin_star"] = pin
    return out


# ----------------------------------------------------------- v2 expansion (11)
def _ribbed_container(img, cell, col):
    fill(img, cell, col)
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    for xx in range(x0 + 8, x1, 18):
        d.line((xx, y0, xx, y1), fill=shade(col, 0.76), width=4)
        d.line((xx + 4, y0, xx + 4, y1), fill=shade(col, 1.12), width=2)
    d.rectangle((x0 + 6, y0 + 6, x1 - 6, y1 - 6), outline=shade(col, 0.65), width=4)


def _whale_face(img, cell, bg=(54, 156, 238)):
    fill(img, cell, bg)
    x0, y0, x1, y1 = box(*cell)
    d = ImageDraw.Draw(img)
    for cx_ in (x0 + 74, x0 + 182):
        cy_ = y0 + 112
        d.ellipse((cx_ - 20, cy_ - 22, cx_ + 20, cy_ + 22), fill=(18, 24, 34))
        d.ellipse((cx_ - 9, cy_ - 14, cx_ + 4, cy_ - 1), fill=(255, 255, 255))
        d.ellipse((cx_ + 4, cy_ + 4, cx_ + 11, cy_ + 11), fill=(220, 240, 255))
        d.ellipse((cx_ - 26, cy_ + 26, cx_ + 6, cy_ + 42), fill=(116, 196, 250))
    d.arc((x0 + 86, y0 + 148, x0 + 170, y0 + 204), 10, 170, fill=(24, 38, 62), width=8)


def build_expansion_atlases() -> dict[str, Image.Image]:
    out: dict[str, Image.Image] = {}

    cs = new_atlas()  # vebay_veh_container_ship
    fill(cs, (0, 0), (216, 46, 42))        # crimson lower hull
    fill(cs, (1, 0), (34, 62, 118))        # navy freeboard
    window_grid(cs, (2, 0), (242, 246, 250), cols=4, rows=2, lit=(64, 138, 212), dark=(32, 68, 118), lit_ratio=0.85, margin=12)
    noise_fill(cs, (3, 0), (152, 162, 174), amp=6, seed=101)
    for idx, col in enumerate(((238, 72, 58), (48, 152, 238), (255, 208, 52), (46, 178, 112))):
        _ribbed_container(cs, (idx, 1), col)
    out["vebay_veh_container_ship"] = cs

    cb = new_atlas()  # vebay_veh_car_blocky (rescue/city car, no medical emblem)
    fill(cb, (0, 0), (236, 56, 44))
    x0, y0, x1, y1 = box(0, 0)
    ImageDraw.Draw(cb).rectangle((x0, y0 + 108, x1, y0 + 148), fill=(248, 250, 252))
    fill(cb, (1, 0), (244, 246, 250))
    fill(cb, (2, 0), (116, 198, 246))      # windshield glass
    x0, y0, x1, y1 = box(2, 0)
    ImageDraw.Draw(cb).line((x0 + 24, y0 + 24, x0 + 96, y0 + 96), fill=(235, 250, 255), width=12)
    fill(cb, (3, 0), (220, 224, 232))      # grille/headlight strip
    x0, y0, x1, y1 = box(3, 0)
    dd = ImageDraw.Draw(cb)
    dd.rectangle((x0 + 14, y0 + 80, x0 + 68, y0 + 148), fill=(255, 232, 120))
    dd.rectangle((x0 + 188, y0 + 80, x0 + 242, y0 + 148), fill=(255, 232, 120))
    dd.rectangle((x0 + 82, y0 + 92, x0 + 174, y0 + 150), fill=(48, 54, 64))
    x0, y0, x1, y1 = box(0, 1)
    dd.rectangle((x0, y0, x0 + 128, y1), fill=(244, 48, 48))
    dd.rectangle((x0 + 128, y0, x1, y1), fill=(40, 132, 246))
    fill(cb, (1, 1), (38, 40, 44))         # tire rubber
    fill(cb, (2, 1), (202, 208, 218))      # wheel rim
    out["vebay_veh_car_blocky"] = cb

    sat = new_atlas()  # vebay_space_satellite
    noise_fill(sat, (0, 0), (236, 184, 54), amp=12, seed=102)
    x0, y0, x1, y1 = box(0, 0)
    dd = ImageDraw.Draw(sat)
    for g in range(x0 + 32, x1, 64):
        dd.line((g, y0, g, y1), fill=(196, 144, 34), width=3)
        dd.line((x0, y0 + (g - x0), x1, y0 + (g - x0)), fill=(196, 144, 34), width=3)
    fill(sat, (1, 0), (36, 138, 245))      # solar wing blue
    x0, y0, x1, y1 = box(1, 0)
    for k in range(1, 4):
        dd.line((x0 + k * 64, y0, x0 + k * 64, y1), fill=(220, 235, 250), width=4)
        dd.line((x0, y0 + k * 64, x1, y0 + k * 64), fill=(220, 235, 250), width=4)
    fill(sat, (2, 0), (240, 244, 248))      # dish white
    fill(sat, (3, 0), (62, 68, 78))        # dark metal
    glow(sat, (0, 1), (180, 252, 255), (48, 188, 238))
    out["vebay_space_satellite"] = sat

    wh = new_atlas()  # vebay_bio_blue_whale
    noise_fill(wh, (0, 0), (54, 156, 238), amp=7, seed=103)
    stripes(wh, (1, 0), (228, 246, 255), (194, 224, 246), n=8, vertical=True)
    _whale_face(wh, (2, 0), bg=(54, 156, 238))
    fill(wh, (3, 0), (36, 114, 186))
    fill(wh, (0, 1), (242, 252, 255))
    out["vebay_bio_blue_whale"] = wh

    vol = new_atlas()  # vebay_env_volcano_mountain
    noise_fill(vol, (0, 0), (136, 126, 118), amp=12, seed=104)
    noise_fill(vol, (1, 0), (245, 250, 255), amp=5, seed=105)
    glow(vol, (2, 0), (255, 230, 90), (235, 74, 24))
    noise_fill(vol, (3, 0), (64, 58, 56), amp=8, seed=106)
    out["vebay_env_volcano_mountain"] = vol

    tr = new_atlas()  # vebay_env_tree_cluster
    noise_fill(tr, (0, 0), (52, 168, 88), amp=8, seed=107)
    noise_fill(tr, (1, 0), (38, 142, 74), amp=8, seed=108)
    noise_fill(tr, (2, 0), (78, 188, 96), amp=8, seed=109)
    fill(tr, (3, 0), (52, 168, 88))
    x0, y0, x1, y1 = box(3, 0)
    ImageDraw.Draw(tr).rectangle((x0, y0, x1, y0 + 150), fill=(244, 250, 255))
    noise_fill(tr, (0, 1), (128, 82, 48), amp=10, seed=110)
    noise_fill(tr, (1, 1), (88, 166, 76), amp=10, seed=111)
    out["vebay_env_tree_cluster"] = tr

    ice = new_atlas()  # vebay_env_iceberg
    noise_fill(ice, (0, 0), (248, 253, 255), amp=4, seed=112)
    noise_fill(ice, (1, 0), (196, 238, 250), amp=6, seed=113)
    noise_fill(ice, (2, 0), (88, 214, 236), amp=8, seed=114)
    fill(ice, (3, 0), (56, 168, 206))
    out["vebay_env_iceberg"] = ice

    pyr = new_atlas()  # vebay_landmark_pyramid
    bricks(pyr, (0, 0), brick=(242, 202, 112), mortar=(216, 174, 92), seed=115)
    bricks(pyr, (1, 0), brick=(214, 168, 84), mortar=(188, 142, 68), seed=116)
    glow(pyr, (2, 0), (255, 240, 150), (255, 208, 64))
    fill(pyr, (3, 0), (46, 36, 28))
    x0, y0, x1, y1 = box(3, 0)
    ImageDraw.Draw(pyr).rectangle((x0 + 8, y0 + 8, x1 - 8, y1 - 8), outline=(232, 186, 86), width=8)
    noise_fill(pyr, (0, 1), (236, 198, 126), amp=8, seed=117)
    out["vebay_landmark_pyramid"] = pyr

    dam = new_atlas()  # vebay_infra_hydro_dam
    noise_fill(dam, (0, 0), (212, 218, 224), amp=7, seed=118)
    x0, y0, x1, y1 = box(0, 0)
    dd = ImageDraw.Draw(dam)
    for xx in range(x0 + 32, x1, 64):
        dd.line((xx, y0, xx, y1), fill=(176, 184, 192), width=3)
    fill(dam, (1, 0), (68, 74, 82))
    x0, y0, x1, y1 = box(1, 0)
    for xx in range(x0 + 12, x1, 48):
        dd.rectangle((xx, y0 + 122, xx + 28, y0 + 134), fill=(250, 250, 250))
    stripes(dam, (2, 0), (52, 178, 242), (98, 212, 252), n=10, vertical=True)
    noise_fill(dam, (3, 0), (242, 250, 255), amp=8, seed=119)
    fill(dam, (0, 1), (230, 150, 48))
    out["vebay_infra_hydro_dam"] = dam

    hud = new_atlas()  # vebay_fx_hud_ring
    glow(hud, (0, 0), (180, 252, 255), (32, 212, 245))
    glow(hud, (1, 0), (255, 242, 170), (255, 214, 64))
    fill(hud, (2, 0), (245, 252, 255))
    out["vebay_fx_hud_ring"] = hud

    rx = new_atlas()  # vebay_fx_red_cross (diagonal 45-deg X strategic marker)
    glow(rx, (0, 0), (255, 190, 180), (242, 44, 44))
    glow(rx, (1, 0), (255, 236, 150), (255, 196, 48))
    fill(rx, (2, 0), (255, 244, 240))
    out["vebay_fx_red_cross"] = rx

    # --- V23.2 10 new contextual vehicles & diorama infrastructure assets ---
    hst = new_atlas()  # vebay_veh_highspeed_train
    noise_fill(hst, (0, 0), (244, 247, 252), amp=4, seed=120)     # aerodynamic white shell
    fill(hst, (1, 0), (28, 86, 196))                              # cobalt stripe
    ImageDraw.Draw(hst).rectangle((CELL, 88, CELL * 2, 168), fill=(22, 34, 62))  # tinted window band
    glow(hst, (2, 0), (255, 248, 175), (245, 158, 11))            # nose amber light
    noise_fill(hst, (3, 0), (54, 62, 74), amp=5, seed=121)        # bogie & pantograph dark steel
    out["vebay_veh_highspeed_train"] = hst

    air = new_atlas()  # vebay_veh_passenger_airliner
    noise_fill(air, (0, 0), (245, 248, 252), amp=4, seed=122)     # fuselage & wings white
    fill(air, (1, 0), (218, 226, 236))                            # wing aluminum
    fill(air, (2, 0), (24, 96, 204))                              # cobalt-amber tail livery
    ImageDraw.Draw(air).rectangle((CELL * 2, 0, CELL * 3, 72), fill=(245, 158, 11))
    fill(air, (3, 0), (42, 52, 68))                               # cockpit glass & turbofan intakes
    out["vebay_veh_passenger_airliner"] = air

    otk = new_atlas()  # vebay_veh_oil_tanker
    fill(otk, (0, 0), (168, 42, 38))                              # crimson waterline boot
    noise_fill(otk, (1, 0), (28, 38, 56), amp=6, seed=123)        # deep navy freeboard
    noise_fill(otk, (2, 0), (176, 52, 44), amp=8, seed=124)       # rust-crimson tanker deck
    noise_fill(otk, (3, 0), (222, 228, 236), amp=5, seed=125)     # bridge & pipe manifolds
    out["vebay_veh_oil_tanker"] = otk

    des = new_atlas()  # vebay_mil_naval_destroyer
    noise_fill(des, (0, 0), (108, 118, 130), amp=6, seed=126)     # naval stealth grey hull
    noise_fill(des, (1, 0), (76, 86, 98), amp=5, seed=127)        # dark combat deck & radar
    fill(des, (2, 0), (212, 218, 226))                            # turret / mast steel
    fill(des, (3, 0), (62, 70, 82))                               # helipad w/ white circle
    x0, y0, x1, y1 = box(3, 0)
    ImageDraw.Draw(des).ellipse((x0 + 36, y0 + 36, x1 - 36, y1 - 36), outline=(240, 244, 248), width=12)
    out["vebay_mil_naval_destroyer"] = des

    trk = new_atlas()  # vebay_veh_heavy_truck
    noise_fill(trk, (0, 0), (236, 136, 32), amp=6, seed=128)      # industrial orange cab
    fill(trk, (1, 0), (242, 245, 250))                            # cargo trailer shell
    fill(trk, (2, 0), (42, 52, 68))                               # dark windshield & chassis
    ImageDraw.Draw(trk).rectangle((CELL * 2 + 20, 140, CELL * 2 + 90, 210), fill=(254, 240, 138))
    ImageDraw.Draw(trk).rectangle((CELL * 2 + 166, 140, CELL * 2 + 236, 210), fill=(254, 240, 138))
    noise_fill(trk, (3, 0), (34, 38, 44), amp=4, seed=129)        # rubber tires
    out["vebay_veh_heavy_truck"] = trk

    sub = new_atlas()  # vebay_veh_deepsea_sub
    noise_fill(sub, (0, 0), (245, 184, 28), amp=6, seed=130)      # research yellow hull
    glow(sub, (1, 0), (195, 252, 255), (42, 168, 228))            # glowing viewport sphere
    glow(sub, (2, 0), (255, 255, 230), (250, 220, 120))           # bow floodlight lens
    fill(sub, (3, 0), (44, 52, 64))                               # thruster shroud dark steel
    out["vebay_veh_deepsea_sub"] = sub

    rkt = new_atlas()  # vebay_space_launch_rocket
    noise_fill(rkt, (0, 0), (245, 248, 252), amp=4, seed=131)     # pearl-white rocket body
    ImageDraw.Draw(rkt).rectangle((0, 170, CELL, 220), fill=(28, 36, 48))
    fill(rkt, (1, 0), (226, 54, 44))                              # nose/booster fairing red
    glow(rkt, (2, 0), (255, 250, 195), (245, 118, 24))            # launch exhaust flame
    fill(rkt, (3, 0), (54, 62, 74))                               # interstage dark metal
    out["vebay_space_launch_rocket"] = rkt

    rst = new_atlas()  # vebay_infra_rail_station
    noise_fill(rst, (0, 0), (218, 224, 232), amp=6, seed=132)     # platform concrete
    noise_fill(rst, (1, 0), (56, 152, 224), amp=8, seed=133)      # glazed arched roof
    fill(rst, (2, 0), (245, 158, 11))                             # station clock / canopy fascia
    fill(rst, (3, 0), (58, 66, 76))                               # rail trackbed
    out["vebay_infra_rail_station"] = rst

    drg = new_atlas()  # vebay_infra_drill_rig
    noise_fill(drg, (0, 0), (128, 136, 146), amp=8, seed=134)     # concrete/gravel pad
    stripes(drg, (1, 0), (242, 148, 28), (242, 244, 248), n=6)    # derrick safety stripes
    noise_fill(drg, (2, 0), (46, 52, 62), amp=5, seed=135)        # borehole casing & pipe
    fill(drg, (3, 0), (52, 138, 206))                             # mud-pump machinery cab
    out["vebay_infra_drill_rig"] = drg

    pwr = new_atlas()  # vebay_infra_nuclear_geothermal
    noise_fill(pwr, (0, 0), (214, 218, 224), amp=7, seed=136)     # hyperboloid tower concrete
    noise_fill(pwr, (1, 0), (62, 128, 178), amp=6, seed=137)      # generator hall steel
    noise_fill(pwr, (2, 0), (246, 251, 255), amp=5, seed=138)     # clean white cooling steam
    fill(pwr, (3, 0), (168, 176, 188))                            # pipeworks
    out["vebay_infra_nuclear_geothermal"] = pwr
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "assets" / "3d" / "textures" / "blocky_kit"))
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for name, img in build_infra_atlases().items():
        brighten_albedo(img, 1.15).save(out_dir / f"{name}.png")
        count += 1
    for name, img in build_fx_atlases().items():
        if name != "vebay_fx_explosion_fireball":
            img = brighten_albedo(img, 1.15)
        img.save(out_dir / f"{name}.png")
        count += 1
    for name, img in build_expansion_atlases().items():
        img.save(out_dir / f"{name}.png")
        count += 1
    print(f"BLOCKY_TEXTURES_OK count={count} dir={out_dir}")


if __name__ == "__main__":
    main()
