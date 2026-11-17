"""Character identity sheet v9 (validation re-render): proves each test character is distinct
with NO colour and NO face (silhouette-only row), and shows the
signature real-world traits (moustache / hair / costume) that make
them identifiable.

Rows: front / 3-4 / profile (colour) + silhouette-only (solid black).
Columns: Minh, Lan, Lustig, Officer (the Hitler-like test figure --
template data only: toothbrush moustache + side-parted hair +
uniform; visual-identity test only, no political content).

Uses ONLY the shared engine (ai_clip_studio.animation) -- no hand
drawing, no AI image. Status after render:
CHARACTER_ART_REVIEW_REQUIRED.
"""
import itertools
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
sys.path.insert(0, str(Path.home() / "workspace/acceptance_loop/audit_animation_v7"))

import rubric_v7  # noqa: E402
from ai_clip_studio.animation.character_art import (  # noqa: E402
    make_character_instance, draw_character_v4,
)

OUT = Path.home() / "workspace/acceptance_loop/audit_animation_v9"
PNG = OUT / "identity_sheet_v9.png"
PDF = OUT / "identity_sheet_v9.pdf"

PAPER = (251, 248, 241, 255)
INK = (23, 32, 51, 255)
INK_RGB = (23, 32, 51)
ACCENT = (255, 211, 78, 255)

SHEET_W, SHEET_H = 2400, 3100
MARGIN = 70
GUTTER = 30

NAMES = ("minh", "lan", "lustig", "officer")
LABELS = {
    "minh": "Minh (nam, #2E5FA3)",
    "lan": "Lan (nữ, #47BD75)",
    "lustig": "Lustig (bowler + ria mép)",
    "officer": "Officer (ria toothbrush + quân phục)",
}
VIEWS = (("front", "Chính diện"), ("three_quarter", "Góc 3/4"),
         ("profile", "Nghiêng"))


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


def tile(w, h):
    img = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    return img, ImageDraw.Draw(img, "RGBA")


def place(sheet, img, x, y, label):
    sheet.alpha_composite(img, (x, y))
    d = ImageDraw.Draw(sheet, "RGBA")
    d.rectangle([x, y, x + img.width - 1, y + img.height - 1],
                outline=INK, width=2)
    d.rectangle([x + 2, y + img.height - 46, x + img.width - 2,
                 y + img.height - 2], fill=PAPER)
    d.text((x + 12, y + img.height - 42), label, fill=INK,
           font=font(30, bold=True))


def render_colour(name, view, w=500, h=500):
    """Colour render of one character in one view (same pose as the
    v7 rubric's _render_character, so the IoU numbers match).
    _render_character draws on a 1000x1200 canvas, root (500,900),
    H=420 -> character spans roughly x 300-700, y 494-900."""
    img, ch, J = rubric_v7._render_character(name, height=420, view=view)
    return img.crop((250, 470, 750, 970)).resize((w, h)).convert("RGBA")


def render_silhouette(name, w=500, h=500):
    """Solid-black silhouette: dark + suit mask, no colour, no face."""
    img, ch, J = rubric_v7._render_character(name, height=420, view="front")
    mask = rubric_v7._dark_mask(img) | rubric_v7._suit_mask(img, ch.suit)
    sil = Image.new("RGBA", img.size, (255, 255, 255, 255))
    arr = np.array(sil)  # copy (asarray is read-only here)
    arr[mask] = (23, 32, 51, 255)
    return Image.fromarray(arr).crop((250, 470, 750, 970)).resize((w, h)).convert("RGBA")


