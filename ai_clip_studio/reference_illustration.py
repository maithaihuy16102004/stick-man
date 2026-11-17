"""Illustrated reference cards for fictional places.

Mai's rule (2026-11-17): a named place with no accurate photo must
never show a wrong photo -- and must not silently drop either. When
the script declares a place fictional/mythological, the pop-up card
is an ILLUSTRATION drawn by the production environment painter
itself (``build_environment`` + ``render_environment``, the fixed
CAM camera): the card is the scene's own art, with the place name
painted in a title bar. Provenance says ``provider: "illustrated"``
and the license is original artwork -- no photo claim is ever made.

``is_fictional_location`` reads the script's own world declaration
(period/year/type/geography fields). A location with no fictional
marker is treated as real: the photo crawl runs, and a failed crawl
drops the card honestly (see ``reference_popups``). Nothing here
guesses from the name alone: a "Mount Olympus" in a script set in
Greece is real; the same name in a mythological-era script is not.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

# Markers of a fictional/mythological world, matched on folded
# (accent-stripped, lowercased) field text. "Legendary" is
# deliberately absent: real places can be legendary.
_FICTIONAL_MARKERS = (
    "mythological", "mythical", "mythology", "fictional",
    "fictitious", "fantasy", "imaginary", "than thoai",
    "huyen thoai", "hu cau", "tuong tuong", "co tich",
    "thế giới thần thoại", "thế giới hư cấu",
)

#: Card illustration size: 2x the 620x380 card cap, same aspect, so
#: the renderer's LANCZOS downscale stays crisp.
CARD_IMAGE_W = 1240
CARD_IMAGE_H = 760


def _fold(text: str) -> str:
    s = (text or "").replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w\s]", " ", s.lower()).split())


def is_fictional_location(location: dict | None) -> bool:
    """True when the location's own declaration marks its world
    fictional/mythological. Reads period, type, geography and the
    verbatim fields block (YEAR/TYPE/COUNTRY/GEOGRAPHY/...)."""
    if not isinstance(location, dict):
        return False
    texts = [
        str(location.get("period") or ""),
        str(location.get("type") or ""),
        str(location.get("geography") or ""),
    ]
    fields = location.get("fields")
    if isinstance(fields, dict):
        for value in fields.values():
            if isinstance(value, str):
                texts.append(value)
            elif isinstance(value, list):
                texts.extend(str(v) for v in value)
    folded = " ".join(_fold(t) for t in texts)
    folded_raw = " ".join(str(t).lower() for t in texts)
    return any(m in folded or m in folded_raw
               for m in _FICTIONAL_MARKERS)


def location_time_of_day(location: dict | None) -> str:
    """Best time-of-day label for the illustration, from the
    location's fields (TIME_OF_DAY) or a day default."""
    fields = (location or {}).get("fields")
    if isinstance(fields, dict):
        tod = str(fields.get("TIME_OF_DAY") or "").strip()
        if tod:
            return tod
    return "day"


def _title_bar(img, title: str) -> None:
    """Paint the place name in a bottom title bar, in the subtitle
    typeface (DejaVuSans-Bold) so the card matches the video."""
    from PIL import ImageDraw, ImageFont

    w, h = img.size
    bar_h = 96
    overlay = img.convert("RGBA")
    band = overlay.crop((0, h - bar_h, w, h))
    dark = band.point(lambda v: int(v * 0.35))
    overlay.paste(dark, (0, h - bar_h))
    draw = ImageDraw.Draw(overlay)
    font = None
    for size in (52, 46, 40, 34):
        try:
            font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                size)
        except OSError:
            continue
        if draw.textlength(title, font=font) <= w - 64:
            break
    if font is None:
        font = ImageFont.load_default()
    tw = draw.textlength(title, font=font)
    draw.text(((w - tw) / 2.0, h - bar_h + 22), title,
              font=font, fill=(255, 255, 255, 255))
    img.paste(overlay.convert("RGB"), (0, 0))


def illustrate_location(location: dict, cache_dir,
                        *, time_of_day: str | None = None) -> dict | None:
    """Render + cache the illustrated card for one location.

    Returns a crawl-manifest-shaped dict (``file``, ``provider``,
    ``license``, ``title``, ``width``, ``height``, ``sha256``) so
    ``resolve_shot_popups`` treats it exactly like a crawled
    image, or None when the illustration cannot be produced (the
    caller drops the record honestly). The filename hashes the
    location data, so changed traits re-render and identical
    traits reuse the cached file. Never raises.
    """
    try:
        from ai_clip_studio.environment_v2 import (
            build_environment, render_environment)
        from ai_clip_studio.product_renderer import CAM

        name = str(location.get("name") or "").strip()
        if not name:
            return None
        cache = Path(cache_dir)
        cache.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(
            json.dumps(location, sort_keys=True, ensure_ascii=False,
                       default=str).encode("utf-8")).hexdigest()[:12]
        loc_id = re.sub(r"[^A-Za-z0-9_]+", "_",
                        str(location.get("id") or "loc")).strip("_")
        filename = f"illustrated_{loc_id}_{digest}.png"
        path = cache / filename
        if not path.exists():
            env = build_environment(
                dict(location),
                time_of_day=time_of_day or location_time_of_day(location))
            if env.get("kind") == "map_deferred":
                return None
            img = render_environment(
                env, CAM, (CARD_IMAGE_W, CARD_IMAGE_H),
                draw_layers=("BG", "MG", "FG"))
            _title_bar(img, name)
            img.save(path)
        blob = path.read_bytes()
        return {
            "file": filename,
            "provider": "illustrated",
            "license": "Original artwork rendered by AI Clip Studio",
            "author": None,
            "page_url": None,
            "title": name,
            "width": CARD_IMAGE_W,
            "height": CARD_IMAGE_H,
            "sha256": hashlib.sha256(blob).hexdigest(),
        }
    except Exception:  # noqa: BLE001 - illustration must never fail a job
        return None
