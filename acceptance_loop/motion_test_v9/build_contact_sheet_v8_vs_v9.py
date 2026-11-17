"""Before/after contact sheet: motion test v8 vs v9 at the same actions.

Each row is one action; left = v8, right = v9. Frames are the real
rendered PNGs (v8: acceptance_loop/motion_test_v8/frames,
v9: acceptance_loop/motion_test_v9/frames), downscaled to 960x540.
The timing grid is IDENTICAL in v8 and v9 (walk 0-2.1 s, run 2.1-3.2 s,
kneel 3.2-4.6 s, walk_hold 4.6-5.7 s, handover 5.7-6.9 s, wave 6.9-8.0 s),
so the same frame numbers line up exactly. What changed is the SCENE
(awning, lantern, bicycle, puddles, reflections, camera shift) + the
wave lean-inheritance fix (E10) + the shared scene package.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ACC = Path.home() / "workspace/acceptance_loop"
OUT = ACC / "motion_test_v9" / "contact_sheet_v8_vs_v9.png"

ROWS = [
    # (label, frame)
    ("1. DI BO — v8: dau Minh cham me trai ~8px (frame 0) | v9: camera dich -0.15, dau cach me +34px",
     "f0024.png"),
    ("2. CHAY — v8: mai hien do phang (Box3D slab) | v9: mai hien soc do/kem + diem + tay do + bong do tren tuong",
     "f0052.png"),
    ("3. QUY GOI NHAT VI — v8: duong pho 9 chi tiet | v9: 16 chi tiet (den long do, xe dap, bien COM BINH DAN, vung nuoc phan chieu)",
     "f0096.png"),
    ("4. DI BO CAM VI — v8: nen toi, it chi tiet mat duong | v9: vet nut, cong thoat nuoc, phan chieu den tren vung nuoc",
     "f0125.png"),
    ("5. TRAO VI — v8: bien BANH MI bi dau Lan che (1651-1841) | v9: bien doi sang 1680-1830, hep 150px, khong bi che",
     "f0151.png"),
    ("6. VAY TAY — v8: dau GIAT 10.7px/frame khi bat dau vay (lean snap, E10 0.84) | v9: dau 2.6px/frame (ke thua lean, E10 0.21)",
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
    v7d = ACC / "motion_test_v8" / "frames"
    v8d = ACC / "motion_test_v9" / "frames"
    W = CELL_W * 2
    H = TITLE_H + len(ROWS) * (CELL_H + LABEL_H)
    sheet = Image.new("RGB", (W, H), (16, 20, 32))
    d = ImageDraw.Draw(sheet)
    d.text((24, 18), "MOTION TEST — TRUOC / SAU  •  v8 (trai) vs v9 (phai)",
           fill=(255, 255, 255), font=font(34, bold=True))
    d.text((24, 56), "Cung 6 dong tac, cung khung gio, cung camera 1920x1080 24fps — chi khac scene (mai hien, den long, vung nuoc, camera) + wave (E10)",
           fill=(255, 211, 78), font=font(22))
    y = TITLE_H
    for label, frame in ROWS:
        for x, (ver, path) in enumerate((("v8", v7d / frame),
                                         ("v9", v8d / frame))):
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