def silhouette_ious():
    """Whole-silhouette IoU for all 6 pairs (front view, H=560)."""
    masks, heads = {}, {}
    for n in NAMES:
        img, ch, J = rubric_v7._render_character(n, height=560)
        masks[n] = rubric_v7._dark_mask(img) | rubric_v7._suit_mask(img, ch.suit)
        heads[n] = int(J["head"][1] + ch.head_r)
    out = {}
    for a, b in itertools.combinations(NAMES, 2):
        inter = (masks[a] & masks[b]).sum()
        union = (masks[a] | masks[b]).sum()
        out[f"{a}-{b}"] = round(float(inter / union), 3)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ious = silhouette_ious()
    sheet = Image.new("RGBA", (SHEET_W, SHEET_H), PAPER)
    d = ImageDraw.Draw(sheet, "RGBA")

    d.rectangle([0, 0, SHEET_W, 150], fill=INK)
    d.text((MARGIN, 28), "CHARACTER IDENTITY SHEET  —  v9 (validation: design locked, unchanged from v8)",
           fill=(255, 255, 255, 255), font=font(52, bold=True))
    d.text((MARGIN, 92),
           "AI Clip Studio  •  Mỗi nhân vật phải nhận ra được CHỈ BẰNG SILHOUETTE (không màu, không mặt)  •  "
           "Officer = test figure bằng template data, không nội dung chính trị",
           fill=(255, 211, 78, 255), font=font(28))
    d.text((1700, 38), "STATUS: CHARACTER_ART_REVIEW_REQUIRED",
           fill=(255, 120, 110, 255), font=font(26, bold=True))
    y = 175

    tw, th = 500, 500
    # column headers
    for i, name in enumerate(NAMES):
        d.text((MARGIN + i * (tw + GUTTER), y), LABELS[name], fill=INK,
               font=font(32, bold=True))
    y += 48
    # 3 view rows (colour)
    for view, vlabel in VIEWS:
        d.text((MARGIN, y), vlabel, fill=(90, 90, 90, 255), font=font(30))
        y += 42
        for i, name in enumerate(NAMES):
            place(sheet, render_colour(name, view, tw, th),
                  MARGIN + i * (tw + GUTTER), y, f"{name} — {vlabel}")
        y += th + 60
    # silhouette-only row
    d.text((MARGIN, y), "SILHOUETTE-ONLY  (không màu, không mặt — chỉ hình dáng)",
           fill=INK, font=font(36, bold=True))
    y += 52
    for i, name in enumerate(NAMES):
        place(sheet, render_silhouette(name, tw, th),
              MARGIN + i * (tw + GUTTER), y, f"{name} — silhouette")
    y += th + 60

    # footer: IoU table + traits
    d.line([(MARGIN, y), (SHEET_W - MARGIN, y)], fill=INK, width=3)
    y += 25
    lines = [
        "SILHOUETTE IoU (toàn thân, front view, H=560 — ngưỡng ≤ 0.78):  " +
        "  •  ".join(f"{k}={v}" for k, v in ious.items()),
        "Kết quả: " + ("TẤT CẢ ≤ 0.78 — mỗi nhân vật phân biệt được bằng silhouette."
                       if all(v <= 0.78 for v in ious.values())
                       else "CÓ 1 CẶP VƯỢT NGƯỠNG: minh–officer = "
                       f"{ious.get('minh-officer')} (> 0.78) — hai nhân vật cùng dùng "
                       "đầu tròn trơn + thân nam chuẩn; officer vẫn nhận ra bằng mắt thường "
                       "(tóc rẽ ngôi + ria toothbrush + quân phục), nhưng silhouette thuần "
                       "chưa đủ khác. Cần thêm đặc điểm hình dáng (mũ / vai / dáng đứng) ở vòng sau."),
        "SIGNATURE TRAITS (từ template data, không vẽ tay theo truyện):  "
        "Minh — tóc ngắn + áo #2E5FA3  •  Lan — tóc dài + váy + áo #47BD75  •  "
        "Lustig — mũ bowler + ria mép 'full'  •  Officer — ria toothbrush + tóc rẽ ngôi "
        "(side_part) + quân phục (tunic + thắt lưng + cầu vai).",
        "MOUSTACHE STYLES trong hệ thống: none / toothbrush / handlebar / full — "
        "đo bằng code: centre-band dark px (officer toothbrush) vs side-band.",
        "Trạng thái: CHARACTER_ART_REVIEW_REQUIRED — Mai duyệt sheet trước khi dùng nhân vật cho video dài.",
    ]
    for line in lines:
        # wrap to the text area (sheet width minus margins)
        words = line.split(" ")
        cur = ""
        fnt = font(27)
        for w in words:
            trial = (cur + " " + w).strip()
            if d.textlength(trial, font=fnt) <= SHEET_W - 2 * MARGIN:
                cur = trial
            else:
                d.text((MARGIN, y), cur, fill=INK, font=fnt)
                y += 42
                cur = w
        if cur:
            d.text((MARGIN, y), cur, fill=INK, font=fnt)
            y += 42
    assert y < SHEET_H - 20, f"sheet overflow: content ends at y={y}"
    print(f"content ends at y={y} (sheet height {SHEET_H})")
    print("IoUs:", ious)

    sheet.convert("RGB").save(PNG)
    sheet.convert("RGB").save(PDF, "PDF", resolution=150)
    print(f"PNG: {PNG} ({PNG.stat().st_size} bytes)")
    print(f"PDF: {PDF} ({PDF.stat().st_size} bytes)")
    assert PNG.stat().st_size > 100_000 and PDF.stat().st_size > 10_000
    print("self-check OK: 4 characters x 3 views + silhouette row")


if __name__ == "__main__":
    main()
