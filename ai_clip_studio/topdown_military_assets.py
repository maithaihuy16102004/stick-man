"""Procedural top-down military equipment for cinematic map animation.

Every design is drawn locally at high resolution and downsampled.  The source
shapes are intentionally top-down so heading rotation remains spatially
coherent with a top-down map camera; no photographed side-view stickers are
used.
"""
from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter


TOPDOWN_DESIGNS = {
    "tank": "tank_modern",
    "apc": "apc_8x8",
    "rocket_artillery": "rocket_truck",
    "artillery": "towed_howitzer",
    "aircraft": "fighter_swept",
    "helicopter": "attack_helicopter",
    "warship": "guided_destroyer",
}


def _mix(color: tuple[int, int, int], target: tuple[int, int, int], amount: float):
    return tuple(round(color[i] * (1 - amount) + target[i] * amount) for i in range(3))


def _layer_with_shadow(art: Image.Image, shadow_offset: tuple[int, int] = (18, 24)) -> Image.Image:
    alpha = art.getchannel("A")
    shadow_alpha = alpha.filter(ImageFilter.GaussianBlur(18)).point(lambda value: round(value * .72))
    shadow = Image.new("RGBA", art.size, (0, 3, 8, 0))
    shadow.putalpha(shadow_alpha)
    result = Image.new("RGBA", art.size, (0, 0, 0, 0))
    result.alpha_composite(shadow, shadow_offset)
    result.alpha_composite(art)
    return result


def _draw_tank(draw: ImageDraw.ImageDraw, base: tuple[int, int, int], accent: tuple[int, int, int]):
    dark = _mix(base, (3, 7, 9), .68)
    mid = _mix(base, (12, 18, 16), .28)
    light = _mix(base, (255, 245, 205), .28)
    outline = (6, 10, 12, 255)
    for y0, y1 in ((205, 292), (476, 563)):
        draw.rounded_rectangle((126, y0, 642, y1), radius=32, fill=dark + (255,), outline=outline, width=11)
        for x in range(155, 622, 58):
            draw.line((x, y0 + 8, x - 13, y1 - 8), fill=_mix(dark, (255, 255, 255), .18) + (220,), width=9)
    hull = [(162, 276), (530, 264), (646, 326), (646, 442), (530, 504), (162, 492), (112, 430), (112, 338)]
    draw.polygon(hull, fill=mid + (255,), outline=outline, width=13)
    draw.line((178, 298, 530, 287), fill=light + (170,), width=8)
    draw.line((178, 470, 530, 481), fill=dark + (190,), width=7)
    draw.rounded_rectangle((260, 321, 500, 447), radius=52, fill=base + (255,), outline=outline, width=12)
    draw.ellipse((310, 332, 432, 436), fill=light + (220,), outline=outline, width=10)
    draw.ellipse((341, 354, 402, 415), fill=dark + (255,), outline=accent + (230,), width=6)
    draw.line((410, 380, 690, 380), fill=outline, width=38)
    draw.line((410, 380, 690, 380), fill=base + (255,), width=22)
    draw.rounded_rectangle((675, 359, 730, 401), radius=11, fill=dark + (255,), outline=outline, width=8)
    draw.rounded_rectangle((188, 330, 248, 438), radius=16, fill=dark + (190,), outline=light + (180,), width=5)
    for y in (346, 384, 422):
        draw.line((198, y, 238, y), fill=accent + (190,), width=5)


def _draw_apc(draw: ImageDraw.ImageDraw, base: tuple[int, int, int], accent: tuple[int, int, int]):
    dark = _mix(base, (2, 6, 9), .72)
    mid = _mix(base, (14, 22, 18), .22)
    light = _mix(base, (255, 250, 214), .25)
    outline = (5, 9, 12, 255)
    for x in (178, 300, 422, 544):
        for y in (238, 530):
            draw.ellipse((x - 38, y - 38, x + 38, y + 38), fill=dark + (255,), outline=outline, width=9)
            draw.ellipse((x - 18, y - 18, x + 18, y + 18), fill=light + (210,))
    hull = [(122, 305), (188, 267), (572, 267), (672, 330), (672, 438), (572, 501), (188, 501), (122, 463)]
    draw.polygon(hull, fill=mid + (255,), outline=outline, width=13)
    draw.polygon([(515, 293), (606, 328), (606, 440), (515, 476)], fill=light + (155,), outline=outline, width=7)
    draw.rounded_rectangle((210, 302, 486, 466), radius=28, fill=base + (255,), outline=outline, width=9)
    for x in (252, 338, 424):
        draw.rounded_rectangle((x - 31, 330, x + 31, 418), radius=14, fill=dark + (210,), outline=accent + (170,), width=5)
    draw.ellipse((545, 350, 620, 425), fill=dark + (255,), outline=outline, width=8)
    draw.line((582, 387, 700, 387), fill=outline, width=20)
    draw.line((582, 387, 700, 387), fill=base + (255,), width=10)


