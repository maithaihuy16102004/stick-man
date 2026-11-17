"""Before/after contact sheet: motion test v7 vs v8 at the same actions.

Each row is one action; left = v7, right = v8. Frames are the real
rendered PNGs (v7: acceptance_loop/motion_test_v7/frames,
v8: acceptance_loop/motion_test_v8/frames), downscaled to 960x540.
The timing grid is IDENTICAL in v7 and v8 (walk 0-2.1 s, run 2.1-3.2 s,
kneel 3.2-4.6 s, walk_hold 4.6-5.7 s, handover 5.7-6.9 s, wave 6.9-8.0 s),
so the same frame numbers line up exactly. What changed is the ENGINE
(smoothness fixes) + the SCENE (Vietnamese street features).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ACC = Path.home() / "workspace/acceptance_loop"
OUT = ACC / "motion_test_v8" / "contact_sheet_v7_vs_v8.png"

ROWS = [
    # (label, frame)
    ("1. DI BO — v7: dau khong co secondary motion | v8: dau lac theo than (head_sway_x) + settle overshoot",
     "f0024.png"),
    ("2. CHAY: ANTICIPATION — v7: NHAY len ca 2 chan 44px (hop) | v8: buoc chan nho, nang ~8px theo buoc di",
     "f0052.png"),
    ("3. QUY GOI NHAT VI — v7: tay dung lai tren vi, blend sang walk_hold GIAT 66px/frame | v8: tay dua vi ve hong",
     "f0096.png"),
    ("4. DI BO CAM VI — v7: tay GIAT khi blend ket thuc (elbow flip 60px) | v8: tay o hong, khong giat",
     "f0125.png"),
    ("5. TRAO VI — v7: chan doi vi tri 196px trong 0.2s (59px/frame) | v8: chan GIU NGUYEN split (standing giu split da trong)",
     "f0151.png"),
    ("6. VAY TAY — v7: tay di THANG (arc 0.1px), Lan vay SAU LUNG | v8: tay ve cung (arc >=10px) theo huong nhin",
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
    v7d = ACC / "motion_test_v7" / "frames"
    v8d = ACC / "motion_test_v8" / "frames"
    W = CELL_W * 2
    H = TITLE_H + len(ROWS) * (CELL_H + LABEL_H)
    sheet = Image.new("RGB", (W, H), (16, 20, 32))
    d = ImageDraw.Draw(sheet)
    d.text((24, 18), "MOTION TEST — TRUOC / SAU  •  v7 (trai) vs v8 (phai)",
           fill=(255, 255, 255), font=font(34, bold=True))
    d.text((24, 56), "Cung 6 dong tac, cung khung gio, cung camera 1920x1080 24fps — chi khac engine animation (muot) + scene (duong pho VN)",
           fill=(255, 211, 78), font=font(22))
    y = TITLE_H
    for label, frame in ROWS:
        for x, (ver, path) in enumerate((("v7", v7d / frame),
                                         ("v8", v8d / frame))):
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
