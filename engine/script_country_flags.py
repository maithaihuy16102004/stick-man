"""Resolve scripted countries and named route endpoints to sourced flags.

Only explicit country names with matching Natural Earth geometry can introduce
a territory layer.  Route endpoints are checked against that geometry, so an
unrelated place name cannot silently turn into a national flag.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import unicodedata
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any

from .geographic_integrity import _point_in_polygon


FLAG_ICONS_COMMIT = "4612960fd030e9e37648ec0f0cd19a663e27831e"
FLAG_ICONS_ROOT = f"https://raw.githubusercontent.com/lipis/flag-icons/{FLAG_ICONS_COMMIT}"
RASTERIZER = Path(__file__).resolve().parents[1] / "scripts" / "rasterize_flag.mjs"
LOCAL_FLAGS = Path(__file__).resolve().parents[1] / "assets" / "vendor" / "flag-icons"
# Editorial Vietnamese short names, resolved only when the sourced endpoint
# also lies inside that country's Natural Earth polygon.
COUNTRY_ALIASES_VI = {"mỹ": "USA", "anh": "GBR", "ả rập xê út": "SAU", "úc": "AUS"}


@lru_cache(maxsize=1)
def _local_flag_hashes() -> dict[str, str]:
    catalog = LOCAL_FLAGS / "catalog.json"
    if not catalog.is_file():
        return {}
    data = json.loads(catalog.read_text(encoding="utf-8"))
    return {item["path"]: item["sha256"] for item in data.get("items", [])}


def _iso2(properties: dict[str, Any]) -> str:
    # Natural Earth marks a few otherwise ordinary countries as ISO_A2=-99
    # because of its disputed/exception handling.  Its EH field carries the
    # corresponding ISO code, so use that before declaring the flag missing.
    for key in ("ISO_A2", "ISO_A2_EH"):
        value = str(properties.get(key) or "").strip().lower()
        if len(value) == 2 and value.isalpha():
            return value
    return ""


def _words(value: str) -> str:
    value = unicodedata.normalize("NFC", value).casefold()
    return re.sub(r"[^\w]+", " ", value, flags=re.UNICODE).strip()


def _named_country(feature: dict[str, Any], label: str) -> bool:
    name = _words(label)
    props = feature.get("properties") or {}
    if COUNTRY_ALIASES_VI.get(name) == str(props.get("ADM0_A3") or ""):
        return True
    return bool(name) and name in {
        _words(str(props.get(key) or ""))
        for key in ("NAME_VI", "ADMIN", "NAME", "NAME_LONG")
    }


def _contains_point(feature: dict[str, Any], point: list[Any]) -> bool:
    if len(point) < 2:
        return False
    location = float(point[0]), float(point[1])
    geometry = feature.get("geometry") or {}
    coordinates = geometry.get("coordinates") or []
    if geometry.get("type") == "Polygon":
        return _point_in_polygon(location, coordinates)
    if geometry.get("type") == "MultiPolygon":
        return any(_point_in_polygon(location, polygon) for polygon in coordinates)
    return False


def _atomic_write_bytes(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.{os.urandom(4).hex()}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _download(url: str, target: Path) -> None:
    if target.is_file() and target.stat().st_size >= 30:
        return
    # Episode files use ISO A3 names; the source URL carries the ISO A2 key.
    source = LOCAL_FLAGS / "flags" / "4x3" / url.rsplit("/", 1)[-1]
    if source.is_file():
        relative = source.relative_to(LOCAL_FLAGS).as_posix()
        expected = _local_flag_hashes().get(relative)
        raw = source.read_bytes()
        if not expected or hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f"local flag catalog integrity failed: {source}")
        _atomic_write_bytes(target, raw)
        return
    if not url.startswith("https://"):
        raise ValueError(f"unsupported flag URL scheme: {url}")
    max_svg_bytes = 400_000
    request = urllib.request.Request(url, headers={"User-Agent": "VEBAY/1.0"})
    with urllib.request.urlopen(request, timeout=25) as response:
        data = response.read(max_svg_bytes + 1)
    if len(data) > max_svg_bytes:
        raise ValueError(f"flag SVG exceeds {max_svg_bytes} bytes: {url}")
    if len(data) < 30 or b"<svg" not in data[:1000]:
        raise ValueError(f"flag source is not SVG: {url}")
    _atomic_write_bytes(target, data)


def _license_notice(folder: Path) -> None:
    target = folder / "assets" / "flags" / "LICENSE.flag-icons.txt"
    if target.is_file() and target.stat().st_size > 0:
        return
    local_license = LOCAL_FLAGS / "LICENSE"
    if local_license.is_file():
        _atomic_write_bytes(target, local_license.read_bytes())
        return
    url = f"{FLAG_ICONS_ROOT}/LICENSE"
    if not url.startswith("https://"):
        raise ValueError(f"unsupported flag license URL scheme: {url}")
    max_license_bytes = 20_000
    request = urllib.request.Request(url, headers={"User-Agent": "VEBAY/1.0"})
    with urllib.request.urlopen(request, timeout=25) as response:
        data = response.read(max_license_bytes + 1)
    if len(data) > max_license_bytes:
        raise ValueError(f"flag license exceeds {max_license_bytes} bytes: {url}")
    if b"The MIT License" not in data:
        raise ValueError(f"flag license source invalid: {url}")
    _atomic_write_bytes(target, data)


def _resolve_node_executable() -> str:
    """Resolve node executable across explicit env, PATH, user home WinGet, and Windows user profiles."""
    explicit = os.environ.get("VEBAY_NODE_BIN", "").strip()
    if explicit:
        try:
            if Path(explicit).is_file():
                return explicit
        except OSError:
            pass
    found = shutil.which("node") or shutil.which("node.exe")
    if found:
        return found

    candidate_locals: list[Path] = [Path.home() / "AppData" / "Local"]
    if os.environ.get("LOCALAPPDATA"):
        candidate_locals.append(Path(os.environ["LOCALAPPDATA"]))
    for local_app in candidate_locals:
        winget_root = local_app / "Microsoft" / "WinGet" / "Packages"
        try:
            if winget_root.is_dir():
                for pat in ("OpenJS.NodeJS*/node-*/node.exe", "OpenJS.NodeJS*/**/node.exe"):
                    matches = sorted(winget_root.glob(pat))
                    if matches:
                        return str(matches[-1])
        except OSError:
            pass

    for direct in (
        Path("C:/Program Files/nodejs/node.exe"),
        Path("C:/Program Files (x86)/nodejs/node.exe"),
    ):
        try:
            if direct.is_file():
                return str(direct)
        except OSError:
            continue

    users_root = Path("C:/Users")
    try:
        if users_root.is_dir():
            for user_dir in sorted(users_root.iterdir()):
                local_app = user_dir / "AppData" / "Local"
                winget_root = local_app / "Microsoft" / "WinGet" / "Packages"
                try:
                    if winget_root.is_dir():
                        for pat in ("OpenJS.NodeJS*/node-*/node.exe", "OpenJS.NodeJS*/**/node.exe"):
                            matches = sorted(winget_root.glob(pat))
                            if matches:
                                return str(matches[-1])
                    winget_link = local_app / "Microsoft" / "WinGet" / "Links" / "node.exe"
                    if winget_link.is_file():
                        return str(winget_link)
                except OSError:
                    continue
    except OSError:
        pass
    return "node"


def _rasterize(svg: Path) -> Path:
    png = svg.with_suffix(".png")
    if not png.is_file() or png.stat().st_size <= 64 or png.stat().st_mtime < svg.stat().st_mtime:
        node_bin = _resolve_node_executable()
        result = subprocess.run([node_bin, str(RASTERIZER), str(svg), str(png)],
                                capture_output=True, text=True, timeout=30)
        if result.returncode or not png.is_file() or png.stat().st_size <= 64:
            raise RuntimeError(f"flag SVG rasterization failed: {svg}: {result.stderr[-500:]}")
    return png


def _feature_label_point(feature: dict[str, Any]) -> tuple[float, float] | None:
    """Return an interior coordinate verified inside the country polygon."""
    props = feature.get("properties") or {}
    lx, ly = props.get("LABEL_X"), props.get("LABEL_Y")
    if (isinstance(lx, (int, float)) and isinstance(ly, (int, float))
            and -180.0 <= float(lx) <= 180.0 and -90.0 <= float(ly) <= 90.0
            and _contains_point(feature, [float(lx), float(ly)])):
        return float(lx), float(ly)
    geom = feature.get("geometry") or {}
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    rings: list[list[list[float]]] = []
    if gtype == "Polygon" and coords:
        rings = [coords[0]]
    elif gtype == "MultiPolygon":
        rings = [poly[0] for poly in coords if poly and poly[0]]
    if not rings:
        return None
    best = max(rings, key=len)
    cx = sum(float(pt[0]) for pt in best) / len(best)
    cy = sum(float(pt[1]) for pt in best) / len(best)
    if _contains_point(feature, [cx, cy]):
        return cx, cy
    ys = [float(pt[1]) for pt in best]
    min_y, max_y = min(ys), max(ys)
    best_span = -1.0
    best_pt: tuple[float, float] | None = None
    for frac in (0.5, 0.38, 0.62, 0.25, 0.75):
        y = min_y + (max_y - min_y) * frac
        xs: list[float] = []
        for a, b in zip(best, best[1:] + best[:1]):
            y1, y2 = float(a[1]), float(b[1])
            if (y1 <= y < y2) or (y2 <= y < y1):
                x1, x2 = float(a[0]), float(b[0])
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            span = xs[k + 1] - xs[k]
            mid_x = (xs[k] + xs[k + 1]) * 0.5
            if span > best_span and _contains_point(feature, [mid_x, y]):
                best_span = span
                best_pt = (mid_x, y)
    return best_pt or (cx, cy)


def _build_country_alias_map(
    features: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], int]:
    """Index valid country aliases once so compound names consume inner substrings."""
    alias_map: dict[str, dict[str, Any]] = {}
    max_words = 1
    iso3_to_feature: dict[str, dict[str, Any]] = {}
    for feature in features:
        props = feature.get("properties") or {}
        iso3 = str(props.get("ADM0_A3") or "").upper()
        if len(iso3) != 3 or not _iso2(props):
            continue
        iso3_to_feature[iso3] = feature
        for key in ("NAME_VI", "ADMIN", "NAME", "NAME_LONG"):
            alias = _words(str(props.get(key) or ""))
            if len(alias) < 2:
                continue
            words_len = len(alias.split())
            max_words = max(max_words, words_len)
            prev = alias_map.get(alias)
            if prev is None or words_len > prev["word_len"]:
                alias_map[alias] = {
                    "iso3": iso3,
                    "alias_len": len(alias),
                    "word_len": words_len,
                    "feature": feature,
                }
    for vi_name, vi_iso3 in COUNTRY_ALIASES_VI.items():
        feat = iso3_to_feature.get(vi_iso3)
        if feat is None:
            continue
        alias = _words(vi_name)
        if len(alias) < 2:
            continue
        words_len = len(alias.split())
        max_words = max(max_words, words_len)
        alias_map.setdefault(
            alias,
            {"iso3": vi_iso3, "alias_len": len(alias), "word_len": words_len, "feature": feat},
        )
    return alias_map, max_words


def is_subnational_country_collocation(
    tokens: list[str],
    start: int,
    end: int,
    iso3: str,
    full_tokens: list[str] | None = None,
) -> bool:
    """Return True when an apparent country token belongs to a sub-national US/city toponym."""
    prev_tok = tokens[start - 1] if start > 0 else ""
    next_tok = tokens[end] if end < len(tokens) else ""
    next_two = " ".join(tokens[end : min(len(tokens), end + 2)])
    ctx = set(full_tokens or tokens)
    us_ctx = bool(ctx & {"florida", "miami", "hoa", "kỳ", "mỹ", "usa", "california", "texas", "atlanta"})
    if iso3 == "PAN" and next_tok in {"city", "beach", "canal_zone"}:
        # "Panama City" / "Panama City Beach" in Florida is US geography, not country Panama.
        return True
    if iso3 == "PAN" and ("panama city" in " ".join(tokens[max(0, start) : min(len(tokens), end + 2)])):
        return True
    if iso3 == "MEX" and (prev_tok == "new" or next_tok == "beach"):
        return True
    if iso3 == "GEO" and us_ctx and "tbilisi" not in ctx and "caucasus" not in ctx:
        return True
    if iso3 == "JEY" and prev_tok == "new":
        return True
    if iso3 == "GBR" and prev_tok == "new" and next_two.startswith("england"):
        return True
    return False


def _match_country_aliases(
    text: str,
    alias_map: dict[str, dict[str, Any]],
    max_words: int,
    *,
    full_text: str = "",
) -> list[dict[str, Any]]:
    """Greedy non-overlapping token matcher prioritizing longest country spans."""
    tokens = _words(text).split()
    if not tokens:
        return []
    full_tokens = _words(full_text).split() if full_text else tokens
    found: dict[str, dict[str, Any]] = {}
    total = len(tokens)
    start = 0
    while start < total:
        upper = min(total, start + max_words)
        matched_end = 0
        for end in range(upper, start, -1):
            hit = alias_map.get(" ".join(tokens[start:end]))
            if hit:
                iso3 = hit["iso3"]
                if is_subnational_country_collocation(tokens, start, end, iso3, full_tokens):
                    continue
                prev = found.get(iso3)
                if prev is None or hit["alias_len"] > prev["alias_len"]:
                    found[iso3] = dict(hit)
                matched_end = end
                break
        start = matched_end if matched_end else start + 1
    return list(found.values())


def apply_script_country_flags(folder: Path, layer: dict[str, Any],
                               shots: list[dict[str, Any]]) -> dict[str, Any]:
    source = folder / str(layer["boundary_dataset"])
    features = json.loads(source.read_text(encoding="utf-8"))["features"]
    alias_map, alias_max_words = _build_country_alias_map(features)
    countries = list(layer.get("countries") or [])
    existing = {str(item.get("iso_a3", "")).upper() for item in countries}
    manifest = folder / "assets" / "flags" / "manifest.json"
    previous_sources = (json.loads(manifest.read_text(encoding="utf-8"))
                        .get("items", []) if manifest.is_file() else [])
    sources = {str(item.get("country", "")): item for item in previous_sources}

    def add_country(feature: dict[str, Any], shot_id: str,
                    reveal_start: float, reveal_end: float,
                    *, explicit_flag_mask: bool = False) -> None:
        props = feature["properties"]
        iso3 = str(props["ADM0_A3"]).upper()
        if iso3 in existing:
            return
        iso2 = _iso2(props)
        if not iso2:
            raise ValueError(f"country {iso3} has no verified flag ISO code")
        flag_url = f"{FLAG_ICONS_ROOT}/flags/4x3/{iso2}.svg"
        relative = f"assets/flags/{iso3}.svg"
        target = folder / relative
        _download(flag_url, target)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        png = _rasterize(target)
        display_name = str(props.get("NAME_VI") or props.get("NAME") or props["ADMIN"]).strip()
        label_pt = _feature_label_point(feature)
        entry = {
            "name": props["ADMIN"], "display_name": display_name,
            "iso_a3": iso3, "iso_a2": iso2.upper(),
            "boundary_source": layer["boundary_dataset"],
            "border_color": [255, 203, 69], "border_alpha": 225,
            "border_width": 2.4, "border_hold_glow": .38,
            "color": [53, 184, 229], "alpha": 36,
            "reveal_shot": shot_id, "reveal_start": reveal_start,
            "reveal_end": reveal_end, "persist_after_reveal": True,
            "show_round_flag_badge": True,
            "show_polygon_flag_texture": True,
            "flag_path": png.relative_to(folder).as_posix(),
            "flag_sha256": hashlib.sha256(png.read_bytes()).hexdigest(),
            "flag_source_url": flag_url, "flag_license": "MIT (flag-icons)",
            "explicit_flag_mask": bool(explicit_flag_mask),
            "flag_render_mode": "territory_texture",
            "flag_territory_alpha": .62 if explicit_flag_mask else .52,
        }
        if label_pt:
            entry["label_lon"], entry["label_lat"] = round(label_pt[0], 6), round(label_pt[1], 6)
        countries.append(entry)
        sources[iso3] = {"country": iso3, "path": relative, "url": flag_url,
                         "sha256": digest, "license": "MIT (flag-icons)",
                         "raster_path": png.relative_to(folder).as_posix(),
                         "raster_sha256": hashlib.sha256(png.read_bytes()).hexdigest(),
                         "boundary_source": layer["boundary_dataset"]}
        existing.add(iso3)
    # Authored map_data already owns the exact country geometry and reveal
    # timing.  Enrich it with a flag; never replace its styling or provenance.
    for item in countries:
        iso3 = str(item.get("iso_a3") or "").upper()
        if len(iso3) != 3 and (item.get("name") or item.get("display_name")):
            named_feat = next(
                (feature for feature in features if _named_country(feature, str(item.get("name") or item.get("display_name") or ""))),
                None,
            )
            if named_feat is not None:
                cand_iso = str((named_feat.get("properties") or {}).get("ADM0_A3") or "").upper()
                if len(cand_iso) == 3:
                    iso3 = cand_iso
                    item["iso_a3"] = iso3
        if len(iso3) == 3:
            feat = next((feature for feature in features
                         if str((feature.get("properties") or {}).get("ADM0_A3")).upper() == iso3), None)
            if feat is not None:
                props = feat.get("properties") or {}
                if not item.get("display_name"):
                    item["display_name"] = str(props.get("NAME_VI") or props.get("NAME") or props.get("ADMIN") or "").strip()
                has_valid_label = (
                    item.get("label_lon") is not None
                    and item.get("label_lat") is not None
                    and _contains_point(feat, [float(item["label_lon"]), float(item["label_lat"])])
                )
                if not has_valid_label:
                    label_pt = _feature_label_point(feat)
                    if label_pt:
                        item["label_lon"] = round(label_pt[0], 6)
                        item["label_lat"] = round(label_pt[1], 6)
        if (item.get("flag_path") and (folder / str(item["flag_path"])).is_file()) or len(iso3) != 3:
            continue
        feature = next((feature for feature in features
                        if str((feature.get("properties") or {}).get("ADM0_A3")) == iso3), None)
        if feature is None:
            raise ValueError(f"authored country {iso3} missing from boundary dataset")
        iso2 = _iso2(feature["properties"])
        if not iso2:
            raise ValueError(f"country {iso3} has no verified flag ISO code")
        flag_url = f"{FLAG_ICONS_ROOT}/flags/4x3/{iso2}.svg"
        relative = f"assets/flags/{iso3}.svg"
        target = folder / relative
        _download(flag_url, target)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        png = _rasterize(target)
        props = feature["properties"] if isinstance(feature.get("properties"), dict) else {}
        item.update({"flag_path": png.relative_to(folder).as_posix(),
                     "flag_sha256": hashlib.sha256(png.read_bytes()).hexdigest(),
                     "flag_source_url": flag_url, "flag_license": "MIT (flag-icons)",
                     "show_round_flag_badge": bool(item.get("show_round_flag_badge", True)),
                     "show_polygon_flag_texture": bool(item.get("show_polygon_flag_texture", True)),
                     "flag_render_mode": str(item.get("flag_render_mode") or "territory_texture"),
                     "flag_territory_alpha": float(item.get("flag_territory_alpha", .52)),
                     "persist_after_reveal": bool(item.get("persist_after_reveal", True)),
                     "display_name": str(item.get("display_name") or props.get("NAME_VI") or props.get("NAME") or props.get("ADMIN") or "").strip()})
        sources[iso3] = {"country": iso3, "path": relative, "url": flag_url,
                         "sha256": digest, "license": "MIT (flag-icons)",
                         "raster_path": png.relative_to(folder).as_posix(),
                         "raster_sha256": hashlib.sha256(png.read_bytes()).hexdigest(),
                         "boundary_source": layer["boundary_dataset"]}
    for shot in shots:
        visual = str(shot.get("visual", ""))
        voice = str(shot.get("voice", ""))
        has_border_trace = "border_trace" in str(shot.get("motion_rule", "")).lower()
        # Give the visual instruction priority.  A negated instruction such
        # as "không hiển thị Việt Nam" must never activate a country.
        positive_clauses: list[str] = []
        negated_clauses: list[str] = []
        for match in re.finditer(
            r"(không\s+)(?:vẽ|tô|gắn|đặt|nổi\s+bật|hiện|hiển\s+thị|khoanh)\s+(?:(?:huy\s+hiệu\s+)?(?:lá\s+)?(?:cờ(?:\s+tròn)?|quốc\s+kỳ|viền|lãnh\s+thổ|quốc\s+gia|nước)\b)?([^.;]{0,100})"
            r"|(?:(?:vẽ|tô|gắn|đặt|nổi\s+bật|hiện|hiển\s+thị|khoanh)\s+)?(?:(?:huy\s+hiệu\s+)?(?:lá\s+)?(?:cờ(?:\s+tròn)?(?:\s+quốc\s+gia)?|quốc\s+kỳ)|(?:vẽ|tô|gắn|đặt|hiện|hiển\s+thị|khoanh)\s+(?:viền|lãnh\s+thổ|quốc\s+gia|nước))\b([^.;]{0,100})",
            visual,
            re.IGNORECASE,
        ):
            if match.group(1):
                negated_clauses.append(match.group(2))
            else:
                positive_clauses.append(match.group(3))
        directed = _words(" ".join(positive_clauses))
        negated = _words(" ".join(negated_clauses))
        if not has_border_trace and not directed:
            continue
        full_shot_ctx = f"{visual} {voice}"
        negated_isos = (
            {hit["iso3"] for hit in _match_country_aliases(negated, alias_map, alias_max_words, full_text=full_shot_ctx)}
            if negated else set()
        )
        candidates: list[tuple[int, int, dict[str, Any]]] = []
        if directed:
            for hit in _match_country_aliases(directed, alias_map, alias_max_words, full_text=full_shot_ctx):
                if hit["iso3"] not in existing and hit["iso3"] not in negated_isos:
                    candidates.append((2, hit["alias_len"], hit["feature"]))
        elif has_border_trace:
            for hit in _match_country_aliases(voice, alias_map, alias_max_words, full_text=full_shot_ctx):
                if hit["iso3"] not in existing and hit["iso3"] not in negated_isos:
                    candidates.append((1, hit["alias_len"], hit["feature"]))
        if not candidates:
            continue
        # One unambiguous visual instruction gets one border reveal; multiple
        # countries require explicit entries in map_data.json.
        candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        if len(candidates) > 1 and candidates[0][:2] == candidates[1][:2]:
            raise ValueError(f"ambiguous border_trace country in {shot['id']}; add countries to map_data.json")
        wants_flag_mask = bool(re.search(r"(?:phủ\s+cờ|tô\s+quốc\s+kỳ|toàn\s+bộ\s+cờ)", visual, re.I))
        add_country(candidates[0][2], shot["id"], .12, .54, explicit_flag_mask=wants_flag_mask)
    shot_ids = {str(shot["id"]) for shot in shots}
    # Recompute illustrative auto-connectors cleanly while keeping authored routes untouched.
    authored_routes = [
        route for route in (layer.get("routes") or [])
        if not (str(route.get("type") or "") == "connector"
                and str(route.get("id") or "").startswith("connector_"))
    ]
    # A named geographic route can explicitly compare countries without a
    # border_trace token.  Match both its text and its sourced endpoint point;
    # then reveal the destination only when its narrative shot begins.
    for route in authored_routes:
        shot_id = str(route.get("reveal_shot") or "")
        points = route.get("points") or []
        if shot_id not in shot_ids or len(points) < 2:
            continue
        for label, point in ((route.get("start_label"), points[0]),
                             (route.get("end_label"), points[-1])):
            if not label:
                continue
            named = [feature for feature in features
                     if _named_country(feature, str(label))]
            matches = [feature for feature in named if _contains_point(feature, point)]
            if named and not matches:
                raise ValueError(
                    f"GEOGRAPHIC_INTEGRITY_FAILED: route endpoint {label!r} in {shot_id} "
                    "falls outside the named country polygon")
            if len(matches) == 1:
                add_country(matches[0], shot_id, .10, .43)
            elif len(matches) > 1:
                raise ValueError(f"ambiguous sourced route endpoint {label!r} in {shot_id}")

    # System-wide honest illustrative connector: when sourced countries span multiple shots
    # with corridor/comparison narration and no authored routes exist, connect Natural Earth centroids.
    if not authored_routes and len(countries) >= 2:
        shot_order = {str(s["id"]): idx for idx, s in enumerate(shots)}
        shot_text = {
            str(s["id"]): f"{s.get('voice', '')} {s.get('visual', '')}".casefold()
            for s in shots
        }
        corridor_pat = re.compile(
            r"\b(?:đi tiếp|hàng hải|tàu|bay|nối|kết nối|eo biển|tuyến|hành lang|chảy|qua|từ|đến|giữa|so sánh|cách)\b",
            re.I,
        )
        ordered_countries = sorted(
            [c for c in countries if str(c.get("reveal_shot") or "") in shot_order],
            key=lambda c: shot_order[str(c["reveal_shot"])],
        )
        generated_routes: list[dict[str, Any]] = []
        for prev_c, curr_c in zip(ordered_countries, ordered_countries[1:]):
            curr_shot = str(curr_c.get("reveal_shot") or "")
            if prev_c.get("reveal_shot") == curr_shot:
                continue
            if not corridor_pat.search(shot_text.get(curr_shot, "")):
                continue
            p_lon, p_lat = prev_c.get("label_lon"), prev_c.get("label_lat")
            c_lon, c_lat = curr_c.get("label_lon"), curr_c.get("label_lat")
            if None in (p_lon, p_lat, c_lon, c_lat):
                continue
            if abs(float(p_lon) - float(c_lon)) + abs(float(p_lat) - float(c_lat)) <= 0.5:
                continue
            prev_iso = str(prev_c.get("iso_a3") or "SRC").lower()
            curr_iso = str(curr_c.get("iso_a3") or "DST").lower()
            generated_routes.append({
                "id": f"connector_{prev_iso}_{curr_iso}",
                "type": "connector",
                "fact_status": "illustrative",
                "schematic": True,
                "disclosure_label": "TUYẾN MINH HỌA",
                "disclosure_top": "42.5%",
                "disclosure_right": "10%",
                "smooth": True,
                "arc_curve": 0.16,
                "flow_pulses": 3,
                "marker_kind": "arrowhead",
                "start_label": str(prev_c.get("display_name") or prev_c.get("name") or ""),
                "end_label": str(curr_c.get("display_name") or curr_c.get("name") or ""),
                "points": [[round(float(p_lon), 4), round(float(p_lat), 4)],
                           [round(float(c_lon), 4), round(float(c_lat), 4)]],
                "reveal_shot": curr_shot,
                "visible_shots": [curr_shot],
                "reveal_start": 0.08,
                "reveal_end": 0.78,
                "color": [255, 214, 74, 255],
                "width": 6.5,
            })
        if generated_routes:
            layer["routes"] = generated_routes

    layer["countries"] = countries

    from .geographic_integrity import ensure_vietnam_sovereignty_overlays

    ensure_vietnam_sovereignty_overlays({"scene": {"map_layer": layer}, "shots": shots})

    if sources:
        _license_notice(folder)
        _atomic_write_bytes(
            manifest,
            json.dumps(
                {"schema": "vebay.flags.v1",
                 "license_source": f"{FLAG_ICONS_ROOT}/LICENSE",
                 "items": list(sources.values())},
                ensure_ascii=False,
                indent=2,
            ).encode("utf-8"),
        )
    return layer
