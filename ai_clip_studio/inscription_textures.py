"""Deterministic inscription textures (general).

An inscription declared in one shot (CONSTRAINT "Inscription: ...")
and referenced by a later shot ("same inscription as ...") must
render IDENTICALLY: the same text always produces the same pixels.
This module renders inscription text once into a tightly-cropped
RGBA texture (transparent background, dark ink) and caches it by
(text, size, ink, font), so every shot sharing the text shares the
texture object itself -- pixel identity by construction, not by
re-rendering luck.

Inscription text may be any script (V5's is CJK). The font search
prefers CJK-capable faces so CJK text renders as glyphs, never
tofu boxes: ``AI_CLIP_CJK_FONT`` overrides, then Noto CJK
(Linux), then common Windows/macOS CJK faces. When no CJK font
resolves, rendering returns None and the caller skips the
inscription (never a tofu substitute, never a crash).
"""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

__all__ = [
    "resolve_cjk_font",
    "render_inscription_texture",
    "get_inscription_texture",
    "clear_texture_cache",
    "DEFAULT_INK",
    "DEFAULT_SIZE",
]

DEFAULT_SIZE = 96
DEFAULT_INK = (35, 30, 25, 255)
_PAD = 4

# (path, ttc index). Index 0 of the Noto CJK collections is the SC
# face; CJK Unified Ideographs render in every face.
_FONT_CANDIDATES: tuple = (
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simsun.ttc",
    "C:/Windows/Fonts/YuGothR.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
)

_resolved: tuple | None | bool = False  # False = not yet searched
_cache: dict = {}


def resolve_cjk_font() -> tuple | None:
    """(path, ttc index) of the first usable CJK font, or None."""
    global _resolved
    if _resolved is not False:
        return _resolved
    override = os.environ.get("AI_CLIP_CJK_FONT", "").strip()
    candidates = ([override] if override else []) + list(_FONT_CANDIDATES)
    found = None
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate)
        if not path.is_file():
            continue
        try:
            ImageFont.truetype(str(path), 32, index=0)
        except (OSError, ValueError):
            continue
        found = (str(path), 0)
        break
    _resolved = found
    return found


def render_inscription_texture(text: str, *, size: int = DEFAULT_SIZE,
                               ink=DEFAULT_INK,
                               font: tuple | None = None):
    """Render ``text`` to a cropped RGBA texture, or None.

    Returns None for blank text and when no CJK font resolves
    (pass an explicit ``font`` -- ``resolve_cjk_font()`` output --
    to pin the face). The same inputs always produce identical
    pixels: fixed size, fixed ink, fixed padding, no randomness.
    """
    text = str(text or "")
    if not text.strip():
        return None
    resolved = font if font is not None else resolve_cjk_font()
    if resolved is None:
        return None
    path, index = resolved
    try:
        pil_font = ImageFont.truetype(str(path), int(size), index=index)
    except (OSError, ValueError):
        return None
    left, top, right, bottom = pil_font.getbbox(text)
    width = max(1, right - left + 2 * _PAD)
    height = max(1, bottom - top + 2 * _PAD)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.text((_PAD - left, _PAD - top), text, font=pil_font,
              fill=tuple(ink))
    return image


def get_inscription_texture(text: str, *, size: int = DEFAULT_SIZE,
                            ink=DEFAULT_INK):
    """Cached texture for ``text`` (same object for same inputs).

    The cache is what makes cross-shot identity structural: two
    shots resolving to the same inscription text paste the same
    texture object. Returns None exactly when
    :func:`render_inscription_texture` would.
    """
    font = resolve_cjk_font()
    if font is None:
        return None
    key = (str(text), int(size), tuple(ink), font)
    texture = _cache.get(key)
    if texture is None:
        texture = render_inscription_texture(
            text, size=size, ink=ink, font=font)
        if texture is None:
            return None
        _cache[key] = texture
    return texture


def clear_texture_cache() -> None:
    """Drop cached textures and the resolved font (tests only)."""
    global _resolved
    _cache.clear()
    _resolved = False
