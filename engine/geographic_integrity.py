"""Strict geographic integrity gate for every VEBAY map render.

Gemini may choose a verified geometry record, but it never authors political
boundaries or freehand coordinates.  This module validates the compiled
episode data against the staged Natural Earth dataset immediately before
rendering and writes an auditable report beside the output.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any


def _safe(folder: Path, relative: str) -> Path:
    path = (folder / relative).resolve()
    if not path.is_relative_to(folder.resolve()):
        raise ValueError(f"GEOGRAPHIC_INTEGRITY_FAILED: path escapes episode: {relative}")
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _valid_point(point: Any) -> bool:
    return (isinstance(point, (list, tuple)) and len(point) == 2
            and all(isinstance(value, (int, float)) and math.isfinite(float(value))
                    for value in point)
            and -180 <= float(point[0]) <= 180 and -90 <= float(point[1]) <= 90)


def _unwrap_lon(value: float, reference: float) -> float:
    while value - reference > 180:
        value -= 360
    while value - reference < -180:
        value += 360
    return value


def _point_in_ring(point: tuple[float, float], ring: list[list[float]]) -> bool:
    if len(ring) < 4:
        return False
    px, py = point
    inside = False
    previous = ring[-1]
    for current in ring:
        x1, y1 = _unwrap_lon(float(previous[0]), px), float(previous[1])
        x2, y2 = _unwrap_lon(float(current[0]), px), float(current[1])
        if (y1 > py) != (y2 > py):
            # The crossing predicate guarantees a non-zero denominator. Do
            # not clamp negative slopes: doing so turns valid sea points into
            # false land hits on clockwise polygon edges.
            crossing = (x2 - x1) * (py - y1) / (y2 - y1) + x1
            if px < crossing:
                inside = not inside
        previous = current
    return inside


def _point_in_polygon(point: tuple[float, float], polygon: list[list[list[float]]]) -> bool:
    if not polygon or not _point_in_ring(point, polygon[0]):
        return False
    return not any(_point_in_ring(point, hole) for hole in polygon[1:])


def _point_on_land(point: tuple[float, float], features: list[dict[str, Any]]) -> bool:
    for feature in features:
        geometry = feature.get("geometry") or {}
        coordinates = geometry.get("coordinates") or []
        if geometry.get("type") == "Polygon" and _point_in_polygon(point, coordinates):
            return True
        if geometry.get("type") == "MultiPolygon" and any(
                _point_in_polygon(point, polygon) for polygon in coordinates):
            return True
    return False


def _country_indexes(features: list[dict[str, Any]]) -> tuple[dict[str, dict], dict[str, dict]]:
    by_name: dict[str, dict] = {}
    by_iso: dict[str, dict] = {}
    for feature in features:
        props = feature.get("properties") or {}
        name = str(props.get("ADMIN") or props.get("NAME_LONG") or props.get("NAME") or "").strip()
        iso = str(props.get("ADM0_A3") or props.get("ISO_A3") or "").strip().upper()
        if name:
            by_name[name.casefold()] = feature
        if iso and iso not in {"-99", "---"}:
            by_iso[iso] = feature
    return by_name, by_iso


_VERIFIED_CANAL_CORRIDORS = {
    "panama_canal": (-80.15, 8.75, -79.40, 9.50),
    "suez_canal": (32.15, 29.85, 32.70, 31.40),
}


def _in_canal_corridor(a: list[float], b: list[float], corridors: list[str]) -> bool:
    ax, ay = float(a[0]), float(a[1])
    bx, by = float(b[0]), float(b[1])
    for name in corridors:
        bounds = _VERIFIED_CANAL_CORRIDORS.get(str(name).strip().lower())
        if not bounds:
            continue
        west, south, east, north = bounds
        if (west <= ax <= east and south <= ay <= north
                and west <= bx <= east and south <= by <= north):
            return True
    return False


def _is_vnm_sovereign_archipelago(feature: dict[str, Any]) -> bool:
    """Identify Hoàng Sa (B47 Paracel Is.) and Trường Sa (B46 Spratly Is.) features in sourced Natural Earth data."""
    props = feature.get("properties") or {}
    brk_a3 = str(props.get("BRK_A3") or "").strip().upper()
    adm0_vn = str(props.get("ADM0_A3_VN") or "").strip().upper()
    if brk_a3 in {"B46", "B47"} and adm0_vn == "VNM":
        return True
    name_exact = str(props.get("NAME") or "").strip()
    if not brk_a3 and name_exact in {"Paracel Is.", "Spratly Is."}:
        return True
    return False


def _load_vnm_archipelago_geometry_specs(
    map_layer: dict[str, Any],
    folder: Path | None,
) -> dict[str, dict[str, Any]]:
    """Derive Hoàng Sa (B47) & Trường Sa (B46) centroids and padded bounds from Natural Earth disputed areas."""
    from shapely.geometry import shape

    rel_disp = str(map_layer.get("disputed_areas_dataset") or "assets/natural_earth/ne_10m_admin_0_disputed_areas.geojson")
    disp_path = None
    if folder is not None:
        cand = (folder / rel_disp).resolve()
        if cand.is_relative_to(folder.resolve()) and cand.is_file():
            disp_path = cand
    if disp_path is None:
        fallback = Path(__file__).resolve().parents[1] / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_disputed_areas.geojson"
        if fallback.is_file():
            disp_path = fallback
            rel_disp = "assets/natural_earth/ne_10m_admin_0_disputed_areas.geojson"
    if disp_path is None:
        raise ValueError("GEOGRAPHIC_INTEGRITY_FAILED: disputed-areas dataset unavailable for Vietnam archipelagos")

    features = list((json.loads(disp_path.read_text(encoding="utf-8")).get("features")) or [])
    out: dict[str, dict[str, Any]] = {}
    for feat in features:
        if not _is_vnm_sovereign_archipelago(feat):
            continue
        props = feat.get("properties") or {}
        brk_a3 = str(props.get("BRK_A3") or "").strip().upper()
        nm_cf = str(props.get("NAME") or "").casefold()
        key = "HOANG_SA" if (brk_a3 == "B47" or "paracel" in nm_cf) else "TRUONG_SA"
        geom = shape(feat["geometry"])
        minx, miny, maxx, maxy = geom.bounds
        cen = geom.centroid.coords[0]
        pad = 0.28
        w, s, e, n = round(minx - pad, 4), round(miny - pad, 4), round(maxx + pad, 4), round(maxy + pad, 4)
        out[key] = {
            "lon": round(float(cen[0]), 4),
            "lat": round(float(cen[1]), 4),
            "polygon": [[w, s], [e, s], [e, n], [w, n], [w, s]],
            "feature_id": brk_a3 or key,
            "geometry_source": rel_disp,
        }
    if "HOANG_SA" not in out or "TRUONG_SA" not in out:
        raise ValueError("GEOGRAPHIC_INTEGRITY_FAILED: Natural Earth dataset missing B47/B46 archipelago geometry")
    return out


def ensure_vietnam_sovereignty_overlays(
    timeline: dict[str, Any],
    folder: Path | None = None,
) -> dict[str, Any]:
    """Ensure Quần đảo Hoàng Sa & Trường Sa sovereign zones and labels are derived from Natural Earth whenever VNM is rendered."""
    scene = timeline.setdefault("scene", {})
    map_layer = scene.setdefault("map_layer", {})
    countries = [c for c in (map_layer.get("countries") or []) if isinstance(c, dict)]
    vnm_entry = next(
        (
            c for c in countries
            if str(c.get("iso_a3") or "").strip().upper() == "VNM"
            or "vietnam" in str(c.get("name") or "").casefold()
            or "việt nam" in str(c.get("display_name") or "").casefold()
        ),
        None,
    )
    if vnm_entry is None:
        return map_layer

    arch_specs = _load_vnm_archipelago_geometry_specs(map_layer, folder)
    hs_geo = arch_specs["HOANG_SA"]
    ts_geo = arch_specs["TRUONG_SA"]

    shots = [str(s.get("id") or "") for s in (timeline.get("shots") or []) if s.get("id")]
    vnm_vis = list(vnm_entry.get("visible_shots") or [])
    if not vnm_vis and vnm_entry.get("reveal_shot") and shots:
        rev = str(vnm_entry["reveal_shot"])
        if rev in shots:
            idx = shots.index(rev)
            vnm_vis = shots[idx:] if vnm_entry.get("persist_after_reveal", True) else [rev]
    if not vnm_vis and shots:
        vnm_vis = [shots[-1]]

    rev_shot = str(vnm_entry.get("reveal_shot") or (vnm_vis[0] if vnm_vis else (shots[0] if shots else "SHOT_01")))
    markers = [m for m in (map_layer.get("markers") or []) if isinstance(m, dict)]
    existing_mids = {str(m.get("id") or "").upper() for m in markers}
    required_markers = [
        {
            "id": "VNM_HOANG_SA",
            "label": "Quần đảo Hoàng Sa (Việt Nam)",
            "lon": hs_geo["lon"],
            "lat": hs_geo["lat"],
            "color": [255, 212, 74],
            "label_color": [255, 228, 122],
            "label_offset": [0, 26],
            "sovereignty_required": True,
            "fact_status": "verified",
            "source_id": "natural_earth_admin0_disputed",
            "geometry_source": hs_geo["geometry_source"],
            "geometry_feature_id": hs_geo["feature_id"],
            "display_policy": "vietnam_law_of_the_sea_2012",
            "reveal_shot": rev_shot,
            "visible_shots": list(vnm_vis),
            "reveal_start": 0.04,
            "hide_after": 1.05,
        },
        {
            "id": "VNM_TRUONG_SA",
            "label": "Quần đảo Trường Sa (Việt Nam)",
            "lon": ts_geo["lon"],
            "lat": ts_geo["lat"],
            "color": [255, 212, 74],
            "label_color": [255, 228, 122],
            "label_offset": [-48, -28],
            "sovereignty_required": True,
            "fact_status": "verified",
            "source_id": "natural_earth_admin0_disputed",
            "geometry_source": ts_geo["geometry_source"],
            "geometry_feature_id": ts_geo["feature_id"],
            "display_policy": "vietnam_law_of_the_sea_2012",
            "reveal_shot": rev_shot,
            "visible_shots": list(vnm_vis),
            "reveal_start": 0.06,
            "hide_after": 1.05,
        },
    ]
    for req_m in required_markers:
        if req_m["id"] not in existing_mids:
            markers.append(req_m)
        else:
            for m in markers:
                if str(m.get("id") or "").upper() == req_m["id"]:
                    m["sovereignty_required"] = True
                    m["lon"] = req_m["lon"]
                    m["lat"] = req_m["lat"]
                    m["label_color"] = list(req_m["label_color"])
                    m["label_offset"] = list(req_m["label_offset"])
                    m["source_id"] = req_m["source_id"]
                    m["geometry_source"] = req_m["geometry_source"]
                    m["geometry_feature_id"] = req_m["geometry_feature_id"]
                    m["display_policy"] = req_m["display_policy"]
                    m.setdefault("visible_shots", list(vnm_vis))
    map_layer["markers"] = markers

    zones = [z for z in (map_layer.get("control_zones") or []) if isinstance(z, dict)]
    existing_zids = {str(z.get("id") or "").upper() for z in zones}
    required_zones = [
        {
            "id": "VNM_HOANG_SA_ZONE",
            "label": "Quần đảo Hoàng Sa",
            "polygon": hs_geo["polygon"],
            "color": [255, 212, 74],
            "alpha": 0,
            "border_color": [255, 220, 92],
            "border_width": 3.6,
            "sovereignty_required": True,
            "fact_status": "verified",
            "source_id": "natural_earth_admin0_disputed",
            "geometry_source": hs_geo["geometry_source"],
            "geometry_feature_id": hs_geo["feature_id"],
            "display_policy": "vietnam_law_of_the_sea_2012",
            "reveal_shot": rev_shot,
            "visible_shots": list(vnm_vis),
        },
        {
            "id": "VNM_TRUONG_SA_ZONE",
            "label": "Quần đảo Trường Sa",
            "polygon": ts_geo["polygon"],
            "color": [255, 212, 74],
            "alpha": 0,
            "border_color": [255, 220, 92],
            "border_width": 3.6,
            "sovereignty_required": True,
            "fact_status": "verified",
            "source_id": "natural_earth_admin0_disputed",
            "geometry_source": ts_geo["geometry_source"],
            "geometry_feature_id": ts_geo["feature_id"],
            "display_policy": "vietnam_law_of_the_sea_2012",
            "reveal_shot": rev_shot,
            "visible_shots": list(vnm_vis),
        },
    ]
    for req_z in required_zones:
        if req_z["id"] not in existing_zids:
            zones.append(req_z)
        else:
            for z in zones:
                if str(z.get("id") or "").upper() == req_z["id"]:
                    z["sovereignty_required"] = True
                    z["color"] = list(req_z["color"])
                    z["alpha"] = req_z["alpha"]
                    z["border_color"] = list(req_z["border_color"])
                    z["border_width"] = req_z["border_width"]
                    z["polygon"] = [list(pt) for pt in req_z["polygon"]]
                    z["source_id"] = req_z["source_id"]
                    z["geometry_source"] = req_z["geometry_source"]
                    z["geometry_feature_id"] = req_z["geometry_feature_id"]
                    z["display_policy"] = req_z["display_policy"]
                    z.setdefault("visible_shots", list(vnm_vis))
    map_layer["control_zones"] = zones
    return map_layer


def audit_geographic_integrity(folder: Path, timeline: dict[str, Any]) -> dict[str, Any]:
    raw_layer = timeline.get("scene", {}).get("map_layer") or {}
    if not raw_layer.get("strict_require_preauthored_sovereignty"):
        ensure_vietnam_sovereignty_overlays(timeline, folder=folder)
    map_layer = dict(timeline.get("scene", {}).get("map_layer") or {})
    errors: list[str] = []
    warnings: list[str] = []
    relative = str(map_layer.get("boundary_dataset") or "")
    if not relative:
        errors.append("boundary_dataset missing")
        boundary_path = None
        features: list[dict[str, Any]] = []
    else:
        boundary_path = _safe(folder, relative)
        if not boundary_path.is_file():
            errors.append(f"boundary dataset missing: {relative}")
            features = []
        else:
            payload = json.loads(boundary_path.read_text(encoding="utf-8"))
            features = list(payload.get("features") or [])
            if not features:
                errors.append("boundary dataset contains no features")

    provenance = dict(map_layer.get("boundary_provenance") or {})
    actual_boundary_sha = _sha256(boundary_path) if boundary_path and boundary_path.is_file() else ""
    expected_boundary_sha = str(provenance.get("sha256") or "").lower()
    if not provenance.get("source_url") or not provenance.get("license"):
        errors.append("boundary provenance requires source_url and license")
    if not expected_boundary_sha or expected_boundary_sha != actual_boundary_sha.lower():
        errors.append("boundary dataset checksum does not match provenance")

    by_name, by_iso = _country_indexes(features)
    seen_countries: set[str] = set()
    countries_checked = 0
    safe_features: list[dict[str, Any]] = []
    disputed_overlaps: dict[str, list[str]] = {}
    topology_repairs: list[str] = []
    disputed_relative = str(map_layer.get("disputed_areas_dataset") or "")
    disputed_path = _safe(folder, disputed_relative) if disputed_relative else None
    disputed_provenance = dict(map_layer.get("disputed_areas_provenance") or {})
    disputed_features: list[dict[str, Any]] = []
    if map_layer.get("countries"):
        if not disputed_path or not disputed_path.is_file():
            errors.append("disputed-area dataset missing for country territory overlays")
        elif (_sha256(disputed_path).lower() !=
              str(disputed_provenance.get("sha256") or "").lower()
              or not disputed_provenance.get("source_url")):
            errors.append("disputed-area dataset provenance/checksum invalid")
        else:
            disputed_features = json.loads(disputed_path.read_text(encoding="utf-8")).get("features") or []
            if not disputed_features:
                errors.append("disputed-area dataset contains no features")
    vnm_country_present = False
    vnm_archipelago_union_applied = False
    vnm_archipelagos_found: set[str] = set()
    vnm_archipelago_polys: list[Any] = []
    if map_layer.get("countries") and disputed_features:
        try:
            from shapely.geometry import mapping, shape
            from shapely.ops import unary_union
            from shapely.validation import make_valid
        except ImportError as exc:
            raise RuntimeError("GEOGRAPHIC_INTEGRITY_FAILED: install shapely to exclude "
                               "disputed areas from territory overlays") from exc
        disputed_shapes = [(item, shape(item["geometry"])) for item in disputed_features]
        for disp_item, disp_poly in disputed_shapes:
            if _is_vnm_sovereign_archipelago(disp_item):
                vnm_archipelago_polys.append(disp_poly)
                d_lbl = str((disp_item.get("properties") or {}).get("NAME") or "").casefold()
                if "paracel" in d_lbl or "hoàng sa" in d_lbl:
                    vnm_archipelagos_found.add("PARACEL")
                if "spratly" in d_lbl or "trường sa" in d_lbl:
                    vnm_archipelagos_found.add("SPRATLY")
    for country in map_layer.get("countries") or []:
        name = str(country.get("name") or "").strip()
        iso = str(country.get("iso_a3") or "").strip().upper()
        feature = by_iso.get(iso) if iso else by_name.get(name.casefold())
        if feature is None:
            errors.append(f"country {name!r} does not resolve exactly in boundary dataset")
            continue
        props = feature.get("properties") or {}
        canonical_name = str(props.get("ADMIN") or props.get("NAME_LONG") or props.get("NAME") or "")
        canonical_iso = str(props.get("ADM0_A3") or props.get("ISO_A3") or "").upper()
        if canonical_iso == "VNM":
            vnm_country_present = True
        key = canonical_iso or canonical_name.casefold()
        if key in seen_countries:
            errors.append(f"country polygon duplicated after canonicalization: {canonical_name}")
        seen_countries.add(key)
        # The sourced ISO identifies the polygon. Display labels may be
        # translated for the narration language; they must not change which
        # feature is selected. Name-only records still require an exact match.
        if (iso and iso != canonical_iso) or (not iso and name != canonical_name):
            errors.append(
                f"country identity mismatch: name={name!r}, iso={iso!r}, "
                f"expected name={canonical_name!r}, iso={canonical_iso!r}"
            )
        if country.get("boundary_source") and str(country["boundary_source"]) != relative:
            errors.append(f"country {canonical_iso} boundary source differs from staged dataset")
        flag_path = str(country.get("flag_path") or "")
        flag_hash = str(country.get("flag_sha256") or "").lower()
        if not flag_path:
            errors.append(f"country {canonical_iso} missing sourced flag")
        else:
            flag_file = _safe(folder, flag_path)
            if not flag_file.is_file() or _sha256(flag_file).lower() != flag_hash:
                errors.append(f"country {canonical_iso} flag checksum invalid")
        if disputed_features:
            original = shape(feature["geometry"])
            if original.is_empty:
                errors.append(f"country {canonical_iso} source polygon is empty")
            else:
                if not original.is_valid:
                    repaired = make_valid(original)
                    area_delta = abs(repaired.area - original.area) / max(original.area, 1e-12)
                    boundary_delta = original.boundary.hausdorff_distance(repaired.boundary)
                    if (repaired.is_empty or not repaired.is_valid
                            or repaired.geom_type not in {"Polygon", "MultiPolygon"}
                            or area_delta > 1e-10 or boundary_delta > 1e-9):
                        errors.append(f"country {canonical_iso} source polygon needs manual topology review")
                        countries_checked += 1
                        continue
                    original = repaired
                    topology_repairs.append(canonical_iso)
                overlaps = [
                    (item, polygon) for item, polygon in disputed_shapes
                    if not (canonical_iso == "VNM" and _is_vnm_sovereign_archipelago(item))
                    and original.intersects(polygon)
                    and original.intersection(polygon).area > 1e-10
                ]
                safe = original.difference(unary_union([polygon for _, polygon in overlaps])) if overlaps else original
                if canonical_iso == "VNM":
                    if vnm_archipelago_polys and {"PARACEL", "SPRATLY"} <= vnm_archipelagos_found:
                        safe = unary_union([safe, *vnm_archipelago_polys])
                        vnm_archipelago_union_applied = True
                    else:
                        errors.append("Vietnam territory render requires both Paracel Is. (Hoàng Sa) and Spratly Is. (Trường Sa) polygons in disputed-area dataset")
                if safe.is_empty or safe.geom_type not in {"Polygon", "MultiPolygon"} or not safe.is_valid:
                    errors.append(f"country {canonical_iso} neutral territory mask is invalid")
                else:
                    safe_features.append({"type": "Feature", "properties": dict(props),
                                          "geometry": mapping(safe)})
                    disputed_overlaps[canonical_iso] = sorted({
                        str(item.get("properties", {}).get("BRK_NAME") or
                            item.get("properties", {}).get("NAME") or "unnamed")
                        for item, _ in overlaps})
        countries_checked += 1

    render_boundary_relative = ""
    render_boundary_hash = ""
    if safe_features and len(safe_features) == countries_checked and not errors:
        render_boundary_relative = "assets/natural_earth/neutral_territory_masks.geojson"
        render_boundary_file = _safe(folder, render_boundary_relative)
        render_boundary_file.parent.mkdir(parents=True, exist_ok=True)
        render_boundary_file.write_text(json.dumps({"type": "FeatureCollection",
                                                  "features": safe_features},
                                                 ensure_ascii=False, separators=(",", ":")),
                                        encoding="utf-8")
        render_boundary_hash = _sha256(render_boundary_file)
        timeline["scene"]["map_layer"]["render_boundary_dataset"] = render_boundary_relative
        timeline["scene"]["map_layer"]["render_boundary_sha256"] = render_boundary_hash

    geometry_items = []
    for layer_name, point_key in (("routes", "points"), ("front_lines", "points"),
                                  ("territory_spreads", "points"),
                                  ("control_zones", "polygon"),
                                  ("measurements", "points")):
        for item in map_layer.get(layer_name) or []:
            geometry_items.append((layer_name, point_key, item))
    geometry_ids: set[str] = set()
    shipping_routes_checked = 0
    river_routes_checked = 0
    river_path_fidelity: dict[str, Any] = {}
    shipping_land = None
    rivers_rel = str(map_layer.get("rivers_dataset") or "assets/natural_earth/ne_10m_rivers_lake_centerlines.geojson")
    rivers_path = _safe(folder, rivers_rel) if rivers_rel else None
    for layer_name, point_key, item in geometry_items:
        identifier = str(item.get("id") or "<unnamed>")
        if identifier in geometry_ids:
            errors.append(f"duplicate geographic geometry id: {identifier}")
        geometry_ids.add(identifier)
        points = item.get(point_key) or item.get("path") or []
        if len(points) < (3 if point_key == "polygon" else 2) or not all(
                _valid_point(point) for point in points):
            errors.append(f"{layer_name} {identifier} has invalid WGS84 geometry")
            continue
        status = str(item.get("fact_status") or "").casefold()
        if status in {"historical", "verified"}:
            if not (item.get("source_id") or item.get("source_url") or item.get("citation")):
                errors.append(f"{status} {layer_name} {identifier} lacks provenance")
        elif status in {"illustrative", "hypothetical"}:
            if not item.get("schematic") or not str(item.get("disclosure_label") or "").strip():
                errors.append(f"{status} {layer_name} {identifier} lacks visible schematic disclosure")
        else:
            errors.append(f"{layer_name} {identifier} has invalid fact_status {status!r}")

        route_type = str(item.get("type") or item.get("visualization_type") or "").casefold()
        if layer_name == "routes" and route_type == "river":
            from .hydrography_paths import chaikin_smooth_points, measure_polyline_deviation_km

            if item.get("smooth") is True:
                errors.append(f"river route {identifier} must disable Chaikin corner-cutting (smooth=False)")
            river_names = list(item.get("river_names") or [])
            if river_names:
                if not rivers_path or not rivers_path.is_file():
                    errors.append(f"river route {identifier} requires Natural Earth rivers dataset: {rivers_rel}")
                else:
                    eval_points = chaikin_smooth_points(points, 3) if item.get("smooth") else points
                    metrics = measure_polyline_deviation_km(
                        eval_points,
                        rivers_path,
                        river_names,
                        include_lake_centerlines=bool(item.get("include_lake_centerlines", True)),
                    )
                    max_km_allowed = float(item.get("max_deviation_km", 5.0))
                    river_path_fidelity[identifier] = metrics
                    if metrics["max_deviation_km"] > max_km_allowed:
                        errors.append(
                            f"river route {identifier} deviates {metrics['max_deviation_km']} km "
                            f"from Natural Earth hydrography (limit {max_km_allowed} km)"
                        )
                    river_routes_checked += 1
        if layer_name == "routes" and route_type in {"shipping", "shipping_flow"} and len(points) >= 4:
            # The hand-rolled ray caster misclassified high-latitude sea as
            # land when a country polygon spans the antimeridian. Use the
            # verified coastline geometry itself, prepared once per audit.
            try:
                from shapely.geometry import LineString, shape
                from shapely.prepared import prep
            except ImportError as exc:
                raise RuntimeError(
                    "GEOGRAPHIC_INTEGRITY_FAILED: install shapely to validate "
                    "shipping paths against the sourced coastline") from exc
            if shipping_land is None:
                shipping_land = []
                for feature in features:
                    geom = shape(feature["geometry"])
                    shipping_land.append((geom.bounds, prep(geom)))

            def _hits_land(segment: LineString) -> bool:
                minx, miny, maxx, maxy = segment.bounds
                return any(
                    not (bx1 < minx or bx0 > maxx or by1 < miny or by0 > maxy)
                    and pgeom.intersects(segment)
                    for (bx0, by0, bx1, by1), pgeom in shipping_land
                )

            def crosses_land(a: list[float], b: list[float]) -> bool:
                ax, ay = float(a[0]), float(a[1])
                bx, by = float(b[0]), float(b[1])
                if bx - ax > 180:
                    bx -= 360
                elif ax - bx > 180:
                    bx += 360
                if bx > 180 or bx < -180:
                    meridian = 180 if bx > 180 else -180
                    crossing_lat = ay + (by - ay) * (meridian - ax) / (bx - ax)
                    other = -meridian
                    return (_hits_land(LineString([(ax, ay), (meridian, crossing_lat)]))
                            or _hits_land(LineString([
                                (other, crossing_lat),
                                (bx - 360 if bx > 180 else bx + 360, by),
                            ])))
                return _hits_land(LineString([(ax, ay), (bx, by)]))

            # Ports can sit just inside the coast polygon, so only test sea
            # legs. Every intermediate segment is checked, including islands,
            # unless the leg lies inside an explicitly authored canal corridor.
            corridors = [str(c) for c in (item.get("canal_corridors") or [])]
            for segment_index in range(1, len(points) - 2):
                a, b = points[segment_index], points[segment_index + 1]
                if _in_canal_corridor(a, b, corridors):
                    continue
                if crosses_land(a, b):
                    errors.append(
                        f"shipping route {identifier} crosses land on middle segment "
                        f"{segment_index + 1}"
                    )
            if item.get("smooth") is True or (item.get("smooth") is None and len(points) >= 5):
                from .hydrography_paths import chaikin_smooth_points

                smoothed = chaikin_smooth_points(points, 3)
                # Skip only the outermost port-approach endpoints (~4 vertices at each end)
                # and legs transitioning into/out of an explicitly authored canal corridor.
                pad = min(4, max(1, len(smoothed) // 10))
                for s_idx in range(pad, max(pad, len(smoothed) - pad - 1)):
                    sa, sb = smoothed[s_idx], smoothed[s_idx + 1]
                    mid_pt = [0.5 * (sa[0] + sb[0]), 0.5 * (sa[1] + sb[1])]
                    if corridors and (_in_canal_corridor(sa, sa, corridors) or _in_canal_corridor(sb, sb, corridors) or _in_canal_corridor(mid_pt, mid_pt, corridors)):
                        continue
                    if crosses_land(sa, sb):
                        errors.append(
                            f"smoothed shipping route {identifier} crosses land after Chaikin curve at segment {s_idx}"
                        )
                        break
            shipping_routes_checked += 1

    marker_ids: set[str] = set()
    for marker in map_layer.get("markers") or []:
        mid = str(marker.get("id") or "").upper()
        if mid:
            marker_ids.add(mid)
        point = [marker.get("lon"), marker.get("lat")]
        if not _valid_point(point):
            errors.append(f"marker {marker.get('id', '<unnamed>')} is outside WGS84 bounds")

    zone_ids = {str(z.get("id") or "").upper() for z in (map_layer.get("control_zones") or []) if isinstance(z, dict)}
    vnm_markers_ok = {"VNM_HOANG_SA", "VNM_TRUONG_SA"} <= marker_ids
    vnm_zones_ok = {"VNM_HOANG_SA_ZONE", "VNM_TRUONG_SA_ZONE"} <= zone_ids
    vnm_sovereignty_verified = (not vnm_country_present) or (
        vnm_archipelago_union_applied and vnm_markers_ok and vnm_zones_ok
    )
    if vnm_country_present:
        if not vnm_markers_ok:
            errors.append("Vietnam map render requires both VNM_HOANG_SA and VNM_TRUONG_SA markers")
        if not vnm_zones_ok:
            errors.append("Vietnam map render requires both VNM_HOANG_SA_ZONE and VNM_TRUONG_SA_ZONE control zones")

    report = {
        "schema": "vebay.geographic-integrity.v1",
        "status": "PASS" if not errors else "FAIL",
        "boundary_dataset": relative,
        "boundary_sha256": actual_boundary_sha,
        "boundary_policy": provenance.get("boundary_policy"),
        "checks": {
            "boundary_checksum_verified": bool(actual_boundary_sha and
                                                actual_boundary_sha.lower() == expected_boundary_sha),
            "canonical_country_count": countries_checked,
            "unique_country_polygons": len(seen_countries),
            "geometry_records": len(geometry_items),
            "shipping_routes_checked": shipping_routes_checked,
            "river_routes_checked": river_routes_checked,
            "wgs84_only": True,
            "neutral_territory_masks": len(safe_features),
            "vietnam_archipelago_sovereignty_verified": bool(vnm_sovereignty_verified),
        },
        "river_path_fidelity": river_path_fidelity,
        "disputed_areas_dataset": disputed_relative,
        "disputed_areas_sha256": _sha256(disputed_path) if disputed_path and disputed_path.is_file() else "",
        "disputed_areas_excluded": disputed_overlaps,
        "topology_repairs_without_boundary_change": topology_repairs,
        "render_boundary_dataset": render_boundary_relative,
        "render_boundary_sha256": render_boundary_hash,
        "errors": errors,
        "warnings": warnings,
        "policy": (
            "Political boundaries come only from the staged sourced dataset. Historical changes "
            "require episode-local provenance. Illustrative geometry requires visible disclosure."
        ),
    }
    reports = folder / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "geographic_integrity.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if errors:
        raise ValueError("GEOGRAPHIC_INTEGRITY_FAILED: " + "; ".join(errors))
    return report


def __getattr__(name: str):
    if name in {"GeoAccuracyError", "audit_shot_geo_accuracy"}:
        from engine.editor_nhieuchuyen import geo_accuracy_audit as _ga

        return getattr(_ga, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


