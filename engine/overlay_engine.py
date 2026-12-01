"""Reusable 2D actor and information graphics over rendered 3D frames."""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from .nasa_war_map_layer import composite_war_map
from .quality_profiles import resolve_quality_profile
from ai_clip_studio.map_renderer import (
    _compute_perspective_matrices, _project_point_perspective)


def smooth(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def back(t: float) -> float:
    t = max(0.0, min(1.0, t)) - 1
    return 1 + 2.70158 * t ** 3 + 1.70158 * t ** 2


def motion_ease(t: float, name: str) -> float:
    t = max(0.0, min(1.0, t))
    if name == "linear":
        return t
    if name == "ease_out":
        return 1 - (1 - t) ** 3
    if name == "back":
        return back(t)
    return smooth(t)


def font(size: int, bold: bool = False, italic: bool = False) -> ImageFont.FreeTypeFont:
    # Vietnamese-capable faces available here and on the Windows render
    # box. DejaVu Sans (regular/bold) and Noto Sans (italic) both cover
    # Vietnamese diacritics; there is no DejaVuSans-Oblique on this
    # machine, so italic falls through to Noto Sans Italic.
    if bold and italic:
        candidates = (
            Path("C:/Windows/Fonts/arialbi.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSans-BoldItalic.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf"),
        )
    elif bold:
        candidates = (
            Path("C:/Windows/Fonts/arialbd.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        )
    elif italic:
        candidates = (
            Path("C:/Windows/Fonts/ariali.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSans-Italic.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"),
        )
    else:
        candidates = (
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        )
    for candidate in candidates + (Path("C:/Windows/Fonts/arial.ttf"),):
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def _parse_rgb(value: Any, default: tuple[int, int, int]) -> tuple[int, int, int]:
    """Hex '#EA342E', a colour name, or [r, g, b] -> (r, g, b)."""
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        return (int(value[0]), int(value[1]), int(value[2]))
    if isinstance(value, str):
        named = {"red": (234, 52, 46), "teal": (23, 193, 151),
                 "cyan": (56, 189, 248), "yellow": (255, 205, 61),
                 "orange": (255, 150, 40)}
        if value.lower() in named:
            return named[value.lower()]
        text = value.strip().lstrip("#")
        if len(text) == 6:
            try:
                return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
            except ValueError:
                pass
    return default


def _wrap_lines(draw: ImageDraw.ImageDraw, text: str,
                face: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        proposal = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), proposal, font=face)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = proposal
    if current:
        lines.append(current)
    return lines


def _keyword_runs(words: list[str],
                  phrases: list[tuple[str, tuple[int, int, int]]]
                  ) -> dict[int, tuple[int, int, int]]:
    """Flat word indices covered by contiguous phrase matches (case-insensitive)."""
    covered: dict[int, tuple[int, int, int]] = {}
    for phrase, color in phrases:
        parts = str(phrase).upper().split()
        if not parts:
            continue
        for start in range(0, len(words) - len(parts) + 1):
            if words[start:start + len(parts)] == parts:
                for offset in range(len(parts)):
                    covered[start + offset] = color
    return covered


def _draw_pin(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: int,
              color: tuple[int, int, int], alpha: float) -> None:
    """Small map pin: filled circle, white centre dot, point below."""
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                 fill=color + (round(255 * alpha),),
                 outline=(255, 255, 255, round(220 * alpha)), width=max(1, radius // 4))
    draw.polygon([(cx - radius * .55, cy + radius * .35),
                  (cx + radius * .55, cy + radius * .35),
                  (cx, cy + radius * 1.5)], fill=color + (round(255 * alpha),))
    draw.ellipse((cx - radius * .32, cy - radius * .32, cx + radius * .32, cy + radius * .32),
                 fill=(255, 255, 255, round(235 * alpha)))


def _draw_glyph(draw: ImageDraw.ImageDraw, shape: str, cx: float, cy: float,
                size: float, color: tuple[int, int, int], alpha: float) -> None:
    """Built-in vector pictogram (no asset file, so no license question).

    Shapes: person | bag | box | soldier | dot | star.
    """
    fill = color + (round(255 * alpha),)
    half = size / 2
    if shape == "dot":
        draw.ellipse((cx - half, cy - half, cx + half, cy + half), fill=fill)
    elif shape == "star":
        points = []
        for index in range(10):
            angle = -math.pi / 2 + index * math.pi / 5
            radius = half if index % 2 == 0 else half * .45
            points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
        draw.polygon(points, fill=fill)
    elif shape == "person":
        draw.ellipse((cx - half * .42, cy - half, cx + half * .42, cy - half * .12), fill=fill)
        draw.pieslice((cx - half * .72, cy - half * .25, cx + half * .72, cy + half * 1.1),
                      180, 360, fill=fill)
    elif shape == "bag":
        # Money bag: WIDE flat sack + big knot + tie bar. (Two earlier
        # versions read as a water drop at ~40 px — a tall round body
        # with a narrow top is a teardrop silhouette. A sack is wide,
        # short, and flat-topped with the knot sticking up.)
        draw.ellipse((cx - half * .72, cy - half * .05, cx + half * .72, cy + half * .55),
                     fill=fill)
        draw.polygon([(cx - half * .38, cy - half * .05), (cx + half * .38, cy - half * .05),
                      (cx + half * .16, cy - half * .5), (cx - half * .16, cy - half * .5)],
                     fill=fill)
        draw.ellipse((cx - half * .24, cy - half * .72, cx + half * .24, cy - half * .36),
                     fill=fill)
        draw.rectangle((cx - half * .34, cy - half * .52, cx + half * .34, cy - half * .38),
                       fill=fill)
    elif shape == "box":
        draw.rectangle((cx - half * .7, cy - half * .45, cx + half * .7, cy + half * .55),
                       fill=fill)
    elif shape == "soldier":
        draw.ellipse((cx - half * .42, cy - half, cx + half * .42, cy - half * .12), fill=fill)
        draw.arc((cx - half * .55, cy - half * 1.05, cx + half * .55, cy - half * .05),
                 180, 360, fill=fill, width=max(2, int(size * .12)))
        draw.pieslice((cx - half * .72, cy - half * .25, cx + half * .72, cy + half * 1.1),
                      180, 360, fill=fill)
    else:
        draw.ellipse((cx - half, cy - half, cx + half, cy + half), fill=fill)


def kinetic_popup(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                  profile: dict[str, Any] | None = None) -> None:
    text = str(overlay.get("text", "")).strip()
    if not text:
        return
    mg = (profile or resolve_quality_profile())["motion_graphics"]
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    face = font(round(width * 0.038), bold=True)
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        proposal = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), proposal, font=face)[2] > width * 0.80:
            lines.append(current)
            current = word
        else:
            current = proposal
    if current:
        lines.append(current)

    pop = back(min(1.0, t))
    top = round(height * float(overlay.get("top", mg["popup_top_default"])) + height * 0.035 * (1.0 - pop))
    widest = max(draw.textbbox((0, 0), line, font=face)[2] for line in lines)
    left = round((width - widest) / 2)
    row_height = round(width * 0.056)
    pad_x, pad_y = 28, 16
    box = (left - pad_x, top - 4, left + widest + pad_x, top + row_height * len(lines) + pad_y)

    # Drop shadow behind pill.
    shadow_box = (box[0], box[1] + 6, box[2], box[3] + 6)
    draw.rounded_rectangle(shadow_box, radius=20, fill=(0, 0, 0, 140))
    # Clean editorial card: no legacy cyan outline or neon glow.
    draw.rounded_rectangle(
        box,
        radius=20,
        fill=(8, 18, 30, int(mg["popup_bg_alpha"])),
        outline=None,
        width=0,
    )
    text_color = tuple(mg["popup_text_color"]) + (255,)
    stroke_color = tuple(mg["popup_stroke_color"])
    stroke_w = int(mg["popup_stroke_width"])
    for index, line in enumerate(lines):
        extent = draw.textbbox((0, 0), line, font=face)[2]
        draw.text(
            ((width - extent) / 2, top + 6 + index * row_height),
            line,
            font=face,
            fill=text_color,
            stroke_width=stroke_w,
            stroke_fill=stroke_color,
        )
    layer.putalpha(layer.getchannel("A").point(lambda value: round(value * alpha)))
    canvas.alpha_composite(layer)


def data_callout(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                 profile: dict[str, Any] | None = None) -> None:
    """Count-up editorial number with staggered label reveal."""
    raw = str(overlay.get("text", "")).strip()
    match = re.search(r"(-?\d+(?:[., ]\d+)?)", raw)
    if not match:
        kinetic_popup(canvas, overlay, t, alpha, profile)
        return
    token = match.group(1)
    # Vietnamese scripts commonly use a dot as the thousands separator
    # (4.300 km) and a comma for decimals (17,1%). Keep both readable.
    if re.fullmatch(r"-?\d{1,3}(?:[. ]\d{3})+", token):
        normalized = token.replace(".", "").replace(" ", "")
        decimals = 0
    else:
        normalized = token.replace(",", ".")
        decimals = len(normalized.split(".", 1)[1]) if "." in normalized else 0
    target = float(normalized)
    value = target * smooth(t)
    # VEBAY 8.4: Vietnamese number format — dot thousands, comma decimals
    # ("120.538", "17,1"), matching the parsing comment above. The previous
    # code printed space-separated thousands ("120 538").
    number = (f"{value:,.{decimals}f}".replace(",", "\u0000")
              .replace(".", ",").replace("\u0000", "."))
    if overlay.get("plain_number"):
        # EP_061 v3 P2-8: years (1944/1945) must not take the thousands
        # separator ("1.944") — plain integer, count-up animation kept.
        number = str(int(round(value)))
    suffix = (raw[match.end():].strip() or raw[:match.start()].strip()).upper()
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    number_face = font(round(width * .105), bold=True)
    label_face = font(round(width * .032), bold=True)
    nw = draw.textbbox((0, 0), number, font=number_face)[2]
    # VEBAY 8.4 edit study (P0-2): map-pinned number card. With an anchor
    # [lon, lat] and the current frame's map context (framing / pitch /
    # render size, attached by compose()), the card is centred on the
    # anchor's projected screen point — so it drifts with the camera like
    # Vary's number cards. Without an anchor it keeps the old
    # screen-anchored `top` position.
    center_x = width / 2
    top = round(height * float(overlay.get("top", .18)))
    pad = round(width * .035)
    anchor = overlay.get("anchor")
    framing = overlay.get("_map_framing") or {}
    if (anchor and len(anchor) >= 2
            and all(key in framing for key in ("lon_min", "lon_max", "lat_min", "lat_max"))):
        map_size = overlay.get("_map_size") or [width, height]
        map_w, map_h = float(map_size[0]), float(map_size[1])
        lon0, lon1 = float(framing["lon_min"]), float(framing["lon_max"])
        lat0, lat1 = float(framing["lat_min"]), float(framing["lat_max"])
        px = (float(anchor[0]) - lon0) / max(1e-9, lon1 - lon0) * map_w
        py = (lat1 - float(anchor[1])) / max(1e-9, lat1 - lat0) * map_h
        pitch = float(overlay.get("_map_pitch") or 0)
        if pitch > 0.001:
            h_mat, _, _ = _compute_perspective_matrices(int(map_w), int(map_h), pitch)
            px, py = _project_point_perspective(px, py, h_mat)
        cx = px * width / max(1.0, map_w)
        cy = py * height / max(1.0, map_h)
        box_w = nw + 2 * pad
        center_x = max(box_w / 2 + 12, min(width - box_w / 2 - 12, cx))
        top = round(max(12, min(height - round(width * .16) - pad - 28,
                                cy - round(width * .08))))
    # VEBAY 8.5 (W-A): smooth entrance — the card starts ~1.2% of frame
    # height lower and settles upward over the first 30% of its reveal.
    # The count-up mechanism itself (ease-out ~2 s via smooth(t)) is
    # unchanged, and the map anchor (P0-2) still drives the card position.
    entrance = smooth(min(1.0, t / .3)) if t < 1.0 else 1.0
    top = round(top + height * .012 * (1.0 - entrance))
    box = (round(center_x - nw / 2 - pad), top - pad,
           round(center_x + nw / 2 + pad), top + round(width * .16))
    # VEBAY 8.5/9.0 fix (GPT audit P0-1/P0-4, minimal smart layout): the
    # card nudges down clear of flag emblems / marker cards supplied by
    # compose() via _avoid_boxes, and stays clear of the credit strip.
    # The `label` pill sits ABOVE the box, so the overlap test uses the
    # pill's top edge too — otherwise the pill itself lands on the marker
    # card it just dodged (seen in TEST 05 frame 60). Best effort — at
    # most 4 nudges, then it keeps the position.
    label = str(overlay.get("label", "")).strip().upper()
    pill_h = (label_face.size + round(height * .012)
              + round(height * .008) + 4) if label else 0
    avoid = []
    for entry in (overlay.get("_avoid_boxes") or []):
        if isinstance(entry, (list, tuple)) and len(entry) == 4:
            avoid.append(tuple(float(v) for v in entry))
    for _ in range(4):
        hit_bottom = None
        eff_top = box[1] - pill_h
        for ax0, ay0, ax1, ay1 in avoid:
            if (box[0] < ax1 + 8 and box[2] > ax0 - 8
                    and eff_top < ay1 + 8 and box[3] > ay0 - 8):
                hit_bottom = ay1
                break
        if hit_bottom is None:
            break
        shift = int(hit_bottom - eff_top + 12)
        top += shift
        box = (box[0], box[1] + shift, box[2], box[3] + shift)
    max_bottom = height - 70
    if box[3] > max_bottom:
        shift = box[3] - max_bottom
        top -= shift
        box = (box[0], box[1] - shift, box[2], box[3] - shift)
    boost = bool(overlay.get("contrast_boost", True))
    if boost:
        shadow = (box[0] - 7, box[1] + 10, box[2] + 7, box[3] + 16)
        draw.rounded_rectangle(shadow, radius=round(width * .03), fill=(0, 0, 0, 175))
    draw.rounded_rectangle(box, radius=round(width * .025),
                           fill=(3, 9, 17, 242 if boost else 218),
                           outline=(255, 221, 112, 150 if boost else 0),
                           width=max(1, round(width * .002)))
    draw.text((center_x - nw / 2, top), number, font=number_face,
              fill=(255, 209, 73, 255), stroke_width=2, stroke_fill=(0, 0, 0, 235))
    if suffix:
        lw = draw.textbbox((0, 0), suffix, font=label_face)[2]
        draw.text((center_x - lw / 2, top + round(width * .112)), suffix,
                  font=label_face, fill=(242, 247, 250, round(255 * smooth(t * 1.4 - .35))))
    # VEBAY 8.5/9.0 fix (GPT audit P0-1): an explicit `label` names what
    # the number measures ("DIỆN TÍCH TRIỀU TIÊN") so a bare "120.538 km²"
    # next to the capital card is never read as the city's area. Drawn as
    # a small pill above the number box.
    if label:
        lab_w = draw.textbbox((0, 0), label, font=label_face)[2]
        pill_pad = round(width * .02)
        pill_h = label_face.size + round(height * .012)
        pill_x0 = round(center_x - lab_w / 2 - pill_pad)
        pill_y0 = max(4, box[1] - pill_h - round(height * .008))
        pill_x1 = round(center_x + lab_w / 2 + pill_pad)
        pill_y1 = pill_y0 + pill_h
        draw.rounded_rectangle((pill_x0, pill_y0, pill_x1, pill_y1),
                               radius=round(width * .02),
                               fill=(3, 9, 17, 230),
                               outline=(255, 255, 255, 70), width=1)
        draw.text((center_x - lab_w / 2, pill_y0 + round(height * .006)), label,
                  font=label_face, fill=(255, 221, 112, 255))
    layer.putalpha(layer.getchannel("A").point(lambda value_: round(value_ * alpha)))
    canvas.alpha_composite(layer)


def switch_panel(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                 profile: dict[str, Any] | None = None) -> None:
    labels = [str(value) for value in overlay.get("items", [])]
    if not labels:
        return
    width, height = canvas.size
    draw = ImageDraw.Draw(canvas, "RGBA")
    face = font(round(width * 0.032), bold=True)
    for index, label in enumerate(labels):
        local = smooth(t * len(labels) - index)
        y = round(height * (0.18 + index * 0.072))
        color = (35, 220, 208, round(alpha * 240 * local))
        draw.rounded_rectangle((width * 0.1, y, width * 0.9, y + width * 0.058),
                               radius=14, fill=(9, 24, 38, round(alpha * 225)),
                               outline=(70, 210, 210, round(alpha * 160)), width=2)
        draw.ellipse((width * 0.13, y + 10, width * 0.13 + 26, y + 36), fill=color)
        draw.text((width * 0.2, y + 8), label, font=face,
                  fill=(235, 250, 248, round(alpha * 255)),
                  stroke_width=2, stroke_fill=(6, 14, 22, round(alpha * 220)))


def force_vectors(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                  profile: dict[str, Any] | None = None) -> None:
    width, height = canvas.size
    draw = ImageDraw.Draw(canvas, "RGBA")
    origin = overlay.get("origin", [0.5, 0.5])
    x0, y0 = width * origin[0], height * origin[1]
    for vector in overlay.get("vectors", []):
        dx, dy = vector.get("direction", [0, -1])
        length = width * float(vector.get("length", 0.2)) * smooth(t)
        norm = max(math.hypot(dx, dy), 0.001)
        x1, y1 = x0 + dx / norm * length, y0 + dy / norm * length
        color = tuple(vector.get("color", [255, 201, 102])) + (round(255 * alpha),)
        draw.line((x0, y0, x1, y1), fill=color, width=max(4, round(width * 0.007)))
        draw.ellipse((x1 - 8, y1 - 8, x1 + 8, y1 + 8), fill=color)


def split_screen_chart(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                       profile: dict[str, Any] | None = None) -> None:
    values = [float(value) for value in overlay.get("values", [])]
    if len(values) < 2:
        return
    width, height = canvas.size
    draw = ImageDraw.Draw(canvas, "RGBA")
    top = height * float(overlay.get("top", 0.64))
    bottom = height * 0.91
    draw.rounded_rectangle((width * 0.08, top, width * 0.92, bottom), radius=18,
                           fill=(6, 20, 31, round(225 * alpha)),
                           outline=(77, 229, 225, round(150 * alpha)), width=2)
    maximum = max(max(values), 0.001)
    count = max(2, math.ceil(len(values) * smooth(t)))
    points = [(width * (0.13 + 0.74 * i / (len(values) - 1)),
               bottom - 28 - (bottom - top - 58) * values[i] / maximum) for i in range(count)]
    draw.line(points, fill=(77, 229, 225, round(255 * alpha)), width=max(4, round(width * 0.007)), joint="curve")
    for px, py in points:
        draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(255, 240, 180, round(255 * alpha)))
    if overlay.get("label"):
        draw.text((width * 0.13, top + 12), str(overlay["label"]), font=font(round(width * 0.03), bold=True),
                  fill=(235, 250, 248, round(255 * alpha)))