def _draw_rocket_truck(draw: ImageDraw.ImageDraw, base: tuple[int, int, int], accent: tuple[int, int, int]):
    dark = _mix(base, (2, 5, 8), .7)
    light = _mix(base, (255, 246, 210), .26)
    outline = (5, 9, 12, 255)
    for x in (184, 318, 452, 586):
        for y in (252, 516):
            draw.ellipse((x - 35, y - 35, x + 35, y + 35), fill=dark + (255,), outline=outline, width=8)
    draw.rounded_rectangle((120, 298, 654, 470), radius=35, fill=base + (255,), outline=outline, width=13)
    draw.polygon([(526, 298), (654, 326), (698, 370), (698, 438), (654, 470), (526, 470)],
                 fill=light + (220,), outline=outline, width=10)
    draw.polygon([(548, 325), (630, 340), (659, 371), (659, 401), (548, 401)],
                 fill=(18, 35, 39, 235), outline=accent + (200,), width=5)
    draw.rounded_rectangle((150, 315, 510, 453), radius=20, fill=dark + (255,), outline=outline, width=9)
    for row in range(2):
        for col in range(6):
            x = 182 + col * 54
            y = 349 + row * 68
            draw.ellipse((x - 18, y - 18, x + 18, y + 18), fill=(12, 17, 18, 255),
                         outline=accent + (240,), width=5)
            draw.ellipse((x - 8, y - 8, x + 8, y + 8), fill=light + (180,))
    draw.line((505, 318, 505, 452), fill=accent + (220,), width=6)


def _draw_howitzer(draw: ImageDraw.ImageDraw, base: tuple[int, int, int], accent: tuple[int, int, int]):
    dark = _mix(base, (2, 5, 8), .7)
    light = _mix(base, (255, 246, 214), .28)
    outline = (5, 9, 12, 255)
    draw.line((348, 384, 724, 384), fill=outline, width=46)
    draw.line((348, 384, 724, 384), fill=base + (255,), width=27)
    draw.rounded_rectangle((690, 354, 744, 414), radius=10, fill=dark + (255,), outline=outline, width=7)
    draw.polygon([(300, 312), (470, 336), (470, 432), (300, 456), (250, 416), (250, 352)],
                 fill=base + (255,), outline=outline, width=12)
    draw.ellipse((300, 286, 434, 420), fill=dark + (255,), outline=outline, width=11)
    draw.ellipse((324, 310, 410, 396), fill=light + (225,), outline=accent + (220,), width=7)
    draw.line((300, 405, 100, 520), fill=outline, width=34)
    draw.line((300, 405, 100, 520), fill=base + (255,), width=18)
    draw.line((300, 363, 100, 248), fill=outline, width=34)
    draw.line((300, 363, 100, 248), fill=base + (255,), width=18)
    for x, y in ((92, 526), (92, 242)):
        draw.ellipse((x - 28, y - 28, x + 28, y + 28), fill=dark + (255,), outline=accent + (210,), width=6)


def _draw_fighter(draw: ImageDraw.ImageDraw, base: tuple[int, int, int], accent: tuple[int, int, int]):
    dark = _mix(base, (5, 10, 18), .62)
    light = _mix(base, (245, 252, 255), .34)
    outline = (4, 8, 14, 255)
    body = [(724, 384), (598, 342), (500, 324), (364, 154), (304, 150), (336, 327),
            (190, 342), (126, 300), (96, 306), (136, 384), (96, 462), (126, 468),
            (190, 426), (336, 441), (304, 618), (364, 614), (500, 444), (598, 426)]
    draw.polygon(body, fill=base + (255,), outline=outline, width=13)
    draw.line((178, 384, 682, 384), fill=light + (170,), width=8)
    draw.polygon([(555, 356), (656, 373), (656, 395), (555, 412), (495, 384)],
                 fill=(30, 58, 70, 245), outline=outline, width=7)
    draw.polygon([(315, 327), (375, 190), (406, 202), (394, 343)], fill=dark + (185,))
    draw.polygon([(315, 441), (375, 578), (406, 566), (394, 425)], fill=dark + (185,))
    for y in (236, 532):
        draw.rounded_rectangle((430, y - 12, 548, y + 12), radius=8,
                               fill=dark + (255,), outline=accent + (210,), width=4)
    draw.ellipse((137, 365, 186, 403), fill=dark + (255,), outline=accent + (220,), width=5)


