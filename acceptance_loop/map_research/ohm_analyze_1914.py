"""OHM 1914 coverage + accuracy analysis (B2 research, 2026-11-12).

Reads the Overpass API response saved at
ohm_1914_europe_response.json (research-only, never a production
asset), stitches relation member ways into rings, and re-runs B's
point-probe set (geometry_check_1914.json + reprobe_1914.json)
against the stitched OHM polygons. Stdlib only; no shapely on
this VM (same limitation B recorded).

Outputs ohm_1914_analysis.json. Verdicts are computed, never
hand-edited: every probe records the raw containing-relation
names, and the match rule is a transparent token/alias check
(OHM relation names vary by mapper; B's exact names are NOT
required).
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_json(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def stitch_rings(ways):
    """Join way polylines into closed rings by shared endpoints.

    Returns (rings, leftover_way_count). A ring is a list of
    (lon, lat). Ways whose endpoints never meet another way are
    left over (incomplete relation) and reported, never forced.
    """
    segs = [list(w) for w in ways]
    rings = []
    while segs:
        ring = segs.pop(0)
        extended = True
        while extended:
            extended = False
            if ring[0] == ring[-1] and len(ring) > 3:
                break
            for i, seg in enumerate(segs):
                if seg[0] == ring[-1]:
                    ring.extend(seg[1:])
                    extended = True
                elif seg[-1] == ring[-1]:
                    ring.extend(reversed(seg[:-1]))
                    extended = True
                elif seg[-1] == ring[0]:
                    ring = seg[:-1] + ring
                    extended = True
                elif seg[0] == ring[0]:
                    ring = list(reversed(seg[1:])) + ring
                    extended = True
                if extended:
                    segs.pop(i)
                    break
        if ring[0] == ring[-1] and len(ring) > 3:
            rings.append(ring)
        else:
            # Unclosed chain: count its ways as leftover by
            # returning them to the pool count via a marker.
            rings.append(None)
    closed = [r for r in rings if r is not None]
    return closed, len(rings) - len(closed)


def point_in_ring(lon, lat, ring):
    """Even-odd ray casting. Ring is closed (first == last)."""
    inside = False
    n = len(ring) - 1
    x1, y1 = ring[0]
    for i in range(1, n + 1):
        x2, y2 = ring[i]
        if (y1 > lat) != (y2 > lat):
            xinters = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            if lon < xinters:
                inside = not inside
        x1, y1 = x2, y2
    return inside


def point_in_relation(lon, lat, outers, inners):
    count = sum(1 for r in outers if point_in_ring(lon, lat, r))
    if count % 2 == 0:
        return False
    return not any(point_in_ring(lon, lat, r) for r in inners)


# Expected-polity -> name tokens that identify it in OHM names.
# OHM's `name` tag is the local endonym; `name:en` carries the
# English name. Matching checks BOTH (plus endonym tokens as a
# backstop), so a "miss" means the geometry really points
# elsewhere — not that the name is in another language. The
# expected label is normalised by stripping parentheticals
# ("Russian Empire (Tiflis Governorate)" -> "Russian Empire").
POLITY_TOKENS = {
    "German Empire": ["german", "deutsches"],
    "Austro-Hungarian Empire": ["austria-hungary", "austro-hungarian",
                                "austria–hungary", "österreich"],
    "Russian Empire": ["russian", "российская"],
    "France": ["france", "french third republic", "république"],
    "Belgium": ["belgium", "belgique"],
    "Netherlands": ["netherlands", "nederlanden"],
    "Luxembourg": ["luxembourg", "lëtzebuerg"],
    "Switzerland": ["switzerland", "swiss", "schweiz"],
    "Kingdom of Italy": ["italy", "italia"],
    "Serbia": ["serbia", "србија"],
    "Montenegro": ["montenegro", "црна"],
    "Romania": ["romania", "româniei"],
    "Bulgaria": ["bulgaria", "българия"],
    "Greece": ["greece", "ελλάδος"],
    "Ottoman Empire": ["ottoman", "osman", "عثمانی"],
    "United Kingdom of Great Britain and Ireland": [
        "united kingdom", "great britain"],
    "Grand Duchy of Finland": ["finland"],
    "Denmark": ["denmark", "danmark"],
    "Norway": ["norway", "norge"],
    "Sweden": ["sweden", "sverige"],
    "Spain": ["spain", "españa"],
    "Portugal": ["portugal"],
    "Albania": ["albania", "shqipërisë"],
}


def _expected_base(expected):
    return expected.split(" (")[0].strip()


def name_matches(expected, names):
    base = _expected_base(expected)
    tokens = POLITY_TOKENS.get(base, [])
    lows = [(n or "").lower() for n in names]
    return any(tok in low for tok in tokens for low in lows)


def main():
    resp = load_json("ohm_1914_europe_response.json")
    elements = resp["elements"]
    relations = [e for e in elements if e["type"] == "relation"]
    print(f"elements={len(elements)} relations={len(relations)}")

    rel_records = []
    licensed = []
    undated = []
    for rel in relations:
        tags = rel.get("tags", {})
        name = tags.get("name", "")
        rec = {"id": rel["id"], "name": name,
               "name_en": tags.get("name:en"),
               "start_date": tags.get("start_date"),
               "end_date": tags.get("end_date"),
               "license": tags.get("license"),
               "source": tags.get("source"),
               "wikidata": tags.get("wikidata")}
        rel_records.append(rec)
        if tags.get("license"):
            licensed.append(rec)
        if not tags.get("start_date"):
            undated.append(rec)

    # Stitch geometry per relation.
    stitched = []
    incomplete = []
    for rel in relations:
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
        tags = rel.get("tags", {})
        entry = {"id": rel["id"], "name": tags.get("name", ""),
                 "name_en": tags.get("name:en"),
                 "outer_rings": outer_rings, "inner_rings": inner_rings,
                 "outer_ways": len(outers), "inner_ways": len(inners),
                 "unclosed_chains": outer_left + inner_left}
        stitched.append(entry)
        if outer_left or not outer_rings:
            incomplete.append({"id": rel["id"],
                               "name": tags.get("name", ""),
                               "outer_ways": len(outers),
                               "outer_rings": len(outer_rings),
                               "unclosed_chains": outer_left})

    # Probe set: B's 36 + reprobe file, loaded verbatim (no
    # re-typing coordinates).
    probes = []
    check = load_json("geometry_check_1914.json")
    probes.extend(check["point_tests"])
    reprobe = load_json("reprobe_1914.json")
    probes.extend(reprobe["probes"])
    print(f"probes={len(probes)}")

    results = []
    for p in probes:
        hits = [s for s in stitched
                if point_in_relation(p["lon"], p["lat"],
                                     s["outer_rings"],
                                     s["inner_rings"])]
        hit_names = [h["name"] for h in hits]
        hit_names_en = [h["name_en"] for h in hits]
        match = any(name_matches(p["expected"], [h["name"], h["name_en"]])
                    for h in hits)
        results.append({"point": p["point"], "lon": p["lon"],
                        "lat": p["lat"], "expected": p["expected"],
                        "hits": hit_names,
                        "hits_en": hit_names_en,
                        "hit_ids": [h["id"] for h in hits],
                        "match": match})

    # Coverage: which of B's 16 required polities appear as
    # relation names (token rule, same as probes)?
    required = list(check["required_present"].keys())
    coverage = {req: sorted({r["name_en"] or r["name"]
                             for r in rel_records
                             if name_matches(req, [r["name"],
                                                   r["name_en"]])})
                for req in required}

    analysis = {
        "query_file": "ohm_1914_query.overpassql",
        "response_file": "ohm_1914_europe_response.json",
        "osm_base_timestamp": resp.get("osm3s", {}).get(
            "timestamp_osm_base"),
        "copyright_notice": resp.get("osm3s", {}).get("copyright"),
        "generator": resp.get("generator"),
        "relation_count": len(relations),
        "relations": sorted(rel_records, key=lambda r: r["name"]),
        "licensed_relations": licensed,
        "undated_relations_no_start_date": undated,
        "incomplete_relations": incomplete,
        "coverage_16_required": coverage,
        "coverage_present_count": sum(
            1 for v in coverage.values() if v),
        "probe_results": results,
        "probes_passed": sum(1 for r in results if r["match"]),
        "probes_total": len(results),
    }
    (HERE / "ohm_1914_analysis.json").write_text(
        json.dumps(analysis, indent=1, ensure_ascii=False),
        encoding="utf-8")
    print(f"licensed={len(licensed)} undated={len(undated)} "
          f"incomplete={len(incomplete)}")
    print(f"coverage={analysis['coverage_present_count']}/16 "
          f"probes={analysis['probes_passed']}/{len(results)}")
    for r in results:
        if not r["match"]:
            print("MISS:", r["point"], "expected", r["expected"],
                  "hits", r["hits"])


if __name__ == "__main__":
    main()