def meme_asset(canvas: Image.Image, folder: Path, overlay: dict, t: float, alpha: float) -> None:
    relative = str(overlay.get("path", ""))
    source = (folder / relative).resolve()
    if not source.is_relative_to(folder.resolve()) or not source.is_file():
        raise FileNotFoundError(f"meme overlay missing: {relative}")
    width, height = canvas.size
    with Image.open(source) as opened:
        image = opened.convert("RGBA")
    target_width = max(8, round(width * float(overlay.get("width", .28)) * back(min(1.0, t))))
    target_height = max(8, round(image.height * target_width / max(1, image.width)))
    image = image.resize((target_width, target_height), Image.Resampling.LANCZOS)
    image.putalpha(image.getchannel("A").point(lambda value: round(value * alpha)))
    x = round(width * float(overlay.get("x", .76)) - target_width / 2)
    y = round(height * float(overlay.get("y", .24)) - target_height / 2)
    canvas.alpha_composite(image, (x, y))


def _episode_image(folder: Path, relative: str) -> Image.Image:
    source = (folder / relative).resolve()
    if not source.is_relative_to(folder.resolve()) or not source.is_file():
        raise FileNotFoundError(f"episode image overlay missing: {relative}")
    with Image.open(source) as opened:
        return opened.convert("RGBA")


