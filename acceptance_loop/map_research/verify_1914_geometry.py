"""Geometry verification for world_1914.geojson (research evidence).

Pure stdlib: no shapely/fiona on this VM, so topology validation
(self-intersection) is NOT performed here and is recorded as
UNCHECKED. What this script does measure:

* feature/polygon/ring/vertex counts, coordinate ranges
* ring closure + degenerate rings + duplicate consecutive points
* point-in-polygon membership for documented 1914 signature
  points (capitals + partition/border probes), each point
  reporting EVERY feature that contains it (double coverage
  would show as >1 hit)
* NAME/SUBJECTO presence for the 16 required polities + negative
  checks for modern-only names (Poland, Czechoslovakia, ...)

Coordinates are (lon, lat) per the file's WGS84 CRS. Point
locations are well-known city coordinates; the script asserts
nothing about history itself — the historical reading of the
results lives in VERIFICATION_EVIDENCE.md with cited references.
"""

import json
import sys
from pathlib import Path

GEOJSON = Path.home() / ("workspace/external/historical-basemaps-study"
                         "/geojson/world_1914.geojson")

# (label, lon, lat, expected NAME or None)
POINTS = [
    ("Berlin", 13.405, 52.52, "German Empire"),
    ("Munich (script location)", 11.58, 48.14, "German Empire"),
    ("Strasbourg (Alsace-Lorraine)", 7.75, 48.58, "German Empire"),
    ("Konigsberg (East Prussia)", 20.45, 54.71, "German Empire"),
    ("Poznan (Prussian Poland)", 16.93, 52.41, "German Empire"),
    ("Vienna", 16.37, 48.21, "Austro-Hungarian Empire"),
    ("Budapest", 19.04, 47.50, "Austro-Hungarian Empire"),
    ("Prague", 14.42, 50.08, "Austro-Hungarian Empire"),
    ("Krakow (Galicia)", 19.94, 50.06, "Austro-Hungarian Empire"),
    ("Sarajevo (Bosnia)", 18.41, 43.86, "Austro-Hungarian Empire"),
    ("St. Petersburg", 30.31, 59.94, "Russian Empire"),
    ("Moscow", 37.62, 55.76, "Russian Empire"),
    ("Warsaw (Congress Poland)", 21.01, 52.23, "Russian Empire"),
    ("Helsinki", 24.94, 60.17, "Grand Duchy of Finland"),
    ("Paris", 2.35, 48.86, "France"),
    ("Brussels", 4.35, 50.85, "Belgium"),
    ("Amsterdam", 4.90, 52.37, "Netherlands"),
    ("Luxembourg City", 6.13, 49.61, "Luxembourg"),
    ("Bern", 7.45, 46.95, "Switzerland"),
    ("Rome", 12.50, 41.90, "Kingdom of Italy"),
    ("Belgrade", 20.50, 44.79, "Serbia"),
    ("Cetinje", 18.92, 42.39, "Montenegro"),
    ("Bucharest", 26.10, 44.43, "Romania"),
    ("Sofia", 23.32, 42.70, "Bulgaria"),
    ("Athens", 23.73, 37.98, "Greece"),
    ("Thessaloniki (Greek since 1913)", 22.94, 40.64, "Greece"),
    ("Istanbul/Constantinople", 28.98, 41.01, "Ottoman Empire"),
    ("Edirne/Adrianople", 26.55, 41.68, "Ottoman Empire"),
    ("London", 0.13, 51.51,
     "United Kingdom of Great Britain and Ireland"),
    ("Dublin", -6.26, 53.35,
     "United Kingdom of Great Britain and Ireland"),
    ("Copenhagen", 12.57, 55.68, "Denmark"),
    ("Oslo", 10.75, 59.91, "Norway"),
    ("Stockholm", 18.07, 59.33, "Sweden"),
    ("Madrid", -3.70, 40.42, "Spain"),
    ("Lisbon", -9.14, 38.72, "Portugal"),
    ("Tirana", 19.82, 41.33, "Albania"),
]

REQUIRED = ["German Empire", "Austro-Hungarian Empire", "Russian Empire",
            "France", "Belgium", "Netherlands", "Luxembourg",
            "Switzerland", "Kingdom of Italy", "Serbia", "Montenegro",
            "Romania", "Bulgaria", "Greece", "Ottoman Empire",
            "United Kingdom of Great Britain and Ireland"]

MODERN_ONLY = ["Poland", "Germany", "Austria", "Czechoslovakia",
               "Yugoslavia", "Republic of Turkey", "Turkey",
               "Czech Republic", "Slovakia", "Hungary"]


def _point_in_ring(x, y, ring):
    """Ray-casting point-in-polygon for one linear ring."""
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y):
            xinters = xi + (y - yi) * (xj - xi) / (yj - yi)
            if x < xinters:
                inside = not inside
        j = i
    return inside


