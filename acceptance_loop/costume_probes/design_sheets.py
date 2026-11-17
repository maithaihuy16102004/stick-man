"""Design sheets for the 14 Wukong V4 characters (standing rule:
design sheet BEFORE any video render, CHARACTER_ART_REVIEW_REQUIRED
until Mai approves).

Each sheet shows the character drawn by the SAME art layer the
renderer uses (draw_character_v4 + map_character with the resolved
costume variant): 4 views, 8 expressions, 6 action poses sampled
from REAL animation primitives, and a prop-interaction panel with
the signature prop's semantic geometry at the hand. The hero gets
a second sheet with all 6 costume variants. A 14-character lineup
is rendered alongside.

Usage: python3 design_sheets.py [CHAR_ID ...]  (default: all)
Output: ~/workspace/acceptance_loop/costume_probes/design_sheets/
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.animation.character_art import (
    EXPRESSION_NAMES, draw_character_v4)
from ai_clip_studio.animation.primitives import PRIMITIVES
from ai_clip_studio.costume_system import resolve_package_costumes
from ai_clip_studio.product_renderer import _draw_prop, map_character
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

V4_PATH = (Path("/home/hatch/workspace/acceptance_loop/wukong_check")
           / "WUKONG_EP001_V4.studio.md")
OUT = Path("/home/hatch/workspace/acceptance_loop/costume_probes"
           "/design_sheets")
BG = (250, 248, 243)
INK = (26, 26, 46)
GREY = (120, 120, 130)
CELL = (255, 255, 255)
SHEET_H = 700  # common figure height for comparable proportions


def _font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(name, size)


def _standing(char, cx, ground_y, facing=1):
    char.set_pose(root_x=cx, root_y=ground_y, facing=facing,
                  thigh_l=0.0, thigh_r=0.0, knee_l=0.0,
                  knee_r=0.0, arm_l=0.05, arm_r=0.05,
                  elbow_l=0.15, elbow_r=0.15, bob=0.0,
                  torso_lean=0.0)
    char.hand_target_l = None
    char.hand_target_r = None


def _figure(char, width, height, view="front", expression="neutral",
            pose_fn=None):
    """Render one figure on a transparent canvas; returns the image
    and the joint map. pose_fn(char) runs after the standing pose
    (a sampled primitive). The canvas is taller than the figure:
    the crown/headwear rises above the head and the feet sit below
    the root, so a tight canvas would clip both."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")
    cx, ground_y = width // 2, int(height * 0.88)
    _standing(char, cx, ground_y)
    if pose_fn is not None:
        pose_fn(char)
    joints = draw_character_v4(draw, char, expression=expression,
                               view=view)
    return img, joints


FIG_H = 860
FIG_GROUND = int(FIG_H * 0.88)


def _pose(factory_name, t_frac, **factory_kwargs):
    def apply(char):
        factory = PRIMITIVES[factory_name]
        duration = factory_kwargs.pop("duration", 1.2)
        fn = factory(char, duration=duration, **factory_kwargs)
        fn(duration * t_frac)
    return apply


def _head_crop(fig_img, joints, size):
    hx, hy = joints["head"]
    r = max(10.0, float(joints.get("head_r", 90)))
    half = int(r * 1.55)
    box = (int(hx - half), int(hy - half),
           int(hx + half), int(hy + half))
    crop = Image.new("RGBA", (2 * half, 2 * half), (0, 0, 0, 0))
    crop.paste(fig_img.crop(box), (0, 0))
    return crop.resize((size, size), Image.LANCZOS)


def _label(draw, x, y, text, size=26, color=INK, bold=False):
    draw.text((x, y), text, font=_font(size, bold), fill=color)


def _cell(img, draw, x, y, w, h, title=None):
    draw.rounded_rectangle([x, y, x + w, y + h], radius=14,
                           fill=CELL, outline=(210, 205, 195), width=2)
    if title:
        _label(draw, x + 16, y + 10, title, size=24, color=GREY)