def reference_photo(canvas: Image.Image, folder: Path, overlay: dict,
                    t: float, alpha: float) -> None:
    """Episode-local sourced evidence image, including map-anchored expansion."""
    image = _episode_image(folder, str(overlay.get("path", "")))
    width, height = canvas.size
    reveal_t = max(0.0, min(1.0, t))
    lifetime_t = max(0.0, min(1.0, float(overlay.get("_lifetime_t", reveal_t))))
    presentation = str(overlay.get("presentation", "card"))
    anchored = presentation == "marker_expansion"
    if anchored:
        # The evidence grows out of its geographic anchor, then settles as a
        # full-screen documentary cutaway. This keeps photo and map in one
        # visual sentence instead of producing a detached slideshow card.
        expansion = smooth(min(1.0, reveal_t / .72))
        target_width = max(32, round(width * (.18 + .82 * expansion)))
        target_height = max(24, round(height * (.12 + .88 * expansion)))
    else:
        target_width = max(32, round(width * float(overlay.get("width", .72)) * (.88 + .12 * back(reveal_t))))
        target_height = max(24, round(height * float(overlay.get("height", .32))))
    fit_mode = str(overlay.get("fit_mode", "cover")).lower()
    scale = (min(target_width / image.width, target_height / image.height)
             if fit_mode == "contain" else max(target_width / image.width, target_height / image.height))
    motion_model = str(overlay.get("motion_model", "documentary_parallax"))
    parallax = motion_model in {"documentary_parallax", "geographic_parallax"} and fit_mode != "contain"
    if parallax:
        # Overscan creates genuine crop room. The sharp source then travels on
        # an opposing eased path for the whole evidence hold—not only during
        # its entrance—so a sourced still becomes an editorial camera move.
        landscape_to_portrait = image.width > image.height and target_height > target_width
        overscan = 1.20 if landscape_to_portrait else 1.10
        # A 3% crop drift disappears on a phone and was repeatedly judged as
        # a static hold. Use a restrained but visible documentary push over
        # the full lifetime; this is principal-picture motion, not an entrance.
        scale *= overscan + .14 * smooth(lifetime_t)
    resized = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
    if fit_mode == "contain":
        fitted = Image.new("RGBA", (target_width, target_height), (3, 8, 14, 255))
        fitted.alpha_composite(resized, ((target_width - resized.width) // 2,
                                         (target_height - resized.height) // 2))
        resized = fitted
    else:
        crop_anchor = overlay.get("crop_anchor") or [.5, .5]
        crop_x = max(0.0, min(1.0, float(crop_anchor[0])))
        crop_y = max(0.0, min(1.0, float(crop_anchor[1])))
        if parallax:
            drift = smooth(lifetime_t) - .5
            direction = -1.0 if crop_x > .55 else 1.0
            crop_x = max(.08, min(.92, crop_x + direction * drift * .20))
            crop_y = max(.08, min(.92, crop_y - drift * .10))
        left = max(0, min(resized.width - target_width,
                          round(resized.width * crop_x - target_width * crop_x)))
        top = max(0, min(resized.height - target_height,
                         round(resized.height * crop_y - target_height * crop_y)))
        resized = resized.crop((left, top, left + target_width, top + target_height))
    radius = (0 if presentation in {"full_bleed_cutaway", "split_screen_top", "marker_expansion"} else
              max(12, round(width * .025)))
    mask = Image.new("L", resized.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, resized.width - 1, resized.height - 1), radius=radius, fill=255)
    use_wipe = (presentation in {"editorial_strip", "split_screen_top"} or
                (presentation == "full_bleed_cutaway" and str(overlay.get("mask", "none")) == "wipe"))
    if use_wipe:
        # A real mask reveal plus a small opposing image pan avoids a detached
        # slideshow-card entrance while keeping the source crop deterministic.
        visible_width = max(1, round(resized.width * smooth(reveal_t)))
        reveal_mask = Image.new("L", resized.size, 0)
        ImageDraw.Draw(reveal_mask).rectangle((0, 0, visible_width, resized.height), fill=255)
        mask = ImageChops.multiply(mask, reveal_mask)
    if str(overlay.get("mask", "none")) == "iris" and not anchored and reveal_t < .24:
        iris = Image.new("L", resized.size, 0)
        iris_draw = ImageDraw.Draw(iris)
        radius_x = max(1, round(resized.width * smooth(reveal_t / .24)))
        radius_y = max(1, round(resized.height * smooth(reveal_t / .24)))
        cx, cy = resized.width // 2, resized.height // 2
        iris_draw.ellipse((cx - radius_x, cy - radius_y, cx + radius_x, cy + radius_y), fill=255)
        mask = ImageChops.multiply(mask, iris)
    # Marker expansion already reveals through geometry. Fading the pixels at
    # the same time lets the map bleed through the evidence image and creates
    # an amateur "ghost" composite. Keep the growing image opaque.
    image_alpha = 1.0 if anchored else alpha
    resized.putalpha(ImageChops.multiply(resized.getchannel("A"), mask).point(
        lambda value: round(value * image_alpha)))
    anchor_x = float(overlay.get("x", .5))
    anchor_y = float(overlay.get("y", .64))
    if anchored:
        expansion = smooth(min(1.0, reveal_t / .72))
        center_x = anchor_x + (.5 - anchor_x) * expansion
        center_y = anchor_y + (.5 - anchor_y) * expansion
    else:
        center_x, center_y = anchor_x, anchor_y
    x = round(width * center_x - target_width / 2)
    entrance = 1.0 - smooth(max(0.0, min(1.0, t)))
    slide_distance = .08 if str(overlay.get("reveal_style", "fade")) == "slide" else .035
    y = round(height * center_y - target_height / 2 + height * slide_distance * entrance)
    if presentation == "side_card":
        x += round(width * .05 * entrance)
    # A researched image remains attached to the geographic story.  Reveal a
    # restrained pin pulse and routed connector before the card settles.  The
    # line is deliberately drawn behind the card and uses a two-segment path so
    # it stays legible over detailed satellite imagery.
    if bool(overlay.get("geographic_connector")) and presentation in {"side_card", "split_screen_top"}:
        source_x = round(width * max(.04, min(.96, float(overlay.get("source_x", .5)))))
        source_y = round(height * max(.06, min(.94, float(overlay.get("source_y", .5)))))
        card_edge_x = x if source_x <= x + target_width / 2 else x + target_width
        card_edge_y = max(y + 20, min(y + target_height - 20, source_y))
        elbow_x = round(source_x + (card_edge_x - source_x) * .46)
        connector_t = smooth(min(1.0, reveal_t / .68))
        points = [(source_x, source_y), (elbow_x, source_y), (card_edge_x, card_edge_y)]
        lengths = [abs(elbow_x - source_x), abs(card_edge_x - elbow_x) + abs(card_edge_y - source_y)]
        remaining = (sum(lengths) or 1) * connector_t
        visible = [points[0]]
        for start_point, end_point, segment_length in zip(points, points[1:], lengths):
            if remaining <= 0:
                break
            ratio = min(1.0, remaining / max(1, segment_length))
            visible.append((round(start_point[0] + (end_point[0] - start_point[0]) * ratio),
                            round(start_point[1] + (end_point[1] - start_point[1]) * ratio)))
            remaining -= segment_length
            if ratio < 1.0:
                break
        connector = ImageDraw.Draw(canvas, "RGBA")
        if len(visible) >= 2:
            connector.line(visible, fill=(2, 8, 14, round(210 * alpha)),
                           width=max(5, round(width * .009)), joint="curve")
            connector.line(visible, fill=(255, 207, 72, round(245 * alpha)),
                           width=max(2, round(width * .004)), joint="curve")
        pulse = max(4, round(width * (.012 + .014 * (1.0 - connector_t))))
        connector.ellipse((source_x - pulse, source_y - pulse, source_x + pulse, source_y + pulse),
                          outline=(255, 207, 72, round(245 * alpha)),
                          width=max(2, round(width * .004)))
        connector.ellipse((source_x - 3, source_y - 3, source_x + 3, source_y + 3),
                          fill=(255, 247, 220, round(255 * alpha)))
    repaired = bool(overlay.get("repair_shadow_boost", False))
    if presentation not in {"full_bleed_cutaway", "split_screen_top", "marker_expansion"}:
        shadow = Image.new("RGBA", resized.size, (0, 0, 0, 190 if repaired else 150))
        shadow_strength = .85 if repaired else .65
        shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(max(5, width * .018))).point(
            lambda value: round(value * alpha * shadow_strength)))
        canvas.alpha_composite(shadow, (x + 8, y + 14))
    canvas.alpha_composite(resized, (x, y))
    draw = ImageDraw.Draw(canvas, "RGBA")
    caption = str(overlay.get("caption", "")).strip()
    if caption:
        # Size against the card, not the delivery canvas, so long captions do
        # not spill out when a phone-safe inset is intentionally small.
        estimated = target_width / max(1.0, len(caption) * .62)
        face = font(max(13, min(round(width * .028), round(estimated))), bold=True)
        caption_bottom = (y + target_height - round(height * .08)
                          if presentation == "full_bleed_cutaway" else y + target_height - 10)
        caption_top = caption_bottom - 48
        draw.rounded_rectangle((x + 12, caption_top - 2, x + target_width - 12, caption_bottom),
                               radius=12, fill=(3, 10, 18, round(210 * alpha)))
        caption_width = draw.textbbox((0, 0), caption, font=face)[2]
        draw.text((x + (target_width - caption_width) / 2, caption_top + 6), caption, font=face,
                  fill=(255, 247, 220, round(255 * alpha)))
    credit = str(overlay.get("credit", "")).strip() if overlay.get("draw_credit", True) else ""
    if credit:
        credit_face = font(max(10, min(round(width * .017),
                                       round(target_width / max(1.0, len(credit) * .55)))))
        draw.text((x + 8, y + target_height + 6), credit, font=credit_face,
                  fill=(225, 232, 238, round(215 * alpha)), stroke_width=2,
                  stroke_fill=(2, 7, 12, round(230 * alpha)))


