"""Round 1 baseline character sheet (BEFORE fixes).

Draws the current engine's character: 8 expressions, 4 views, moustache
and one-eye variants, plus face close-ups. Evidence for the RicksClips
loop, not engine code.
"""
import os

from PIL import Image, ImageDraw, ImageFont

from ai_clip_studio.animation.character_art import (
    EXPRESSION_NAMES,
    draw_character_v4,
    make_character,
)
from ai_clip_studio.animation.primitives import standing

try:
    FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    FONT_SM = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
except OSError:
    FONT = ImageFont.load_default()
    FONT_SM = FONT

CELL_W, CELL_H, LABEL_H = 320, 430, 34
BG = (245, 242, 235)


def draw_cell(char, expression, view, label, box_w=CELL_W, box_h=CELL_H):
    img = Image.new("RGB", (box_w, box_h), BG)
    d = ImageDraw.Draw(img, "RGBA")
    standing(char, box_w // 2, box_h - 30, facing=1)
    draw_character_v4(d, char, expression=expression, view=view)
    d.rectangle([0, 0, box_w, LABEL_H], fill=(20, 34, 43))
    d.text((10, 6), label, fill=(255, 255, 255), font=FONT_SM)
    return img


def face_closeup(char, expression, view, label, size=480):
    """Head-only crop centred on the head joint (like a close-up shot)."""
    H = 700
    char.H = H
    char.head_r = 0.34 * H / 2
    img = Image.new("RGB", (1000, 1000), BG)
    d = ImageDraw.Draw(img, "RGBA")
    standing(char, 500, 950, facing=1)
    joints = draw_character_v4(d, char, expression=expression, view=view)
    hx, hy = joints["head"]
    crop = img.crop((int(hx - size / 2), int(hy - size / 2),
                     int(hx + size / 2), int(hy + size / 2)))
    d2 = ImageDraw.Draw(crop, "RGBA")
    d2.rectangle([0, 0, size, LABEL_H], fill=(20, 34, 43))
    d2.text((10, 6), label, fill=(255, 255, 255), font=FONT_SM)
    return crop


def main():
    suffix = os.environ.get("SHEET_SUFFIX", "")
    cols = 6
    # Row 1: 8 expressions (front view) -> 2 rows of 4 in the 6-col grid
    cells = []
    for name in EXPRESSION_NAMES:
        cells.append(draw_cell(
            make_character("male", name="T", height=300),
            name, "front", f"front / {name}"))
    # Row: views + variants
    for view in ("front", "three_quarter", "profile", "back"):
        cells.append(draw_cell(
            make_character("male", name="T", height=300),
            "neutral", view, f"neutral / {view}"))
    cells.append(draw_cell(
        make_character("male", name="T", height=300,
                       moustache_style="toothbrush"),
        "neutral", "front", "front / toothbrush moustache"))
    cells.append(draw_cell(
        make_character("male", name="T", height=300, eye_count=1),
        "neutral", "front", "front / eye_count=1 (as rendered now)"))
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * CELL_W, rows * CELL_H), (255, 255, 255))
    for i, cell in enumerate(cells):
        sheet.paste(cell, ((i % cols) * CELL_W, (i // cols) * CELL_H))
    sheet.save(f"/home/hatch/workspace/acceptance_loop/ricksclips_loop/round1/character_sheet{suffix}.png")

    # Close-ups
    cups = [
        face_closeup(make_character("male", name="T", height=300),
                     "neutral", "front", "CLOSE-UP neutral"),
        face_closeup(make_character("male", name="T", height=300),
                     "angry", "front", "CLOSE-UP angry"),
        face_closeup(make_character("male", name="T", height=300,
                                    moustache_style="toothbrush"),
                     "neutral", "front", "CLOSE-UP toothbrush moustache"),
        face_closeup(make_character("male", name="T", height=300, eye_count=1),
                     "neutral", "front", "CLOSE-UP eye_count=1"),
    ]
    sheet2 = Image.new("RGB", (2 * 480, 2 * 480), (255, 255, 255))
    for i, cell in enumerate(cups):
        sheet2.paste(cell, ((i % 2) * 480, (i // 2) * 480))
    sheet2.save(f"/home/hatch/workspace/acceptance_loop/ricksclips_loop/round1/face_closeups{suffix}.png")
    print("SHEETS DONE")


if __name__ == "__main__":
    main()
