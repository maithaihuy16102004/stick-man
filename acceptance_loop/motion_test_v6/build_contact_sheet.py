"""Before/after contact sheet: motion test v5 vs v6 at the same actions.

Each row is one action; left = v5, right = v6. Frames are the real
rendered PNGs (v5: acceptance_loop/motion_test_v5/frames,
v6: acceptance_loop/motion_test_v6/frames), downscaled to 960x540.
The timing grid is IDENTICAL in v5 and v6 (walk 0-2.1 s, run 2.1-3.2 s,
kneel 3.2-4.6 s, walk_hold 4.6-5.7 s, handover 5.7-6.9 s, wave 6.9-8.0 s),
so the same frame numbers line up exactly.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ACC = Path.home() / "workspace/acceptance_loop"
OUT = ACC / "motion_test_v6" / "contact_sheet_v5_vs_v6.png"

ROWS = [
    # (label, frame)
    ("1. DI BO — v5: goi gap NGUOC + tay cung phia | v6: goi gap TRUOC, tay doi phia (mat: phai, di: phai)",
     "f0024.png"),
    ("2. CHAY — v5: goi nguoc, tay cung phia | v6: goi truoc, tay doi phia, flight phase (mat: phai, di: phai)",
     "f0062.png"),
    ("3. NHAT VI — v5: cui 77 do gan nam ngang | v6: quy goi 63 do, goi sau cham dat, tay giu vi 9 khung",
     "f0096.png"),
    ("4. DI BO CAM VI — v5: goi nguoc | v6: goi truoc, tay phai giu vi (mat: phai, di: phai)",
     "f0125.png"),
    ("5. TRAO VI — 2 tay gap nhau o giua; Minh huong phai, Lan huong trai (doi mat nhau)",
     "f0151.png"),
    ("6. VAY TAY — v5: khuyu tay 87.8px/khung | v6: lac ngang 1.85 Hz, tay len mem",
     "f0178.png"),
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
    v5d = ACC / "motion_test_v5" / "frames"
    v6d = ACC / "motion_test_v6" / "frames"
    W = CELL_W * 2
    H = TITLE_H + len(ROWS) * (CELL_H + LABEL_H)
    sheet = Image.new("RGB", (W, H), (16, 20, 32))
    d = ImageDraw.Draw(sheet)
    d.text((24, 18), "MOTION TEST — TRUOC / SAU  •  v5 (trai) vs v6 (phai)",
           fill=(255, 255, 255), font=font(34, bold=True))
    d.text((24, 56), "Cung 6 dong tac, cung khung gio, cung camera 1920x1080 24fps — chi khac engine animation (v6)",
           fill=(255, 211, 78), font=font(22))
    y = TITLE_H
    for label, frame in ROWS:
        for x, (ver, path) in enumerate((("v5", v5d / frame),
                                         ("v6", v6d / frame))):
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
