"""Authoritative Natural Earth 10m hydrography path extraction and geometric fidelity helpers."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


def chaikin_smooth_points(points: list[list[float]], passes: int = 3) -> list[list[float]]:
    """Mirror Cesium runtime.js 0.25/0.75 Chaikin rounding with dateline unwrapping."""
    if len(points) < 3 or passes <= 0:
        return [[float(p[0]), float(p[1])] for p in points]
    anchors: list[list[float]] = []
    for raw in points:
        lon, lat = float(raw[0]), float(raw[1])
        if not (math.isfinite(lon) and math.isfinite(lat)):
            continue
        if anchors:
            prev_lon = anchors[-1][0]
            lon = prev_lon + ((lon - prev_lon + 540.0) % 360.0) - 180.0
            if math.hypot(lon - prev_lon, lat - anchors[-1][1]) <= 1e-5:
                continue
        anchors.append([lon, lat])
    if len(anchors) < 3:
        return anchors
    for _ in range(passes):
        rounded = [anchors[0]]
        for idx in range(len(anchors) - 1):
            ax, ay = anchors[idx]
            bx, by = anchors[idx + 1]
            rounded.append([ax + (bx - ax) * 0.25, ay + (by - ay) * 0.25])
            rounded.append([ax + (bx - ax) * 0.75, ay + (by - ay) * 0.75])
        rounded.append(anchors[-1])
        anchors = rounded
    return [[round(((p[0] + 180.0) % 360.0) - 180.0, 6), round(p[1], 6)] for p in anchors]


def load_river_features(
    dataset_path: Path,
    river_names: list[str] | set[str],
    *,
    include_lake_centerlines: bool = True,
) -> list[dict[str, Any]]:
    """Return Natural Earth GeoJSON features matching any canonical river name."""
    payload = json.loads(Path(dataset_path).read_text(encoding="utf-8"))
    wanted = {str(n).strip().casefold() for n in river_names if str(n).strip()}
    allowed_classes = {"River", "Lake Centerline"} if include_lake_centerlines else {"River"}
    matched: list[dict[str, Any]] = []
    for feat in payload.get("features") or []:
        props = feat.get("properties") or {}
        if props.get("featurecla") not in allowed_classes:
            continue
        names = {
            str(props.get(k) or "").strip().casefold()
            for k in ("name", "name_en", "name_alt")
            if props.get(k)
        }
        if names & wanted:
            matched.append(feat)
    return matched


def _extract_feature_segments(features: list[dict[str, Any]]) -> list[list[tuple[float, float]]]:
    segs: list[list[tuple[float, float]]] = []
    for feat in features:
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates") or []
        raw_lines = [coords] if gtype == "LineString" else (coords if gtype == "MultiLineString" else [])
        for line in raw_lines:
            pts = [(float(p[0]), float(p[1])) for p in line if isinstance(p, (list, tuple)) and len(p) >= 2]
            if len(pts) >= 2:
                segs.append(pts)
    return segs


def _dist_deg(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def extract_stitched_river_centerline(
    dataset_path: Path,
    river_names: list[str] | set[str],
    *,
    start_point: tuple[float, float],
    end_point: tuple[float, float],
    simplify_deg: float = 0.012,
    snap_tol_deg: float = 0.04,
    include_lake_centerlines: bool = True,
) -> list[list[float]]:
    """Extract an ordered river centerline path from Natural Earth 10m segments."""
    from shapely.geometry import LineString

    features = load_river_features(
        dataset_path,
        river_names,
        include_lake_centerlines=include_lake_centerlines,
    )
    segments = _extract_feature_segments(features)
    if not segments:
        raise ValueError(f"No river segments found in {dataset_path} for {sorted(river_names)}")

    # Build topological segment graph keyed by quantized node coordinates (~0.005 deg).
    def _cluster_nodes(all_segs: list[list[tuple[float, float]]]) -> tuple[list[tuple[float, float]], list[tuple[int, int, list[tuple[float, float]]]]]:
        nodes: list[tuple[float, float]] = []

        def _get_node(pt: tuple[float, float]) -> int:
            for idx, existing in enumerate(nodes):
                if _dist_deg(pt, existing) <= snap_tol_deg:
                    return idx
            nodes.append(pt)
            return len(nodes) - 1

        edges: list[tuple[int, int, list[tuple[float, float]]]] = []
        for seg in all_segs:
            u = _get_node(seg[0])
            v = _get_node(seg[-1])
            edges.append((u, v, seg))
        return nodes, edges

    nodes, edges = _cluster_nodes(segments)
    adj: dict[int, list[tuple[int, int, bool]]] = {}
    for e_idx, (u, v, _) in enumerate(edges):
        adj.setdefault(u, []).append((v, e_idx, False))
        adj.setdefault(v, []).append((u, e_idx, True))

    start_node = min(range(len(nodes)), key=lambda i: _dist_deg(nodes[i], start_point))
    end_node = min(range(len(nodes)), key=lambda i: _dist_deg(nodes[i], end_point))

    # Dijkstra shortest topological path in segment graph so tributary spurs are ignored cleanly.
    import heapq

    pq: list[tuple[float, int]] = [(0.0, start_node)]
    dist_map: dict[int, float] = {start_node: 0.0}
    prev_map: dict[int, tuple[int, int, bool]] = {}
    while pq:
        cost, u = heapq.heappop(pq)
        if u == end_node:
            break
        if cost > dist_map.get(u, float("inf")):
            continue
        for v, e_idx, reversed_dir in adj.get(u, []):
            seg = edges[e_idx][2]
            seg_len = sum(_dist_deg(seg[k], seg[k + 1]) for k in range(len(seg) - 1))
            nxt_cost = cost + seg_len
            if nxt_cost < dist_map.get(v, float("inf")):
                dist_map[v] = nxt_cost
                prev_map[v] = (u, e_idx, reversed_dir)
                heapq.heappush(pq, (nxt_cost, v))

    if end_node not in prev_map and start_node != end_node:
        raise ValueError(
            f"Disconnected river segments between {start_point} and {end_point} for {sorted(river_names)}"
        )

    chain_edges: list[tuple[int, bool]] = []
    cur = end_node
    while cur != start_node:
        u, e_idx, rev = prev_map[cur]
        chain_edges.append((e_idx, rev))
        cur = u
    chain_edges.reverse()

    merged: list[tuple[float, float]] = []
    for e_idx, rev in chain_edges:
        pts = list(reversed(edges[e_idx][2])) if rev else list(edges[e_idx][2])
        if merged and _dist_deg(merged[-1], pts[0]) <= snap_tol_deg:
            merged.extend(pts[1:])
        else:
            merged.extend(pts)

    if len(merged) < 2:
        raise ValueError(f"Insufficient river centerline points between {start_point} and {end_point}")

    line = LineString(merged)
    if simplify_deg > 0.0:
        line = line.simplify(simplify_deg, preserve_topology=True)
    return [[round(float(x), 5), round(float(y), 5)] for x, y in line.coords]


def measure_polyline_deviation_km(
    points: list[list[float]],
    dataset_path: Path,
    river_names: list[str] | set[str],
    *,
    include_lake_centerlines: bool = True,
) -> dict[str, float]:
    """Measure max and RMS deviation (in degrees and km) from candidate points to Natural Earth rivers."""
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union

    features = load_river_features(
        dataset_path,
        river_names,
        include_lake_centerlines=include_lake_centerlines,
    )
    segs = _extract_feature_segments(features)
    if not segs:
        raise ValueError(f"Missing Natural Earth river features for {sorted(river_names)}")
    ref_union = unary_union([LineString(s) for s in segs])

    sample_pts: list[tuple[float, float]] = [(float(p[0]), float(p[1])) for p in points]
    # Also sample segment midpoints so straight shortcuts between bends cannot hide large chord error.
    for idx in range(len(points) - 1):
        ax, ay = float(points[idx][0]), float(points[idx][1])
        bx, by = float(points[idx + 1][0]), float(points[idx + 1][1])
        seg_deg = math.hypot(bx - ax, by - ay)
        n_sub = max(2, min(40, math.ceil(seg_deg / 0.15)))
        for s_i in range(1, n_sub):
            u = s_i / n_sub
            sample_pts.append((ax + (bx - ax) * u, ay + (by - ay) * u))

    max_deg = 0.0
    max_km = 0.0
    sum_sq_km = 0.0
    for lon, lat in sample_pts:
        d_deg = float(ref_union.distance(Point(lon, lat)))
        # Convert angular degree offset into local metric approximation at latitude.
        km_per_deg = 111.195 * max(0.25, math.sqrt(0.5 * (1.0 + math.cos(math.radians(lat)) ** 2)))
        d_km = d_deg * km_per_deg
        if d_deg > max_deg:
            max_deg = d_deg
        if d_km > max_km:
            max_km = d_km
        sum_sq_km += d_km * d_km
    rms_km = math.sqrt(sum_sq_km / max(1, len(sample_pts)))
    return {
        "max_deviation_deg": round(max_deg, 5),
        "max_deviation_km": round(max_km, 3),
        "rms_deviation_km": round(rms_km, 3),
        "samples_checked": float(len(sample_pts)),
    }
