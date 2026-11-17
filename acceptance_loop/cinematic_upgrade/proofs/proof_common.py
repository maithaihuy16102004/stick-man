"""Shared helpers for the Cinematic Engine Upgrade proof renders.

These scripts CALL the existing renderer (character_art.draw_character_v4)
and the existing primitives; they never modify pipeline code. Staging is
deliberately minimal and flat (sky, ground, desk) so the proof shows the
MOTION, not environment art (Subagent B's area).
"""
from __future__ import annotations

import json
import math
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

from ai_clip_studio.animation.character_art import (
    draw_character_v4,
    resolve_view,
)

W, H = 1920, 1080
FPS = 24

SKY = (214, 226, 235)
GROUND = (168, 152, 128)
GROUND_LINE = (90, 80, 64)
LABEL_BG = (20, 28, 40)
LABEL_FG = (240, 244, 248)
DESK_TOP = (120, 86, 52)
DESK_BODY = (96, 66, 40)
PAPER_FILL = (248, 246, 240)
PAPER_EDGE = (120, 116, 108)
PEN_COLOR = (30, 30, 34)


def _font(size=30):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def base_frame(ground_y, label=""):
    img = Image.new("RGB", (W, H), SKY)
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rectangle([0, ground_y, W, H], fill=GROUND)
    draw.line([(0, ground_y), (W, ground_y)], fill=GROUND_LINE, width=4)
    if label:
        draw.rectangle([0, 0, W, 56], fill=LABEL_BG)
        draw.text((24, 12), label, fill=LABEL_FG, font=_font(30))
    return img, draw


def draw_desk(draw, x0, x1, top_y, ground_y):
    draw.rectangle([x0, top_y, x1, top_y + 14], fill=DESK_TOP)
    draw.rectangle([x0 + 8, top_y + 14, x0 + 26, ground_y], fill=DESK_BODY)
    draw.rectangle([x1 - 26, top_y + 14, x1 - 8, ground_y], fill=DESK_BODY)


def draw_chair(draw, chair_x, seat_y, ground_y):
    wood = (110, 78, 46)
    draw.rectangle([chair_x - 46, seat_y, chair_x + 46, seat_y + 12],
                   fill=wood)
    draw.rectangle([chair_x - 46, seat_y - 130, chair_x - 34, seat_y],
                   fill=wood)
    draw.rectangle([chair_x - 40, seat_y + 12, chair_x - 28, ground_y],
                   fill=wood)
    draw.rectangle([chair_x + 28, seat_y + 12, chair_x + 40, ground_y],
                   fill=wood)


def draw_paper(draw, cx, cy, w=220, h=140):
    draw.rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
                   fill=PAPER_FILL, outline=PAPER_EDGE, width=2)
    for i in range(3):
        y = cy - h / 2 + 30 + i * 26
        draw.line([(cx - w / 2 + 20, y), (cx + w / 2 - 20, y)],
                  fill=(150, 148, 140), width=2)


def draw_pen(draw, x, y, angle_deg, length=56):
    rad = math.radians(angle_deg)
    x2 = x + math.cos(rad) * length
    y2 = y + math.sin(rad) * length
    draw.line([(x, y), (x2, y2)], fill=PEN_COLOR, width=5)


def draw_character(draw, char, expression="neutral", view=None):
    if view is None:
        view = resolve_view(char)
    return draw_character_v4(draw, char, expression=expression, view=view)


def encode_video(frames_dir, out_path, fps=FPS):
    cmd = ["ffmpeg", "-y", "-framerate", str(fps), "-i",
           os.path.join(frames_dir, "%04d.png"),
           "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", out_path]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr[-800:]}")
    return out_path


def contact_sheet(frame_paths, labels, out_path, cols=4, thumb_w=480):
    thumbs = []
    for path in frame_paths:
        img = Image.open(path).convert("RGB")
        ratio = thumb_w / img.width
        thumbs.append(img.resize((thumb_w, int(img.height * ratio))))
    thumb_h = thumbs[0].height
    bar = 34
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * thumb_w, rows * (thumb_h + bar)),
                      (255, 255, 255))
    draw = ImageDraw.Draw(sheet)
    font = _font(22)
    for i, (thumb, label) in enumerate(zip(thumbs, labels)):
        r, c = divmod(i, cols)
        x, y = c * thumb_w, r * (thumb_h + bar)
        sheet.paste(thumb, (x, y))
        draw.text((x + 8, y + thumb_h + 4), label, fill=(20, 20, 20),
                  font=font)
    sheet.save(out_path)
    return out_path


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    return path