def _draw_helicopter(draw: ImageDraw.ImageDraw, base: tuple[int, int, int], accent: tuple[int, int, int], phase: float):
    dark = _mix(base, (3, 8, 13), .67)
    light = _mix(base, (245, 250, 236), .3)
    outline = (4, 8, 12, 255)
    draw.polygon([(118, 364), (338, 344), (338, 424), (118, 404)], fill=dark + (255,), outline=outline, width=9)
    draw.polygon([(112, 344), (198, 318), (198, 450), (112, 424)], fill=base + (255,), outline=outline, width=9)
    draw.ellipse((290, 278, 632, 490), fill=base + (255,), outline=outline, width=13)
    draw.polygon([(538, 306), (670, 352), (706, 384), (670, 416), (538, 462)],
                 fill=light + (225,), outline=outline, width=10)
    draw.polygon([(568, 333), (662, 366), (682, 384), (662, 402), (568, 435)],
                 fill=(25, 53, 63, 240), outline=accent + (210,), width=5)
    draw.ellipse((395, 334, 473, 412), fill=dark + (255,), outline=accent + (220,), width=7)
    import math
    angle = phase * math.tau
    cx, cy, radius = 434, 373, 290
    for offset in (0, math.pi / 2):
        dx, dy = math.cos(angle + offset) * radius, math.sin(angle + offset) * radius
        draw.line((cx - dx, cy - dy, cx + dx, cy + dy), fill=(210, 232, 235, 145), width=14)
        draw.line((cx - dx, cy - dy, cx + dx, cy + dy), fill=accent + (190,), width=5)
    draw.ellipse((cx - 22, cy - 22, cx + 22, cy + 22), fill=light + (255,), outline=outline, width=7)
    draw.ellipse((80, 338, 152, 410), outline=accent + (230,), width=8)
    draw.line((89, 374, 143, 374), fill=light + (210,), width=6)
    draw.line((116, 347, 116, 401), fill=light + (210,), width=6)


def _draw_warship(draw: ImageDraw.ImageDraw, base: tuple[int, int, int], accent: tuple[int, int, int]):
    dark = _mix(base, (3, 8, 14), .65)
    light = _mix(base, (245, 250, 252), .3)
    outline = (4, 8, 13, 255)
    hull = [(730, 384), (636, 310), (214, 282), (94, 338), (72, 384), (94, 430), (214, 486), (636, 458)]
    draw.polygon(hull, fill=base + (255,), outline=outline, width=14)
    draw.polygon([(610, 326), (690, 384), (610, 442), (520, 430), (520, 338)],
                 fill=light + (210,), outline=outline, width=8)
    draw.rounded_rectangle((250, 326, 520, 442), radius=28, fill=dark + (245,), outline=outline, width=9)
    draw.polygon([(326, 326), (382, 250), (438, 326)], fill=light + (235,), outline=outline, width=8)
    for x in (160, 566):
        draw.ellipse((x - 38, 346, x + 38, 422), fill=dark + (255,), outline=accent + (220,), width=7)
        draw.line((x, 384, x + 92, 384), fill=light + (240,), width=12)
    for x in (278, 334, 446, 502):
        draw.ellipse((x - 11, 373, x + 11, 395), fill=accent + (220,))


@lru_cache(maxsize=96)
def _render_cached(design: str, width: int, color: tuple[int, int, int],
                   accent: tuple[int, int, int], phase_key: int) -> Image.Image:
    working = 768
    art = Image.new("RGBA", (working, working), (0, 0, 0, 0))
    draw = ImageDraw.Draw(art, "RGBA")
    if design.startswith("tank"):
        _draw_tank(draw, color, accent)
    elif design.startswith("apc"):
        _draw_apc(draw, color, accent)
    elif design.startswith("rocket"):
        _draw_rocket_truck(draw, color, accent)
    elif design.startswith("artillery") or design.startswith("towed"):
        _draw_howitzer(draw, color, accent)
    elif design.startswith("fighter") or design.startswith("aircraft"):
        _draw_fighter(draw, color, accent)
    elif design.startswith("attack_helicopter") or design.startswith("helicopter"):
        _draw_helicopter(draw, color, accent, phase_key / 60)
    elif design.startswith("warship") or design.startswith("guided"):
        _draw_warship(draw, color, accent)
    else:
        raise ValueError(f"unsupported top-down military design: {design}")
    image = _layer_with_shadow(art)
    bbox = image.getchannel("A").getbbox()
    image = image.crop(bbox) if bbox else image
    height = max(2, round(image.height * width / max(1, image.width)))
    return image.resize((width, height), Image.Resampling.LANCZOS)


def render_topdown_asset(kind: str, width: int, color=(91, 111, 72),
                         accent=(246, 194, 72), design: str = "",
                         animation_phase: float = 0.0) -> tuple[Image.Image, str]:
    kind = str(kind).lower()
    resolved = design or TOPDOWN_DESIGNS.get(kind)
    if not resolved:
        raise ValueError(f"no top-down military design registered for kind: {kind}")
    phase_key = round((animation_phase % 1.0) * 60) % 60
    image = _render_cached(resolved, max(48, int(width)), tuple(color), tuple(accent), phase_key).copy()
    return image, resolved