def _point_in_multipolygon(x, y, coords):
    for polygon in coords:
        if not polygon:
            continue
        if _point_in_ring(x, y, polygon[0]):
            # Exclude holes.
            if any(_point_in_ring(x, y, hole)
                   for hole in polygon[1:]):
                continue
            return True
    return False


def _bbox(coords):
    xs, ys = [], []
    for polygon in coords:
        for ring in polygon:
            for px, py in ring:
                xs.append(px)
                ys.append(py)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def main():
    data = json.loads(GEOJSON.read_text(encoding="utf-8"))
    features = data["features"]
    out = {"file": str(GEOJSON), "crs": data.get("crs"),
           "feature_count": len(features)}

    total_polys = total_rings = total_verts = 0
    unclosed = degenerate = dup_points = 0
    all_x, all_y = [], []
    indexed = []
    for feat in features:
        props = feat.get("properties") or {}
        geom = feat["geometry"]
        coords = geom["coordinates"]
        polys = len(coords)
        total_polys += polys
        for polygon in coords:
            for ring in polygon:
                total_rings += 1
                total_verts += len(ring)
                if len(ring) < 4:
                    degenerate += 1
                if ring and (ring[0][0] != ring[-1][0]
                             or ring[0][1] != ring[-1][1]):
                    unclosed += 1
                for a, b in zip(ring, ring[1:]):
                    if a[0] == b[0] and a[1] == b[1]:
                        dup_points += 1
                for px, py in ring:
                    all_x.append(px)
                    all_y.append(py)
        indexed.append((props.get("NAME"), props, coords,
                        _bbox(coords)))
    out["polygon_count"] = total_polys
    out["ring_count"] = total_rings
    out["vertex_count"] = total_verts
    out["lon_range"] = [round(min(all_x), 4), round(max(all_x), 4)]
    out["lat_range"] = [round(min(all_y), 4), round(max(all_y), 4)]
    out["unclosed_rings"] = unclosed
    out["degenerate_rings_lt4"] = degenerate
    out["duplicate_consecutive_points"] = dup_points
    out["self_intersection_check"] = (
        "UNCHECKED — no shapely/fiona/geopandas on this VM")

    names = {(p.get("NAME")) for _, p, _, _ in indexed}
    out["names_present"] = sorted(n or "<NULL>" for n in names)
    out["required_present"] = {r: (r in names) for r in REQUIRED}
    out["modern_only_absent"] = {m: (m not in names)
                                 for m in MODERN_ONLY}
    out["null_name_features"] = [
        {"subjecto": p.get("SUBJECTO"), "bbox": list(b)}
        for n, p, _, b in indexed if n is None]

    # SUBJECTO / BORDERPRECISION for the required polities.
    out["polity_properties"] = {}
    for name in REQUIRED:
        rows = [(p.get("SUBJECTO"), p.get("PARTOF"),
                 p.get("BORDERPRECISION"))
                for n, p, _, _ in indexed if n == name]
        out["polity_properties"][name] = rows
    for extra in ("Grand Duchy of Finland", "Armenia", "Georgia",
                  "Azerbaijan", "Albania", "Denmark", "Norway",
                  "Sweden", "Spain", "Portugal"):
        rows = [(p.get("SUBJECTO"), p.get("PARTOF"),
                 p.get("BORDERPRECISION"))
                for n, p, _, _ in indexed if n == extra]
        out["polity_properties"][extra] = rows

    # Point membership.
    results = []
    for label, lon, lat, expected in POINTS:
        hits = []
        for name, props, coords, bbox in indexed:
            if bbox is None:
                continue
            if not (bbox[0] <= lon <= bbox[2]
                    and bbox[1] <= lat <= bbox[3]):
                continue
            if _point_in_multipolygon(lon, lat, coords):
                hits.append(name)
        results.append({"point": label, "lon": lon, "lat": lat,
                        "expected": expected, "hits": hits,
                        "match": hits == [expected]})
    out["point_tests"] = results
    out["point_tests_passed"] = sum(1 for r in results if r["match"])
    out["point_tests_total"] = len(results)

    # Geometry kinds present (routes?).
    out["geometry_types"] = sorted(
        {f["geometry"]["type"] for f in features})
    out["route_or_line_features"] = sum(
        1 for f in features
        if "Line" in f["geometry"]["type"]
        or "Point" in f["geometry"]["type"])

    print(json.dumps(out, indent=1, ensure_ascii=False))
    dest = (Path.home() / "workspace/acceptance_loop/map_research"
            / "geometry_check_1914.json")
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False),
                    encoding="utf-8")
    print(f"\nwrote {dest}", file=sys.stderr)


if __name__ == "__main__":
    main()
