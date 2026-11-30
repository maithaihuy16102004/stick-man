"""Reusable 2D actor and information graphics over rendered 3D frames."""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from .nasa_war_map_layer import composite_war_map
from .quality_profiles import resolve_quality_profile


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


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        (Path("C:/Windows/Fonts/arialbd.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
        if bold else
        (Path("C:/Windows/Fonts/arial.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    )
    for candidate in candidates + (Path("C:/Windows/Fonts/arial.ttf"),):
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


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
    number = f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")
    suffix = (raw[match.end():].strip() or raw[:match.start()].strip()).upper()
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    number_face = font(round(width * .105), bold=True)
    label_face = font(round(width * .032), bold=True)
    nw = draw.textbbox((0, 0), number, font=number_face)[2]
    top = round(height * float(overlay.get("top", .18)))
    pad = round(width * .035)
    box = (round((width - nw) / 2 - pad), top - pad,
           round((width + nw) / 2 + pad), top + round(width * .16))
    boost = bool(overlay.get("contrast_boost", True))
    if boost:
        shadow = (box[0] - 7, box[1] + 10, box[2] + 7, box[3] + 16)
        draw.rounded_rectangle(shadow, radius=round(width * .03), fill=(0, 0, 0, 175))
    draw.rounded_rectangle(box, radius=round(width * .025),
                           fill=(3, 9, 17, 242 if boost else 218),
                           outline=(255, 221, 112, 150 if boost else 0),
                           width=max(1, round(width * .002)))
    draw.text(((width - nw) / 2, top), number, font=number_face,
              fill=(255, 209, 73, 255), stroke_width=2, stroke_fill=(0, 0, 0, 235))
    if suffix:
        lw = draw.textbbox((0, 0), suffix, font=label_face)[2]
        draw.text(((width - lw) / 2, top + round(width * .112)), suffix,
                  font=label_face, fill=(242, 247, 250, round(255 * smooth(t * 1.4 - .35))))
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
                    t: float, alpha: float) -> None:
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
    """Documentary headline with staggered words and an animated accent rule."""
    text = str(overlay.get("text", "")).strip().upper()
    if not text:
        return
    words = text.split()
    width, height = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    face = font(round(width * float(overlay.get("font_ratio", .072))), bold=True)
    accent = tuple(overlay.get("accent_color", (255, 205, 61)))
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
    cursor_x, cursor_y = x, y
    row_h = round(face.size * 1.18)
    word_index = 0
    for row_index, row in enumerate(rows):
        cursor_x = x
        cursor_y = y + row_index * row_h
        for word in row:
            token = word + " "
            token_w = draw.textbbox((0, 0), token, font=face)[2]
            local = smooth(t * 1.7 - word_index * .12)
            if local > 0:
                rise = round(width * .045 * (1 - local))
                color = accent if word_index in set(overlay.get("accent_words", [])) else (248, 249, 246)
                draw.text((cursor_x, cursor_y + rise), word, font=face,
                          fill=color + (round(255 * alpha * local),),
                          stroke_width=2, stroke_fill=(0, 0, 0, round(210 * alpha * local)))
            cursor_x += token_w
            word_index += 1
    rule_t = smooth(t * 1.45 - .35)
    draw.rounded_rectangle((x, cursor_y + row_h + 8,
                            x + round(max_width * rule_t), cursor_y + row_h + 15),
                           radius=4, fill=accent + (round(245 * alpha),))
    canvas.alpha_composite(layer)


OVERLAYS = {
    "kinetic_popup": kinetic_popup,
    "data_callout": data_callout,
    "switch_panel": switch_panel,
    "force_vectors": force_vectors,
    "split_screen_chart": split_screen_chart,
    "area_comparison": area_comparison,
    "kinetic_headline": kinetic_headline,
}

ASSET_OVERLAYS = {
    "meme_asset": meme_asset,
    "reference_photo": reference_photo,
    "flag_comparison": flag_comparison,
    "flag_badge": flag_badge,
}


def _event_pair(events: list[dict], progress: float, transition_window: float = 0.08) -> tuple[dict, dict | None, float, float]:
    if not events:
        return {"action": "idle"}, None, 0.0, progress
    ordered = sorted(events, key=lambda item: float(item.get("at", 0)))
    current = ordered[0]
    upcoming = None
    for event in ordered[1:]:
        if progress >= float(event.get("at", 0)):
            current = event
        else:
            upcoming = event
            break
    phase_t = max(0.0, progress - float(current.get("at", 0)))
    if upcoming is None:
        return current, None, 0.0, phase_t
    half_win = transition_window * 0.5
    start = float(upcoming.get("at", 0)) - half_win
    blend = smooth((progress - start) / max(0.001, transition_window))
    return current, upcoming, blend, phase_t


def _fallback_actor_image(pose: Image.Image, width: int, scale_y: float,
                         tilt: float, facing: str, warmth: float,
                         light_color: tuple[int, int, int] = (255, 255, 255),
                         light_gain: float = 0.0) -> Image.Image:
    image = pose.resize((width, round(pose.height * width / pose.width * scale_y)), Image.Resampling.LANCZOS)
    if facing == "left":
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if warmth:
        mixed = Image.blend(image.convert("RGB"), Image.new("RGB", image.size, (255, 178, 103)), warmth)
        mixed.putalpha(image.getchannel("A"))
        image = mixed
    if light_gain:
        lit = Image.blend(image.convert("RGB"), Image.new("RGB", image.size, light_color),
                          max(0.0, min(0.35, light_gain)))
        lit.putalpha(image.getchannel("A"))
        image = lit
    image = image.rotate(tilt, Image.Resampling.BICUBIC, expand=True)
    bounds = image.getchannel("A").getbbox()
    return image.crop(bounds) if bounds else image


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

    # Render overlays first or after? Overlays stay crisp on top of character/scene.
    positions = timeline["scene"].get("character_positions", {})
    char_prof = profile["character"]
    anim_prof = profile["animation"]

    render_mode = str(timeline.get("scene", {}).get("character_render_mode", "DISABLED")).upper()
    if render_mode != "DISABLED" or shot.get("characters"):
        raise ValueError("NASA map-only compositor rejects character rendering")
    # Legacy actor drawing code below is intentionally unreachable and imports
    # no character renderer. It remains temporarily for old timeline review,
    # while the production path is hard-locked to the map compositor.
    for index, actor in enumerate(()):
        poses = sprites[actor]
        layout = positions.get(actor, {})
        anchor = frame_meta.get("anchors", {}).get(actor)
        if anchor:
            x = width * float(anchor["x"])
            y = height * float(anchor["y"])
            distance = max(0.1, float(anchor["distance"]))
            scale = min(1.5, max(0.68, float(layout.get("reference_distance", distance)) / distance))
        else:
            x = width * float(layout.get("x", 0.28 + index * 0.28))
            y = height * float(layout.get("y", 0.68))
            scale = 1.0
        raw_x, raw_y = x, y
        desired_height = height * float(layout.get("height", .34)) * scale
        if render_mode == "STICKMAN_LIBRARY":
            x, y, library_height = fit_placement(x, y, desired_height, width, height)
        width_px = round(width * float(layout.get("width", 0.19)) * scale)
        current, upcoming, blend, phase_t = _event_pair(
            shot.get("actions", {}).get(actor, []),
            progress,
            float(anim_prof["transition_window"]),
        )
        action = str(current.get("action", "idle"))
        next_action = str(upcoming.get("action", action)) if upcoming else None
        facing = str(current.get("facing", layout.get("facing", "right")))
        warmth = float(current.get("warmth", 0))

        # Grounded contact shadow.
        if anchor:
            blur = max(3, width_px // int(char_prof["contact_shadow_blur_divisor"]))
            radius = width_px * float(char_prof["contact_shadow_width_ratio"])
            pad = round(radius + 3 * blur)
            shadow = Image.new("RGBA", (2 * pad, 2 * pad), (0, 0, 0, 0))
            shadow_draw = ImageDraw.Draw(shadow)
            shadow_draw.ellipse(
                (pad - radius, pad - width_px * 0.048, pad + radius, pad + width_px * 0.048),
                fill=(0, 0, 0, int(char_prof["contact_shadow_alpha"])),
            )
            canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(blur)),
                                   (round(x - pad), round(y - pad)))

        # Resolve prop target for IK & eye tracking.
        ik_target = None
        look_target = None
        if current.get("target"):
            prop = frame_meta.get("props", {}).get(current["target"])
            if prop:
                pt = (width * float(prop["x"]), height * float(prop["y"]))
                look_target = pt
                if current.get("interaction") == "press" or action in ("press", "reach", "point"):
                    ik_target = pt

        if render_mode == "STICKMAN_LIBRARY":
            identity = timeline.get("scene", {}).get("character_identities", {}).get(actor, {})
            library_audit = render_stickman(
                canvas, character_id=actor, identity=identity, anchor_x=x, anchor_y=y,
                height_px=library_height,
                action=action, phase=phase_t,
                view=str(anchor.get("view", "profile") if anchor else "profile"),
                facing=str(anchor.get("screen_facing", facing) if anchor else facing),
                elevation_deg=float(anchor.get("elevation_deg", 0) if anchor else 0),
                look_target=look_target,
                explicit_view=str(current["view"]) if current.get("view") else None,
            )
            library_audit.update({
                "render_source": "ai_clip_studio.animation.character_art.draw_character_v4",
                "anchor_shift_px": [round(x - raw_x, 2), round(y - raw_y, 2)],
                "action": action,
            })
            frame_meta.setdefault("character_render_audit", {})[actor] = library_audit
            continue

        # Pick canonical reference sprite (prefer rig_base or idle) for identity decomposition.
        ref_sprite = poses.get("rig_base") or poses.get("idle") or next(iter(poses.values()))
        parts = extract_character_parts(ref_sprite, tuple(char_prof["default_ink"]))
        if parts.decomposed:
            render_animated_character(
                canvas=canvas,
                sprite=ref_sprite,
                anchor_x=x,
                anchor_y=y,
                width_px=width_px,
                action=action,
                next_action=next_action,
                blend=blend,
                phase_t=phase_t,
                facing=facing,
                frame=frame,
                fps=fps,
                amplitude=amplitude,
                profile=profile,
                ik_target=ik_target,
                look_target=look_target,
                light_color=light_color,
                light_gain=light_gain,
                warmth=warmth,
                centered=not bool(anchor),
            )
        else:
            # Zero-ghosting hard snap at blend >= 0.5 for non-decomposable custom sprites.
            chosen = next_action if (upcoming and blend >= 0.5) else action
            pose_img = poses.get(chosen, ref_sprite)
            breath = 1.0 + 0.015 * math.sin(2 * math.pi * frame / max(1, fps) * 0.85) + 0.016 * amplitude
            tilt = 1.3 * math.sin(frame / max(1, fps) * 2) + 2.0 * amplitude
            actor_img = _fallback_actor_image(pose_img, width_px, breath, tilt, facing, warmth, light_color, light_gain)
            top = y - actor_img.height if anchor else y - actor_img.height / 2
            canvas.alpha_composite(actor_img, (round(x - actor_img.width / 2), round(top)))

        # Subtle interactive contact glow at prop when pressing/activating.
        if ik_target is not None and action in ("press", "point"):
            px, py = ik_target
            contact = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            c_draw = ImageDraw.Draw(contact)
            pulse = 1.0 + 0.28 * math.sin(frame * 0.4)
            radius = width * 0.011 * pulse
            c_draw.ellipse((px - radius, py - radius, px + radius, py + radius),
                           fill=(91, 239, 235, 165))
            canvas.alpha_composite(contact.filter(ImageFilter.GaussianBlur(width * 0.007)))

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
            if kind in ASSET_OVERLAYS:
                ASSET_OVERLAYS[kind](canvas, folder, render_overlay, motion_t, opacity)
            else:
                OVERLAYS[kind](canvas, render_overlay, motion_t, opacity, profile)

    return canvas.convert("RGB")
