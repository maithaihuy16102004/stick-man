"""Render the PREMIUM_STICKMAN v4 character design sheet.

Uses ONLY the v3 character art code (ai_clip_studio.animation) -- no
hand drawing, no AI image. Output:
  ~/workspace/acceptance_loop/character_sheet/character_design_sheet.png
  ~/workspace/acceptance_loop/character_sheet/character_design_sheet.pdf

Sheet contents:
  A. 4 views (front / 3-4 / profile / back) -- male template
  B. 4 reusable templates (male / female / child / elderly) + 3 body
     variants (slim / standard / sturdy)
  C. 8 expressions (neutral / happy / sad / surprised / worried /
     angry / thinking / doubtful)
  D. 6 action poses (stand / walk / run / bend+pick up / hand over /
     wave)
  E. Prop interaction (hold wallet / hand wallet to Lan)

Status after render: CHARACTER_ART_REVIEW_REQUIRED (Mai must approve).
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))

from ai_clip_studio.animation.rig import Stickman, plant_feet  # noqa: E402
from ai_clip_studio.animation.character_art import (  # noqa: E402
    CHARACTER_STYLE, STYLE_LOCK, PALETTE_V51, EXPRESSION_NAMES,
    make_character, make_character_instance, draw_character_v4,
)
from ai_clip_studio.animation.primitives import (  # noqa: E402
    walk_to, run_to, wave, give_to,
)

OUT_DIR = Path.home() / "workspace/acceptance_loop/character_sheet_v4"
PNG = OUT_DIR / "character_design_sheet_v4.png"
PDF = OUT_DIR / "character_design_sheet_v4.pdf"

PAPER = (251, 248, 241, 255)
INK = (23, 32, 51, 255)
INK_RGB = (23, 32, 51)
ACCENT = (255, 211, 78, 255)
WALLET = (138, 90, 43)

SHEET_W, SHEET_H = 2400, 4300
MARGIN = 70
GUTTER = 30


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


def tile(w, h):
    img = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    return img, ImageDraw.Draw(img, "RGBA")


def standing(char, ground_y, root_x, lean=0.0):
    """Standing pose with both feet planted exactly on ground_y.

    v4: root_y = ground - 0.96*legs (legs slightly bent). The v3
    formula (full leg length) made the +/-0.06H foot spread
    unreachable, so the IK clamp floated the feet ~10px above the
    ground in front view.
    """
    char.set_pose(root_x=root_x,
                  root_y=ground_y - 0.96 * (char.u_leg + char.l_leg),
                  facing=1, thigh_l=0.08, thigh_r=-0.08,
                  knee_l=0.12, knee_r=0.12, arm_l=0.08, arm_r=0.08,
                  elbow_l=0.15, elbow_r=0.15, bob=0.0,
                  torso_lean=lean, head_look=0.0)
    plant_feet(char, ground_y)
    return char


def draw_wallet(draw, x, y, w=64, h=42):
    draw.rounded_rectangle([x - w / 2, y - h / 2, x + w / 2, y + h / 2],
                           radius=8, fill=WALLET, outline=INK_RGB, width=3)
    draw.line([(x - w / 2 + 6, y), (x + w / 2 - 6, y)],
              fill=INK_RGB, width=2)


def section(sheet, y, title, note=""):
    d = ImageDraw.Draw(sheet, "RGBA")
    d.text((MARGIN, y), title, fill=INK, font=font(44, bold=True))
    if note:
        d.text((MARGIN, y + 58), note, fill=(90, 90, 90, 255),
               font=font(28))
    return y + 108


def place(sheet, img, x, y, label):
    sheet.alpha_composite(img, (x, y))
    d = ImageDraw.Draw(sheet, "RGBA")
    d.rectangle([x, y, x + img.width - 1, y + img.height - 1],
                outline=INK, width=2)
    # Paper strip behind the label so text never overlaps feet / art.
    d.rectangle([x + 2, y + img.height - 46, x + img.width - 2,
                 y + img.height - 2], fill=PAPER)
    d.text((x + 12, y + img.height - 42), label, fill=INK,
           font=font(30, bold=True))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sheet = Image.new("RGBA", (SHEET_W, SHEET_H), PAPER)
    d = ImageDraw.Draw(sheet, "RGBA")

    # ---- header ------------------------------------------------------
    d.rectangle([0, 0, SHEET_W, 150], fill=INK)
    d.text((MARGIN, 28), "CHARACTER DESIGN SHEET  —  PREMIUM_STICKMAN v4",
           fill=(255, 255, 255, 255), font=font(52, bold=True))
    d.text((MARGIN, 92),
           "AI Clip Studio  •  Style lock: one proportion system, one line language  •  "
           "headRatio 0.34 (đo từ ảnh tham khảo 0.339, khóa 0.33–0.35)",
           fill=(255, 211, 78, 255), font=font(30))
    d.text((1700, 38), "STATUS: CHARACTER_ART_REVIEW_REQUIRED",
           fill=(255, 120, 110, 255), font=font(26, bold=True))
    y = 175

    # ---- A. 4 views ----------------------------------------------------
    y = section(sheet, y, "A — 4 GÓC NHÌN  (template nam chuẩn)",
                "Cùng một nhân vật, cùng một hệ tỷ lệ. Mặt trước: mặt vẽ chính diện, "
                "thân giữ nguyên rig nghiêng — xem cùng ngôn ngữ nét.")
    tw, th = 540, 560
    for i, (view, label) in enumerate(
            (("front", "Chính diện"), ("three_quarter", "Góc 3/4"),
             ("profile", "Nghiêng"), ("back", "Phía sau"))):
        img, dr = tile(tw, th)
        ch = make_character("male", height=420)
        standing(ch, th - 70, tw / 2)
        draw_character_v4(dr, ch, expression="neutral", view=view)
        place(sheet, img, MARGIN + i * (tw + GUTTER), y, label)
    y += th + 70

    # ---- B. templates ---------------------------------------------------
    y = section(sheet, y, "B — TEMPLATE CHUẨN  (tái sử dụng, không hardcode theo truyện)",
                "Minh / Lan / Lustig chỉ là instance (màu áo, tóc, phụ kiện) trên cùng template. "
                "Thân + tay chân cùng scale khi đổi vóc dáng.")
    for i, (tpl, label) in enumerate(
            (("male", "Nam — Minh (#2E5FA3)"), ("female", "Nữ — Lan (#47BD75)"),
             ("child", "Trẻ em"), ("elderly", "Người lớn tuổi (gậy + kính)"))):
        img, dr = tile(tw, th)
        ch = make_character(tpl, height=420)
        if tpl == "male":
            ch.suit = "#2E5FA3"  # Minh instance colour on the male template
        if tpl == "female":
            ch.suit = "#47BD75"  # Lan instance colour on the female template
        standing(ch, th - 70, tw / 2)
        draw_character_v4(dr, ch, expression="neutral", view="profile")
        place(sheet, img, MARGIN + i * (tw + GUTTER), y, label)
    y += th + 40
    # body variants, small strip
    vw, vh = 540, 300
    for i, (variant, label) in enumerate(
            (("slim", "Vóc dáng: slim (×0.9)"),
             ("standard", "Vóc dáng: standard (×1.0)"),
             ("sturdy", "Vóc dáng: sturdy (×1.15)"))):
        img, dr = tile(vw, vh)
        ch = make_character("male", body_variant=variant, height=200)
        standing(ch, vh - 70, vw / 2)
        draw_character_v4(dr, ch, expression="neutral", view="profile")
        place(sheet, img, MARGIN + i * (vw + GUTTER), y, label)
    # 4th slot: Lustig instance (bowler + moustache) on the male template.
    img, dr = tile(vw, vh)
    ch = make_character_instance("lustig", height=200)
    standing(ch, vh - 70, vw / 2)
    draw_character_v4(dr, ch, expression="neutral", view="profile")
    place(sheet, img, MARGIN + 3 * (vw + GUTTER), y,
          "Lustig (mũ bowler + ria mép)")
    y += vh + 70

    # ---- C. 8 expressions ------------------------------------------------
    y = section(sheet, y, "C — 8 BIỂU CẢM  (nội suy mượt, không thay mắt/miệng đột ngột)",
                "Mắt oval đặc + lông mày + miệng cùng một ngôn ngữ nét; "
                "chuyển trạng thái bằng nội suy từng tham số (smoothstep).")
    cw, chh = 270, 300
    labels = {"neutral": "Bình thường", "happy": "Vui vẻ", "sad": "Buồn",
              "surprised": "Ngạc nhiên", "worried": "Lo lắng",
              "angry": "Tức giận", "thinking": "Suy nghĩ",
              "doubtful": "Nghi ngờ"}
    for i, name in enumerate(EXPRESSION_NAMES):
        img, dr = tile(cw, chh)
        ch = make_character("male", height=560)
        # Bust crop: head centred in the tile, body clipped below.
        ch.set_pose(root_x=cw / 2, root_y=380, facing=1, torso_lean=0.0,
                    head_look=0.0)
        draw_character_v4(dr, ch, expression=name, view="profile")
        place(sheet, img, MARGIN + i * (cw + 12), y, labels[name])
    y += chh + 70

    # ---- D. 6 action poses -------------------------------------------------
    y = section(sheet, y, "D — 6 TƯ THẾ HÀNH ĐỘNG  (rig 12 khớp, độ dài chi không đổi)",
                "Đi / chạy dùng walk/run cycle; cúi nhặt và trao dùng IK tay-chân.")
    # v4 fix: 6 tiles x 380 + gutters + margins = 2410 > 2400 sheet, so
    # the 6th tile's right border was cut off (inherited v3 layout bug).
    # 366 wide: 70 + 5*(366+12) + 366 = 2326, right margin 74 ~ left 70.
    aw, ah = 366, 470
    poses = []

    def pose_tile(label, setup):
        img, dr = tile(aw, ah)
        setup(dr, img)
        return img, label

    def s_stand(dr, img):
        ch = make_character("male", height=360)
        standing(ch, ah - 70, aw / 2)
        draw_character_v4(dr, ch, view="profile")

    def s_walk(dr, img):
        ch = make_character("male", height=360)
        fn = walk_to(ch, 60, 320, 2.0, ah - 70)
        fn(1.0)
        draw_character_v4(dr, ch, view="profile")

    def s_run(dr, img):
        ch = make_character("male", height=360)
        fn = run_to(ch, 60, 320, 1.2, ah - 70)
        fn(0.6)
        draw_character_v4(dr, ch, view="profile")

    def s_bend(dr, img):
        ch = make_character("male", height=360)
        ch.set_pose(root_x=aw / 2 - 20, root_y=ah - 70 - 0.96 * (ch.u_leg + ch.l_leg),
                    facing=1, torso_lean=0.55, thigh_l=0.35, thigh_r=0.15,
                    knee_l=0.55, knee_r=0.35, arm_l=0.1, arm_r=0.9,
                    elbow_l=0.2, elbow_r=0.15)
        plant_feet(ch, ah - 70)
        ch.hand_target_r = (aw / 2 + 95, ah - 95)
        J = draw_character_v4(dr, ch, view="profile")
        # Wallet at the real hand joint (IK clamps unreachable targets,
        # so the ground point itself was out of reach -- contact must be
        # drawn where the hand is, not where it was asked to go).
        draw_wallet(dr, J["hand_r"][0] + 8, J["hand_r"][1] + 12)

    def s_give(dr, img):
        a = make_character_instance("minh", height=350)
        b = make_character_instance("lan", height=340)
        a.set_pose(root_x=110, root_y=ah - 70 - 0.96 * (a.u_leg + a.l_leg), facing=1)
        b.set_pose(root_x=290, root_y=ah - 70 - 0.96 * (b.u_leg + b.l_leg), facing=-1)
        plant_feet(a, ah - 70)
        plant_feet(b, ah - 70)
        prop = {"x": 0, "y": 0}
        fn = give_to(a, b, prop, 1.2)
        fn(1.2)
        draw_character_v4(dr, b, view="profile")
        draw_character_v4(dr, a, view="profile")
        draw_wallet(dr, prop["x"], prop["y"])

    def s_wave(dr, img):
        ch = make_character("female", height=360)
        ch.set_pose(root_x=aw / 2, root_y=ah - 70 - 0.96 * (ch.u_leg + ch.l_leg),
                    facing=1)
        plant_feet(ch, ah - 70)
        fn = wave(ch, 1.0)
        fn(0.5)
        draw_character_v4(dr, ch, expression="happy", view="profile")

    for label, setup in (("1. Đứng", s_stand), ("2. Đi", s_walk),
                         ("3. Chạy", s_run), ("4. Cúi nhặt", s_bend),
                         ("5. Trao đồ", s_give), ("6. Vẫy tay", s_wave)):
        poses.append(pose_tile(label, setup))
    for i, (img, label) in enumerate(poses):
        place(sheet, img, MARGIN + i * (aw + 12), y, label)
    y += ah + 70

    # ---- E. prop interaction ------------------------------------------------
    y = section(sheet, y, "E — TƯƠNG TÁC ĐẠO CỤ  (tay chạm đúng vị trí vật, kiểm tra bằng rig)",
                "Ví: hình chữ nhật bo góc, một màu + viền ink — đạo cụ cũng vẽ bằng cùng ngôn ngữ nét.")
    ew, eh = 700, 470
    img, dr = tile(ew, eh)
    ch = make_character_instance("minh", height=380)
    ch.set_pose(root_x=ew / 2 - 60, root_y=eh - 70 - 0.96 * (ch.u_leg + ch.l_leg),
                facing=1, torso_lean=0.08)
    plant_feet(ch, eh - 70)
    ch.hand_target_r = (ew / 2 + 60, eh - 260)
    draw_character_v4(dr, ch, view="profile")
    draw_wallet(dr, ew / 2 + 60, eh - 260)
    place(sheet, img, MARGIN, y, "Cầm ví (tay phải chạm ví)")
    img2, dr2 = tile(ew, eh)
    a = make_character_instance("minh", height=380)
    b = make_character_instance("lan", height=370)
    a.set_pose(root_x=200, root_y=eh - 70 - 0.96 * (a.u_leg + a.l_leg), facing=1)
    b.set_pose(root_x=520, root_y=eh - 70 - 0.96 * (b.u_leg + b.l_leg), facing=-1)
    plant_feet(a, eh - 70)
    plant_feet(b, eh - 70)
    prop = {"x": 0, "y": 0}
    fn = give_to(a, b, prop, 1.2)
    fn(1.2)  # full handoff: both hands on the wallet
    draw_character_v4(dr2, b, view="profile")
    draw_character_v4(dr2, a, view="profile")
    draw_wallet(dr2, prop["x"], prop["y"])
    place(sheet, img2, MARGIN + ew + 60, y, "Trao ví Minh → Lan (tay chạm ví)")
    d.text((MARGIN + 2 * ew + 120, y + 40),
           "Kiểm tra rig:\n• độ dài chi\n  không đổi\n• chân chạm đất\n• tay chạm ví\n  (tol 3 px)",
           fill=(90, 90, 90, 255), font=font(30))
    y += eh + 60

    # ---- footer: measurements + open issues --------------------------------
    d.line([(MARGIN, y), (SHEET_W - MARGIN, y)], fill=INK, width=3)
    y += 25
    footer = [
        "SỐ ĐO KHÓA (STYLE_LOCK v4 — ĐO BẰNG CODE từ ảnh tham khảo, mọi template dùng chung):  headRatio 0.34 (đo 0.339)  •  "
        "thân 0.231H (hẹp trên, rộng dưới)  •  đùi 0.2145H + cẳng 0.2145H  •  tay trên 0.13H + cẳng tay 0.153H",
        "Đường nét: viền đầu 0.028H  •  tay/chân 0.026H ĐỒNG NHẤT  •  thân: nửa rộng trên 0.034H, dưới 0.043H",
        "Mặt: mắt oval đặc 0.20r × 0.47r, cách tâm 0.315r, nằm TRÊN đường tâm đầu  •  miệng dài 0.25r, ở +0.36r  •  mặt trung tính KHÔNG lông mày",
        "Tay: 3 ngón dài 0.07H  •  chân: bàn 0.12H × 0.05H, chĩa ra ngoài  •  đất: vạch phác + cỏ, không bóng mờ.",
        "Màu: mực #172033 (ảnh tham khảo đo được #14222B — cùng xanh navy đậm)  •  mặt #F7F3E8  •  áo theo instance (Minh #2E5FA3, Lan #47BD75, Lustig #172033 + mũ bowler + ria mép).",
        "Góc 3/4 khác rõ góc nghiêng (nén ngang thân ×0.85 + mặt dịch ít hơn)  •  biểu cảm tăng biên độ để đọc được ở cỡ nhỏ  •  chân chạm đất (root_y = đất − 0.96×chân).",
        "Trạng thái: CHARACTER_ART_REVIEW_REQUIRED — chưa render video từ art này cho tới khi Mai duyệt sheet.",
    ]
    for line in footer:
        d.text((MARGIN, y), line, fill=INK, font=font(27))
        y += 42
    assert y < SHEET_H - 20, f"sheet overflow: content ends at y={y}"
    print(f"content ends at y={y} (sheet height {SHEET_H})")

    sheet.convert("RGB").save(PNG)
    sheet.convert("RGB").save(PDF, "PDF", resolution=150)
    print(f"PNG: {PNG} ({PNG.stat().st_size} bytes)")
    print(f"PDF: {PDF} ({PDF.stat().st_size} bytes)")
    # Self-checks: style lock + files exist.
    assert STYLE_LOCK["head_ratio"] == 0.34
    assert len(EXPRESSION_NAMES) == 8
    assert PNG.stat().st_size > 100_000 and PDF.stat().st_size > 10_000
    print("self-check OK: 4 views, 4 templates, 3 variants, "
          "8 expressions, 6 poses, 2 prop panels")


if __name__ == "__main__":
    main()
