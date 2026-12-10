"""Unified, license-safe visual meme, audio meme, and reference photo matcher.

Connects the local warehouse (``library/media_warehouse/catalog.json``), staged
episode reference photos, and optional ``ai_clip_studio.reference_crawl`` to the
compiler without hardcoding episode data or risking unverified/unsafe media.

All public ``select_*`` entry points degrade cleanly to ``None`` when no safe,
high-relevance match is available or when network access is disabled/offline.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import unicodedata
import wave
from pathlib import Path
from typing import Any

from PIL import Image

from .sfx_engine import SAMPLE_RATE

ROOT = Path(__file__).resolve().parents[1]

ALLOWED_RIGHTS = frozenset({"CLEARED", "ORIGINAL", "CC0"})

BLANK_MEME_PATTERNS = (
    "mau trong",
    "template",
    "blank",
    "placeholder",
)

UNSAFE_MEME_PATTERNS = (
    "hitler",
    "nazi",
    "swastika",
    "isis",
    "terrorist",
    "suicide",
    "tu tu",
    "porn",
    "nsfw",
    "sex",
    "ma tuy",
    "giet nguoi",
    "dam chet",
    "dao gam",
    "deo doa",
    "de doa meo bang dao",
)

# Spoken Vietnamese/English clips or gag songs would clash with narration.
VOCAL_OR_NOISE_SFX_PATTERNS = (
    "10 diem",
    "oi doi oi",
    "goi goi",
    "cuu tui",
    "hahaha",
    "laugh",
    "cuoi",
    "ba noi",
    "ghe chua",
    "chua gap bao gio",
    "troi oi",
    "khoan",
    "ai o si ma",
    "met moi",
    "xong goi",
    "boc phet",
    "nhac xo so",
    "backgroundmusic",
    "fart",
    "oh no no",
    "faaah",
)

CLEAN_CLEARED_SFX_ALLOWLIST = (
    "vine boom",
    "among us role reveal",
    "anime wow",
    "tieng vo tay",
    "mac quack",
)

# Semantic emotion/topic clusters mapped from Vietnamese & English shot copy to
# warehouse categories, tags, and title hints.
_MEME_SEMANTIC_CLUSTERS: tuple[tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]], ...] = (
    # Shock / unbelievable facts / extreme numbers
    (
        ("bat ngo", "khong ngo", "ky la", "doc nhat", "co doc", "co don", "ngac nhien",
         "soc", "khung khiep", "khong tuong", "kho tin", "vi sao", "tai sao", "dam dat chan",
         "bi mat", "bi an", "nghich ly", "point nemo", "400 km", "vu tru"),
        ("surprise", "reaction", "impact"),
        ("huh", "ngac nhien", "shiba", "surprise", "shock", "burst", "hoang mang", "het len"),
    ),
    # Ocean / sea / strait / depth / naval / ship
    (
        ("dai duong", "bien", "eo bien", "tau", "hai luu", "nuoc sau", "day bien",
         "song", "cang", "hanh lang", "van tai", "malacca", "suez", "panama", "bab el mandeb"),
        ("naval", "movement", "reveal"),
        ("day bien", "tau", "bien", "chim canh cut", "speed lines"),
    ),
    # Scale / money / economy / trade / comparison
    (
        ("ty do", "nghin", "trieu", "thuong mai", "kinh te", "giau", "ngheo", "tien",
         "chi phi", "dat gap", "gap doi", "hon ca", "chiem", "ty le", "phan tram", "tan"),
        ("comedy", "reaction", "reveal"),
        ("vi rong", "so sanh", "reveal rays", "yu gi oh", "10 diem"),
    ),
    # Danger / geopolitical flashpoint / quake / rift / volcano / explosion
    (
        ("chien tranh", "nguy hiem", "boc chay", "roi thang", "no", "chan dong", "nui lua",
         "vet nut", "tach doi", "dong dat", "vanh dai lua", "ranh", "xung dot", "phong toa"),
        ("impact", "tension", "movement"),
        ("no", "impact star", "speed lines", "het len", "tham chien"),
    ),
    # Curiosity / explanation / irony / confusion
    (
        ("ly do", "co che", "vi", "ma lai", "khong the", "cam bay", "vong quay",
         "tai sao", "that su", "su that", "bay gio", "vo ly"),
        ("reaction", "comedy", "general"),
        ("meo chi tay", "kien thuc", "awkward", "huh", "lac dau"),
    ),
)

_SFX_EVENT_CATEGORIES: dict[str, tuple[str, ...]] = {
    "hook_open": ("impact", "transition", "surprise"),
    "pre_climax_riser": ("tension", "reveal", "transition"),
    "data_reveal": ("reveal", "notification", "technology"),
    "route_reveal": ("movement", "transition", "reveal"),
    "comparison_reveal": ("reveal", "impact", "notification"),
    "evidence_reveal": ("reveal", "technology", "notification"),
    "meme_reveal": ("comedy", "impact", "reaction", "surprise"),
    "photo_reveal": ("reveal", "movement", "notification"),
    "transition": ("transition", "movement"),
}

_STOPWORDS_VI_EN = frozenset({
    "va", "cua", "cac", "nhung", "la", "de", "cho", "voi", "tu", "tren", "duoi",
    "mot", "cai", "khi", "nhu", "ve", "theo", "trong", "den", "nay", "do", "ma",
    "thi", "lai", "roi", "da", "se", "cung", "khong", "duoc", "bi", "tai", "o",
    "the", "and", "of", "in", "on", "at", "for", "from", "with", "into", "is",
})

_CATALOG_CACHE: dict[tuple[str, int], list[dict[str, Any]]] = {}


def _fold(text: Any) -> str:
    value = unicodedata.normalize("NFD", str(text or "").casefold())
    stripped = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d")


def _tokens(text: Any) -> set[str]:
    words = re.findall(r"[a-z0-9]+", _fold(text))
    return {w for w in words if len(w) >= 2 and w not in _STOPWORDS_VI_EN}


def _resolve_ffmpeg_executable() -> str | None:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for base in (
        Path("C:/ffmpeg/bin/ffmpeg.exe"),
        Path("C:/Program Files/ffmpeg/bin/ffmpeg.exe"),
        Path.home() / "AppData/Local/Microsoft/WinGet/Packages",
    ):
        try:
            if base.is_file():
                return str(base)
            if base.is_dir():
                matches = sorted(base.glob("**/ffmpeg.exe"))
                if matches:
                    return str(matches[0])
        except OSError:
            continue
    return None


def _warehouse_license_ok(entry: dict[str, Any]) -> bool:
    """Verify warehouse entry carries an explicit original or verifiable commercial license."""
    rights = str(entry.get("rights_status") or "").strip().upper()
    if rights not in ALLOWED_RIGHTS:
        return False
    lic = str(entry.get("license_name") or entry.get("license") or "").strip()
    if not lic:
        return False
    low = lic.casefold()
    if (
        "asserted" in low
        or "user-authorized source crawl" in low
        or "non-commercial" in low
        or "noncommercial" in low
        or "no-derivatives" in low
        or "noderivatives" in low
        or "all rights reserved" in low
        or "copyrighted" in low
        or "limited rights" in low
        or "fair use" in low
        or re.search(r"\bnot\s+(?:public\s+domain|free|commercial|open)\b", low)
        or re.search(r"(?:^|[^a-z])(?:nc|nd)(?:$|[^a-z])", low)
    ):
        return False
    if rights == "ORIGINAL":
        return "vebay original" in low or _commercial_license_ok(lic)
    return _commercial_license_ok(lic)


def _confine_relative_path(raw_rel: Any, target_root: Path) -> Path | None:
    """Resolve a nested relative catalog path strictly inside target_root."""
    text = str(raw_rel or "").strip().replace("\\", "/")
    if not text or text.startswith("/") or ":" in text:
        return None
    parts = [p for p in text.split("/") if p]
    if not parts or any(p in {".", ".."} for p in parts):
        return None
    base = target_root.resolve()
    resolved = base.joinpath(*parts).resolve()
    if not resolved.is_relative_to(base):
        return None
    return resolved


def load_warehouse_catalog(root: Path | None = None) -> list[dict[str, Any]]:
    """Return cached list of disk-verified, commercial-licensed warehouse items."""
    base_root = Path(root) if root is not None else ROOT
    wh_dir = base_root / "library" / "media_warehouse"
    catalog_path = wh_dir / "catalog.json"
    if not wh_dir.is_dir() or not catalog_path.is_file():
        return []
    wh_root = wh_dir.resolve()
    try:
        stat = catalog_path.stat()
    except OSError:
        return []
    cache_key = (str(catalog_path.resolve()), int(stat.st_mtime_ns))
    if cache_key in _CATALOG_CACHE:
        return _CATALOG_CACHE[cache_key]
    try:
        raw = json.loads(catalog_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return []
    raw_items = raw.get("items") if isinstance(raw, dict) else raw
    if not isinstance(raw_items, list):
        return []
    verified: list[dict[str, Any]] = []
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        if not _warehouse_license_ok(entry):
            continue
        rights = str(entry.get("rights_status") or "").strip().upper()
        rel = str(entry.get("relative_path") or "").strip()
        item_id = _sanitize_asset_slug(entry.get("id"))
        if not rel or item_id is None:
            continue
        abs_path = _confine_relative_path(rel, wh_root)
        if abs_path is None or not abs_path.is_file():
            continue
        try:
            if abs_path.stat().st_size <= 0:
                continue
        except OSError:
            continue
        enriched = dict(entry)
        enriched["id"] = item_id
        enriched["rights_status"] = rights
        enriched["abs_path"] = abs_path
        enriched["_folded_title"] = _fold(entry.get("title") or "")
        enriched["_folded_tags"] = " ".join(_fold(t) for t in (entry.get("tags") or []))
        verified.append(enriched)
    _CATALOG_CACHE[cache_key] = verified
    return verified


def _is_safe_meme_candidate(item: dict[str, Any], *, allow_gif: bool = True) -> bool:
    ext = Path(str(item.get("relative_path") or "")).suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        return False
    if not allow_gif and ext == ".gif":
        return False
    folded = f"{item.get('_folded_title', '')} {item.get('_folded_tags', '')}".strip()
    if not folded:
        return False
    if any(pat in folded for pat in BLANK_MEME_PATTERNS):
        return False
    if any(pat in folded for pat in UNSAFE_MEME_PATTERNS):
        return False
    return True


def _is_clean_warehouse_sfx(item: dict[str, Any], *, non_vocal_only: bool = True,
                            allow_mp3: bool = True) -> bool:
    ext = Path(str(item.get("relative_path") or "")).suffix.lower()
    if ext not in {".wav", ".mp3"}:
        return False
    if ext == ".mp3" and not allow_mp3:
        return False
    if not non_vocal_only:
        return True
    rights = str(item.get("rights_status") or "").upper()
    if rights == "ORIGINAL" and ext == ".wav":
        return True
    title = str(item.get("_folded_title") or "")
    if any(pat in title for pat in VOCAL_OR_NOISE_SFX_PATTERNS):
        return False
    return any(allowed in title for allowed in CLEAN_CLEARED_SFX_ALLOWLIST)


def _shot_text(shot: dict[str, Any]) -> tuple[str, str]:
    voice = str(shot.get("voice") or "")
    popup = str(shot.get("popup") or "")
    visual = str(shot.get("visual") or "")
    raw = " ".join(part for part in (voice, popup, visual) if part).strip()
    return raw, _fold(raw)


def _score_meme_item(item: dict[str, Any], raw_text: str, folded_text: str,
                     text_tokens: set[str], prefer_real: bool) -> float:
    score = 0.0
    cat = str(item.get("category") or "").casefold()
    title = str(item.get("_folded_title") or "")
    tags = str(item.get("_folded_tags") or "")
    combined = f"{title} {tags}".strip()

    for triggers, cats, title_hints in _MEME_SEMANTIC_CLUSTERS:
        hits = sum(1 for kw in triggers if kw in folded_text)
        if hits:
            if cat in cats:
                score += 6.0 + min(4.0, hits * 1.5)
            for hint in title_hints:
                if hint in combined:
                    score += 5.5

    item_tokens = _tokens(f"{title} {tags}")
    overlap = len(text_tokens & item_tokens)
    score += overlap * 3.5

    ext = Path(str(item.get("relative_path") or "")).suffix.lower()
    rights = str(item.get("rights_status") or "")
    if prefer_real:
        if rights == "CLEARED":
            score += 4.5
        if ext == ".gif":
            # Crisp reaction GIFs stand out cleanly in Shorts cards.
            score += 1.5
    elif rights == "ORIGINAL":
        score += 3.0

    # Slightly prefer non-generic categories so "general" fallback doesn't dominate.
    if cat in {"reaction", "surprise", "naval", "impact", "comedy", "reveal", "tension", "movement"}:
        score += 2.0
    if "variant-" in tags and cat == "general":
        score -= 1.0
    return score


def _update_json_manifest(manifest_path: Path, key: str, record: dict[str, Any]) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {}
    if manifest_path.is_file():
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, ValueError):
            data = {}
    items = data.get("items")
    if not isinstance(items, dict):
        items = {}
    items[key] = record
    data["schema"] = data.get("schema") or "vebay.episode-assets.v1"
    data["items"] = items
    manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _prune_orphan_ref_manifest(
    manifest_path: Path, cache_dir: Path, rejected_name: str = "", *, sync_source: bool = True
) -> None:
    """Remove unlinked or rejected photo records so manifest.json matches files on disk 1:1."""
    if not manifest_path.is_file():
        return
    try:
        loaded = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return
    if not isinstance(loaded, dict):
        return
    changed = False
    for k in list(loaded.keys()):
        if k in {"schema", "items"}:
            continue
        val = loaded.get(k)
        if not isinstance(val, dict):
            continue
        fname = str(val.get("file") or "")
        if (rejected_name and fname == rejected_name) or (fname and not (cache_dir / fname).is_file()):
            loaded.pop(k, None)
            changed = True
    items = loaded.get("items")
    if isinstance(items, dict):
        for fname in list(items.keys()):
            val = items.get(fname)
            rec_file = str(val.get("file") or fname) if isinstance(val, dict) else fname
            if (rejected_name and (fname == rejected_name or rec_file == rejected_name)) or not (cache_dir / rec_file).is_file():
                items.pop(fname, None)
                changed = True
    if changed:
        manifest_path.write_text(json.dumps(loaded, ensure_ascii=False, indent=2), encoding="utf-8")
    if sync_source:
        _sync_reference_photos_source_json(cache_dir, manifest_path)


def _sync_reference_photos_source_json(cache_dir: Path, manifest_path: Path) -> None:
    """Prune orphan files in cache_dir and emit schema-valid source.json matching artifact_qa_gate."""
    if not cache_dir.is_dir():
        return
    provenance_names = {"source.json", "manifest.json", "provenance.json", "provenance_manifest.json"}
    loaded: dict[str, Any] = {}
    if manifest_path.is_file():
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            if isinstance(raw, dict):
                loaded = raw
        except (OSError, ValueError):
            loaded = {}

    records_by_name: dict[str, dict[str, Any]] = {}
    items = loaded.get("items")
    # Support both items (dict or list) and pre-staged entries carrying 'path'
    raw_entries: list[tuple[str | None, dict[str, Any]]] = []
    if isinstance(items, dict):
        raw_entries.extend((str(k), v) for k, v in items.items() if isinstance(v, dict))
    elif isinstance(items, list):
        raw_entries.extend((None, v) for v in items if isinstance(v, dict))
    for k, val in list(loaded.items()):
        if k not in {"schema", "items"} and isinstance(val, dict) and val.get("path"):
            raw_entries.append((str(k), val))

    for k, val in raw_entries:
        fname = Path(str(val.get("path") or val.get("file") or k or "")).name
        fpath = cache_dir / fname
        if not fname or not fpath.is_file():
            continue
        src_url = str(val.get("source_url") or val.get("url") or val.get("image_url") or val.get("page_url") or "").strip()
        lic = str(val.get("license") or val.get("credit") or "").strip()
        if not (src_url.startswith(("http://", "https://")) and lic):
            continue
        records_by_name[fname] = {
            "path": fname,
            "sha256": str(val.get("sha256") or "") or _file_sha256(fpath),
            "source_url": src_url,
            "page_url": str(val.get("page_url") or ""),
            "license": lic,
            "credit": str(val.get("credit") or val.get("author") or "Wikimedia / Openverse"),
            "author": str(val.get("author") or val.get("credit") or "Wikimedia / Openverse"),
        }

    # Remove unaccepted / orphan image files so every file on disk has verified provenance
    for fpath in list(cache_dir.iterdir()):
        if not fpath.is_file():
            continue
        if fpath.name in provenance_names or fpath.name.upper().startswith("LICENSE"):
            continue
        if fpath.name not in records_by_name:
            fpath.unlink(missing_ok=True)

    source_path = cache_dir / "source.json"
    if records_by_name:
        payload = {
            "schema": "vebay.asset-source.v1",
            "provider": "wikimedia_wikipedia_openverse",
            "files": [records_by_name[k] for k in sorted(records_by_name)],
        }
        source_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    elif source_path.is_file():
        source_path.unlink(missing_ok=True)


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verify_image_file(path: Path, *, min_width: int = 120, min_height: int = 120) -> tuple[int, int] | None:
    if not path.is_file():
        return None
    try:
        with Image.open(path) as img:
            w, h = img.size
    except Exception:
        return None
    if w < min_width or h < min_height:
        return None
    return int(w), int(h)


def _staged_meme_title_tokens(ep_dir: Path) -> list[set[str]]:
    manifest_path = ep_dir / "assets" / "memes" / "manifest.json"
    if not manifest_path.is_file():
        return []
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return []
    out: list[set[str]] = []
    for rec in (raw.get("items") or {}).values() if isinstance(raw, dict) else []:
        if isinstance(rec, dict) and rec.get("title"):
            toks = _tokens(rec["title"])
            if toks:
                out.append(toks)
    return out


def _is_near_duplicate_title(item: dict[str, Any], staged_titles: list[set[str]]) -> bool:
    cand_toks = _tokens(item.get("title") or "")
    if not cand_toks or not staged_titles:
        return False
    for prev_toks in staged_titles:
        union_len = len(cand_toks | prev_toks)
        inter_len = len(cand_toks & prev_toks)
        if union_len > 0 and (inter_len / union_len) >= 0.60:
            return True
        if inter_len >= 3 and min(len(cand_toks), len(prev_toks)) <= 4:
            return True
    return False


def select_meme_visual(
    folder: Path,
    shot: dict[str, Any],
    *,
    used_ids: set[str] | None = None,
    shot_index: int = 0,
    prefer_real_photo_meme: bool = True,
    allow_gif: bool = True,
    root: Path | None = None,
) -> dict[str, Any] | None:
    """Select a safe, license-cleared warehouse meme visual and stage it into the episode."""
    try:
        catalog = load_warehouse_catalog(root)
        if not catalog:
            return None
        ep_dir = Path(folder)
        used = used_ids if used_ids is not None else set()
        raw_text, folded_text = _shot_text(shot or {})
        text_tokens = _tokens(raw_text)
        candidates = [
            it for it in catalog
            if it.get("media_type") == "meme"
            and str(it.get("id")) not in used
            and _is_safe_meme_candidate(it, allow_gif=allow_gif)
        ]
        if not candidates:
            return None
        staged_titles = _staged_meme_title_tokens(ep_dir)
        distinct = [it for it in candidates if not _is_near_duplicate_title(it, staged_titles)]
        active_candidates = distinct or candidates
        scored = [
            (
                _score_meme_item(it, raw_text, folded_text, text_tokens, prefer_real_photo_meme),
                str(it.get("id") or ""),
                it,
            )
            for it in active_candidates
        ]
        # Higher score first; deterministic tie-break spread gently by shot_index.
        scored.sort(key=lambda row: (-row[0], row[1]))
        top_score = scored[0][0]
        tied = [row[2] for row in scored if abs(row[0] - top_score) < 1e-6]
        chosen = tied[shot_index % len(tied)] if tied else scored[0][2]

        src = Path(chosen["abs_path"])
        ext = src.suffix.lower() or ".png"
        if not re.fullmatch(r"\.[a-z0-9]{1,8}", ext):
            return None
        item_id = _sanitize_asset_slug(chosen.get("id"))
        if item_id is None:
            return None
        ep_dir = Path(folder)
        memes_dir = ep_dir / "assets" / "memes"
        memes_dir.mkdir(parents=True, exist_ok=True)
        dst = _confine_ref_path(f"{item_id}{ext}", memes_dir)
        if dst is None:
            return None
        rel = f"assets/memes/{dst.name}"
        shutil.copy2(src, dst)
        dims = _verify_image_file(dst, min_width=64, min_height=64)
        if dims is None:
            dst.unlink(missing_ok=True)
            return None

        sha = str(chosen.get("sha256") or "") or _file_sha256(dst)
        safe_title = _sanitize_display_text(chosen.get("title"), fallback=item_id, max_len=80)
        raw_lic = str(chosen.get("license_name") or chosen.get("license") or "").strip()
        if not raw_lic or not _warehouse_license_ok(chosen):
            dst.unlink(missing_ok=True)
            return None
        license_name = _sanitize_display_text(raw_lic, fallback=raw_lic, max_len=96)
        credit = _sanitize_display_text(
            chosen.get("creator") or chosen.get("source_url"), fallback="VEBAY Warehouse", max_len=80
        )
        record = {
            "id": item_id,
            "path": rel,
            "title": safe_title,
            "category": _sanitize_display_text(chosen.get("category"), fallback="reaction", max_len=32),
            "rights_status": str(chosen.get("rights_status") or "CLEARED"),
            "license": license_name,
            "credit": credit,
            "source_url": str(chosen.get("source_url") or ""),
            "warehouse_relative_path": str(chosen.get("relative_path") or ""),
            "sha256": sha,
            "width": dims[0],
            "height": dims[1],
            "shot_id": str(shot.get("id") or ""),
        }
        _update_json_manifest(memes_dir / "manifest.json", item_id, record)
        if used_ids is not None:
            used_ids.add(item_id)
        return {
            "id": record["id"],
            "path": record["path"],
            "title": record["title"],
            "category": record["category"],
            "rights_status": record["rights_status"],
            "license": record["license"],
            "credit": record["credit"],
        }
    except Exception:
        return None


def _sanitize_asset_slug(raw_id: Any) -> str | None:
    """Allow only clean single-segment alphanumeric/underscore/dash IDs."""
    text = str(raw_id or "").strip()
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", text):
        return text
    return None


def _sanitize_display_text(value: Any, *, fallback: str = "", max_len: int = 80) -> str:
    """Strip HTML tags and Unicode control characters, collapsing whitespace."""
    raw = html.unescape(str(value or ""))
    no_tags = re.sub(r"<[^>]*>", " ", raw).replace("<", " ").replace(">", " ")
    no_ctrl = "".join(
        ch if unicodedata.category(ch) not in {"Cc", "Cf", "Cs", "Co"} else " "
        for ch in no_tags
    )
    cleaned = " ".join(no_ctrl.split()).strip()
    if not cleaned:
        return fallback
    return cleaned[:max_len].rstrip()


def _commercial_license_ok(license_value: Any) -> bool:
    if not license_value:
        return False
    low = str(license_value).strip().lower()
    if (
        re.search(r"(?:^|[^a-z])(?:nc|nd)(?:$|[^a-z])", low)
        or "non-commercial" in low
        or "noncommercial" in low
        or "no-derivatives" in low
        or "noderivatives" in low
        or "gfdl" in low
        or "copyrighted" in low
        or "all rights reserved" in low
        or "limited rights" in low
        or "proprietary" in low
        or re.search(r"\bnot\s+(?:public\s+domain|free|commercial|open)\b", low)
        or re.search(r"\b(?:restricted|no\s+commercial)\b", low)
        or ("fair" in low and "use" in low)
    ):
        return False
    try:
        from ai_clip_studio.meme_crawl_policy import license_allows_commercial
        return bool(license_allows_commercial(str(license_value)))
    except ImportError:
        pass
    tokens = set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", low))
    if tokens & {"cc0", "cc-by", "cc-by-sa", "pdm", "mit", "original", "nasa"}:
        return True
    if re.search(r"(?<!not\s)(?<!non\s)\bpublic\s+domain\b", low):
        return True
    return bool(re.search(r"\bcc[\s-]+by(?:\s*-?\s*sa)?\b", low))


def _confine_ref_path(raw_ref: Any, target_dir: Path, *,
                      allowed_prefix: str = "") -> Path | None:
    """Resolve raw reference filename strictly inside target_dir without traversal."""
    text = str(raw_ref or "").strip()
    if not text:
        return None
    if allowed_prefix and text.startswith(f"{allowed_prefix}/"):
        text = text[len(allowed_prefix) + 1:]
    if (
        not text
        or "/" in text
        or "\\" in text
        or ".." in text
        or Path(text).is_absolute()
    ):
        return None
    basename = Path(text).name
    if not basename or basename != text:
        return None
    dir_root = target_dir.resolve()
    resolved = (target_dir / basename).resolve()
    if not resolved.is_relative_to(dir_root):
        return None
    return resolved


def _local_reference_candidates(ep_dir: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    ep_root = ep_dir.resolve()
    for sub in ("assets/reference_photos", "assets/reference"):
        ref_dir = ep_dir / sub
        if not ref_dir.is_dir():
            continue
        for manifest_name in ("manifest.json", "sources.json"):
            mpath = ref_dir / manifest_name
            if not mpath.is_file():
                continue
            try:
                raw = json.loads(mpath.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            entries: list[dict[str, Any]] = []
            if isinstance(raw, list):
                entries = [e for e in raw if isinstance(e, dict)]
            elif isinstance(raw, dict):
                if isinstance(raw.get("items"), list):
                    entries = [e for e in raw["items"] if isinstance(e, dict)]
                elif isinstance(raw.get("items"), dict):
                    entries = [v for v in raw["items"].values() if isinstance(v, dict)]
                else:
                    entries = [v for v in raw.values() if isinstance(v, dict)]
            for entry in entries:
                file_ref = entry.get("file") or entry.get("path")
                resolved = _confine_ref_path(file_ref, ref_dir, allowed_prefix=sub)
                if resolved is None or not resolved.is_file():
                    continue
                try:
                    rel = resolved.relative_to(ep_root).as_posix()
                except ValueError:
                    continue
                merged = dict(entry)
                merged["path"] = rel
                merged["_abs_path"] = resolved
                records.append(merged)
    return records


_VI_PHOTO_STOP_PROPER = frozenset({
    "camera", "hinh", "anh", "khung", "nhin", "chi", "dia", "ban", "trong", "khi",
    "neu", "voi", "cua", "cho", "sau", "cach", "vung", "giu", "tai", "quoc",
    "gia", "dau", "tu", "ben", "nay", "vi", "tai sao", "nhat", "nam", "bac",
    "dong", "tay", "shot", "popup", "sfx", "km", "met", "tan", "phan", "tram",
    "giua", "duoi", "tren", "ngoai", "nuoc", "song", "bien", "dao", "de", "rieng",
    "luc", "tuong", "su", "that", "cu", "moi", "nhieu", "hon", "nua",
    "khoanh", "bat", "danh", "hien", "noi", "thu", "so", "tuyen", "duong",
    "theo", "luong", "tau", "bo", "chuyen", "luot", "quet", "phong", "xoay",
    "keo", "day", "vung", "khu", "diem", "vong", "mang", "mat", "long", "cua",
    "nhung", "cac", "mot", "hai", "ba", "bon", "lam", "sau", "bay", "tam", "chin", "muoi",
})

_VI_TO_EN_GEO_TERMS: tuple[tuple[str, str], ...] = (
    (r"\bflorida\s+keys\b|\bseven\s+mile\s+bridge\b|\bcầu\s+vượt\s+biển\b", "Seven Mile Bridge Florida Keys"),
    (r"\bmiami\s+beach\b|\bocean\s+drive\b|\bvịnh\s+miami\b", "Miami Beach skyline"),
    (r"\bcảng\s+miami\b|\bportmiami\b", "PortMiami"),
    (r"\beverglades\b|\bđầm\s+lầy\s+cá\s+sấu\b", "Everglades American alligator"),
    (r"\bđầm\s+lầy\b|\bngập\s+mặn\b", "Everglades wetland"),
    (r"\bcáp\s+quang(?:\s+dưới)?(?:\s+biển)?\b", "submarine communications cable"),
    (r"\btây\s+tạng\b|\bcao\s+nguyên\s+tây\s+tạng\b", "Tibetan Plateau Himalaya"),
    (r"\beverest\b|\bhimalaya\b", "Mount Everest Himalaya"),
    (r"\bkênh\s+đào\s+suez\b|\bsuez\b", "Suez Canal container ship"),
    (r"\brãnh\s+mariana\b|\bchallenger\b", "Mariana Trench"),
    (r"\bpoint\s+nemo\b|\bnghĩa\s+địa\s+tàu\s+vũ\s+trụ\b", "Point Nemo spacecraft"),
    (r"\bkourou\b|\bbệ\s+phóng\b|\btên\s+lửa\s+đẩy\b", "Guiana Space Centre rocket"),
    (r"\bdiomede\b|\beo\s+biển\s+bering\b", "Diomede Islands"),
    (r"\bshinkansen\b|\btokaido\b|\btàu\s+cao\s+tốc\b", "Shinkansen"),
    (r"\bhoàng\s+sa\b|\btrường\s+sa\b|\bbiển\s+đông\b", "South China Sea island"),
    (r"\bkhartoum\b", "Nile River Khartoum"),
    (r"\bsông\s+nile\b", "Nile River"),
    (r"\bđập\s+thủy\s+điện\b", "hydroelectric dam"),
    (r"\bđập\b", "dam"),
    (r"\btrạm\s+vũ\s+trụ\s+quốc\s+tế\b", "International Space Station"),
    (r"\btrạm\s+không\s+gian\b", "space station"),
    (r"\btàu\s+vũ\s+trụ\b", "spacecraft"),
    (r"\btàu\s+(?:hàng\s+)?chở\s+dầu\b", "oil tanker"),
    (r"\btàu\s+(?:hàng|container|vận\s+tải)\b", "container ship"),
    (r"\bvận\s+tải\s+biển\b", "cargo ship"),
    (r"\bhải\s+cảng\b", "seaport"),
    (r"\beo\s+biển\b", "strait"),
    (r"\bkênh\s+đào\b", "canal"),
    (r"\bchâu\s+thổ\b", "river valley"),
    (r"\bdòng\s+sông\b", "river"),
    (r"\bsa\s+mạc\b", "desert"),
    (r"\bnúi\s+lửa\b", "volcano"),
    (r"\bvết\s+nứt\b", "rift valley"),
    (r"\bkiến\s+tạo\b", "tectonic rift"),
    (r"\bhải\s+lưu\b", "ocean current"),
    (r"\bsông\s+băng\b", "glacier"),
    (r"\bbắc\s+cực\b", "Arctic Ocean"),
    (r"\bnam\s+cực\b", "Antarctica"),
    (r"\bbiển\s+đỏ\b", "Red Sea"),
    (r"\bđịa\s+trung\s+hải\b", "Mediterranean Sea"),
    (r"\bthái\s+bình\s+dương\b", "Pacific Ocean"),
    (r"\bđại\s+tây\s+dương\b", "Atlantic Ocean"),
    (r"\bấn\s+độ\s+dương\b", "Indian Ocean"),
    (r"\bcảng\s+biển\b", "container port"),
    (r"\brãnh\b", "trench"),
    (r"\bsông\b", "river"),
    (r"\bhồ\b", "lake"),
    (r"\bđại\s+dương\b", "ocean"),
    (r"\bbờ\s+biển\b", "coastline"),
    (r"\bcách\s+bờ\b", "ocean coastline"),
    (r"\bđảo\b", "island"),
    (r"\bbiển\b", "ocean coast"),
)

_OFF_TOPIC_PHOTO_PATTERNS = (
    "jefa de estado",
    "presidente",
    "presidenta",
    "ministro",
    "ministra",
    "minister",
    "prime minister",
    "secretary",
    "ambassador",
    "governor",
    "senator",
    "diplomat",
    "spokesperson",
    "lanzamiento",
    "ceremonia",
    "inauguracion",
    "conferencia",
    "press conference",
    "briefing",
    "talks about",
    "remarks",
    "podium",
    "statement on",
    "department of state",
    "white house",
    "chile cuida",
    "gobierno de",
    "ministry of",
    "political rally",
    "election",
    "summit",
    "selfie",
    "wedding",
)

_MILITARY_AIRCRAFT_PHOTO_PATTERNS = (
    "f-a-18",
    "f-16",
    "f-15",
    "f-22",
    "f-35",
    "super hornet",
    "fighter jet",
    "warplane",
    "air force",
    "bomber",
)

_MILITARY_SHOT_HINTS = (
    "quan su",
    "khong quan",
    "tiem kich",
    "chien dau",
    "may bay chien dau",
    "military",
    "air force",
    "fighter",
    "warplane",
    "navy",
    "warship",
    "can cu",
)


_ORBITAL_MAP_PHOTO_PATTERNS = (
    "iss0",
    "sts-",
    "wide angle view",
    "modis",
    "landsat",
    "sentinel-",
    "astronaut photograph",
    "satellite image",
    "planet labs",
    "planetlabs",
    "copernicus",
    "earth observatory",
    "orthophoto",
    "satellite view",
    "from space",
)

_SPACE_SHOT_HINTS = (
    "iss",
    "tram vu tru",
    "ve tinh",
    "quy dao",
    "space",
    "orbit",
    "phi hanh gia",
    "tau vu tru",
)


def _photo_title_is_off_topic(title: Any, shot_folded: str) -> bool:
    folded_title = _fold(title)
    if not folded_title:
        return False
    if any(pat in folded_title and pat not in shot_folded for pat in _OFF_TOPIC_PHOTO_PATTERNS):
        return True
    if any(pat in folded_title for pat in _MILITARY_AIRCRAFT_PHOTO_PATTERNS):
        if not any(hint in shot_folded for hint in _MILITARY_SHOT_HINTS):
            return True
    if any(pat in folded_title for pat in _ORBITAL_MAP_PHOTO_PATTERNS):
        if not any(hint in shot_folded for hint in _SPACE_SHOT_HINTS):
            return True
    return False

_COUNTRY_SEARCH_NORMALIZE = {
    "united states of america": "United States",
    "russian federation": "Russia",
}


def _extract_photo_query(
    shot: dict[str, Any], map_layer: dict[str, Any] | None
) -> tuple[str, str, list[str]]:
    """Build clean English-first Wikimedia/Openverse search queries from a Vietnamese shot."""
    shot_id = str(shot.get("id") or "")
    visual = str(shot.get("visual") or "")
    voice = str(shot.get("voice") or "")
    # Exclude Vietnam-specific accidental tokens if any appear in negations ("không ...").
    raw_combined = re.sub(r"không\s+[^.;]+", " ", f"{visual} {voice}", flags=re.IGNORECASE)
    lower_combined = unicodedata.normalize("NFC", raw_combined.casefold())
    folded_combined = _fold(raw_combined)

    # 1) Pure ASCII capitalized proper nouns/acronyms (Point Nemo, Bab el-Mandeb, ISS, Nile...).
    ascii_proper: list[str] = []
    proper_pat = r"(?<!\w)[A-Z][A-Za-z0-9-]*(?:\s+(?:(?:el|al|de|la|van|von)-[A-Z][A-Za-z0-9-]*|[A-Z][A-Za-z0-9-]*)){0,2}(?!\w)"
    for m in re.finditer(proper_pat, raw_combined):
        phrase = m.group(0).strip()
        if any(ord(ch) > 127 for ch in phrase):
            continue
        words = [w for w in phrase.split() if _fold(w) not in _VI_PHOTO_STOP_PROPER and len(w) >= 2]
        if not words:
            continue
        cleaned = " ".join(words)
        if _fold(cleaned) in _VI_PHOTO_STOP_PROPER:
            continue
        if cleaned not in ascii_proper:
            ascii_proper.append(cleaned)

    # 2) Clean English country names from map_layer (active reveal shot first, then text mention).
    country_names: list[str] = []
    mentioned_countries: list[str] = []
    if map_layer and isinstance(map_layer.get("countries"), list):
        for c in map_layer["countries"]:
            if not isinstance(c, dict) or not c.get("name"):
                continue
            cname = str(c["name"]).strip()
            norm_name = _COUNTRY_SEARCH_NORMALIZE.get(cname.casefold(), cname)
            if str(c.get("reveal_shot") or "") == shot_id:
                if norm_name not in country_names:
                    country_names.append(norm_name)
            elif any(
                str(c.get(k) or "").strip()
                and _fold(c.get(k)) in folded_combined
                for k in ("name", "display_name")
            ):
                if norm_name not in mentioned_countries:
                    mentioned_countries.append(norm_name)
    all_countries = list(dict.fromkeys([*country_names, *mentioned_countries]))

    # 3) Map Vietnamese geography/science terms to concrete English nouns.
    geo_terms: list[str] = []
    for vi_pattern, en_val in _VI_TO_EN_GEO_TERMS:
        if re.search(vi_pattern, lower_combined) and en_val not in geo_terms:
            geo_terms.append(en_val)

    # Build primary query + broadened variants (2-3 high-signal English terms each).
    lead_proper = [p for p in ascii_proper if p.casefold() not in {c.casefold() for c in all_countries}]
    primary_parts: list[str] = []
    if lead_proper:
        primary_parts.append(lead_proper[0])
    if geo_terms:
        first_geo = geo_terms[0]
        if not any(first_geo.lower() in p.lower() for p in primary_parts):
            primary_parts.append(first_geo)
    if (
        all_countries
        and not any(all_countries[0].lower() in p.lower() for p in primary_parts)
        and len(" ".join(primary_parts).split()) <= 4
    ):
        primary_parts.append(all_countries[0])
    if not primary_parts:
        primary_parts = [*all_countries[:1], *geo_terms[:2]]

    query = " ".join(primary_parts).strip()
    variants: list[str] = []
    variant_candidates = [
        " ".join([*lead_proper[:1], *geo_terms[:1]]).strip(),
        " ".join([*all_countries[:1], *geo_terms[:1]]).strip(),
        " ".join([*lead_proper[:1], *geo_terms[1:2]]).strip() if len(geo_terms) > 1 else "",
        " ".join([*lead_proper[:1], *all_countries[:1]]).strip(),
        *[g for g in geo_terms[:4] if len(g.split()) >= 2],
        *lead_proper[:2],
    ]
    for cand in variant_candidates:
        if cand and cand.casefold() != query.casefold() and cand not in variants:
            variants.append(cand)

    # Include verified English equivalents in trigger so reference_crawl title_is_relevant
    # recognizes Wikimedia titles for Vietnamese geography copy.
    english_hints = " ".join(dict.fromkeys([*lead_proper[:3], *all_countries[:2], *geo_terms[:3]]))
    trigger = f"{visual} {voice} {english_hints}".strip()
    return query, trigger, variants[:6]


def _classify_photo_asset_role(
    title: Any,
    shot: dict[str, Any],
    map_layer: dict[str, Any] | None,
) -> tuple[str, bool]:
    """Classify whether a photo proves the exact narrated location/subject or is illustrative."""
    title_toks = _tokens(_fold(title))
    if not title_toks:
        return "illustrative_image", True
    shot_id = str((shot or {}).get("id") or "")
    raw_combined = f"{(shot or {}).get('visual') or ''} {(shot or {}).get('voice') or ''}"
    folded_combined = _fold(raw_combined)
    anchor_toks: set[str] = set()
    # Country names explicitly attached to or mentioned in this shot.
    if map_layer and isinstance(map_layer.get("countries"), list):
        for c in map_layer["countries"]:
            if not isinstance(c, dict):
                continue
            cname = str(c.get("name") or "").strip()
            dname = str(c.get("display_name") or "").strip()
            if str(c.get("reveal_shot") or "") == shot_id or (
                cname and _fold(cname) in folded_combined
            ) or (dname and _fold(dname) in folded_combined):
                for tok in _tokens(_fold(cname)):
                    if len(tok) >= 3 and tok not in {"united", "states", "america", "republic", "south", "north"}:
                        anchor_toks.add(tok)
    # Named geographical/proper nouns (Bab el-Mandeb, Suez, Nile, Aden, Easter, ISS, Malacca, Singapore...).
    for m in re.finditer(r"(?<!\w)[A-Z][A-Za-z0-9-]*(?:\s+[A-Z][A-Za-z0-9-]*){0,2}(?!\w)", raw_combined):
        phrase = m.group(0).strip()
        if any(ord(ch) > 127 for ch in phrase):
            continue
        for tok in _tokens(_fold(phrase)):
            if tok not in _VI_PHOTO_STOP_PROPER and len(tok) >= 3:
                anchor_toks.add(tok)
    # Direct geographical waterbody anchors mentioned in Vietnamese prose.
    _geo_anchor_map = (
        ("biển đỏ", {"red", "sea"}),
        ("kênh đào suez", {"suez"}),
        ("sông nile", {"nile"}),
        ("nile trắng", {"white", "nile"}),
        ("nile xanh", {"blue", "nile"}),
        ("malacca", {"malacca"}),
        ("bab el-mandeb", {"mandeb"}),
        ("vịnh aden", {"aden"}),
        ("đảo phục sinh", {"easter", "rapa", "nui"}),
        ("thái bình dương", {"pacific"}),
        ("nam cực", {"antarctica"}),
        ("bắc cực", {"arctic"}),
    )
    low_vi = unicodedata.normalize("NFC", raw_combined.casefold())
    for vi_key, en_toks in _geo_anchor_map:
        if vi_key in low_vi:
            if en_toks <= title_toks:
                return "exact_location_evidence", False
            anchor_toks.update(t for t in en_toks if len(t) >= 4)
    if anchor_toks & title_toks:
        return "exact_location_evidence", False
    return "illustrative_image", True


def _resolve_photo_geolocation(
    meta: dict[str, Any],
    shot: dict[str, Any],
    map_layer: dict[str, Any] | None,
) -> tuple[str, float | None, float | None]:
    """Classify asset geolocation strength without inventing capture coordinates."""
    lon_val = meta.get("capture_lon")
    lat_val = meta.get("capture_lat")
    if lon_val is None or lat_val is None:
        lon_val = meta.get("exif_lon")
        lat_val = meta.get("exif_lat")
    if lon_val is None or lat_val is None:
        lon_val = meta.get("lon")
        lat_val = meta.get("lat")
    if lon_val is not None and lat_val is not None:
        try:
            lon_f = float(lon_val)
            lat_f = float(lat_val)
            if -180.0 <= lon_f <= 180.0 and -90.0 <= lat_f <= 90.0:
                return "EXACT_GEOLOCATED_EVIDENCE", lon_f, lat_f
        except (TypeError, ValueError):
            pass

    title_or_query = meta.get("title") or meta.get("query") or meta.get("caption")
    role, _ = _classify_photo_asset_role(title_or_query, shot or {}, map_layer)
    if role == "exact_location_evidence":
        return "REGIONAL_DOCUMENTARY_EVIDENCE", None, None
    return "GENERAL_ILLUSTRATION", None, None


def _claimed_ref_filenames(manifest_path: Path, cache_dir: Path) -> set[str]:
    if not manifest_path.is_file():
        return set()
    try:
        loaded = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return set()
    items = loaded.get("items") if isinstance(loaded, dict) else None
    if not isinstance(items, dict):
        return set()
    claimed: set[str] = set()
    for key, val in items.items():
        fname = str(val.get("file") or key) if isinstance(val, dict) else str(key)
        if fname and (cache_dir / fname).is_file():
            claimed.add(fname)
    return claimed


def select_reference_photo(
    folder: Path,
    shot: dict[str, Any],
    *,
    map_layer: dict[str, Any] | None = None,
    used_urls: set[str] | None = None,
    allow_network: bool = False,
) -> dict[str, Any] | None:
    """Resolve a license-verified documentary photo (local-first; optional network crawl)."""
    try:
        ep_dir = Path(folder)
        used = used_urls if used_urls is not None else set()
        shot_id = str(shot.get("id") or "")
        raw_text, folded_raw = _shot_text(shot or {})
        shot_toks = _tokens(raw_text)

        # 1) Local staged cache (fast, deterministic, offline-safe).
        best_score = -1.0
        best_local: dict[str, Any] | None = None
        for rec in _local_reference_candidates(ep_dir):
            src_url = str(rec.get("source_url") or rec.get("url") or rec.get("path") or "")
            if src_url and src_url in used:
                continue
            rec_shot = str(rec.get("shot_id") or "")
            if rec_shot and shot_id and rec_shot != shot_id:
                continue
            if _photo_title_is_off_topic(f"{rec.get('title') or ''} {rec.get('author') or ''}", folded_raw):
                continue
            lic = rec.get("license") or rec.get("rights_status")
            if not _commercial_license_ok(lic):
                continue
            dims = _verify_image_file(Path(rec["_abs_path"]), min_width=800, min_height=400)
            if dims is None:
                continue
            score = 0.0
            if shot_id and rec_shot == shot_id:
                score += 20.0
            meta_toks = _tokens(f"{rec.get('caption', '')} {rec.get('title', '')} {rec.get('query', '')}")
            score += len(shot_toks & meta_toks) * 4.0
            if score > best_score:
                best_score = score
                best_local = rec
        if best_local is not None and (best_score >= 8.0 or str(best_local.get("shot_id") or "") == shot_id):
            abs_p = Path(best_local["_abs_path"])
            src_url = str(best_local.get("source_url") or best_local.get("url") or "")
            sha = str(best_local.get("sha256") or "") or _file_sha256(abs_p)
            credit = _sanitize_display_text(
                best_local.get("credit") or best_local.get("author"),
                fallback="Wikimedia Commons",
                max_len=80,
            )
            if used_urls is not None and (src_url or best_local["path"]):
                used_urls.add(src_url or best_local["path"])
            role, needs_label = (
                (str(best_local["asset_role"]), bool(best_local.get("needs_illustrative_label", False)))
                if best_local.get("asset_role")
                else _classify_photo_asset_role(best_local.get("title") or best_local.get("query"), shot or {}, map_layer)
            )
            geo_class, cap_lon, cap_lat = _resolve_photo_geolocation(best_local, shot or {}, map_layer)
            return {
                "path": str(best_local["path"]),
                "caption": _sanitize_display_text(best_local.get("caption") or shot.get("popup"), max_len=64),
                "credit": credit,
                "license": _sanitize_display_text(
                    best_local.get("license") or best_local.get("rights_status"),
                    fallback="CC-BY-SA",
                    max_len=64,
                ),
                "source_url": src_url,
                "author": _sanitize_display_text(best_local.get("author"), fallback=credit, max_len=64),
                "sha256": sha,
                "asset_role": role,
                "needs_illustrative_label": needs_label,
                "geolocation_class": geo_class,
                "capture_lon": cap_lon,
                "capture_lat": cap_lat,
            }

        if not allow_network:
            return None

        # 2) Optional online Wikimedia/Openverse licensed crawl via ai_clip_studio.reference_crawl.
        query, trigger, variants = _extract_photo_query(shot or {}, map_layer)
        if not query:
            return None
        from ai_clip_studio.reference_crawl import fetch_reference
        cache_dir = ep_dir / "assets" / "reference_photos"
        manifest_path = cache_dir / "manifest.json"
        pre_claimed = _claimed_ref_filenames(manifest_path, cache_dir)
        candidate_queries = list(dict.fromkeys(q for q in [query, *variants] if q))
        for cand_q in candidate_queries:
            rec = fetch_reference(
                cand_q, cache_dir, trigger=trigger, query_variants=[],
                min_width=800, timeout=15.0,
            )
            if not rec or not isinstance(rec, dict):
                continue
            img_path = _confine_ref_path(rec.get("file"), cache_dir)
            if img_path is None:
                continue
            if _photo_title_is_off_topic(f"{rec.get('title') or ''} {rec.get('author') or ''}", folded_raw):
                if img_path.name not in pre_claimed:
                    img_path.unlink(missing_ok=True)
                    _prune_orphan_ref_manifest(manifest_path, cache_dir, img_path.name, sync_source=False)
                continue
            dims = _verify_image_file(img_path, min_width=800, min_height=400)
            if dims is None:
                if img_path.name not in pre_claimed:
                    img_path.unlink(missing_ok=True)
                    _prune_orphan_ref_manifest(manifest_path, cache_dir, img_path.name, sync_source=False)
                continue
            if dims[0] < int(dims[1] * 1.15):
                # Documentary map callouts use wide landscape framing (aspect ~0.54);
                # reject vertical sky/mast portraits that crop awkwardly into landscape panels.
                if img_path.name not in pre_claimed:
                    img_path.unlink(missing_ok=True)
                    _prune_orphan_ref_manifest(manifest_path, cache_dir, img_path.name, sync_source=False)
                continue
            if not _commercial_license_ok(rec.get("license")):
                if img_path.name not in pre_claimed:
                    img_path.unlink(missing_ok=True)
                    _prune_orphan_ref_manifest(manifest_path, cache_dir, img_path.name, sync_source=False)
                continue
            src_url = str(rec.get("image_url") or rec.get("source_url") or "")
            if src_url and src_url in used:
                if img_path.name not in pre_claimed:
                    img_path.unlink(missing_ok=True)
                    _prune_orphan_ref_manifest(manifest_path, cache_dir, img_path.name, sync_source=False)
                continue
            filename = img_path.name
            rel = f"assets/reference_photos/{filename}"
            sha = str(rec.get("sha256") or "") or _file_sha256(img_path)
            author = _sanitize_display_text(rec.get("author"), fallback="Wikimedia / Openverse Contributor", max_len=64)
            lic = _sanitize_display_text(rec.get("license"), fallback="CC BY-SA", max_len=64)
            caption = _sanitize_display_text(shot.get("popup") or rec.get("title") or cand_q, fallback=cand_q[:48], max_len=48)
            role, needs_label = _classify_photo_asset_role(rec.get("title"), shot or {}, map_layer)
            geo_class, cap_lon, cap_lat = _resolve_photo_geolocation(rec, shot or {}, map_layer)
            out = {
                "path": rel,
                "caption": caption,
                "title": _sanitize_display_text(rec.get("title"), fallback="", max_len=160),
                "credit": f"{author} ({lic})",
                "license": lic,
                "source_url": src_url,
                "page_url": str(rec.get("page_url") or ""),
                "author": author,
                "sha256": sha,
                "shot_id": shot_id,
                "query": _sanitize_display_text(rec.get("query") or cand_q, fallback=cand_q[:120], max_len=120),
                "width": dims[0],
                "height": dims[1],
                "asset_role": role,
                "needs_illustrative_label": needs_label,
                "geolocation_class": geo_class,
                "capture_lon": cap_lon,
                "capture_lat": cap_lat,
            }
            _update_json_manifest(manifest_path, filename, out)
            _sync_reference_photos_source_json(cache_dir, manifest_path)
            if used_urls is not None and src_url:
                used_urls.add(src_url)
            return {
                "path": out["path"],
                "caption": out["caption"],
                "credit": out["credit"],
                "license": out["license"],
                "source_url": out["source_url"],
                "author": out["author"],
                "sha256": out["sha256"],
                "asset_role": out["asset_role"],
                "needs_illustrative_label": out["needs_illustrative_label"],
                "geolocation_class": out["geolocation_class"],
                "capture_lon": out["capture_lon"],
                "capture_lat": out["capture_lat"],
            }
        _sync_reference_photos_source_json(cache_dir, manifest_path)
        return None
    except Exception:
        return None


def pick_warehouse_sfx_item(
    event_type: str,
    voice: str = "",
    popup: str = "",
    *,
    used_ids: set[str] | None = None,
    non_vocal_only: bool = True,
    root: Path | None = None,
) -> dict[str, Any] | None:
    """Pick a warehouse SFX entry (without copying) matching event_type & tone."""
    try:
        catalog = load_warehouse_catalog(root)
        if not catalog:
            return None
        used = used_ids if used_ids is not None else set()
        ffmpeg_ok = _resolve_ffmpeg_executable() is not None
        candidates = [
            it for it in catalog
            if it.get("media_type") == "sfx"
            and str(it.get("id")) not in used
            and _is_clean_warehouse_sfx(it, non_vocal_only=non_vocal_only, allow_mp3=ffmpeg_ok)
        ]
        if not candidates:
            return None
        preferred_cats = _SFX_EVENT_CATEGORIES.get(str(event_type or ""), ("impact", "reveal", "comedy"))
        folded_text = _fold(f"{voice} {popup}")
        toks = _tokens(folded_text)
        shock_bias = any(kw in folded_text for kw in ("soc", "bat ngo", "khong ngo", "no", "400 km", "ty", "263"))

        def _score(it: dict[str, Any]) -> tuple[float, str]:
            score = 0.0
            cat = str(it.get("category") or "").casefold()
            if cat in preferred_cats:
                score += 8.0 - preferred_cats.index(cat) * 1.5
            ext = Path(str(it.get("relative_path") or "")).suffix.lower()
            title = str(it.get("_folded_title") or "")
            if str(it.get("rights_status")) == "ORIGINAL" and ext == ".wav":
                score += 3.0
            if shock_bias and "vine boom" in title:
                score += 6.0
            score += len(toks & _tokens(f"{title} {it.get('_folded_tags', '')}")) * 2.5
            return (-score, str(it.get("id") or ""))

        candidates.sort(key=_score)
        return candidates[0]
    except Exception:
        return None


def _stage_sfx_to_wav_python(src: Path, dst: Path) -> bool:
    """Convert standard PCM WAV inputs (mono/any sample rate) to 48kHz stereo PCM16 without ffmpeg."""
    try:
        import math
        import numpy as np

        with wave.open(str(src), "rb") as handle:
            n_ch = handle.getnchannels()
            sw = handle.getsampwidth()
            sr = handle.getframerate()
            n_frames = handle.getnframes()
            if n_ch <= 0 or sr <= 0 or n_frames <= 0 or sw not in {1, 2, 4}:
                return False
            raw = handle.readframes(n_frames)
        if sw == 1:
            pcm = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        elif sw == 2:
            pcm = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
        else:
            pcm = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
        pcm = pcm.reshape(-1, n_ch)
        if n_ch == 1:
            pcm = np.repeat(pcm, 2, axis=1)
        elif n_ch > 2:
            pcm = pcm[:, :2]
        if sr != SAMPLE_RATE:
            from scipy import signal

            g = math.gcd(SAMPLE_RATE, sr)
            pcm = signal.resample_poly(pcm, SAMPLE_RATE // g, sr // g, axis=0)
        out_i16 = np.clip(np.round(pcm * 32767.0), -32768, 32767).astype("<i2")
        with wave.open(str(dst), "wb") as out_h:
            out_h.setnchannels(2)
            out_h.setsampwidth(2)
            out_h.setframerate(SAMPLE_RATE)
            out_h.writeframes(out_i16.tobytes())
        return dst.is_file() and dst.stat().st_size > 44
    except Exception:
        return False


def _stage_sfx_to_wav(src: Path, dst: Path) -> bool:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() == ".wav":
        try:
            with wave.open(str(src), "rb") as handle:
                if (handle.getnchannels() == 2 and handle.getsampwidth() == 2
                        and handle.getframerate() == SAMPLE_RATE and handle.getnframes() > 0):
                    shutil.copy2(src, dst)
                    return True
        except Exception:
            pass
        if _stage_sfx_to_wav_python(src, dst):
            return True
    ffmpeg_bin = _resolve_ffmpeg_executable()
    if not ffmpeg_bin:
        return False
    res = subprocess.run(
        [
            ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(src),
            "-ar", str(SAMPLE_RATE), "-ac", "2", "-sample_fmt", "s16",
            str(dst),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    return res.returncode == 0 and dst.is_file() and dst.stat().st_size > 44


def resolve_warehouse_sfx_to_episode(cue: str, folder: Path,
                                     root: Path | None = None) -> Path | None:
    """Resolve cue ``wh_<id>``, ``meme_<id>``, or ``sfx_<id>`` into ``folder/audio/sfx/<cue>.wav``."""
    raw_cue = _sanitize_asset_slug(cue)
    if not raw_cue or not raw_cue.startswith(("wh_", "meme_", "sfx_")):
        return None
    item_id = raw_cue[3:] if raw_cue.startswith("wh_") else raw_cue
    catalog = load_warehouse_catalog(root)
    match = next(
        (it for it in catalog if it.get("media_type") == "sfx" and str(it.get("id")) == item_id),
        None,
    )
    if match is None:
        return None
    sfx_dir = Path(folder) / "audio" / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    dst = _confine_ref_path(f"{raw_cue}.wav", sfx_dir)
    if dst is None:
        return None
    if _stage_sfx_to_wav(Path(match["abs_path"]), dst):
        return dst
    return None


def select_meme_sfx(
    folder: Path,
    shot: dict[str, Any],
    *,
    used_ids: set[str] | None = None,
    event_type: str = "meme_reveal",
    non_vocal_only: bool = True,
    root: Path | None = None,
) -> dict[str, Any] | None:
    """Select a clean warehouse audio meme/accent and convert to 48kHz stereo WAV."""
    try:
        item = pick_warehouse_sfx_item(
            event_type,
            voice=str((shot or {}).get("voice") or ""),
            popup=str((shot or {}).get("popup") or ""),
            used_ids=used_ids,
            non_vocal_only=non_vocal_only,
            root=root,
        )
        if item is None:
            return None
        item_id = _sanitize_asset_slug(item.get("id"))
        if item_id is None:
            return None
        cue = f"wh_{item_id}"
        sfx_dir = Path(folder) / "audio" / "sfx"
        sfx_dir.mkdir(parents=True, exist_ok=True)
        dst = _confine_ref_path(f"{cue}.wav", sfx_dir)
        if dst is None:
            return None
        if not _stage_sfx_to_wav(Path(item["abs_path"]), dst):
            return None
        if used_ids is not None:
            used_ids.add(item_id)
        return {
            "id": item_id,
            "cue": cue,
            "path": f"audio/sfx/{dst.name}",
            "gain_db": -2.5,
            "rights_status": str(item.get("rights_status") or "CLEARED"),
        }
    except Exception:
        return None