def flag_comparison(canvas: Image.Image, folder: Path, overlay: dict,
                    t: float, alpha: float) -> None:
    """Two sourced flag cards; national identity remains episode data."""
    items = list(overlay.get("items") or [])
    if len(items) != 2:
        raise ValueError("flag_comparison requires exactly two items")
    width, height = canvas.size
    draw = ImageDraw.Draw(canvas, "RGBA")
    card_w, card_h = round(width * .37), round(width * .235)
    gap = round(width * .045)
    total = card_w * 2 + gap
    start_x = round((width - total) / 2)
    y = round(height * float(overlay.get("y", .18)))
    for index, item in enumerate(items):
        local = smooth(t * 1.4 - index * .18)
        x = start_x + index * (card_w + gap)
        draw.rounded_rectangle((x, y, x + card_w, y + card_h), radius=18,
                               fill=(4, 13, 23, round(225 * alpha * local)),
                               outline=(255, 255, 255, round(90 * alpha * local)), width=2)
        flag = _episode_image(folder, str(item.get("path", "")))
        fw, fh = card_w - 28, round((card_w - 28) / 2)
        flag = flag.resize((fw, fh), Image.Resampling.LANCZOS)
        flag.putalpha(flag.getchannel("A").point(lambda value: round(value * alpha * local)))
        canvas.alpha_composite(flag, (x + 14, y + 14))
        label = str(item.get("label", ""))
        label_face = font(max(17, round(width * .027)), bold=True)
        extent = draw.textbbox((0, 0), label, font=label_face)[2]
        draw.text((x + (card_w - extent) / 2, y + fh + 22), label, font=label_face,
                  fill=(248, 250, 252, round(255 * alpha * local)), stroke_width=2,
                  stroke_fill=(2, 7, 12, round(240 * alpha * local)))


