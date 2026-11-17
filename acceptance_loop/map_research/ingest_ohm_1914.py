#!/usr/bin/env python3
"""Ingest the VERIFIED OpenHistoricalMap 1914 extract into the production
asset registry (assets/maps/) — Mai's §4 structure, ATLAS verdict
LICENSE_VERDICT_OHM_1914.md (2026-11-12, VERIFIED conditional).

Input: the PINNED extract only (query + OSM base timestamp + SHA-256
checked before any geometry is written). A different response file
fails loudly; a re-query is a new dataset requiring re-verification.

Steps: stitch rings (B2's proven helpers) -> Douglas-Peucker simplify
(0.02 deg, ~2.2 km — sub-pixel on a 1920px Europe frame) -> clip nothing
(the renderer frames; rings keep full geometry so coastlines derive from
outer rings) -> write boundaries.geojson + registry files -> ACCEPTANCE:
re-run the 53 probes against the SIMPLIFIED geometry with B2's exact
matching rule; any flipped probe fails ingestion.

Run from ~/workspace/acceptance_loop/map_research/.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ohm_analyze_1914 import (  # noqa: E402
    stitch_rings, point_in_relation, name_matches,
)

WORKSPACE = Path.home() / "workspace"
ASSETS = WORKSPACE / "agent" / "assets" / "maps"
DATASET_DIR = ASSETS / "historical" / "europe_1914"

PINNED_RESPONSE = "ohm_1914_europe_response.json"
PINNED_SHA256 = "c61c0cf1c0f6cd6667fe27e74cf7b3aa7a39330ae344a1f13c1855339554d134"
PINNED_OSM_BASE = "2026-11-12T14:19:31Z"
TOLERANCE_DEG = 0.02


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _perp_dist(p, a, b):
    ax, ay, bx, by, px, py = a[0], a[1], b[0], b[1], p[0], p[1]
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def simplify_ring(ring, tol):
    """Douglas-Peucker on a closed ring (first == last kept)."""
    if len(ring) <= 4:
        return list(ring)
    pts = list(ring[:-1])  # open the ring; re-close at the end
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i0, i1 = stack.pop()
        if i1 - i0 < 2:
            continue
        dmax, imax = 0.0, -1
        for i in range(i0 + 1, i1):
            d = _perp_dist(pts[i], pts[i0], pts[i1])
            if d > dmax:
                dmax, imax = d, i
        if dmax > tol:
            keep[imax] = True
            stack.append((i0, imax))
            stack.append((imax, i1))
    out = [p for p, k in zip(pts, keep) if k]
    out.append(out[0])
    return out


def main() -> int:
    resp_path = HERE / PINNED_RESPONSE
    digest = sha256_file(resp_path)
    if digest != PINNED_SHA256:
        print(f"FATAL: pinned extract hash mismatch: {digest} != "
              f"{PINNED_SHA256}. Refusing to ingest an unverified file.")
        return 1
    resp = json.loads(resp_path.read_text(encoding="utf-8"))
    osm_base = ((resp.get("osm3s") or {}).get("timestamp_osm_base"))
    if osm_base != PINNED_OSM_BASE:
        print(f"FATAL: OSM base mismatch: {osm_base} != {PINNED_OSM_BASE}")
        return 1

    relations = [e for e in resp["elements"] if e["type"] == "relation"]
    features = []
    total_in, total_out = 0, 0
    for rel in relations:
        tags = rel.get("tags", {})
        outers, inners = [], []
        for m in rel.get("members", []):
            if m.get("type") != "way" or "geometry" not in m:
                continue
            pts = [(g["lon"], g["lat"]) for g in m["geometry"]]
            if len(pts) < 2:
                continue
            (outers if m.get("role") == "outer" else
             inners if m.get("role") == "inner" else outers).append(pts)
        outer_rings, outer_left = stitch_rings(outers)
        inner_rings, inner_left = stitch_rings(inners)
        if outer_left or not outer_rings:
            print(f"FATAL: relation {rel['id']} ({tags.get('name')}) "
                  f"has {outer_left} unclosed chains; refusing.")
            return 1
        if inner_left:
            print(f"FATAL: relation {rel['id']} has {inner_left} "
                  f"unclosed inner chains; refusing.")
            return 1
        polys = []
        for ring in outer_rings:
            total_in += len(ring)
            simp = simplify_ring(ring, TOLERANCE_DEG)
            total_out += len(simp)
            holes = []
            for hole in inner_rings:
                # Assign a hole to this outer ring if its first point
                # falls inside it (holes are few; brute force is fine).
                if point_in_relation(hole[0][0], hole[0][1], [ring], []):
                    total_in += len(hole)
                    sh = simplify_ring(hole, TOLERANCE_DEG)
                    total_out += len(sh)
                    holes.append([list(p) for p in sh])
            polys.append([[list(p) for p in simp]] + holes)
        features.append({
            "type": "Feature",
            "properties": {
                "NAME": tags.get("name:en") or tags.get("name", ""),
                "name": tags.get("name", ""),
                "name_en": tags.get("name:en"),
                "name_vi": tags.get("name:vi"),
                "start_date": tags.get("start_date"),
                "end_date": tags.get("end_date"),
                "wikidata": tags.get("wikidata"),
                "ohm_relation_id": rel["id"],
            },
            "geometry": {"type": "MultiPolygon", "coordinates": polys},
        })

    # ---- Acceptance: re-run the 53 probes on the SIMPLIFIED geometry.
    check = json.loads((HERE / "geometry_check_1914.json").read_text())
    reprobe = json.loads((HERE / "reprobe_1914.json").read_text())
    probes = list(check["point_tests"]) + list(reprobe["probes"])
    stitched = []
    for feat in features:
        outers, inners = [], []
        for poly in feat["geometry"]["coordinates"]:
            outers.append([tuple(p) for p in poly[0]])
            for hole in poly[1:]:
                inners.append([tuple(p) for p in hole])
        stitched.append((feat, outers, inners))
    flipped = []
    for probe in probes:
        lon, lat = probe["lon"], probe["lat"]
        hits = []
        for feat, outers, inners in stitched:
            if point_in_relation(lon, lat, outers, inners):
                hits.append(feat)
        names = []
        for f in hits:
            p = f["properties"]
            names += [p.get("name", ""), p.get("name_en") or ""]
        matched = name_matches(probe["expected"], names)
        probe.setdefault("_ingest_match", matched)
        # Expected outcome per the verified analysis: every probe
        # matches EXCEPT Helsinki + Edirne-west (adjudicated).
        should_match = probe["point"] not in ("Helsinki", "Edirne-west")
        if matched != should_match:
            flipped.append((probe["point"], probe["expected"],
                            [f["properties"]["NAME"] for f in hits]))
    if flipped:
        print("FATAL: simplification flipped probe outcomes:")
        for f in flipped:
            print("  ", f)
        return 1
    print(f"probes: {len(probes)} OK "
          f"(51 match + 2 adjudicated, unchanged by simplification)")

    # ---- Write the registry dataset.
    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS / "licenses").mkdir(parents=True, exist_ok=True)
    fc = {"type": "FeatureCollection", "features": features,
          "provenance": {
              "dataset": "ohm_1914_europe",
              "source": "OpenHistoricalMap",
              "source_url": "https://www.openhistoricalmap.org",
              "query": "Overpass API, admin_level=2, start_date <= "
                       "1914-07-28 < end_date, bbox lat 35-60 lon -12-40",
              "osm_base": PINNED_OSM_BASE,
              "response_sha256": PINNED_SHA256,
              "license": "CC0 dedication + CC BY 4.0 segments "
                         "(see ATTRIBUTION.md)",
          }}
    geo_path = DATASET_DIR / "boundaries.geojson"
    geo_path.write_text(json.dumps(fc, ensure_ascii=False),
                        encoding="utf-8")
    geo_sha = sha256_file(geo_path)
    print(f"features={len(features)} vertices: {total_in} -> {total_out} "
          f"({100.0 * total_out / max(total_in, 1):.1f}% kept)")
    print(f"wrote {geo_path} sha256={geo_sha}")
    print(f"INGEST_OK geo_sha256={geo_sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