def _trim(fig, pad=14):
    """Crop transparent borders so the figure fills its cell."""
    bbox = fig.getchannel("A").getbbox()
    if bbox is None:
        return fig
    x0, y0, x1, y1 = bbox
    return fig.crop((max(0, x0 - pad), max(0, y0 - pad),
                     min(fig.width, x1 + pad),
                     min(fig.height, y1 + pad)))


def _paste_centered(canvas, fig, x, y, w, h):
    fig = _trim(fig)
    fw, fh = fig.size
    scale = min(w / fw, h / fh)
    resized = fig.resize((max(1, int(fw * scale)),
                          max(1, int(fh * scale))), Image.LANCZOS)
    canvas.paste(resized, (x + (w - resized.width) // 2,
                           y + (h - resized.height) // 2), resized)


def build_char(char_dict, index, art):
    return map_character(char_dict, index, costume_variant=art,
                         height_px=SHEET_H)


def primary_variant(states):
    counts = Counter(v for v in states.values() if v)
    return counts.most_common(1)[0][0] if counts else None


def sheet_for(char_dict, index, plan, props_by_name, script_prop_names):
    name = str(char_dict.get("name"))
    cid = str(char_dict.get("identity_id") or char_dict.get("id"))
    states = plan["states"].get(name, {})
    primary = primary_variant(states)
    variants = char_dict.get("costume_variants") or {}
    palette = char_dict.get("costume_palette") or {}
    art = plan["by_name"].get(name, {})
    primary_art = None
    for sid, vid in states.items():
        if vid == primary:
            primary_art = art[sid]
            break

    W, H = 2600, 2010
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img, "RGBA")
    _label(draw, 40, 28, name, size=54, bold=True)
    _label(draw, 40, 92, f"{cid}  ·  COSTUME_ID "
           f"{char_dict.get('costume_id') or '-'}  ·  primary variant "
           f"{primary or '-'}  ·  head ratio "
           f"{char_dict.get('head_ratio') or '0.34'}",
           size=28, color=GREY)
    # Palette swatches.
    px = 40
    for label, hexv in palette.items():
        if label == "_raw":
            continue
        try:
            rgb = tuple(int(hexv[i:i + 2], 16) for i in (1, 3, 5))
        except (ValueError, TypeError):
            continue
        draw.rounded_rectangle([px, 140, px + 64, 184], radius=8,
                               fill=rgb, outline=(180, 175, 165))
        _label(draw, px, 190, label, size=19, color=GREY)
        px += 150

    # Row A: views.
    y0 = 240
    views = ["front", "three_quarter", "profile", "back"]
    cw, chh = 620, 560
    for i, view in enumerate(views):
        x = 40 + i * (cw + 12)
        _cell(img, draw, x, y0, cw, chh, title=view)
        char = build_char(char_dict, index, primary_art)
        fig, _ = _figure(char, 500, FIG_H, view=view)
        _paste_centered(img, fig, x, y0 + 44, cw, chh - 54)

    # Row B: expressions (head crops, front view).
    y1 = y0 + chh + 24
    ew = 300
    for i, expr in enumerate(EXPRESSION_NAMES):
        x = 40 + i * (ew + 12)
        _cell(img, draw, x, y1, ew, 340, title=expr)
        char = build_char(char_dict, index, primary_art)
        fig, joints = _figure(char, 500, FIG_H, view="front",
                              expression=expr)
        crop = _head_crop(fig, joints, 260)
        _paste_centered(img, crop, x + 20, y1 + 44, ew - 40, 280)

    # Row C: action poses (real primitives, sampled mid-motion).
    y2 = y1 + 340 + 24
    pw, ph = 410, 470
    poses = ["wave", "point_at", "bend_pick", "crouch",
             "present_prop", "hand_over"]
    for i, pname in enumerate(poses):
        x = 40 + i * (pw + 12)
        _cell(img, draw, x, y2, pw, ph, title=pname)
        char = build_char(char_dict, index, primary_art)
        if pname == "wave":
            pose_fn = _pose("wave", 0.7)
            fig, _ = _figure(char, 410, FIG_H, view="front",
                             pose_fn=pose_fn)
        elif pname == "point_at":
            def _point(c):
                fn = PRIMITIVES["point_at"](
                    c, (205 + 260, FIG_GROUND - 320), duration=1.0)
                fn(0.6)
            fig, _ = _figure(char, 410, FIG_H, view="front",
                             pose_fn=_point)
        elif pname == "bend_pick":
            def _bend(c):
                fn = PRIMITIVES["bend_pick"](
                    c, (205 + 120, FIG_GROUND), duration=1.2,
                    ground_y=FIG_GROUND)
                fn(0.6)
            fig, _ = _figure(char, 410, FIG_H, view="front",
                             pose_fn=_bend)
        elif pname == "crouch":
            def _crouch(c):
                fn = PRIMITIVES["crouch"](c, duration=1.0,
                                          ground_y=FIG_GROUND)
                fn(0.5)
            fig, _ = _figure(char, 410, FIG_H, view="front",
                             pose_fn=_crouch)
        elif pname == "present_prop":
            fig, _ = _figure(char, 410, FIG_H, view="front",
                             pose_fn=_pose("present_prop", 0.6))
        else:  # hand_over: giver + receiver on one canvas.
            fig = Image.new("RGBA", (700, FIG_H), (0, 0, 0, 0))
            fdraw = ImageDraw.Draw(fig, "RGBA")
            receiver = build_char(char_dict, index, primary_art)
            _standing(char, 230, FIG_GROUND, facing=1)
            _standing(receiver, 480, FIG_GROUND, facing=-1)
            fn = PRIMITIVES["hand_over"](
                char, receiver, {"kind": "generic", "name": "item"},
                duration=1.2)
            fn(0.6)
            draw_character_v4(fdraw, char, expression="neutral",
                              view="front")
            draw_character_v4(fdraw, receiver,
                              expression="neutral", view="front")
        _paste_centered(img, fig, x, y2 + 44, pw, ph - 54)

    # Row D: prop interaction (upper-body crop: the hand is where
    # the prop lives).
    y3 = y2 + ph + 24
    _cell(img, draw, 40, y3, 2560, 300, title="prop interaction")
    weapon_id = (primary_art or {}).get("weapon_prop")
    prop = None
    if weapon_id:
        prop = props_by_name.get(script_prop_names.get(weapon_id))
    if weapon_id and prop is None:
        caption = (f"{weapon_id} declared, but no package prop "
                   f"record resolved")
    elif prop is not None:
        caption = (f"{prop.get('name')} ({weapon_id}, "
                   f"kind {prop.get('kind')})")
    else:
        caption = "no signature prop declared"
    char = build_char(char_dict, index, primary_art)
    fig_img = Image.new("RGBA", (500, FIG_H), (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(fig_img, "RGBA")
    _standing(char, 250, FIG_GROUND)
    fn = PRIMITIVES["present_prop"](char, duration=1.0)
    fn(0.6)
    joints = draw_character_v4(fdraw, char, expression="neutral",
                               view="front")
    if prop is not None:
        # The renderer's own prop drawing (_draw_prop): the sheet
        # shows the prop exactly as the video renders it. Explicit
        # size so a long-handled prop reads at sheet scale; the
        # geometry grip point sits on the hand.
        hand = joints.get("hand_r") or joints["shoulder"]
        _draw_prop(fdraw, hand[0], hand[1],
                   kind=str(prop.get("kind") or "generic"),
                   w=64, h=430)
    # Crop around the head + hand (measured from the joints, never
    # a fixed band: the drawn figure's vertical span depends on the
    # rig proportions, not on the canvas size).
    head_y = float(joints["head"][1])
    hand_y = float((joints.get("hand_r") or joints["shoulder"])[1])
    y0 = max(0, int(min(head_y, hand_y) - 210))
    y1 = min(FIG_H, int(max(head_y, hand_y) + 150))
    crop = fig_img.crop((0, y0, 500, y1))
    # Paste below the cell title (top ~40px) so the figure never
    # covers the "prop interaction" label.
    _paste_centered(img, crop, 60, y3 + 44, 420, 246)
    _label(draw, 600, y3 + 120, caption, size=30)
    _label(draw, 600, y3 + 170,
           "present_prop pose + the renderer's own prop drawing",
           size=24, color=GREY)
    return img


def hero_variants_sheet(char_dict, index, plan):
    name = str(char_dict.get("name"))
    states = plan["states"].get(name, {})
    art = plan["by_name"].get(name, {})
    variants = char_dict.get("costume_variants") or {}
    first_art = {}
    for sid, vid in states.items():
        first_art.setdefault(vid, art[sid])
    cw, chh = 410, 640
    # Width follows the variant count (7 states need 7 panels;
    # a fixed 2600px sheet cut WK06 off after WK04B was added).
    n = len(sorted(variants))
    W, H = 80 + n * (cw + 12) - 12, 900
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img, "RGBA")
    _label(draw, 40, 28, f"{name} — costume states", size=48,
           bold=True)
    _label(draw, 40, 88,
           "One variant per panel (front view). Changes persist "
           "until the next change; WK06 inherits WK05, weathered, "
           "no crown.", size=26, color=GREY)
    for i, vid in enumerate(sorted(variants)):
        x = 40 + i * (cw + 12)
        _cell(img, draw, x, 150, cw, chh, title=vid)
        char = build_char(char_dict, index, first_art.get(vid))
        fig, _ = _figure(char, 410, FIG_H, view="front")
        _paste_centered(img, fig, x, 194, cw, chh - 54)
    return img


def lineup(package, plan):
    chars = package["characters"]
    W, H = 2600, 800
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img, "RGBA")
    _label(draw, 40, 24, "WUKONG EP001 — all 14, primary costumes",
           size=44, bold=True)
    cw = (W - 80) // len(chars)
    name_font = _font(19, bold=True)
    for i, char_dict in enumerate(chars):
        name = str(char_dict.get("name"))
        states = plan["states"].get(name, {})
        primary = primary_variant(states)
        art = plan["by_name"].get(name, {})
        primary_art = next((art[s] for s, v in states.items()
                            if v == primary), None)
        char = build_char(char_dict, i, primary_art)
        fig, _ = _figure(char, cw - 8, FIG_H, view="front")
        x = 40 + i * cw
        _paste_centered(img, fig, x, 100, cw - 8, 560)
        # Wrap the name to the column width so neighbouring labels
        # never overlap (long names: "Hắc Bạch Vô Thường" etc.).
        lines: list[str] = []
        for word in name.split():
            if lines and draw.textlength(lines[-1] + " " + word,
                                         font=name_font) <= cw - 8:
                lines[-1] += " " + word
            else:
                lines.append(word)
        for j, line in enumerate(lines[:2]):
            _label(draw, x + 4, 676 + j * 26, line, size=19, bold=True)
        _label(draw, x + 4, 676 + 26 * min(len(lines), 2) + 4,
               primary or "-", size=20, color=GREY)
    return img


def main(argv):
    text = V4_PATH.read_text(encoding="utf-8")
    doc = parse_studio_script_v1(text)
    package = adapt_document(doc)
    plan = resolve_package_costumes(package)
    props_by_name = {str(p.get("name")): p
                     for p in package.get("props", [])
                     if isinstance(p, dict)}
    script_prop_names = {
        str(p.id): (p.fields or {}).get("NAME")
        for p in doc.props}
    wanted = set(argv[1:])
    OUT.mkdir(parents=True, exist_ok=True)
    for i, char_dict in enumerate(package["characters"]):
        cid = str(char_dict.get("identity_id")
                  or char_dict.get("id"))
        if wanted and cid not in wanted and \
                str(char_dict.get("name")) not in wanted:
            continue
        sheet = sheet_for(char_dict, i, plan, props_by_name,
                          script_prop_names)
        path = OUT / f"design_{cid}.png"
        sheet.save(path)
        print("wrote", path)
        if len(char_dict.get("costume_variants") or {}) > 1:
            vpath = OUT / f"design_{cid}_variants.png"
            hero_variants_sheet(char_dict, i, plan).save(vpath)
            print("wrote", vpath)
    if not wanted:
        lpath = OUT / "lineup_all14.png"
        lineup(package, plan).save(lpath)
        print("wrote", lpath)


if __name__ == "__main__":
    main(sys.argv)