def flag_badge(canvas: Image.Image, folder: Path, overlay: dict,
               t: float, alpha: float) -> None:
    """Small sourced identity badge; never paints a flag over the territory."""
    width, height = canvas.size
    flag = _episode_image(folder, str(overlay.get("path", "")))
    badge_w = round(width * float(overlay.get("width", .18)))
    flag_h = round(badge_w * .52)
    label = str(overlay.get("label", "")).upper()
    label_face = font(max(15, round(width * .025)), bold=True)
    label_w = ImageDraw.Draw(canvas).textbbox((0, 0), label, font=label_face)[2] if label else 0
    card_w = badge_w + (label_w + round(width * .045) if label else 0)
    card_h = flag_h + round(width * .034)
    scale = .88 + .12 * back(min(1.0, t))
    card_w = round(card_w * scale); card_h = round(card_h * scale)
    x = round(width * float(overlay.get("x", .5)) - card_w / 2)
    y = round(height * float(overlay.get("y", .22)) - card_h / 2)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    draw.rounded_rectangle((x, y, x + card_w, y + card_h), radius=max(10, round(width * .018)),
                           fill=(3, 10, 18, round(205 * alpha)),
                           outline=(255, 255, 255, round(65 * alpha)), width=1)
    fw = min(badge_w, card_w - 18)
    fh = round(flag.height * fw / max(1, flag.width))
    if fh > flag_h:
        fh = flag_h
        fw = round(flag.width * fh / max(1, flag.height))
    flag = flag.resize((fw, fh), Image.Resampling.LANCZOS)
    flag.putalpha(flag.getchannel("A").point(lambda value: round(value * alpha)))
    layer.alpha_composite(flag, (x + 9, y + (card_h - fh) // 2))
    if label:
        draw.text((x + fw + round(width * .026), y + (card_h - label_face.size) / 2 - 3), label,
                  font=label_face, fill=(250, 248, 242, round(255 * alpha)),
                  stroke_width=1, stroke_fill=(1, 6, 10, round(230 * alpha)))
    canvas.alpha_composite(layer)


def area_comparison(canvas: Image.Image, overlay: dict,
                    t: float, alpha: float,
                    profile: dict[str, Any] | None = None) -> None:
    """Area-honest comparison using circles whose areas match authored values."""
    items = list(overlay.get("items") or [])
    if len(items) != 2 or any(float(item.get("value", 0)) <= 0 for item in items):
        raise ValueError("area_comparison requires two positive values")
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    panel = (round(width * .055), round(height * float(overlay.get("top", .29))),
             round(width * .945), round(height * float(overlay.get("bottom", .81))))
    draw.rounded_rectangle(panel, radius=round(width * .035), fill=(3, 10, 17, round(222 * alpha)),
                           outline=(255, 255, 255, round(48 * alpha)), width=1)
    title = str(overlay.get("title", "SO SÁNH DIỆN TÍCH THỰC")).upper()
    title_face = font(round(width * .032), bold=True)
    draw.text((panel[0] + 25, panel[1] + 24), title, font=title_face,
              fill=(238, 243, 246, round(245 * alpha)))
    values = [float(item["value"]) for item in items]
    maximum = max(values)
    max_r = min(width * .245, (panel[3] - panel[1]) * .27)
    centers = [(width * .29, panel[1] + (panel[3] - panel[1]) * .56),
               (width * .71, panel[1] + (panel[3] - panel[1]) * .56)]
    for index, (item, value, center) in enumerate(zip(items, values, centers)):
        local = smooth(t * 1.8 - index * .22)
        radius = max_r * math.sqrt(value / maximum) * local
        color = tuple(item.get("color", [91, 206, 232] if index == 0 else [255, 190, 74]))
        cx, cy = center
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                     fill=color + (round(82 * alpha),), outline=color + (round(245 * alpha),),
                     width=max(2, round(width * .005)))
        label = str(item.get("label", "")).upper()
        value_text = str(item.get("display", value))
        label_face = font(round(width * .028), bold=True)
        number_face = font(round(width * .036), bold=True)
        lw = draw.textbbox((0, 0), label, font=label_face)[2]
        nw = draw.textbbox((0, 0), value_text, font=number_face)[2]
        draw.text((cx - lw / 2, panel[3] - 105), label, font=label_face,
                  fill=(245, 247, 248, round(255 * alpha * local)))
        draw.text((cx - nw / 2, panel[3] - 68), value_text, font=number_face,
                  fill=color + (round(255 * alpha * local),))
    ratio = str(overlay.get("ratio_label", "")).strip()
    if ratio:
        ratio_face = font(round(width * .045), bold=True)
        rw = draw.textbbox((0, 0), ratio, font=ratio_face)[2]
        draw.text(((width - rw) / 2, panel[1] + 75), ratio, font=ratio_face,
                  fill=(255, 223, 126, round(255 * alpha * smooth(t * 1.5 - .4))),
                  stroke_width=2, stroke_fill=(2, 7, 12, round(225 * alpha)))
    canvas.alpha_composite(layer)


def kinetic_headline(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                     profile: dict[str, Any] | None = None) -> None:
    """Documentary headline: pop / masked reveal / word stagger + keyword box.

    Modes (overlay["mode"]):
    - "stagger" (default): the pre-8.5 behaviour — words rise in one by one.
    - "pop": the whole block appears at once within the first ~6% of the
      reveal window (about 0.05 s at the default reveal 0.18 on a 5 s
      shot), matching Vary (pop-in <=0.15 s, no per-word stagger,
      no bounce, no glow).
    - "mask": the whole block is wiped in left-to-right (masked reveal).
    Keyword boxes (overlay["keyword_box"]: ["CỤM TỪ", ...] plus
    overlay["keyword_box_color"]: "#EA342E" | [r, g, b] | "teal" | "cyan",
    or overlay["keyword_boxes"]: [{phrase, color}, ...]): a solid colour
    box is drawn behind exactly the keyword phrase, with the words in
    white on top — Vary's highlight style. Without keyword_box,
    overlay["accent_words"] (word indices) still recolours words, as
    before. Font size is unchanged (§11.1: engine size already matches
    Vary). No cyan frame, no bounce, no glow.
    """
    text = str(overlay.get("text", "")).strip().upper()
    if not text:
        return
    words = text.split()
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    face = font(round(width * float(overlay.get("font_ratio", .072))), bold=True)
    accent = tuple(overlay.get("accent_color", (255, 205, 61)))
    mode = str(overlay.get("mode", "stagger")).lower()
    keyword_specs = overlay.get("keyword_boxes") or []
    if not keyword_specs and overlay.get("keyword_box"):
        shared = overlay.get("keyword_box_color", "#EA342E")
        keyword_specs = [{"phrase": item, "color": shared}
                         for item in overlay["keyword_box"]]
    keyword_phrases = [(str(spec.get("phrase", "")),
                        _parse_rgb(spec.get("color", "#EA342E"), (234, 52, 46)))
                       for spec in keyword_specs if isinstance(spec, dict)]
    x = round(width * float(overlay.get("left", .075)))
    y = round(height * float(overlay.get("top", .16)))
    max_width = width * .84
    def balanced_rows(typeface: ImageFont.FreeTypeFont) -> list[list[str]]:
        whole = draw.textbbox((0, 0), " ".join(words), font=typeface)[2]
        if whole <= max_width or len(words) < 2:
            return [words]
        candidates = []
        for split in range(1, len(words)):
            left, right = words[:split], words[split:]
            left_w = draw.textbbox((0, 0), " ".join(left), font=typeface)[2]
            right_w = draw.textbbox((0, 0), " ".join(right), font=typeface)[2]
            orphan_penalty = 9999 if len(right) == 1 and len(words) > 3 else 0
            candidates.append((max(left_w, right_w) + abs(left_w - right_w) * .18 + orphan_penalty,
                               left_w, right_w, [left, right]))
        return min(candidates, key=lambda item: item[0])[3]

    rows = balanced_rows(face)
    while face.size > 20 and any(draw.textbbox((0, 0), " ".join(row), font=face)[2] > max_width
                                 for row in rows):
        face = font(face.size - 2, bold=True)
        rows = balanced_rows(face)
    covered = _keyword_runs(words, keyword_phrases)
    accent_indices = set(overlay.get("accent_words", []))
    pop_local = smooth(min(1.0, t / .06))
    row_h = round(face.size * 1.18)
    # Precompute each row's word x positions so keyword boxes can be
    # drawn behind exact phrases before any text is painted.
    layout: list[list[tuple[str, int, int, int]]] = []  # (word, flat index, x, width)
    flat = 0
    for row in rows:
        placed = []
        cursor_x = x
        for word in row:
            token_w = draw.textbbox((0, 0), word + " ", font=face)[2]
            word_w = draw.textbbox((0, 0), word, font=face)[2]
            placed.append((word, flat, cursor_x, word_w))
            cursor_x += token_w
            flat += 1
        layout.append(placed)
    # Solid keyword boxes first (Vary: coloured box behind the phrase).
    for row_index, placed in enumerate(layout):
        cursor_y = y + row_index * row_h
        runs: list[list] = []
        current_run = None
        for word, flat_index, wx, ww in placed:
            color = covered.get(flat_index)
            if (color is not None and current_run is not None
                    and current_run[2] == color and current_run[1] == flat_index - 1):
                current_run[1] = flat_index
                current_run[4] = wx + ww
            else:
                if current_run is not None:
                    runs.append(current_run)
                current_run = ([flat_index, flat_index, color, wx, wx + ww]
                               if color is not None else None)
        if current_run is not None:
            runs.append(current_run)
        for start, _end, color, x0, x1 in runs:
            if mode == "pop":
                box_local = pop_local
            elif mode == "mask":
                box_local = 1.0
            else:
                box_local = smooth(t * 1.7 - start * .12)
            if box_local <= 0:
                continue
            pad_x = round(face.size * .18)
            pad_y = round(face.size * .10)
            draw.rounded_rectangle((x0 - pad_x, cursor_y - pad_y,
                                    x1 + pad_x, cursor_y + face.size + pad_y),
                                   radius=round(face.size * .14),
                                   fill=color + (round(255 * alpha * box_local),))
    for row_index, placed in enumerate(layout):
        cursor_y = y + row_index * row_h
        for word, flat_index, wx, _ww in placed:
            if mode == "pop":
                local = pop_local
                rise = round(width * .008 * (1 - local))
            elif mode == "mask":
                local = 1.0
                rise = 0
            else:
                local = smooth(t * 1.7 - flat_index * .12)
                rise = round(width * .045 * (1 - local))
            if local <= 0:
                continue
            if flat_index in covered:
                color = (255, 255, 255)
                stroke_w = 0
            else:
                color = accent if flat_index in accent_indices else (248, 249, 246)
                stroke_w = 2
            draw.text((wx, cursor_y + rise), word, font=face,
                      fill=color + (round(255 * alpha * local),),
                      stroke_width=stroke_w, stroke_fill=(0, 0, 0, round(210 * alpha * local)))
    if mode == "pop":
        rule_t = pop_local
    elif mode == "mask":
        rule_t = smooth(t)
    else:
        rule_t = smooth(t * 1.45 - .35)
    draw.rounded_rectangle((x, cursor_y + row_h + 8,
                            x + round(max_width * rule_t), cursor_y + row_h + 15),
                           radius=4, fill=accent + (round(245 * alpha),))
    if mode == "mask":
        # Masked text reveal: wipe the whole block in left-to-right.
        # (Alpha is already baked into each draw call, so the wipe only
        # clips the alpha channel — it does not scale opacity again.)
        wipe = Image.new("L", canvas.size, 0)
        ImageDraw.Draw(wipe).rectangle((0, 0, round(width * smooth(t)), height), fill=255)
        layer.putalpha(ImageChops.darker(layer.getchannel("A"), wipe))
    canvas.alpha_composite(layer)


def _format_vi(value: float, decimals: int = 0) -> str:
    """Vietnamese number formatting: dot thousands separator, no decimals by default."""
    if decimals > 0:
        whole, _, frac = f"{value:,.{decimals}f}".partition(".")
        return whole.replace(",", ".") + "," + frac
    return f"{int(round(value)):,}".replace(",", ".")


def ranking_bars(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                 profile: dict[str, Any] | None = None) -> None:
    """Animated horizontal ranking bars (Vary-style comparison).

    ``items``: [{label, value, color?, display?}]. Bars grow left to
    right with a stagger; the value at each bar end counts up with it.
    Bars are VALUE-TRUE (length ∝ value) — Vary draws them illustrative
    (532 vs 508 shown ~1.3x), VEBAY keeps true proportion by decision.
    The panel is kept quiet (low alpha, hairline outline) so it reads as
    part of the map composition, not a dashboard widget.
    """
    items = [item for item in (overlay.get("items") or []) if float(item.get("value", 0)) > 0]
    if not items:
        return
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    left = round(width * float(overlay.get("left", .055)))
    right = round(width * float(overlay.get("right", .945)))
    top = round(height * float(overlay.get("top", .795)))
    title = str(overlay.get("title", "")).strip().upper()
    title_face = font(round(width * .030), bold=True)
    label_face = font(round(width * .028), bold=True)
    value_face = font(round(width * .032), bold=True)
    bar_h = max(18, round(width * float(overlay.get("bar_height_ratio", .038))))
    row_gap = round(height * .016)
    pad = round(width * .035)
    maximum = max(float(item["value"]) for item in items)
    title_h = title_face.size + round(height * .012) if title else 0
    panel_h = pad * 2 + title_h + sum(label_face.size + round(height * .006) + bar_h + row_gap
                                      for _ in items) - row_gap
    panel = (left, top, right, top + panel_h)
    draw.rounded_rectangle(panel, radius=round(width * .035),
                           fill=(3, 10, 17, round(208 * alpha)),
                           outline=(255, 255, 255, round(36 * alpha)), width=1)
    cursor_y = top + pad
    if title:
        draw.text((left + pad, cursor_y), title, font=title_face,
                  fill=(238, 243, 246, round(245 * alpha)))
        cursor_y += title_h
    track_x = left + pad
    track_w = right - left - pad * 2
    for index, item in enumerate(items):
        local = smooth(t * 1.6 - index * .25)
        if local <= 0:
            continue
        color = tuple(item.get("color", [91, 206, 232] if index == 0 else [255, 190, 74]))
        label = str(item.get("label", "")).strip().upper()
        draw.text((track_x, cursor_y), label, font=label_face,
                  fill=(245, 247, 248, round(255 * alpha * local)))
        cursor_y += label_face.size + round(height * .006)
        value = float(item["value"])
        fill_w = max(bar_h, round(track_w * (value / maximum) * local))
        draw.rounded_rectangle((track_x, cursor_y, track_x + track_w, cursor_y + bar_h),
                               radius=bar_h // 2, fill=(255, 255, 255, round(20 * alpha)))
        draw.rounded_rectangle((track_x, cursor_y, track_x + fill_w, cursor_y + bar_h),
                               radius=bar_h // 2, fill=color + (round(245 * alpha),))
        value_text = str(item.get("display") or _format_vi(value * local))
        vw = draw.textbbox((0, 0), value_text, font=value_face)[2]
        vx = min(track_x + fill_w + round(width * .02), right - pad - vw)
        draw.text((vx, cursor_y + (bar_h - value_face.size) // 2), value_text,
                  font=value_face, fill=(248, 249, 246, round(255 * alpha * local)),
                  stroke_width=1, stroke_fill=(0, 0, 0, round(180 * alpha * local)))
        cursor_y += bar_h + row_gap
    canvas.alpha_composite(layer)


def donut_chart(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                profile: dict[str, Any] | None = None) -> None:
    """Proportional donut chart (Vary-style share visual).

    ``items``: [{label, value, color?, display?}] with at least two
    positive values. The ring sweeps with ``smooth(t)`` from -90 deg; the
    first item's share sits in the centre; a legend lists each item's
    label, share and formatted value. The ring is SMALL by default
    (diameter_ratio 0.30 of frame width, cap 220 px at 720 w — down from
    0.42/300) so it does not cover the map, and it shrinks further to
    fit above the NASA credit line, or inside overlay["free_rect"]
    ([x0, y0, x1, y1] fractions of the frame that must stay visible).
    """
    items = [item for item in (overlay.get("items") or []) if float(item.get("value", 0)) > 0]
    if len(items) < 2:
        return
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    left = round(width * float(overlay.get("left", .055)))
    right = round(width * float(overlay.get("right", .945)))
    top = round(height * float(overlay.get("top", .60)))
    title = str(overlay.get("title", "")).strip().upper()
    title_face = font(round(width * .030), bold=True)
    label_face = font(round(width * .028), bold=True)
    value_face = font(round(width * .030), bold=True)
    center_face = font(round(width * .052), bold=True)
    pad = round(width * .035)
    total = sum(float(item["value"]) for item in items)
    title_h = title_face.size + round(height * .012) if title else 0
    legend_row_h = label_face.size + round(height * .010)
    gap = round(height * .014)
    # Fit the ring above the credit line: the panel bottom must stay clear
    # of the attribution strip at the bottom of the frame.
    budget = (height - 70) - top - (pad * 2 + title_h + gap + legend_row_h * len(items))
    ring_d = max(96, min(round(width * float(overlay.get("diameter_ratio", .30))), 220, budget))
    free = overlay.get("free_rect")
    if free and len(free) == 4:
        fx0, fy0, fx1, fy1 = (float(value) for value in free)
        ring_d = max(96, min(ring_d, round((fx1 - fx0) * width),
                             round((fy1 - fy0) * height * .55)))
    # VEBAY 8.5/9.0 fix (GPT audit P0-3): the panel was full-width
    # (0.055..0.945 of the frame) while the ring is only 0.30 — it covered
    # ~30% of the map. Narrow the panel to its content (ring + widest
    # legend row + title) and centre it on the episode's left/right
    # midpoint, so the map stays visible on both sides. The rest of this
    # function reads `left`/`right`, so reassigning them is enough.
    chip = max(10, round(width * .02))
    legend_w = 0
    for item in items:
        label = str(item.get("label", "")).strip().upper()
        share_text = f"{100 * float(item['value']) / total:.1f}".replace(".", ",") + "%"
        value_text = str(item.get("display") or _format_vi(float(item["value"])))
        right_text = f"{share_text}  ·  {value_text}"
        legend_w = max(legend_w,
                       draw.textbbox((0, 0), label, font=label_face)[2] + chip + 10
                       + draw.textbbox((0, 0), right_text, font=value_face)[2])
    title_w = draw.textbbox((0, 0), title, font=title_face)[2] if title else 0
    panel_w = max(ring_d, legend_w, title_w) + pad * 2
    panel_w = min(right - left, panel_w)
    cx_panel = (left + right) // 2
    left = max(0, cx_panel - panel_w // 2)
    right = left + panel_w
    ring_w = max(14, round(ring_d * .16))
    panel_h = pad * 2 + title_h + ring_d + gap + legend_row_h * len(items)
    panel = (left, top, right, top + panel_h)
    draw.rounded_rectangle(panel, radius=round(width * .035),
                           fill=(3, 10, 17, round(222 * alpha)),
                           outline=(255, 255, 255, round(48 * alpha)), width=1)
    cursor_y = top + pad
    if title:
        draw.text((left + pad, cursor_y), title, font=title_face,
                  fill=(238, 243, 246, round(245 * alpha)))
        cursor_y += title_h
    cx = (left + right) // 2
    cy = cursor_y + ring_d // 2
    bbox = (cx - ring_d // 2, cy - ring_d // 2, cx + ring_d // 2, cy + ring_d // 2)
    drawn = 360.0 * smooth(t)
    angle = -90.0
    for index, item in enumerate(items):
        color = tuple(item.get("color", [91, 206, 232] if index == 0 else [255, 190, 74]))
        share = float(item["value"]) / total
        end = angle + 360.0 * share
        visible_end = min(end, -90.0 + drawn)
        if visible_end > angle:
            draw.arc(bbox, start=angle, end=visible_end,
                     fill=color + (round(245 * alpha),), width=ring_w)
        angle = end
    share0 = float(items[0]["value"]) / total
    center_text = f"{100 * share0:.1f}".replace(".", ",") + "%"
    cw = draw.textbbox((0, 0), center_text, font=center_face)[2]
    draw.text((cx - cw / 2, cy - center_face.size / 2), center_text, font=center_face,
              fill=(248, 249, 246, round(255 * alpha)))
    cursor_y = cy + ring_d // 2 + gap
    for index, item in enumerate(items):
        local = smooth(t * 1.6 - index * .25)
        if local <= 0:
            continue
        color = tuple(item.get("color", [91, 206, 232] if index == 0 else [255, 190, 74]))
        chip = max(10, round(width * .02))
        y0 = cursor_y + (label_face.size - chip) // 2
        draw.rounded_rectangle((left + pad, y0, left + pad + chip, y0 + chip),
                               radius=chip // 3, fill=color + (round(245 * alpha * local),))
        label = str(item.get("label", "")).strip().upper()
        draw.text((left + pad + chip + 10, cursor_y), label, font=label_face,
                  fill=(245, 247, 248, round(255 * alpha * local)))
        share_text = f"{100 * float(item['value']) / total:.1f}".replace(".", ",") + "%"
        value_text = str(item.get("display") or _format_vi(float(item["value"])))
        right_text = f"{share_text}  ·  {value_text}"
        rw = draw.textbbox((0, 0), right_text, font=value_face)[2]
        draw.text((right - pad - rw, cursor_y), right_text, font=value_face,
                  fill=(248, 249, 246, round(255 * alpha * local)))
        cursor_y += legend_row_h
    canvas.alpha_composite(layer)


def _word_span(word: dict) -> tuple[float, float]:
    start = word.get("t0", word.get("start", 0))
    end = word.get("t1", word.get("end", start))
    return float(start), float(end)


def _caption_groups(words: list[dict], max_chars: int = 34,
                    max_duration: float = 2.8) -> list[list[dict]]:
    """Group timed words into caption lines.

    Same rule as engine/viral_captions.semantic_draft_groups, reimplemented
    here so the renderer stays dependency-free (no faster-whisper import
    in the render path).
    """
    groups, current = [], []
    for word in words:
        text = str(word.get("text", "")).strip()
        if not text:
            continue
        item = dict(word)
        item["text"] = text
        trial = " ".join([entry["text"] for entry in current] + [text])
        duration = (_word_span(item)[1] - _word_span(current[0])[0]) if current else 0
        boundary = bool(current and re.search(r"[.!?…,:;]$", current[-1]["text"]))
        if current and (boundary or len(trial) > max_chars or duration > max_duration):
            groups.append(current)
            current = []
        current.append(item)
    if current:
        groups.append(current)
    return groups


def kinetic_captions(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                     profile: dict[str, Any] | None = None) -> None:
    """Word-timed kinetic captions (Gemini-selected; OFF by default).

    Reads overlay["words"]: [{text, t0, t1}] — seconds relative to the
    shot start. The timing data does NOT come from Whisper at render
    time: it is produced offline by engine/viral_captions.align_words
    (Faster-Whisper over the spoken WAV, semantic review required) and
    stored in the episode timeline by the compiler/director; the
    renderer only plays back what is already in the timeline. Without
    words (or without the _t_seconds stamp compose() attaches) this
    overlay draws nothing. The current word is highlighted in the
    episode accent colour; the rest of the current group stays white.
    Vary-style format leaves this kind out entirely (Vary uses headline
    + italic side-line, never full burned-in subtitles) — Gemini picks
    headline vs kinetic captions per beat.
    """
    words = [word for word in (overlay.get("words") or [])
             if str(word.get("text", "")).strip()]
    now = overlay.get("_t_seconds")
    if not words or now is None:
        return
    now = float(now)
    current = None
    for group in _caption_groups(words):
        start, end = _word_span(group[0])[0], _word_span(group[-1])[1]
        if start - .05 <= now <= end + .35:
            current = group
            break
    if current is None:
        return
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    face = font(round(width * float(overlay.get("font_ratio", .05))), bold=True)
    accent = _parse_rgb(overlay.get("accent_color", (255, 205, 61)), (255, 205, 61))
    parts = []
    for word in current:
        start, end = _word_span(word)
        parts.append((str(word["text"]), start <= now <= end,
                      draw.textbbox((0, 0), str(word["text"]) + " ", font=face)[2]))
    total_w = sum(part[2] for part in parts)
    max_w = width * .88
    if total_w > max_w:
        face = font(max(16, round(face.size * max_w / total_w)), bold=True)
        parts = [(text, active, draw.textbbox((0, 0), text + " ", font=face)[2])
                 for text, active, _ in parts]
        total_w = sum(part[2] for part in parts)
    fade = smooth(min(1.0, max(0.0, (now - _word_span(current[0])[0]) / .08)))
    paint_alpha = alpha * fade
    if paint_alpha <= 0:
        return
    top = round(height * float(overlay.get("top", .80)))
    row_h = round(face.size * 1.25)
    pad_x, pad_y = round(width * .03), round(face.size * .28)
    box = (round((width - total_w) / 2) - pad_x, top - pad_y,
           round((width + total_w) / 2) + pad_x, top + row_h + pad_y)
    draw.rounded_rectangle(box, radius=round(face.size * .35),
                           fill=(3, 9, 17, round(170 * paint_alpha)))
    cursor_x = (width - total_w) / 2
    for text, active, part_w in parts:
        color = accent if active else (248, 249, 246)
        draw.text((cursor_x, top), text, font=face,
                  fill=color + (round(255 * paint_alpha),),
                  stroke_width=2, stroke_fill=(0, 0, 0, round(200 * paint_alpha)))
        cursor_x += part_w
    canvas.alpha_composite(layer)


def speech_bubble(canvas: Image.Image, overlay: dict, t: float, alpha: float,
                  profile: dict[str, Any] | None = None) -> None:
    """Vary-style speech bubble: oval + tail + 2-3 lines of white text.

    Only for a counter-voice / rhetorical question or a distinctive
    local saying — Vary uses it twice in six clips. Variants: "navy"
    (dark blue, counter-voice) and "brown" (local saying). Tail points
    down by default ("tail": "up" flips it above the oval).
    Entrance is a small settle (no bounce, no glow).
    """
    text = str(overlay.get("text", "")).strip()
    if not text:
        return
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    variant = str(overlay.get("variant", "navy")).lower()
    fill_color = (13, 34, 64) if variant != "brown" else (96, 62, 32)
    box_w = round(width * float(overlay.get("width_ratio", .80)))
    face = font(round(width * float(overlay.get("font_ratio", .038))), bold=True)
    lines = _wrap_lines(draw, text, face, box_w - round(width * .09))
    while len(lines) > 3 and face.size > 16:
        face = font(face.size - 2, bold=True)
        lines = _wrap_lines(draw, text, face, box_w - round(width * .09))
    lines = lines[:3]
    row_h = round(face.size * 1.28)
    pad_y = round(face.size * .55)
    box_h = pad_y * 2 + row_h * len(lines)
    rise = round(height * .008 * (1 - smooth(min(1.0, t * 2))))
    left = round((width - box_w) / 2 + width * float(overlay.get("left_offset", 0)))
    top = round(height * float(overlay.get("top", .06))) - rise
    tail = str(overlay.get("tail", "down")).lower()
    tail_x = left + round(box_w * float(overlay.get("tail_x", .5)))
    tail_w = round(width * .03)
    tail_h = round(height * .028)
    if tail == "up":
        draw.polygon([(tail_x - tail_w, top + 2), (tail_x + tail_w, top + 2),
                      (tail_x, top - tail_h)], fill=fill_color + (round(255 * alpha),))
    else:
        draw.polygon([(tail_x - tail_w, top + box_h - 2), (tail_x + tail_w, top + box_h - 2),
                      (tail_x, top + box_h + tail_h)], fill=fill_color + (round(255 * alpha),))
    draw.ellipse((left, top, left + box_w, top + box_h),
                 fill=fill_color + (round(255 * alpha),))
    for index, line in enumerate(lines):
        lw = draw.textbbox((0, 0), line, font=face)[2]
        draw.text(((width - lw) / 2, top + pad_y + index * row_h), line, font=face,
                  fill=(255, 255, 255, round(255 * alpha)))
    canvas.alpha_composite(layer)


def icon_row(canvas: Image.Image, overlay: dict, t: float, alpha: float,
             profile: dict[str, Any] | None = None) -> None:
    """Count with pictures instead of digits (Vary: 10 money bags = '10x').

    overlay["count"]: how many glyphs; ["shape"]: person | bag | box |
    soldier | dot | star (built-in vector glyphs — no asset file, no
    license issue); ["cols"]: glyphs per row (default 5); ["color"];
    ["label"]: optional caption under the grid. Each glyph pops in with
    a small stagger.
    """
    count = int(overlay.get("count", 0))
    if count <= 0:
        return
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    shape = str(overlay.get("shape", "person")).lower()
    color = _parse_rgb(overlay.get("color", (167, 139, 250)), (167, 139, 250))
    cols = max(1, int(overlay.get("cols", 5)))
    size = round(width * float(overlay.get("icon_size_ratio", .055)))
    gap = round(width * float(overlay.get("gap_ratio", .02)))
    rows = math.ceil(count / cols)
    grid_w = cols * size + (cols - 1) * gap
    grid_h = rows * size + (rows - 1) * gap
    left = round(width * float(overlay.get("left", .5)) - grid_w / 2)
    top = round(height * float(overlay.get("top", .42)))
    for index in range(count):
        local = smooth(t * 2 - index * .08)
        if local <= 0:
            continue
        row, col = divmod(index, cols)
        cx = left + col * (size + gap) + size / 2
        cy = top + row * (size + gap) + size / 2
        _draw_glyph(draw, shape, cx, cy, size * (.85 + .15 * local), color, alpha * local)
    label = str(overlay.get("label", "")).strip()
    if label:
        face = font(round(width * .03), bold=True)
        lw = draw.textbbox((0, 0), label, font=face)[2]
        draw.text(((width - lw) / 2, top + grid_h + round(height * .012)), label, font=face,
                  fill=(248, 249, 246, round(255 * alpha)),
                  stroke_width=2, stroke_fill=(0, 0, 0, round(200 * alpha)))
    canvas.alpha_composite(layer)


def side_line(canvas: Image.Image, overlay: dict, t: float, alpha: float,
              profile: dict[str, Any] | None = None) -> None:
    """Italic side-line ('lời bình'): 1-2 lines of white italic text.

    Vary puts it at the bottom or mid-sea for ~3-5 s — a joke, an aside,
    or a quoted line, never a full subtitle. Duration is the episode's
    job (delay/end on the overlay, ~3-5 s); this function only draws it.
    Position: overlay["top"] (default .86 = bottom) or
    overlay["position"] "bottom" | "mid_sea" (.55).
    """
    text = str(overlay.get("text", "")).strip()
    if not text:
        return
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    face = font(round(width * float(overlay.get("font_ratio", .038))), italic=True)
    max_w = width * .86
    lines = _wrap_lines(draw, text, face, max_w)[:2]
    position = str(overlay.get("position", "")).lower()
    top = float(overlay.get("top", .55 if position == "mid_sea" else .86))
    y = round(height * top)
    row_h = round(face.size * 1.25)
    for line in lines:
        lw = draw.textbbox((0, 0), line, font=face)[2]
        draw.text(((width - lw) / 2, y), line, font=face,
                  fill=(255, 255, 255, round(255 * alpha)),
                  stroke_width=2, stroke_fill=(0, 0, 0, round(210 * alpha)))
        y += row_h
    canvas.alpha_composite(layer)


def meta_note(canvas: Image.Image, overlay: dict, t: float, alpha: float,
              profile: dict[str, Any] | None = None) -> None:
    """Small metadata pill, bottom centre — e.g. "VỊ TRÍ MINH HỌA".

    EP_061 v3 P1-4 (GPT R1): the illustrative-location disclaimer must be
    present on every shot with map markers, in one consistent place, small
    enough not to cover map/markers/labels. One short pill at top ~0.945,
    same on S01/S02/S03/S05/S07 (S04/S06 already carry their long
    side-line disclaimers).
    """
    text = str(overlay.get("text", "")).strip().upper()
    if not text:
        return
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    face = font(round(width * float(overlay.get("font_ratio", .022))), bold=True)
    tw = draw.textbbox((0, 0), text, font=face)[2]
    pad_x = round(width * .02)
    pad_y = round(face.size * .28)
    cx = round(width / 2)
    y = round(height * float(overlay.get("top", .945)))
    draw.rounded_rectangle((cx - tw / 2 - pad_x, y, cx + tw / 2 + pad_x,
                            y + face.size + pad_y * 2),
                           radius=round(width * .012),
                           fill=(3, 9, 17, round(190 * alpha)),
                           outline=(255, 255, 255, round(70 * alpha)), width=1)
    draw.text((cx - tw / 2, y + pad_y), text, font=face,
              fill=(235, 240, 245, round(235 * alpha)),
              stroke_width=1, stroke_fill=(0, 0, 0, round(200 * alpha)))
    canvas.alpha_composite(layer)


def city_label(canvas: Image.Image, overlay: dict, t: float, alpha: float,
               profile: dict[str, Any] | None = None) -> None:
    """City label, Vary style: white bold text, dark outline, map pin.

    overlay["x"], ["y"]: fractions of the frame (default .5/.5);
    ["pin"]: True draws a small red pin above the text; ["pin_color"].
    Text never carries a cyan frame or a background card.
    """
    text = str(overlay.get("text", "")).strip().upper()
    if not text:
        return
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    face = font(round(width * float(overlay.get("font_ratio", .038))), bold=True)
    cx = round(width * float(overlay.get("x", .5)))
    cy = round(height * float(overlay.get("y", .5)))
    lw = draw.textbbox((0, 0), text, font=face)[2]
    pin = bool(overlay.get("pin", True))
    pin_r = max(6, round(width * .014))
    text_y = cy + (round(pin_r * 1.8) if pin else 0)
    if pin:
        _draw_pin(draw, cx, cy - round(face.size * .1), pin_r,
                  _parse_rgb(overlay.get("pin_color", (234, 52, 46)), (234, 52, 46)), alpha)
    draw.text((cx - lw / 2, text_y), text, font=face,
              fill=(255, 255, 255, round(255 * alpha)),
              stroke_width=2, stroke_fill=(0, 0, 0, round(220 * alpha)))
    canvas.alpha_composite(layer)


def sticker(canvas: Image.Image, folder: Path, overlay: dict,
            t: float, alpha: float) -> None:
    """Licensed transparent-PNG sticker (emoji / pictogram / logo).

    overlay["path"]: episode-relative PNG with a real alpha channel;
    ["license"]: provenance string, REQUIRED (e.g. "Twemoji, CC-BY 4.0"
    — Twemoji graphics are CC-BY 4.0, code MIT, attribution required;
    verified 2026-11-30 from github.com/twitter/twemoji). No license
    string -> ValueError: the engine never renders an unattributed
    third-party sticker. ["credit"] is drawn tiny under the sticker
    when given. Rendered with a small pop settle, no bounce/glow.
    NOTE: PIL cannot render colour emoji from a font on this machine
    except NotoColorEmoji at its single 109 px strike size, so emoji
    reach the frame as PNG stickers, never as font text.
    """
    image = _episode_image(folder, str(overlay.get("path", "")))
    license_text = str(overlay.get("license", "")).strip()
    if not license_text:
        raise ValueError("sticker requires 'license' (provenance, e.g. 'Twemoji, CC-BY 4.0')")
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    if image.getchannel("A").getextrema()[0] >= 250:
        raise ValueError("sticker requires a transparent PNG (alpha channel with real transparency)")
    width, height = canvas.size
    scale = .92 + .08 * smooth(min(1.0, t * 2))
    target_w = max(8, round(width * float(overlay.get("width_ratio", .16)) * scale))
    target_h = max(8, round(image.height * target_w / max(1, image.width)))
    image = image.resize((target_w, target_h), Image.Resampling.LANCZOS)
    image.putalpha(image.getchannel("A").point(lambda value: round(value * alpha)))
    x = round(width * float(overlay.get("x", .5)) - target_w / 2)
    y = round(height * float(overlay.get("y", .24)) - target_h / 2)
    canvas.alpha_composite(image, (x, y))
    credit = str(overlay.get("credit", "")).strip()
    if credit:
        face = font(max(10, round(width * .016)), bold=True)
        draw = ImageDraw.Draw(canvas, "RGBA")
        cw = draw.textbbox((0, 0), credit, font=face)[2]
        draw.text((x + (target_w - cw) / 2, y + target_h + 4), credit, font=face,
                  fill=(225, 232, 238, round(215 * alpha)), stroke_width=2,
                  stroke_fill=(2, 7, 12, round(230 * alpha)))


OVERLAYS = {
    "kinetic_popup": kinetic_popup,
    "data_callout": data_callout,
    "switch_panel": switch_panel,
    "force_vectors": force_vectors,
    "split_screen_chart": split_screen_chart,
    "area_comparison": area_comparison,
    "kinetic_headline": kinetic_headline,
    "ranking_bars": ranking_bars,
    "donut_chart": donut_chart,
    "kinetic_captions": kinetic_captions,
    "speech_bubble": speech_bubble,
    "icon_row": icon_row,
    "side_line": side_line,
    "meta_note": meta_note,
    "city_label": city_label,
}

ASSET_OVERLAYS = {
    "meme_asset": meme_asset,
    "reference_photo": reference_photo,
    "flag_comparison": flag_comparison,
    "flag_badge": flag_badge,
    "sticker": sticker,
}


def compose(background: Image.Image, timeline: dict, folder: Path,
            sprites: dict[str, dict[str, Image.Image]], envelope: list[float],
            frame: int, frame_meta: dict | None = None) -> Image.Image:
    width, height, fps = timeline["width"], timeline["height"], timeline["fps"]
    profile = resolve_quality_profile(timeline)
    canvas = background.resize((width, height), Image.Resampling.BICUBIC).convert("RGBA")
    shot = next(shot for shot in timeline["shots"] if shot["start_frame"] <= frame < shot["end_frame"])
    progress = (frame - shot["start_frame"]) / max(1, (shot["end_frame"] - shot["start_frame"]))
    amplitude = envelope[frame]
    frame_meta = frame_meta or {}
    lighting = frame_meta.get("lighting", {})
    light_color = tuple(round(max(0, min(1, value)) * 255)
                        for value in lighting.get("color", [1, 1, 1]))
    light_gain = float(lighting.get("gain", 0))

    map_layer = timeline.get("scene", {}).get("map_layer")
    is_map_shot = shot.get("scene_type") == "map_studio_stage"
    if is_map_shot and not map_layer:
        raise FileNotFoundError(
            f"{shot['id']}: map_studio_stage requires scene.map_layer with a NASA raster asset"
        )
    if is_map_shot:
        frame_meta["map_layer_audit"] = composite_war_map(
            canvas, timeline, folder, shot, progress,
        )
        # EP_061 v3 P2-7: map-only dim-out — the map dims to `floor`
        # over the last seconds of the shot, but overlays drawn
        # afterwards stay at full brightness, so the closing typography
        # stays brighter than the background in the final frames
        # (GPT R1 P2). The ffmpeg black overlay in finalize is NOT used
        # for v3 — the dim is baked into the frames, before overlays.
        dim = shot.get("map_dim_out") or {}
        if dim:
            start = float(dim.get("start_frac", 0.9))
            floor = float(dim.get("floor", 0.3))
            if progress >= start:
                dt = (progress - start) / max(0.001, 1.0 - start)
                brightness = 1.0 - (1.0 - floor) * max(0.0, min(1.0, dt))
                black = Image.new("RGBA", (width, height), (0, 0, 0, 255))
                canvas = Image.blend(canvas, black, 1.0 - brightness)

    # Render overlays first or after? Overlays stay crisp on top of character/scene.
    positions = timeline["scene"].get("character_positions", {})
    char_prof = profile["character"]
    anim_prof = profile["animation"]

    render_mode = str(timeline.get("scene", {}).get("character_render_mode", "DISABLED")).upper()
    if render_mode != "DISABLED" or shot.get("characters"):
        raise ValueError("NASA map-only compositor rejects character rendering")
    for overlay in shot.get("overlays", []):
        kind = overlay.get("type")
        if kind not in OVERLAYS and kind not in ASSET_OVERLAYS:
            raise ValueError(f"unsupported overlay type: {kind}")
        delay = float(overlay.get("delay", 0.12))
        reveal = (progress - delay) / float(overlay.get("reveal", 0.18))
        end = float(overlay.get("end", 1.0))
        transition_out = str(overlay.get("transition_out", "")).lower()
        if transition_out in {"hold", "match_cut_to_map"}:
            opacity = smooth(reveal) if progress <= end else 0.0
        else:
            opacity = smooth(reveal) * smooth((end - progress) / min(.1, max(.025, end - delay)))
        if opacity > 0:
            motion_t = motion_ease(reveal, str(overlay.get("easing", "smoothstep")))
            render_overlay = dict(overlay)
            render_overlay["_lifetime_t"] = max(0.0, min(1.0,
                (progress - delay) / max(.001, end - delay)))
            # VEBAY 8.5 (W-A): shot-relative clock in seconds, so timed
            # overlays (kinetic_captions words with t0/t1) can play back
            # word timestamps stored in the timeline. No Whisper call
            # happens here — timing data must already be in the episode.
            render_overlay["_t_seconds"] = (frame - shot["start_frame"]) / max(1, fps)
            render_overlay["_shot_duration_s"] = ((shot["end_frame"] - shot["start_frame"])
                                                  / max(1, fps))
            # VEBAY 8.4 edit study (P0-2): map context for this frame so
            # anchored overlays (data_callout with anchor) can project a
            # lat/lon point onto the screen. Harmless for overlays that
            # do not read it.
            audit = frame_meta.get("map_layer_audit") or {}
            render_overlay["_map_framing"] = audit.get("framing")
            render_overlay["_map_pitch"] = audit.get("pitch")
            render_overlay["_map_size"] = audit.get("size")
            # VEBAY 8.5/9.0 fix (P0-1/P0-4): flag emblem + marker card boxes
            # from this frame's map audit, so overlays (data_callout) can
            # nudge clear of them instead of covering them.
            avoid: list = []
            for entry in (audit.get("flag_boxes") or []):
                box = entry.get("emblem_box") or entry.get("box")
                if box:
                    avoid.append(box)
            for entry in (audit.get("marker_cards") or []):
                if entry.get("box"):
                    avoid.append(entry["box"])
            render_overlay["_avoid_boxes"] = avoid
            if kind in ASSET_OVERLAYS:
                ASSET_OVERLAYS[kind](canvas, folder, render_overlay, motion_t, opacity)
            else:
                OVERLAYS[kind](canvas, render_overlay, motion_t, opacity, profile)

    return canvas.convert("RGB")
