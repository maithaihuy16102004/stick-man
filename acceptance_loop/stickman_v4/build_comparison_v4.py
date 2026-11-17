"""Comparison sheet: reference vs v3 vs v4, same pose / same scale.

Rows:
  1. Chinh dien (full body, neutral) -- reference crop | v3 render
     (v3_single_front.png, rendered BEFORE the v4 rebuild) | v4 render.
  2. Bieu cam (head close-ups) -- reference head | v3 heads
     (cropped from the v3 sheet, section C) | v4 heads (cropped from
     the v4 sheet, section C): neutral / happy / surprised.
  3. Tu the hanh dong (vay tay) -- reference (the reference pose IS a
     wave) | v3 wave tile (v3 sheet, section D tile 6) | v4 wave tile
     (v4 sheet, section D tile 6).

All full-body columns are cropped to the character ink bbox and
resized to the SAME height, so silhouettes compare fairly.
Output: ~/workspace/acceptance_loop/stickman_v4/comparison_v4.png
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HOME = Path.home()
REF_IMG = HOME / "workspace/user/media_library/image/image.png"
V3_SINGLE = HOME / "workspace/acceptance_loop/stickman_v4/v3_single_front.png"
V4_SINGLE = HOME / "workspace/acceptance_loop/stickman_v4/v4_single_front.png"
V3_SHEET = HOME / "workspace/acceptance_loop/character_sheet/character_design_sheet.png"
V4_SHEET = HOME / "workspace/acceptance_loop/character_sheet_v4/character_design_sheet_v4.png"
OUT = HOME / "workspace/acceptance_loop/stickman_v4/comparison_v4.png"

PAPER = (251, 248, 241, 255)
INK = (23, 32, 51, 255)
INK_RGB = (23, 32, 51)
ACCENT = (255, 211, 78, 255)


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


def ink_bbox(img):
    """Tight bbox of dark pixels (the character), ignoring the paper."""
    a = np.asarray(img.convert("RGB")).astype(int)
    mask = a.mean(axis=2) < 150
    ys, xs = np.where(mask)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def crop_to_height(img, box, height, margin=8):
    x0, y0, x1, y1 = box
    x0 = max(0, x0 - margin)
    y0 = max(0, y0 - margin)
    x1 = min(img.width - 1, x1 + margin)
    y1 = min(img.height - 1, y1 + margin)
    c = img.crop((x0, y0, x1 + 1, y1 + 1))
    w = int(round(c.width * height / c.height))
    return c.resize((w, height), Image.LANCZOS)


def tile(img, w, h):
    """Top-aligned tile: the image sits at the top, the label strip
    below it (never covering the feet)."""
    t = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    t.alpha_composite(img.convert("RGBA"), ((w - img.width) // 2, 0))
    return t


def place(sheet, img, x, y, label, sub=""):
    sheet.alpha_composite(img, (x, y))
    d = ImageDraw.Draw(sheet, "RGBA")
    d.rectangle([x, y, x + img.width - 1, y + img.height - 1],
                outline=INK, width=2)
    # Label strip BELOW the image: two lines (label + sub).
    strip_h = 74 if sub else 46
    sy = y + img.height - strip_h
    d.rectangle([x + 2, sy, x + img.width - 2, y + img.height - 2],
                fill=PAPER)
    d.text((x + 12, sy + 4), label, fill=INK, font=font(28, bold=True))
    if sub:
        d.text((x + 12, sy + 38), sub, fill=(90, 90, 90, 255),
               font=font(23))


def section(sheet, y, title, note=""):
    d = ImageDraw.Draw(sheet, "RGBA")
    d.text((70, y), title, fill=INK, font=font(40, bold=True))
    if note:
        d.text((70, y + 52), note, fill=(90, 90, 90, 255), font=font(26))
    return y + 96


def main():
    ref = Image.open(REF_IMG).convert("RGB")
    v3 = Image.open(V3_SINGLE).convert("RGB")
    v4 = Image.open(V4_SINGLE).convert("RGB")
    v3_sheet = Image.open(V3_SHEET).convert("RGB")
    v4_sheet = Image.open(V4_SHEET).convert("RGB")

    W, H = 2400, 3400
    sheet = Image.new("RGBA", (W, H), PAPER)
    d = ImageDraw.Draw(sheet, "RGBA")
    d.rectangle([0, 0, W, 150], fill=INK)
    d.text((70, 28), "SO SÁNH STICKMAN — THAM KHẢO vs v3 vs v4",
           fill=(255, 255, 255, 255), font=font(48, bold=True))
    d.text((70, 92),
           "Cùng tư thế, cùng chiều cao chuẩn (crop theo bbox mực, resize cùng chiều cao)  •  "
           "Ảnh tham khảo: ~/workspace/user/media_library/image/image.png",
           fill=(255, 211, 78, 255), font=font(28))
    d.text((1750, 38), "STATUS: CHARACTER_ART_REVIEW_REQUIRED",
           fill=(255, 120, 110, 255), font=font(26, bold=True))
    y = 175

    # ---- Row 1: front, full body, same height -------------------------
    y = section(sheet, y, "1 — CHÍNH DIỆN, TOÀN THÂN  (cùng chiều cao chuẩn)",
                "Tham khảo: đầu tròn lớn, thân mảnh, tay chân nét dày đều. v3: đầu nhỏ, nét mảnh. v4: đo lại theo tham khảo.")
    rh = 780
    # Reference: include the full ground sketch line.
    ref_body = crop_to_height(ref, (200, 120, 800, 910), rh)
    v3_body = crop_to_height(v3, ink_bbox(v3), rh)
    v4_body = crop_to_height(v4, ink_bbox(v4), rh)
    tw, th = 760, rh + 74
    for i, (img, label, sub) in enumerate((
            (ref_body, "THAM KHẢO", "headRatio 0.339 (đo bằng code)"),
            (v3_body, "v3", "headRatio 0.154 (đo) — đầu nhỏ, nét mảnh"),
            (v4_body, "v4", "headRatio 0.339 (đo) — khớp tham khảo"))):
        place(sheet, tile(img, tw, th), 70 + i * (tw + 30), y, label, sub)
    y += th + 90

    # ---- Row 2: expressions (head close-ups) ---------------------------
    y = section(sheet, y, "2 — BIỂU CẢM  (cận mặt, cùng cỡ)",
                "Tham khảo chỉ có mặt trung tính (2 mắt + miệng, KHÔNG lông mày). "
                "v3: biểu cảm tinh tế, khó phân biệt ở cỡ nhỏ. v4: biên độ lớn hơn.")
    def head_norm(crop, height=290):
        return crop.resize((int(crop.width * height / crop.height),
                            height), Image.LANCZOS)

    # Reference head: fixed crop around the measured head circle
    # (centre 510,260, r 131).
    ref_head = head_norm(ref.crop((368, 118, 652, 402)))
    # Expression tiles from the sheets: section C, tiles 270x300 at
    # y=2099, x = 70 + i*(270+12). neutral i=0, happy i=1, surprised i=3.
    # Bust crop: character H=560, root (135,380). Head bbox differs by
    # version -- v3 head r=41 at (135,160), v4 head r=95 at (135,156) --
    # so the crop window is version-specific, then resized to the same
    # display height (row 1 already shows the size gap; row 2 is about
    # expression readability at equal head size).
    def expr_tile(sheet_img, i, v4):
        raw = sheet_img.crop((70 + i * 282, 2099, 70 + i * 282 + 270, 2099 + 300))
        if v4:
            return head_norm(raw.crop((28, 48, 242, 262)))
        return head_norm(raw.crop((82, 107, 188, 213)))
    hw, hh = 320, 290 + 74
    heads = [
        (ref_head, "THAM KHẢO", "trung tính"),
        (expr_tile(v3_sheet, 0, False), "v3", "trung tính"),
        (expr_tile(v3_sheet, 1, False), "v3", "vui vẻ"),
        (expr_tile(v3_sheet, 3, False), "v3", "ngạc nhiên"),
        (expr_tile(v4_sheet, 0, True), "v4", "trung tính"),
        (expr_tile(v4_sheet, 1, True), "v4", "vui vẻ"),
        (expr_tile(v4_sheet, 3, True), "v4", "ngạc nhiên"),
    ]
    for i, (img, label, sub) in enumerate(heads):
        t = tile(img, hw, hh)
        place(sheet, t, 70 + i * (hw + 14), y, f"{label} — {sub}")
    y += hh + 90

    # ---- Row 3: action pose (wave) --------------------------------------
    y = section(sheet, y, "3 — TƯ THẾ HÀNH ĐỘNG: VẪY TAY  (tư thế của ảnh tham khảo)",
                "Tham khảo vẫy tay phải, 3 ngón xòe. v3: tay vẫy hơi gắt (tay chạm giới hạn tầm với). "
                "v4: wave() mềm hơn (tầm với có biên độ an toàn).")
    # Reference wave: upper body + waving hand.
    # Reference wave: head + torso + waving arm (upper body).
    ref_wave = ref.crop((340, 115, 760, 560))
    ref_wave = ref_wave.resize(
        (int(ref_wave.width * 540 / ref_wave.height), 540), Image.LANCZOS)
    # Wave tiles from the sheets: section D, tile 6 (index 5), 380x470
    # at y=2577, x = 70 + 5*(380+12).
    def wave_tile(sheet_img, v4):
        # Section D tiles: v3 sheet aw=380 (tile 6 at x=2030, cut by
        # 10px at the sheet edge -- crop inside the image, no PIL
        # black padding); v4 sheet aw=366 (tile 6 at x=1960, fits).
        if v4:
            raw = sheet_img.crop((70 + 5 * 378, 2577, 70 + 5 * 378 + 366, 2577 + 470))
        else:
            raw = sheet_img.crop((70 + 5 * 392, 2577, 2400, 2577 + 470))
        # Drop the tile's own label strip (bottom 46px) before placing.
        return raw.crop((0, 0, raw.width, raw.height - 46)).resize(
            (int(raw.width * 540 / (raw.height - 46)), 540), Image.LANCZOS)
    ww, wh = 560, 560 + 74
    for i, (img, label, sub) in enumerate((
            (ref_wave, "THAM KHẢO", "vẫy tay phải, 3 ngón"),
            (wave_tile(v3_sheet, False), "v3", "vẫy tay (nữ, vui vẻ)"),
            (wave_tile(v4_sheet, True), "v4", "vẫy tay (nữ, vui vẻ)"))):
        t = tile(img, ww, wh)
        place(sheet, t, 70 + i * (ww + 30), y, label, sub)
    y += wh + 70

    # ---- footer: key numbers ---------------------------------------------
    d.line([(70, y), (W - 70, y)], fill=INK, width=3)
    y += 25
    footer = [
        "SỐ ĐO CHÍNH (đo bằng code, xem reference_measurements.json / v3_measurements.json / v4_measurements.json):",
        "headRatio: tham khảo 0.339  •  v3 0.154 (0.46×)  •  v4 0.339 (1.00×)      "
        "nét tay/chân: tham khảo 0.0258H  •  v3 0.0147H (0.57×)  •  v4 0.0245H (0.95×)",
        "mắt (cao): tham khảo 0.47r  •  v3 0.33r (0.67×)  •  v4 0.48r (0.98×)      "
        "thân dài: tham khảo 0.231H  •  v3 0.332H (1.44×)  •  v4 0.231H (1.00×)",
        "Trạng thái: CHARACTER_ART_REVIEW_REQUIRED — Mai duyệt bằng mắt trên sheet này + sheet v4 + motion test v4.",
    ]
    for line in footer:
        d.text((70, y), line, fill=INK, font=font(26))
        y += 40
    assert y < H - 20, f"sheet overflow: {y} >= {H}"
    sheet.convert("RGB").save(OUT)
    print(f"comparison: {OUT} ({OUT.stat().st_size} bytes) size={sheet.size}")


if __name__ == "__main__":
    main()
