"""Generic data-driven viral thumbnail generator for VEBAY episodes (9:16 and 16:9)."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FONT_CANDIDATES = [
    REPO_ROOT / "assets" / "fonts" / "baloo_2" / "Baloo2-ExtraBold.ttf",
    REPO_ROOT / "assets" / "fonts" / "baloo_2" / "Baloo2-Bold.ttf",
    Path(r"C:\Windows\Fonts\segoeuib.ttf"),
    Path(r"C:\Windows\Fonts\arialbd.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]

ASPECT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "16:9": (1280, 720),
}

YOUTUBE_MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024  # 2 MiB API limit


def resolve_font_path(explicit_font: str | Path | None = None) -> Path:
    """Resolve the bold Vietnamese-compatible font path."""
    if explicit_font:
        p = Path(explicit_font)
        if p.exists():
            return p
    for cand in DEFAULT_FONT_CANDIDATES:
        if cand.exists():
            return cand
    raise FileNotFoundError("No bold TrueType font found for thumbnail rendering.")


def extract_video_frame(video_path: Path, timestamp_s: float, out_image: Path) -> Path:
    """Extract a single crisp frame from video_path at timestamp_s using ffmpeg."""
    out_image.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{max(0.0, float(timestamp_s)):.3f}",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(out_image),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not out_image.exists():
        raise RuntimeError(f"ffmpeg frame extraction failed: {res.stderr.strip()}")
    return out_image


def _draw_centered_text(
    draw: ImageDraw.ImageDraw,
    width: int,
    y: int,
    text: str,
    font_path: Path,
    base_size: int,
    fill: tuple[int, int, int, int],
    stroke_fill: tuple[int, int, int, int] = (7, 13, 28, 255),
    stroke_w: int = 10,
    max_width_frac: float = 0.90,
) -> int:
    """Draw single-line centered text auto-scaled so it never clips horizontally."""
    size = base_size
    max_px = int(width * max_width_frac)
    font = ImageFont.truetype(str(font_path), size)
    while size > 24:
        bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
        if (bbox[2] - bbox[0]) <= max_px:
            break
        size -= 4
        font = ImageFont.truetype(str(font_path), size)

    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (width - tw) // 2 - bbox[0]
    draw.text(
        (x, y + 6),
        text,
        font=font,
        fill=(0, 0, 0, 175),
        stroke_width=stroke_w + 3,
        stroke_fill=(0, 0, 0, 175),
    )
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)
    return y + th


def _draw_pill(
    draw: ImageDraw.ImageDraw,
    width: int,
    cx: int,
    cy: int,
    text: str,
    font_path: Path,
    font_size: int,
    bg_color: tuple[int, int, int, int],
    border_color: tuple[int, int, int, int],
    text_color: tuple[int, int, int, int],
    pad_x: int = 32,
    pad_y: int = 12,
    border_w: int = 4,
    edge_margin: int = 18,
) -> None:
    """Draw a rounded pill badge clamped inside horizontal frame margins."""
    size = font_size
    font = ImageFont.truetype(str(font_path), size)
    max_pill_w = width - edge_margin * 2
    while size > 18:
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) + pad_x * 2 <= max_pill_w:
            break
        size -= 2
        font = ImageFont.truetype(str(font_path), size)

    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pw = tw + pad_x * 2
    ph = th + pad_y * 2 + 6
    x0 = max(edge_margin, min(width - edge_margin - int(pw), int(cx - pw / 2)))
    x1 = x0 + int(pw)
    y0 = int(cy - ph / 2)
    y1 = int(cy + ph / 2)
    radius = ph // 2

    draw.rounded_rectangle([x0, y0 + 5, x1, y1 + 5], radius=radius, fill=(0, 0, 0, 145))
    draw.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=radius,
        fill=bg_color,
        outline=border_color,
        width=border_w,
    )
    tx = int((x0 + x1) / 2 - tw / 2 - bbox[0])
    ty = int((y0 + y1) / 2 - th / 2 - bbox[1])
    draw.text((tx, ty), text, font=font, fill=text_color)


def _draw_prohibition_plane_marker(
    draw: ImageDraw.ImageDraw, cx: int, cy: int, radius: int
) -> None:
    """Draw a vector prohibition circle with an airplane silhouette."""
    draw.ellipse(
        [cx - radius - 4, cy - radius - 4, cx + radius + 4, cy + radius + 4],
        fill=(180, 15, 30, 110),
    )
    draw.ellipse(
        [cx - radius, cy - radius, cx + radius, cy + radius],
        fill=(20, 24, 38, 190),
        outline=(255, 59, 48, 255),
        width=max(5, radius // 6),
    )
    s = radius / 42.0
    plane_pts = [
        (cx - 23 * s, cy + 4 * s),
        (cx - 6 * s, cy - 2 * s),
        (cx - 9 * s, cy - 21 * s),
        (cx - 2 * s, cy - 21 * s),
        (cx + 8 * s, cy - 4 * s),
        (cx + 23 * s, cy - 6 * s),
        (cx + 27 * s, cy - 2 * s),
        (cx + 23 * s, cy + 2 * s),
        (cx + 8 * s, cy + 4 * s),
        (cx - 2 * s, cy + 21 * s),
        (cx - 9 * s, cy + 21 * s),
        (cx - 6 * s, cy + 2 * s),
    ]
    draw.polygon(plane_pts, fill=(255, 255, 255, 238))
    slash = int(28 * s)
    draw.line(
        [(cx - slash, cy - slash), (cx + slash, cy + slash)],
        fill=(255, 59, 48, 255),
        width=max(6, int(8 * s)),
    )


def _draw_jet_marker(
    draw: ImageDraw.ImageDraw, cx: int, cy: int, angle_deg: float, scale: float
) -> None:
    """Draw a clean stylized top-down aircraft marker angled along a route."""
    raw = [
        (36, 0), (16, -6), (-6, -34), (-16, -34), (-4, -6),
        (-26, -5), (-34, -15), (-40, -15), (-35, 0),
        (-40, 15), (-34, 15), (-26, 5), (-4, 6), (-16, 34), (-6, 34), (16, 6),
    ]
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    pts = [(cx + (px * ca - py * sa) * scale, cy + (px * sa + py * ca) * scale) for px, py in raw]
    draw.polygon([(x, y + 6) for x, y in pts], fill=(0, 0, 0, 150))
    draw.polygon(pts, fill=(255, 250, 230, 255), outline=(180, 83, 9, 255))


def _render_markers(
    draw: ImageDraw.ImageDraw, width: int, height: int, font_path: Path, markers: list[dict[str, Any]]
) -> None:
    """Render declarative map/scene markers specified in normalized coordinates."""
    for m in markers:
        kind = str(m.get("kind", "")).strip()
        nx = float(m.get("nx", 0.5))
        ny = float(m.get("ny", 0.5))
        cx = int(nx * width)
        cy = int(ny * height)
        if kind == "prohibition_plane":
            radius = int(float(m.get("radius_frac", 0.039)) * width)
            _draw_prohibition_plane_marker(draw, cx, cy, radius)
            label = str(m.get("label", "")).strip()
            if label:
                ly = cy + radius + int(0.015 * height)
                _draw_pill(
                    draw,
                    width,
                    cx,
                    ly,
                    label,
                    font_path,
                    font_size=max(20, int(0.022 * width)),
                    bg_color=(153, 27, 27, 240),
                    border_color=(255, 214, 10, 240),
                    text_color=(255, 255, 255, 255),
                    pad_x=16,
                    pad_y=6,
                    border_w=2,
                )
        elif kind == "jet":
            _draw_jet_marker(
                draw,
                cx,
                cy,
                angle_deg=float(m.get("angle_deg", 0.0)),
                scale=float(m.get("scale", 1.3)) * (width / 1080.0),
            )
        elif kind == "pill":
            label = str(m.get("label", "")).strip()
            if label:
                _draw_pill(
                    draw,
                    width,
                    cx,
                    cy,
                    label,
                    font_path,
                    font_size=max(20, int(0.025 * width)),
                    bg_color=(15, 23, 42, 235),
                    border_color=(250, 204, 21, 240),
                    text_color=(255, 255, 255, 255),
                    pad_x=18,
                    pad_y=7,
                    border_w=3,
                )


def generate_thumbnail(
    bg_image_path: Path,
    out_path: Path,
    *,
    aspect: str = "9:16",
    eyebrow: str = "",
    headline_top: str = "",
    headline_accent: str = "",
    bottom_badge: str = "",
    subline: str = "",
    markers: list[dict[str, Any]] | None = None,
    font_path: Path | None = None,
    max_bytes: int = YOUTUBE_MAX_THUMBNAIL_BYTES,
) -> Path:
    """Compose a high-CTR viral thumbnail fitted to 9:16 (profile-crop safe) or 16:9."""
    if aspect not in ASPECT_DIMENSIONS:
        raise ValueError(f"Unsupported aspect ratio: {aspect!r}")
    target_w, target_h = ASPECT_DIMENSIONS[aspect]
    resolved_font = resolve_font_path(font_path)

    src = Image.open(bg_image_path).convert("RGBA")
    if src.size != (target_w, target_h):
        # Center-crop to target aspect ratio before high-quality resize
        src_ratio = src.width / src.height
        tgt_ratio = target_w / target_h
        if src_ratio > tgt_ratio:
            new_w = int(src.height * tgt_ratio)
            left = (src.width - new_w) // 2
            src = src.crop((left, 0, left + new_w, src.height))
        elif src_ratio < tgt_ratio:
            new_h = int(src.width / tgt_ratio)
            top = (src.height - new_h) // 2
            src = src.crop((0, top, src.width, top + new_h))
        src = src.resize((target_w, target_h), Image.Resampling.LANCZOS)

    scrim = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    top_band = int(target_h * (0.29 if aspect == "9:16" else 0.38))
    top_solid = int(target_h * (0.09 if aspect == "9:16" else 0.10))
    for y in range(top_band):
        t = max(0.0, min(1.0, (y - top_solid) / max(1, top_band - top_solid)))
        alpha = int(210 * (1.0 - t) ** 1.35)
        sd.line([(0, y), (target_w, y)], fill=(4, 9, 20, alpha))

    bot_start = int(target_h * (0.72 if aspect == "9:16" else 0.68))
    for y in range(bot_start, target_h):
        t = max(0.0, min(1.0, (y - bot_start) / max(1, target_h - bot_start)))
        alpha = int(215 * (t ** 1.3))
        sd.line([(0, y), (target_w, y)], fill=(4, 9, 20, alpha))

    composed = Image.alpha_composite(src, scrim)
    overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    if aspect == "9:16":
        # Safe inside TikTok 3:4 profile crop (y=240..1680)
        eyebrow_y = 290
        h1_y = 336
        h2_y = 434
        bot_pill_y = 1522
        sub_y = 1592
        eyebrow_sz, h1_sz, h2_sz, bot_sz, sub_sz, stroke_w = 34, 86, 92, 44, 28, 10
    else:
        eyebrow_y = 66
        h1_y = 104
        h2_y = 186
        bot_pill_y = 592
        sub_y = 650
        eyebrow_sz, h1_sz, h2_sz, bot_sz, sub_sz, stroke_w = 28, 72, 78, 36, 24, 8

    if eyebrow:
        _draw_pill(
            draw,
            target_w,
            target_w // 2,
            eyebrow_y,
            eyebrow,
            resolved_font,
            eyebrow_sz,
            bg_color=(215, 25, 45, 245),
            border_color=(255, 214, 10, 255),
            text_color=(255, 255, 255, 255),
            pad_x=32,
            pad_y=12,
            border_w=4,
        )
    if headline_top:
        _draw_centered_text(
            draw,
            target_w,
            h1_y,
            headline_top,
            resolved_font,
            h1_sz,
            fill=(255, 255, 255, 255),
            stroke_w=stroke_w,
        )
    if headline_accent:
        _draw_centered_text(
            draw,
            target_w,
            h2_y,
            headline_accent,
            resolved_font,
            h2_sz,
            fill=(255, 214, 10, 255),
            stroke_w=stroke_w,
        )

    if markers:
        _render_markers(draw, target_w, target_h, resolved_font, markers)

    if bottom_badge:
        _draw_pill(
            draw,
            target_w,
            target_w // 2,
            bot_pill_y,
            bottom_badge,
            resolved_font,
            bot_sz,
            bg_color=(185, 28, 28, 248),
            border_color=(250, 204, 21, 255),
            text_color=(255, 255, 255, 255),
            pad_x=38,
            pad_y=15,
            border_w=5,
        )
    if subline:
        _draw_centered_text(
            draw,
            target_w,
            sub_y,
            subline,
            resolved_font,
            sub_sz,
            fill=(224, 242, 254, 255),
            stroke_w=max(5, stroke_w - 4),
        )

    final_img = Image.alpha_composite(composed, overlay).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_img.save(out_path, format="PNG", optimize=True)

    # Guarantee compliance with YouTube's 2 MiB thumbnail ceiling
    if out_path.stat().st_size > max_bytes:
        jpg_path = out_path.with_suffix(".jpg")
        for quality in (92, 86, 80, 72):
            final_img.save(jpg_path, format="JPEG", quality=quality, optimize=True)
            if jpg_path.stat().st_size <= max_bytes:
                shutil.move(str(jpg_path), str(out_path)) if out_path.suffix.lower() in {".jpg", ".jpeg"} else None
                if out_path.suffix.lower() == ".png":
                    return jpg_path
                return out_path
    return out_path


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a viral VEBAY thumbnail.")
    parser.add_argument("--bg-image", type=Path, help="Background PNG/JPG image path.")
    parser.add_argument("--video", type=Path, help="Video MP4 path (extracts frame at --bg-time if no --bg-image).")
    parser.add_argument("--bg-time", type=float, default=2.4, help="Timestamp in seconds to extract frame.")
    parser.add_argument("--out", type=Path, required=True, help="Output thumbnail image path.")
    parser.add_argument("--aspect", choices=["9:16", "16:9"], default="9:16")
    parser.add_argument("--eyebrow", default="")
    parser.add_argument("--headline-top", default="")
    parser.add_argument("--headline-accent", default="")
    parser.add_argument("--bottom-badge", default="")
    parser.add_argument("--subline", default="")
    parser.add_argument("--markers-json", type=Path, help="Optional JSON file containing marker list.")
    parser.add_argument("--font", type=Path, help="Optional TrueType font path.")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    bg_path = args.bg_image
    tmp_frame: Path | None = None
    if not bg_path:
        if not args.video:
            raise SystemExit("Provide either --bg-image or --video.")
        tmp_frame = args.out.parent / f"._tmp_frame_{os.getpid()}.png"
        bg_path = extract_video_frame(args.video, args.bg_time, tmp_frame)

    markers: list[dict[str, Any]] | None = None
    if args.markers_json and args.markers_json.exists():
        loaded = json.loads(args.markers_json.read_text(encoding="utf-8"))
        markers = loaded if isinstance(loaded, list) else loaded.get("markers", [])

    try:
        saved = generate_thumbnail(
            bg_path,
            args.out,
            aspect=args.aspect,
            eyebrow=args.eyebrow,
            headline_top=args.headline_top,
            headline_accent=args.headline_accent,
            bottom_badge=args.bottom_badge,
            subline=args.subline,
            markers=markers,
            font_path=args.font,
        )
    finally:
        if tmp_frame and tmp_frame.exists():
            tmp_frame.unlink(missing_ok=True)

    print(json.dumps({"thumbnail": str(saved), "bytes": saved.stat().st_size}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
