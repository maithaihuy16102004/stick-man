"""Contact sheet: motion test v3 frames vs Chiec Vi v4 (v2 art) frames.

Top row: 5 motion-test frames (PREMIUM_STICKMAN v3, renderer 2.5D).
Bottom row: 5 CV v4 frames (old v2 character art, same Minh/Lan).
Plus expression close-ups cropped from the motion test frames.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HOME = Path.home()
MT = HOME / "workspace/acceptance_loop/motion_test"
CV4 = HOME / "workspace/acceptance_loop/test_chiec_vi_trong_mua/frames"
OUT = MT / "contact_sheet_v3_vs_v4.png"
OUT2 = MT / "expression_closeups_v3.png"

INK = (23, 32, 51)
PAPER = (251, 248, 241)
ACCENT = (255, 211, 78)


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


def thumb(path, w=640, h=360):
    img = Image.open(path).convert("RGB")
    img.thumbnail((w, h))
    canvas = Image.new("RGB", (w, h), (20, 20, 26))
    canvas.paste(img, ((w - img.width) // 2, (h - img.height) // 2))
    return canvas


def main():
    motion = [
        ("f0024.png", "1. DI BO — 1.0s"),
        ("f0062.png", "2. CHAY — 2.6s"),
        ("f0106.png", "3. CUI NHAT VI — 4.4s"),
        ("f0173.png", "5. TRAO VI — 7.2s"),
        ("f0204.png", "6. VAY TAY — 8.5s"),
    ]
    v4 = [
        ("f0200.png", "CV v4 f0200 (8.3s)"),
        ("f0600.png", "CV v4 f0600 (25.0s)"),
        ("f1000.png", "CV v4 f1000 (41.7s)"),
        ("f1400.png", "CV v4 f1400 (58.3s)"),
        ("f1700.png", "CV v4 f1700 (70.8s)"),
    ]
    tw, th, gap = 640, 360, 12
    label_h = 44
    header_h = 120
    W = 5 * tw + 6 * gap
    H = header_h + 2 * (th + label_h) + 3 * gap
    sheet = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(sheet)
    d.rectangle([0, 0, W, 96], fill=INK)
    d.text((24, 18), "CONTACT SHEET — MOTION TEST v3 (trên) vs CHIEC VI v4 — ART v2 (dưới)",
           fill=(255, 255, 255), font=font(36, bold=True))
    d.text((24, 62), "Nhan vat v3: PREMIUM_STICKMAN, headRatio 0.146, tay 3 ngon, chan co ban ro rang  •  "
                     "v4: art v2 cu (tay cham trang, ao jacket ghep)",
           fill=ACCENT, font=font(26))

    def row(items, y, row_label, base_dir):
        d.text((24, y - 6), row_label, fill=INK, font=font(30, bold=True))
        y += 34
        for i, (fn, label) in enumerate(items):
            x = gap + i * (tw + gap)
            base = base_dir / fn
            sheet.paste(thumb(base, tw, th), (x, y))
            d.rectangle([x, y + th, x + tw, y + th + label_h], fill=INK)
            d.text((x + 10, y + th + 8), label, fill=(255, 255, 255),
                   font=font(26, bold=True))
        return y + th + label_h + gap

    y = header_h
    y = row(motion, y, "TREN — MOTION TEST v3  •  Minh + Lan, renderer 2.5D, 24fps, 1920x1080",
            MT / "frames")
    y = row(v4, y, "DUOI — CHIEC VI v4 (art v2)  •  cung Minh / Lan, render frame-by-frame cu",
            CV4)
    sheet.save(OUT)
    print(f"saved {OUT} ({OUT.stat().st_size} bytes)")

    # ---- expression close-ups (head crops from motion test frames) ----
    # 480px boxes resized to 320: tolerant to ~80px error in the
    # estimated head centre (positions read off the full frames).
    crops = [
        (MT / "frames/f0106.png", (975, 735), "Cui nhat — suy nghi (4.4s)"),
        (MT / "frames/f0173.png", (1440, 490), "Trao vi — Lan ngac nhien"),
        (MT / "frames/f0204.png", (1440, 490), "Vay tay — Lan vui ve (8.5s)"),
        (MT / "frames/f0204.png", (1205, 490), "Vay tay — Minh vui ve (8.5s)"),
    ]
    cw = 320
    sheet2 = Image.new("RGB", (4 * cw + 5 * gap, cw + 150), PAPER)
    d2 = ImageDraw.Draw(sheet2)
    d2.rectangle([0, 0, sheet2.width, 64], fill=INK)
    d2.text((24, 14), "CANH CAM BIEU CAM — MOTION TEST v3 (crop dau, khong phong to gia)",
            fill=(255, 255, 255), font=font(28, bold=True))
    for i, (path, (cx, cy), label) in enumerate(crops):
        img = Image.open(path).convert("RGB")
        box = (max(0, cx - 240), max(0, cy - 240),
               min(img.width, cx + 240), min(img.height, cy + 240))
        crop = img.crop(box).resize((cw, cw), Image.LANCZOS)
        x = gap + i * (cw + gap)
        sheet2.paste(crop, (x, 76))
        d2.text((x, 76 + cw + 8), label, fill=INK, font=font(20, bold=True))
    sheet2.save(OUT2)
    print(f"saved {OUT2} ({OUT2.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
