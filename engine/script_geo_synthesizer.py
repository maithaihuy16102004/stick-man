"""Data-driven sub-national place resolver, sovereignty enforcer, and multi-sector camera synthesizer.

Resolves geographic places named in authored SCRIPT.MD into verified WGS84
coordinates, guarantees Vietnam sovereignty overlays (Hoang Sa / Truong Sa),
suppresses accidental flags on international ocean topics, and synthesizes
non-overlapping multi-sector shot_editorial poses so raw scripts compile with
zero camera replay.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import unicodedata
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text or "").casefold()).strip()


def _strip_east_asia_sea_collocation(text: str) -> str:
    """Prevent regional terms like 'Đông Á' / 'biển Đông Bắc' from matching 'Biển Đông'."""
    return re.sub(r"biển\s+đông\s+(?:á|nam\s+á|bắc|trung\s+hoa)\b", "vùng biển phía đông", text)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=1)
def load_place_gazetteer() -> tuple[dict[str, Any], ...]:
    """Load verified WGS84 sub-national place gazetteer with SHA-256 check."""
    places_dir = ROOT / "library" / "maps" / "places"
    gaz_path = places_dir / "place_gazetteer.json"
    src_path = places_dir / "source.json"
    if not gaz_path.is_file() or not src_path.is_file():
        return ()
    src_meta = json.loads(src_path.read_text(encoding="utf-8"))
    rec = next(
        (f for f in (src_meta.get("files") or []) if isinstance(f, dict) and f.get("path") == gaz_path.name),
        None,
    )
    if not rec or not rec.get("sha256"):
        raise ValueError(f"PLACE_GAZETTEER_PROVENANCE_INVALID: missing sha256 in {src_path}")
    raw = gaz_path.read_bytes()
    actual_sha = _sha256_bytes(raw).lower()
    if actual_sha != str(rec["sha256"]).lower():
        raise ValueError(f"PLACE_GAZETTEER_CHECKSUM_MISMATCH: {actual_sha} != {rec['sha256']}")
    doc = json.loads(raw.decode("utf-8"))
    places: list[dict[str, Any]] = []
    for row in doc.get("places") or []:
        if not isinstance(row, dict):
            continue
        kws = tuple(sorted({_norm(str(k)) for k in (row.get("keywords") or []) if _norm(str(k))}, key=len, reverse=True))
        if not kws or "lon" not in row or "lat" not in row:
            continue
        places.append({
            "id": str(row.get("id") or kws[0]),
            "label": str(row.get("label") or kws[0]),
            "lon": float(row["lon"]),
            "lat": float(row["lat"]),
            "kind": str(row.get("kind") or "place"),
            "range_m": float(row.get("range_m") or 1_200_000.0),
            "keywords": kws,
        })
    return tuple(places)


def match_places_in_text(text: str, *, limit: int = 4) -> list[dict[str, Any]]:
    """Return ordered verified gazetteer matches found in text without overlapping spans."""
    normed = _strip_east_asia_sea_collocation(_norm(text))
    if not normed:
        return []
    hits: list[tuple[int, int, dict[str, Any]]] = []
    for entry in load_place_gazetteer():
        best_pos: int | None = None
        best_len = 0
        for kw in entry["keywords"]:
            m = re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", normed, flags=re.UNICODE)
            if m and (best_pos is None or len(kw) > best_len):
                best_pos = m.start()
                best_len = len(kw)
        if best_pos is not None:
            hits.append((best_pos, -best_len, entry))
    hits.sort(key=lambda item: (item[0], item[1]))
    seen_ids: set[str] = set()
    out: list[dict[str, Any]] = []
    for _, _, entry in hits:
        if entry["id"] in seen_ids:
            continue
        seen_ids.add(entry["id"])
        out.append(dict(entry))
        if len(out) >= limit:
            break
    return out


def _wikipedia_geosearch_place(query: str, timeout: float = 3.5) -> dict[str, Any] | None:
    """Query Wikipedia GeoSearch + coordinates API for an unseen landmark (optional cached fallback)."""
    q = str(query or "").strip()
    if len(q) < 3:
        return None
    params = urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrsearch": q,
        "gsrlimit": "3",
        "prop": "coordinates",
        "format": "json",
    })
    url = f"https://en.wikipedia.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "VEBAYStudio/1.0 (geo synthesizer)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    pages = (payload.get("query") or {}).get("pages") or {}
    for page in sorted(pages.values(), key=lambda p: int(p.get("index") or 999)):
        coords = (page.get("coordinates") or [])
        if not coords:
            continue
        c0 = coords[0]
        lon = float(c0.get("lon", 999.0))
        lat = float(c0.get("lat", 999.0))
        if -180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0:
            title = str(page.get("title") or q)
            return {
                "id": f"wiki_{re.sub(r'[^a-z0-9]+', '_', _norm(title)).strip('_')[:32]}",
                "label": title[:48],
                "lon": round(lon, 4),
                "lat": round(lat, 4),
                "kind": "landmark",
                "range_m": 850_000.0,
                "source_url": f"https://en.wikipedia.org/?curid={page.get('pageid', '')}",
            }
    return None


def _resolve_unseen_place_cached(
    folder: Path,
    shot: dict[str, Any],
    *,
    allow_network: bool,
) -> dict[str, Any] | None:
    crawled_dir = folder / "assets" / "crawled"
    cache_file = crawled_dir / "geo_places.json"
    source_file = crawled_dir / "source.json"
    cached_map: dict[str, dict[str, Any]] = {}
    if cache_file.is_file():
        try:
            loaded = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cached_map = dict(loaded.get("places") or {})
        except (OSError, ValueError):
            cached_map = {}

    raw_text = f"{shot.get('visual') or ''} {shot.get('voice') or ''}"
    proper_cands = re.findall(
        r"(?<!\w)[A-ZĐ][A-Za-zÀ-ỹ0-9-]*(?:\s+[A-ZĐ][A-Za-zÀ-ỹ0-9-]*){1,3}(?!\w)",
        raw_text,
    )
    skip_words = {"SHOT", "VOICE", "HÌNH ẢNH", "POPUP", "CAMERA", "MOTION", "Việt Nam"}
    for cand in proper_cands:
        cand_clean = cand.strip()
        if cand_clean in skip_words or len(cand_clean) < 4:
            continue
        key = _norm(cand_clean)
        if key in cached_map:
            return dict(cached_map[key])
        if not allow_network:
            continue
        try:
            hit = _wikipedia_geosearch_place(cand_clean)
        except Exception:
            hit = None
        if hit is not None:
            cached_map[key] = hit
            crawled_dir.mkdir(parents=True, exist_ok=True)
            doc_bytes = json.dumps({"schema": "vebay.crawled-geo-places.v1", "places": cached_map}, ensure_ascii=False, indent=2).encode("utf-8")
            cache_file.write_bytes(doc_bytes)
            existing_files: list[dict[str, Any]] = []
            if source_file.is_file():
                try:
                    prev_src = json.loads(source_file.read_text(encoding="utf-8"))
                    existing_files = [
                        f for f in (prev_src.get("files") or [])
                        if isinstance(f, dict)
                        and f.get("path") != cache_file.name
                        and (crawled_dir / str(f.get("path") or "")).is_file()
                    ]
                except (OSError, ValueError):
                    existing_files = []
            existing_files.append({
                "path": cache_file.name,
                "sha256": _sha256_bytes(doc_bytes),
                "source_url": str(hit.get("source_url") or "https://en.wikipedia.org/w/api.php"),
                "license": "CC-BY-SA-4.0",
            })
            src_payload = {
                "schema": "vebay.asset-source.v1",
                "provider": "wikipedia_geosearch",
                "license": "CC-BY-SA-4.0",
                "url": "https://en.wikipedia.org/w/api.php",
                "files": existing_files,
            }
            source_file.write_text(json.dumps(src_payload, ensure_ascii=False, indent=2), encoding="utf-8")
            return dict(hit)
    return None


def _ensure_vnm_country_in_layer(
    folder: Path,
    layer: dict[str, Any],
    reveal_shot: str,
    visible_shots: list[str],
) -> None:
    """Stage VNM polygon + MIT flag into layer['countries'] when script references Vietnam/Bien Dong."""
    countries = list(layer.get("countries") or [])
    if any(str(c.get("iso_a3") or "").upper() == "VNM" for c in countries if isinstance(c, dict)):
        return
    boundary_rel = str(layer.get("boundary_dataset") or "")
    boundary_path = (folder / boundary_rel) if boundary_rel else None
    if not boundary_path or not boundary_path.is_file():
        return
    features = json.loads(boundary_path.read_text(encoding="utf-8")).get("features") or []
    vnm_feat = next(
        (f for f in features if str((f.get("properties") or {}).get("ADM0_A3") or "").upper() == "VNM"),
        None,
    )
    if vnm_feat is None:
        return

    from .script_country_flags import (
        FLAG_ICONS_ROOT,
        _download,
        _feature_label_point,
        _license_notice,
        _rasterize,
    )

    flag_url = f"{FLAG_ICONS_ROOT}/flags/4x3/vn.svg"
    rel_svg = "assets/flags/VNM.svg"
    target_svg = folder / rel_svg
    _download(flag_url, target_svg)
    svg_sha = hashlib.sha256(target_svg.read_bytes()).hexdigest()
    png_path = _rasterize(target_svg)
    props = vnm_feat.get("properties") or {}
    label_pt = _feature_label_point(vnm_feat)
    entry: dict[str, Any] = {
        "name": props.get("ADMIN", "Vietnam"),
        "display_name": "Việt Nam",
        "iso_a3": "VNM",
        "iso_a2": "VN",
        "boundary_source": boundary_rel,
        "border_color": [255, 203, 69],
        "border_alpha": 235,
        "border_width": 3.0,
        "border_hold_glow": 0.38,
        "color": [53, 184, 229],
        "alpha": 36,
        "reveal_shot": reveal_shot,
        "visible_shots": list(visible_shots),
        "reveal_start": 0.04,
        "reveal_end": 0.32,
        "persist_after_reveal": True,
        "show_round_flag_badge": True,
        "show_polygon_flag_texture": True,
        "flag_path": png_path.relative_to(folder).as_posix(),
        "flag_sha256": hashlib.sha256(png_path.read_bytes()).hexdigest(),
        "flag_source_url": flag_url,
        "flag_license": "MIT (flag-icons)",
        "explicit_flag_mask": False,
        "flag_render_mode": "territory_texture",
        "flag_territory_alpha": 0.56,
    }
    if label_pt:
        entry["label_lon"], entry["label_lat"] = round(label_pt[0], 6), round(label_pt[1], 6)
    countries.append(entry)
    layer["countries"] = countries

    _license_notice(folder)
    manifest = folder / "assets" / "flags" / "manifest.json"
    existing_items = []
    if manifest.is_file():
        try:
            existing_items = list(json.loads(manifest.read_text(encoding="utf-8")).get("items") or [])
        except (OSError, ValueError):
            existing_items = []
    sources = {str(it.get("country") or ""): it for it in existing_items if isinstance(it, dict)}
    sources["VNM"] = {
        "country": "VNM",
        "path": rel_svg,
        "url": flag_url,
        "sha256": svg_sha,
        "license": "MIT (flag-icons)",
        "raster_path": png_path.relative_to(folder).as_posix(),
        "raster_sha256": entry["flag_sha256"],
        "boundary_source": boundary_rel,
    }
    manifest.write_text(
        json.dumps(
            {"schema": "vebay.flags.v1", "license_source": f"{FLAG_ICONS_ROOT}/LICENSE", "items": list(sources.values())},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def enrich_map_layer_from_script(
    folder: Path,
    layer: dict[str, Any],
    shots: list[dict[str, Any]],
    *,
    allow_network: bool | None = None,
) -> dict[str, Any]:
    """Resolve script places, enforce Vietnam/open-ocean rules, and synthesize multi-sector shot_editorial."""
    if not shots:
        return layer

    has_authored_map_data = (Path(folder) / "map_data.json").is_file()
    all_text = _strip_east_asia_sea_collocation(
        _norm(" ".join(f"{s.get('voice', '')} {s.get('visual', '')} {s.get('popup', '')}" for s in shots))
    )
    mentions_vietnam = any(
        tok in all_text for tok in ("việt nam", "vietnam", "biển đông", "hoàng sa", "trường sa", "hoang sa", "truong sa")
    )
    is_open_ocean_pole = ("point nemo" in all_text or "cực bất khả tiếp cận" in all_text) and not mentions_vietnam
    has_sovereign_flag_cue = any(
        tok in all_text for tok in ("cờ đỏ sao vàng", "gắn huy hiệu cờ", "hiển thị lãnh thổ", "vẽ viền")
    )
    if is_open_ocean_pole and not has_sovereign_flag_cue:
        layer["countries"] = []

    if mentions_vietnam:
        vn_shots = [
            str(s.get("id") or "")
            for s in shots
            if any(
                tok in _strip_east_asia_sea_collocation(_norm(f"{s.get('voice', '')} {s.get('visual', '')}"))
                for tok in ("việt nam", "vietnam", "biển đông", "hoàng sa", "trường sa", "hoang sa", "truong sa")
            )
        ]
        all_shot_ids = [str(s.get("id") or "") for s in shots if s.get("id")]
        rev_sh = vn_shots[0] if vn_shots else (all_shot_ids[0] if all_shot_ids else "SHOT_01")
        vis_sh: list[str] = []
        foreign_cues = (
            "trung quốc", "china", "tam hiệp", "three gorges", "mỹ", "hoa kỳ", "united states",
            "new york", "manhattan", "nga", "russia", "nhật bản", "japan", "hàn quốc", "korea",
            "pháp", "france", "tây ban nha", "spain", "đức", "germany", "ai cập", "egypt", "suez",
            "iran", "hormuz", "panama", "ukraine", "dubai", "singapore", "malacca", "campuchia",
            "phù nam", "funan", "thái lan", "indonesia", "philippines", "taiwan", "đài loan",
        )
        start_idx = all_shot_ids.index(rev_sh) if rev_sh in all_shot_ids else 0
        for s_idx, s in enumerate(shots):
            sid = str(s.get("id") or "")
            if not sid:
                continue
            s_txt = _strip_east_asia_sea_collocation(_norm(f"{s.get('voice', '')} {s.get('visual', '')} {s.get('popup', '')}"))
            is_closeup = str(s.get("zoom_mode") or "") == "facility_closeup" or "[zoom:" in s_txt
            has_foreign = any(fk in s_txt for fk in foreign_cues)
            if sid in vn_shots and not is_closeup and not (has_foreign and not any(t in s_txt for t in ("biển đông", "hoàng sa", "trường sa", "toàn cảnh việt nam"))):
                vis_sh.append(sid)
            elif s_idx >= start_idx and not vn_shots and not has_foreign and not is_closeup:
                vis_sh.append(sid)
            elif s_idx >= start_idx and sid not in vn_shots and not has_foreign and not is_closeup:
                # Only keep follow-on shots in a homogeneous Vietnam episode
                if all(not any(fk in _norm(f"{x.get('voice', '')} {x.get('visual', '')}") for fk in foreign_cues) for x in shots):
                    vis_sh.append(sid)
        if not vis_sh:
            vis_sh = [rev_sh]
        _ensure_vnm_country_in_layer(folder, layer, rev_sh, vis_sh)
        from .geographic_integrity import ensure_vietnam_sovereignty_overlays

        ensure_vietnam_sovereignty_overlays({"scene": {"map_layer": layer}, "shots": shots}, folder=folder)

    if allow_network is None:
        try:
            in_episodes_dir = folder.resolve().is_relative_to((ROOT / "episodes").resolve())
        except Exception:
            in_episodes_dir = False
        allow_network = (
            os.environ.get("VEBAY_ALLOW_ONLINE_CRAWL", "1") != "0"
            and (in_episodes_dir or os.environ.get("VEBAY_FORCE_CRAWL") == "1")
            and not folder.name.startswith("tmp")
        )

    countries = [c for c in (layer.get("countries") or []) if isinstance(c, dict)]
    country_fallback: dict[str, dict[str, Any]] = {}
    for c in countries:
        clon, clat = c.get("label_lon"), c.get("label_lat")
        if isinstance(clon, (int, float)) and isinstance(clat, (int, float)):
            country_fallback[str(c.get("reveal_shot") or "")] = {
                "id": f"country_{str(c.get('iso_a3') or 'geo').lower()}",
                "label": str(c.get("display_name") or c.get("name") or ""),
                "lon": float(clon),
                "lat": float(clat),
                "kind": "country",
                "range_m": 2_400_000.0,
            }

    def _clean_geo_clauses(raw_val: Any) -> str:
        return re.sub(
            r"(?i)(?:tuyệt đối không|không hiển thị|không ghim|không nối|không chuyển|tránh|cấm)[^.;!\n]*",
            " ",
            str(raw_val or ""),
        )

    resolved_by_shot: dict[str, list[dict[str, Any]]] = {}
    last_places: list[dict[str, Any]] = []
    for sh in shots:
        sid = str(sh.get("id") or "")
        text = (
            f"{_clean_geo_clauses(sh.get('voice'))} "
            f"{_clean_geo_clauses(sh.get('popup'))} "
            f"{_clean_geo_clauses(sh.get('visual'))}"
        )
        matched = match_places_in_text(text, limit=3)
        if not matched:
            wiki_hit = _resolve_unseen_place_cached(folder, sh, allow_network=allow_network)
            if wiki_hit is not None:
                matched = [wiki_hit]
        if not matched and sid in country_fallback:
            matched = [dict(country_fallback[sid])]
        if not matched and last_places:
            matched = [dict(last_places[0])]
        if matched:
            last_places = matched
        resolved_by_shot[sid] = matched

    # Backfill leading shots that lacked an explicit place before a later shot resolved
    first_known = next((v for v in resolved_by_shot.values() if v), [])
    if first_known:
        for sid, vals in list(resolved_by_shot.items()):
            if not vals:
                resolved_by_shot[sid] = [dict(first_known[0])]

    layer["resolved_shot_places"] = resolved_by_shot

    existing_markers = list(layer.get("markers") or [])
    seen_marker_ids = {str(m.get("id") or "").upper() for m in existing_markers if isinstance(m, dict)}
    non_sov_shots_with_markers = {
        str(m.get("reveal_shot") or "")
        for m in existing_markers
        if isinstance(m, dict) and not m.get("sovereignty_required")
    }
    for sh in shots:
        sid = str(sh.get("id") or "")
        if sid in non_sov_shots_with_markers:
            continue
        p_added = 0
        for pl in (resolved_by_shot.get(sid) or []):
            if p_added >= 2:
                break
            if str(pl.get("kind") or "").lower() in {"global", "country"}:
                continue
            p_added += 1
            mid = f"SYN_{sid}_{p_added}"
            if mid.upper() in seen_marker_ids:
                continue
            seen_marker_ids.add(mid.upper())
            existing_markers.append({
                "id": mid,
                "label": pl["label"],
                "lon": round(float(pl["lon"]), 4),
                "lat": round(float(pl["lat"]), 4),
                "color": [255, 203, 69],
                "label_color": None,
                "fact_status": "verified",
                "source_id": "vebay_place_gazetteer",
                "citation": "Natural Earth / VEBAY Verified Place Gazetteer (WGS84)",
                "reveal_shot": sid,
                "visible_shots": [sid],
                "reveal_start": 0.05,
                "hide_after": 0.96,
            })
    layer["markers"] = existing_markers

    existing_routes = list(layer.get("routes") or [])
    has_authored_non_connector = any(
        isinstance(r, dict) and str(r.get("type") or "") != "connector"
        for r in existing_routes
    )
    authored_or_existing_route_shots: set[str] = set()
    for r in existing_routes:
        if not isinstance(r, dict):
            continue
        if r.get("reveal_shot"):
            authored_or_existing_route_shots.add(str(r["reveal_shot"]))
        for vs in (r.get("visible_shots") or []):
            if vs:
                authored_or_existing_route_shots.add(str(vs))
    seen_geom_ids = {
        str(it.get("id") or "")
        for col in ("routes", "front_lines", "territory_spreads", "control_zones", "measurements")
        for it in (layer.get(col) or [])
        if isinstance(it, dict) and it.get("id")
    }
    prev_anchor: dict[str, Any] | None = None
    forbid_epidemic_routes = any(
        tok in all_text for tok in ("tuyệt đối không nối", "không nối thành tuyến", "không có tuyến lây lan", "không vẽ tuyến")
    )
    if not (has_authored_map_data or has_authored_non_connector or forbid_epidemic_routes):
        for idx, sh in enumerate(shots):
            sid = str(sh.get("id") or "")
            places = resolved_by_shot.get(sid) or []
            vis_l = _norm(f"{sh.get('visual', '')} {sh.get('voice', '')}")
            if sid not in authored_or_existing_route_shots and places and not any(tok in vis_l for tok in ("không nối", "chỉ ping")):
                pts: list[list[float]] = []
                start_lbl, end_lbl = "", ""
                if len(places) >= 2:
                    p0, p1 = places[0], places[1]
                    if abs(p0["lon"] - p1["lon"]) + abs(p0["lat"] - p1["lat"]) >= 0.35:
                        pts = [[round(p0["lon"], 4), round(p0["lat"], 4)], [round(p1["lon"], 4), round(p1["lat"], 4)]]
                        start_lbl, end_lbl = p0["label"], p1["label"]
                elif prev_anchor is not None:
                    p0, p1 = prev_anchor, places[0]
                    span_deg = abs(p0["lon"] - p1["lon"]) + abs(p0["lat"] - p1["lat"])
                    wants_route = any(tok in vis_l for tok in ("nối", "kết nối", "vươn", "tới", "chuyển", "dạt", "từ", "đến", "bay", "vượt"))
                    if wants_route and 0.45 <= span_deg <= 150.0:
                        pts = [[round(p0["lon"], 4), round(p0["lat"], 4)], [round(p1["lon"], 4), round(p1["lat"], 4)]]
                        start_lbl, end_lbl = p0["label"], p1["label"]
                if len(pts) >= 2:
                    rid = f"synth_route_{sid.lower()}"
                    if rid not in seen_geom_ids:
                        seen_geom_ids.add(rid)
                        existing_routes.append({
                            "id": rid,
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
                            "start_label": "",
                            "end_label": "",
                            "points": pts,
                            "reveal_shot": sid,
                            "visible_shots": [sid],
                            "reveal_start": 0.08,
                            "reveal_end": 0.80,
                            "color": [255, 214, 74, 255],
                            "width": 6.0,
                        })
            if places:
                prev_anchor = places[0]
    layer["routes"] = existing_routes

    # 8-spoke 45-deg primary compass wheel (+ 4 midpoint overflow slots), alternating pitch parity & separated range tiers
    shot_editorial = dict(layer.get("shot_editorial") or {})
    spoke_angles = (
        -158.0,   # idx 0 (SHOT 01)
        22.0,     # idx 1 (SHOT 02) - 180 deg opposite
        112.0,    # idx 2 (SHOT 03) - +90 deg orthogonal
        -68.0,    # idx 3 (SHOT 04) - 180 deg opposite
        67.0,     # idx 4 (SHOT 05) - 45 deg diagonal
        -113.0,   # idx 5 (SHOT 06) - 180 deg opposite
        157.0,    # idx 6 (SHOT 07) - 45 deg diagonal
        -23.0,    # idx 7 (SHOT 08) - 180 deg opposite
        44.5, -135.5, 134.5, -45.5,  # idx 8..11 overflow midpoints
    )
    sector_rng_mults = (1.35, 0.78, 2.15, 0.92, 1.65, 2.55, 1.15, 1.95, 0.68, 2.85, 0.72, 2.70)
    sector_styles = (
        "low_oblique_reveal",
        "route_flythrough",
        "orbit_reveal",
        "terrain_skimming",
        "macro_to_micro",
        "orbit_reveal",
        "low_oblique_reveal",
        "route_flythrough",
    )
    for idx, sh in enumerate(shots):
        sid = str(sh.get("id") or "")
        existing_ed = dict(shot_editorial.get(sid) or {})
        if isinstance(existing_ed.get("camera_focus"), dict) and existing_ed["camera_focus"].get("lon") is not None:
            continue
        places = resolved_by_shot.get(sid) or []
        if not places:
            continue
        p0 = places[0]
        p1 = places[1] if len(places) >= 2 else p0
        lon0, lat0 = float(p0["lon"]), float(p0["lat"])
        cam_rule = str(sh.get("camera_rule") or "").strip().casefold()
        zoom_mode = str(sh.get("zoom_mode") or "").strip().casefold()
        sh_txt = _norm(f"{sh.get('voice', '')} {sh.get('visual', '')} {sh.get('popup', '')}")
        is_facility_closeup = (
            zoom_mode == "facility_closeup"
            or ("[zoom:" in sh_txt and any(t in sh_txt for t in ("sát công trình", "cận công trình", "sát địa điểm")))
            or any(
                fk in sh_txt
                for fk in (
                    "sân bay gia lâm", "đập tam hiệp", "cảng cái mép",
                    "cảng lạch huyện", "đảo pheasant", "đảo nhỏ 200", "kim tự tháp giza",
                )
            )
        )
        if is_facility_closeup:
            hdg0 = 0.0
            hdg1 = 0.0
            pt0, pt1 = -89.0, -89.0
            rng_start = 2_800.0
            rng_end = rng_start if cam_rule == "overhead_locked" else round(rng_start * 0.85, 1)
            cam_focus = {
                "lon": round(lon0, 4),
                "lat": round(lat0, 4),
                "end_lon": round(lon0, 4),
                "end_lat": round(lat0, 4),
                "range_m": rng_start,
                "end_range_m": rng_end,
                "heading_deg": hdg0,
                "end_heading_deg": hdg1,
                "pitch_deg": pt0,
                "end_pitch_deg": pt1,
                "style": "overhead_locked" if cam_rule == "overhead_locked" else "slow_push_in",
                "allow_nadir": True,
                "synthesized_from_script": True,
            }
            existing_ed["camera_focus"] = cam_focus
            shot_editorial[sid] = existing_ed
            continue
        hdg0 = spoke_angles[idx % len(spoke_angles)]
        hdg1 = round(((hdg0 + 10.0 + 180.0) % 360.0) - 180.0, 2)
        if idx % 2 == 0:
            pt0, pt1 = -56.5, -45.5
        else:
            pt0, pt1 = -24.5, -35.5
        s_mult = sector_rng_mults[idx % len(sector_rng_mults)]
        if len(places) >= 2:
            lon1 = round(0.5 * (lon0 + float(p1["lon"])), 4)
            lat1 = round(0.5 * (lat0 + float(p1["lat"])), 4)
            span_m = math.hypot((float(p1["lon"]) - lon0) * 105_000.0, (float(p1["lat"]) - lat0) * 111_000.0)
            base_raw = max(float(p0.get("range_m") or 650_000.0), min(5_600_000.0, span_m * 1.65))
        else:
            d_az = math.radians(hdg0)
            lon1 = round(lon0 + 1.4 * math.sin(d_az), 4)
            lat1 = round(max(-78.0, min(78.0, lat0 + 1.1 * math.cos(d_az))), 4)
            base_raw = max(450_000.0, min(5_400_000.0, float(p0.get("range_m") or 1_250_000.0)))
        base_rng = max(380_000.0, min(9_600_000.0, base_raw * s_mult))

        is_finale = (idx == len(shots) - 1 and len(shots) >= 3)
        if is_finale:
            # Finale panoramic pull-back across the episode's geographic cluster
            all_lons = [float(p[0]["lon"]) for p in resolved_by_shot.values() if p]
            all_lats = [float(p[0]["lat"]) for p in resolved_by_shot.values() if p]
            if all_lons and all_lats:
                lon0 = round(sum(all_lons) / len(all_lons), 4)
                lat0 = round(sum(all_lats) / len(all_lats), 4)
                lon1 = round(lon0 + 1.2, 4)
                lat1 = round(max(-76.0, min(76.0, lat0 + 0.8)), 4)
                base_rng = max(base_rng, 2_400_000.0)
        rng_start = round(base_rng, 1)
        rng_end = round(base_rng * (1.28 if is_finale else 0.86), 1)
        cam_focus = {
            "lon": round(lon0, 4),
            "lat": round(lat0, 4),
            "end_lon": lon1,
            "end_lat": lat1,
            "range_m": rng_start,
            "end_range_m": rng_end,
            "heading_deg": hdg0,
            "end_heading_deg": hdg1,
            "pitch_deg": pt0,
            "end_pitch_deg": pt1,
            "style": sector_styles[idx % len(sector_styles)],
            "allow_nadir": (len(shots) >= 5 and idx == len(shots) - 2),
            "synthesized_from_script": True,
        }
        if is_finale:
            cam_focus["start_lon"] = round(lon0, 4)
            cam_focus["start_lat"] = round(lat0, 4)
            cam_focus["start_range_m"] = rng_start
            cam_focus["start_heading_deg"] = hdg0
            cam_focus["start_pitch_deg"] = pt0
        existing_ed["camera_focus"] = cam_focus
        shot_editorial[sid] = existing_ed
    layer["shot_editorial"] = shot_editorial
    return layer
