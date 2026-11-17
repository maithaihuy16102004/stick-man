"""Before/after contact sheet: motion test v4 vs v5 at the same actions.

Each row is one action; left = v4, right = v5. Frames are the real
rendered PNGs (v4: acceptance_loop/motion_test_v4/frames,
v5: acceptance_loop/motion_test_v5/frames), downscaled to 960x540.
Timestamps differ slightly per version because the v5 segment timing
moved (walk 2.1 s, run 1.1 s, bend 1.4 s) -- the ACTION is the same.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ACC = Path.home() / "workspace/acceptance_loop"
OUT = ACC / "motion_test_v5" / "contact_sheet_v4_vs_v5.png"

ROWS = [
    # (label, v4 frame, v5 frame)
    ("1. DI BO — chan dat, khong truot", "f0024.png", "f0024.png"),
    ("2. CHAY — flight phase (ca 2 chan roi dat)", "f0055.png", "f0062.png"),
    ("3. CUI NHAT VI — goi gap, tay giu vi", "f0094.png", "f0096.png"),
    ("4. DI BO CAM VI", "f0120.png", "f0125.png"),
    ("5. TRAO VI — 2 tay gap nhau", "f0149.png", "f0151.png"),
    ("6. VAY TAY — lac ngang, mem", "f0178.png", "f0178.png"),
]
CELL_W, CELL_H = 960, 540
LABEL_H = 44
TITLE_H = 84


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


def main():
    v4d = ACC / "motion_test_v4" / "frames"
    v5d = ACC / "motion_test_v5" / "frames"
    W = CELL_W * 2
    H = TITLE_H + len(ROWS) * (CELL_H + LABEL_H)
    sheet = Image.new("RGB", (W, H), (16, 20, 32))
    d = ImageDraw.Draw(sheet)
    d.text((24, 18), "MOTION TEST — TRUOC / SAU  •  v4 (trai) vs v5 (phai)",
           fill=(255, 255, 255), font=font(34, bold=True))
    d.text((24, 56), "Cung 6 dong tac, cung camera 1920x1080 24fps — chi khac engine animation (v5)",
           fill=(255, 211, 78), font=font(22))
    y = TITLE_H
    for label, f4, f5 in ROWS:
        for x, (ver, path) in enumerate((("v4", v4d / f4), ("v5", v5d / f5))):
            img = Image.open(path).convert("RGB").resize((CELL_W, CELL_H))
            sheet.paste(img, (x * CELL_W, y))
            tag = Image.new("RGBA", (CELL_W, 40), (0, 0, 0, 150))
            sheet.paste(tag, (x * CELL_W, y), tag)
            td = ImageDraw.Draw(sheet)
            td.text((x * CELL_W + 14, y + 8), f"{ver}  •  {path.name}",
                    fill=(255, 255, 255), font=font(24, bold=True))
        d.rectangle([0, y + CELL_H, W, y + CELL_H + LABEL_H],
                    fill=(30, 36, 54))
        d.text((24, y + CELL_H + 8), label, fill=(255, 255, 255),
               font=font(26, bold=True))
        y += CELL_H + LABEL_H
    sheet.save(OUT)
    print("saved", OUT, sheet.size)


if __name__ == "__main__":
    main()
