"""Shared, rights-aware meme and sound-effect warehouse.

Every item retains a fingerprint and provenance record. Remote import is only
performed by an explicit crawler job with a documented authorization basis.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import threading
import time
import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "library" / "media_warehouse"
FILES = WAREHOUSE / "files"
CATALOG = WAREHOUSE / "catalog.json"
SOURCES = WAREHOUSE / "sources.json"
LOCK = threading.RLock()
ALLOWED = {".wav", ".mp3", ".ogg", ".flac", ".png", ".jpg", ".jpeg", ".webp", ".gif"}
RIGHTS = {"ORIGINAL", "USER_OWNED", "CLEARED", "CC0", "NEEDS_CLEARANCE"}

SOURCE_REGISTRY = [
    {
        "id": "myinstants_us", "name": "Myinstants — United States",
        "url": "https://www.myinstants.com/en/index/us/", "kind": "sfx",
        "access": "USER_AUTHORIZED_CRAWL", "download_enabled": True,
        "reason": "User asserted explicit crawl and use permission on 2026-12-01; retain per-file provenance.",
        "terms_url": "https://www.myinstants.com/en/terms_of_use.html",
        "checked_at": "2026-11-27",
    },
    {
        "id": "myinstants_vn", "name": "Myinstants — Việt Nam",
        "url": "https://www.myinstants.com/en/index/vn/", "kind": "sfx",
        "access": "USER_AUTHORIZED_CRAWL", "download_enabled": True,
        "reason": "Người dùng xác nhận đã được cấp quyền crawl và sử dụng ngày 2026-12-01; lưu provenance từng file.",
        "terms_url": "https://www.myinstants.com/en/terms_of_use.html",
        "checked_at": "2026-11-27",
    },
    {
        "id": "memekoo_vn", "name": "Memekoo Việt Nam",
        "url": "https://vn.memekoo.com/", "kind": "meme",
        "access": "USER_AUTHORIZED_CRAWL", "download_enabled": True,
        "reason": "Người dùng xác nhận đã được cấp quyền crawl và sử dụng ngày 2026-12-01; lưu provenance từng file.",
        "terms_url": None, "checked_at": "2026-11-27",
    },
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # A unique neighbour avoids Windows replace collisions when the API and an
    # authorized import job update the warehouse at the same time.
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        for attempt in range(8):
            try:
                temporary.replace(path)
                break
            except PermissionError:
                if attempt == 7:
                    raise
                time.sleep(0.04 * (attempt + 1))
    finally:
        temporary.unlink(missing_ok=True)


def initialize() -> None:
    with LOCK:
        FILES.mkdir(parents=True, exist_ok=True)
        if not CATALOG.is_file():
            _atomic_json(CATALOG, {"version": 1, "items": []})
        _atomic_json(SOURCES, {"version": 1, "sources": SOURCE_REGISTRY})


def sources() -> list[dict[str, Any]]:
    initialize()
    return list(SOURCE_REGISTRY)


def _catalog() -> dict[str, Any]:
    initialize()
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def list_items(search: str = "", media_type: str | None = None,
               rights_status: str | None = None) -> list[dict[str, Any]]:
    items = _catalog()["items"]
    needle = search.casefold().strip()
    if needle:
        items = [item for item in items if needle in " ".join(
            [item["title"], item.get("category", ""), *item.get("tags", [])]
        ).casefold()]
    if media_type:
        items = [item for item in items if item["media_type"] == media_type]
    if rights_status:
        items = [item for item in items if item["rights_status"] == rights_status]
    return sorted(items, key=lambda item: item["created_at"], reverse=True)


def get_item(asset_id: str) -> dict[str, Any]:
    for item in _catalog()["items"]:
        if item["id"] == asset_id:
            return item
    raise FileNotFoundError(f"warehouse asset not found: {asset_id}")


def asset_path(item: dict[str, Any]) -> Path:
    path = (WAREHOUSE / item["relative_path"]).resolve()
    if not path.is_relative_to(WAREHOUSE.resolve()) or not path.is_file():
        raise FileNotFoundError(f"warehouse file missing: {item['id']}")
    return path


def import_asset(source: Path, *, title: str, media_type: str, category: str,
                 tags: list[str], rights_status: str, source_url: str = "",
                 labels: list[str] | None = None,
                 license_name: str = "", creator: str = "") -> dict[str, Any]:
    if media_type not in {"meme", "sfx"}:
        raise ValueError("media_type must be meme or sfx")
    if rights_status not in RIGHTS:
        raise ValueError(f"unsupported rights_status: {rights_status}")
    suffix = source.suffix.lower()
    if suffix not in ALLOWED:
        raise ValueError(f"unsupported warehouse file: {suffix or '(none)'}")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with LOCK:
        catalog = _catalog()
        duplicate = next((item for item in catalog["items"] if item["sha256"] == digest), None)
        if duplicate:
            duplicate["labels"] = sorted(set(duplicate.get("labels", [])) | set(labels or []))
            duplicate["tags"] = sorted(set(duplicate.get("tags", [])) | {tag.strip() for tag in tags if tag.strip()})
            _atomic_json(CATALOG, catalog)
            return duplicate
        asset_id = f"{media_type}_{uuid.uuid4().hex[:12]}"
        directory = FILES / media_type
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / f"{asset_id}{suffix}"
        shutil.copy2(source, target)
        item = {
            "id": asset_id, "title": title.strip() or source.stem,
            "media_type": media_type, "category": category.strip() or "uncategorized",
            "tags": sorted({tag.strip() for tag in tags if tag.strip()}),
            "labels": sorted({label.strip() for label in (labels or []) if label.strip()}),
            "relative_path": target.relative_to(WAREHOUSE).as_posix(),
            "size": target.stat().st_size, "sha256": digest,
            "rights_status": rights_status, "source_url": source_url.strip(),
            "license_name": license_name.strip(), "creator": creator.strip(),
            "created_at": _now(),
        }
        catalog["items"].append(item)
        _atomic_json(CATALOG, catalog)
        return item


def _write_wav(path: Path, audio: np.ndarray, rate: int = 48_000) -> None:
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > .95:
        audio = audio * (.95 / peak)
    data = np.int16(np.clip(audio, -1, 1) * 32767)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as sink:
        sink.setnchannels(1); sink.setsampwidth(2); sink.setframerate(rate)
        sink.writeframes(data.tobytes())


def _starter_audio(name: str, variant: int = 1, rate: int = 48_000) -> np.ndarray:
    rng = np.random.default_rng(int(hashlib.sha256(f"{name}:{variant}".encode()).hexdigest()[:8], 16))
    durations = {"comic_pop": .28, "soft_whoosh": .55, "tiny_reveal": .8, "error_buzz": .42,
                 "light_impact": .5, "sparkle_transition": .9, "awkward_tick": .36, "soft_bounce": .7,
                 "dramatic_hit": .75, "rimshot": .55, "comic_swish": .45, "digital_glitch": .48,
                 "bright_ding": .65, "record_stop": .72, "tension_tick": .8, "comedy_drop": .62}
    pitch = .86 + variant * .035
    duration = durations[name] * (.92 + variant * .018)
    t = np.arange(round(duration * rate)) / rate
    if name == "comic_pop":
        out = np.sin(2 * np.pi * (210 + 680 * t) * t * pitch) * np.exp(-15 * t)
    elif name == "soft_whoosh":
        noise = rng.normal(0, 1, len(t)); out = np.convolve(noise, np.ones(55) / 55, mode="same") * np.sin(np.pi * t / t[-1])
    elif name == "tiny_reveal":
        out = sum(.35 * np.sin(2 * np.pi * f * pitch * t) * np.exp(-2.7 * np.maximum(0, t - i * .08)) * (t >= i * .08) for i, f in enumerate((523.25, 659.25, 783.99)))
    elif name == "error_buzz":
        out = (.55 * np.sin(2 * np.pi * 115 * pitch * t) + .25 * np.sin(2 * np.pi * 230 * pitch * t)) * (1 - .35 * np.sin(2 * np.pi * 7 * t)) * np.exp(-2 * t)
    elif name == "light_impact":
        out = (.6 * np.sin(2 * np.pi * 82 * pitch * t) + .16 * rng.normal(0, 1, len(t))) * np.exp(-11 * t)
    elif name == "sparkle_transition":
        out = sum(.22 * np.sin(2 * np.pi * f * pitch * t) * np.exp(-5 * np.maximum(0, t - i * .11)) * (t >= i * .11) for i, f in enumerate((880, 1174.7, 1396.9, 1760)))
    elif name == "awkward_tick":
        out = np.sin(2 * np.pi * 1680 * t) * np.exp(-42 * t) + .35 * np.sin(2 * np.pi * 940 * np.maximum(0, t - .18)) * np.exp(-42 * np.maximum(0, t - .18)) * (t >= .18)
    elif name == "soft_bounce":
        frequency = 180 + 520 * np.exp(-4 * t); out = np.sin(2 * np.pi * frequency * t) * np.exp(-4.5 * t)
    elif name == "dramatic_hit":
        out = (.72 * np.sin(2 * np.pi * 58 * pitch * t) + .22 * rng.normal(0, 1, len(t))) * np.exp(-5.8 * t)
    elif name == "rimshot":
        out = (rng.normal(0, 1, len(t)) * np.exp(-35 * t) + .5 * np.sin(2 * np.pi * 185 * pitch * t) * np.exp(-14 * t))
    elif name == "comic_swish":
        phase = 2 * np.pi * (180 * t + 900 * t * t) * pitch; out = np.sin(phase) * np.sin(np.pi * t / t[-1])
    elif name == "digital_glitch":
        steps = np.sign(np.sin(2 * np.pi * (45 + variant * 7) * t)); out = steps * np.sin(2 * np.pi * 330 * pitch * t) * np.exp(-2.5 * t)
    elif name == "bright_ding":
        out = sum(weight * np.sin(2 * np.pi * 880 * ratio * pitch * t) for ratio, weight in ((1, 1), (2.01, .42), (3.98, .18))) * np.exp(-4.2 * t)
    elif name == "record_stop":
        phase = 2 * np.pi * (520 * t - 310 * t * t) * pitch; out = np.sin(phase) * np.maximum(0, 1 - t / t[-1])
    elif name == "tension_tick":
        pulse = (np.mod(t * (4 + variant * .12), 1) < .08).astype(float); out = pulse * np.sin(2 * np.pi * 1050 * pitch * t) * np.exp(-1.2 * np.mod(t * 4, 1))
    else:
        out = np.sin(2 * np.pi * (410 - 250 * t) * pitch * t) * np.exp(-3.8 * t)
    fade = min(len(t) // 4, round(rate * .012))
    if fade:
        out[:fade] *= np.linspace(0, 1, fade); out[-fade:] *= np.linspace(1, 0, fade)
    return (.32 * out).astype(np.float32)


def generate_starter_pack() -> list[dict[str, Any]]:
    definitions = [
        ("comic_pop", "Comic Pop", "comedy", ["pop", "reaction", "light"], ["sfx:reaction", "sfx:surprise"]),
        ("soft_whoosh", "Soft Whoosh", "transition", ["whoosh", "movement"], ["sfx:movement", "sfx:transition"]),
        ("tiny_reveal", "Tiny Reveal", "reveal", ["chime", "reveal", "positive"], ["sfx:reveal"]),
        ("error_buzz", "Comic Error Buzz", "reaction", ["error", "awkward", "comic"], ["sfx:error"]),
        ("light_impact", "Light Impact", "impact", ["impact", "contact", "light"], ["sfx:impact"]),
        ("sparkle_transition", "Sparkle Transition", "transition", ["sparkle", "magic", "transition"], ["sfx:sparkle"]),
        ("awkward_tick", "Awkward Double Tick", "reaction", ["awkward", "pause", "tick"], ["sfx:awkward"]),
        ("soft_bounce", "Soft Bounce", "movement", ["bounce", "landing", "comic"], ["sfx:bounce"]),
        ("dramatic_hit", "Dramatic Hit", "impact", ["dramatic", "hit", "reveal"], ["sfx:dramatic"]),
        ("rimshot", "Comic Rimshot", "comedy", ["joke", "rimshot", "punchline"], ["sfx:comedy"]),
        ("comic_swish", "Comic Swish", "movement", ["swish", "move", "fast"], ["sfx:swish"]),
        ("digital_glitch", "Digital Glitch", "technology", ["glitch", "digital", "error"], ["sfx:glitch"]),
        ("bright_ding", "Bright Ding", "notification", ["ding", "notice", "positive"], ["sfx:notification"]),
        ("record_stop", "Comic Stop", "reaction", ["stop", "awkward", "cut"], ["sfx:stop"]),
        ("tension_tick", "Tension Tick", "tension", ["tension", "tick", "anticipation"], ["sfx:tension"]),
        ("comedy_drop", "Comedy Drop", "comedy", ["drop", "fail", "comic"], ["sfx:fail"]),
    ]
    created = []
    temporary = WAREHOUSE / ".generated"
    temporary.mkdir(parents=True, exist_ok=True)
    for key, title, category, tags, labels in definitions:
        for variant in range(1, 17):
            path = temporary / f"{key}_{variant:02d}.wav"
            _write_wav(path, _starter_audio(key, variant))
            created.append(import_asset(
                path, title=title if variant == 1 else f"{title} {variant:02d}",
                media_type="sfx", category=category, tags=[*tags, f"variant-{variant:02d}"],
                labels=labels, rights_status="ORIGINAL", source_url="", license_name="VEBAY Original",
                creator="VEBAY procedural sound generator",
            ))
            path.unlink(missing_ok=True)
    meme_definitions = [
        ("surprise_burst", "Surprise Burst", "reaction", ["surprise", "burst"], ["meme:surprise"]),
        ("awkward_dots", "Awkward Dots", "reaction", ["awkward", "pause"], ["meme:awkward"]),
        ("speed_lines", "Speed Lines", "movement", ["speed", "run", "motion"], ["meme:movement"]),
        ("impact_star", "Impact Star", "impact", ["impact", "contact"], ["meme:impact"]),
        ("reveal_rays", "Reveal Rays", "reveal", ["reveal", "focus"], ["meme:reveal"]),
        ("comic_frame", "Comic Frame", "comedy", ["comic", "frame"], ["meme:comedy"]),
        ("tension_corner", "Tension Corners", "tension", ["tension", "focus"], ["meme:tension"]),
        ("notification_ping", "Notification Ping", "notification", ["notification", "attention"], ["meme:notification"]),
    ]
    for key, title, category, tags, labels in meme_definitions:
        for variant in range(1, 17):
            path = temporary / f"{key}_{variant:02d}.png"
            _starter_meme(key, variant=variant).save(path)
            created.append(import_asset(
                path, title=title if variant == 1 else f"{title} {variant:02d}",
                media_type="meme", category=category, tags=[*tags, f"variant-{variant:02d}"],
                labels=labels, rights_status="ORIGINAL", source_url="",
                license_name="VEBAY Original", creator="VEBAY procedural graphic generator",
            ))
            path.unlink(missing_ok=True)
    return created


def _starter_meme(name: str, variant: int = 1, size: int = 512) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image, "RGBA")
    cx = cy = size // 2
    palettes = [((71, 218, 204, 235), (255, 193, 83, 245)), ((98, 169, 255, 235), (255, 116, 139, 245)),
                ((165, 116, 255, 235), (90, 230, 172, 245)), ((255, 137, 77, 235), (255, 220, 94, 245))]
    teal, gold = palettes[(variant - 1) % len(palettes)]
    ink = (12, 18, 24, 230)
    # Every variant changes geometry as well as colour.  This prevents the
    # catalogue's content fingerprinting from collapsing visually distinct
    # choices into a handful of repeated files.
    turn = ((variant - 1) % 8) * math.tau / 128
    scale = .91 + ((variant - 1) % 5) * .025
    stroke = 8 + ((variant - 1) % 4) * 2
    if name in {"surprise_burst", "impact_star"}:
        points = []
        spikes = 18 if name == "surprise_burst" else 12
        for index in range(spikes * 2):
            angle = math.pi * index / spikes - math.pi / 2 + turn
            radius = size * scale * (.43 if index % 2 == 0 else (.24 if name == "surprise_burst" else .18))
            points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
        draw.polygon(points, fill=gold if name == "surprise_burst" else teal, outline=ink, width=stroke)
    elif name == "awkward_dots":
        gap = 100 + ((variant - 1) % 6) * 7
        radius = 31 + ((variant - 1) % 5) * 3
        for index, x in enumerate((cx - gap, cx, cx + gap)):
            y = cy + int(math.sin(turn * 16 + index * 1.4) * 18)
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=teal, outline=ink, width=stroke)
    elif name in {"speed_lines", "reveal_rays"}:
        count = 16 if name == "speed_lines" else 20
        for index in range(count):
            angle = math.tau * index / count + turn
            inner = size * scale * (.20 if name == "reveal_rays" else .28)
            outer = size * scale * (.46 if index % 2 == 0 else .39)
            color = gold if index % 2 == 0 else teal
            draw.line((cx + math.cos(angle) * inner, cy + math.sin(angle) * inner,
                       cx + math.cos(angle) * outer, cy + math.sin(angle) * outer), fill=color, width=stroke + 3)
    elif name == "comic_frame":
        inset = 34 + ((variant - 1) % 7) * 3
        radius = 42 + ((variant - 1) % 6) * 5
        draw.rounded_rectangle((inset, inset, size - inset, size - inset), radius=radius, outline=teal, width=stroke + 10)
        draw.rounded_rectangle((inset + 28, inset + 28, size - inset - 28, size - inset - 28), radius=max(18, radius - 12), outline=gold, width=stroke)
    elif name == "tension_corner":
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            corner = 198 + ((variant - 1) % 5) * 7
            arm = 82 + ((variant - 1) % 7) * 7
            x, y = cx + sx * corner, cy + sy * corner
            draw.line((x, y, x - sx * arm, y), fill=gold, width=stroke + 8)
            draw.line((x, y, x, y - sy * arm), fill=teal, width=stroke + 8)
    else:
        radius = 102 + ((variant - 1) % 8) * 6
        dot = 27 + ((variant - 1) % 6) * 4
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=teal, outline=ink, width=stroke + 4)
        draw.ellipse((cx - dot, cy - dot, cx + dot, cy + dot), fill=gold)
    return image


def stage_for_episode(asset_id: str, episode: Path, target_name: str = "") -> Path:
    item = get_item(asset_id)
    if item["rights_status"] == "NEEDS_CLEARANCE":
        raise PermissionError(f"asset {asset_id} needs rights clearance before production use")
    source = asset_path(item)
    if item["media_type"] == "sfx":
        destination = episode / "audio" / "sfx"
    else:
        destination = episode / "assets" / "memes"
    destination.mkdir(parents=True, exist_ok=True)
    safe = Path(target_name).name if target_name else source.name
    target = destination / safe
    shutil.copy2(source, target)
    return target
