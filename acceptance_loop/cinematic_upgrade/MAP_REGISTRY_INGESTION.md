# Map Registry Ingestion — OHM 1914 (ATLAS, 2026-11-12 22:05)

Verdict: LICENSE_VERDICT_OHM_1914.md (VERIFIED, conditional, pinned
extract only). This note records the ingestion that opens the
MissingHistoricalMapData gate for 1914.

## What was ingested

- Source: pinned Overpass response (OSM base 2026-11-12T14:19:31Z,
  SHA-256 c61c0cf1…). Hash + timestamp re-checked by the ingestion
  script before any geometry was written; a different file fails.
- Script: `acceptance_loop/map_research/ingest_ohm_1914.py` (stdlib
  only; reuses B2's proven ring-stitching + probe-matching helpers).
- Output: `agent/assets/maps/historical/europe_1914/boundaries.geojson`
  — 35 features, MultiPolygon with holes, properties NAME (name:en),
  name (endonym), name_vi, dates, wikidata, ohm_relation_id.
- Simplification: Douglas-Peucker 0.02 deg (~2.2 km); vertices
  902,212 -> 17,729 (2.0% kept); file 470 KB; SHA-256
  438369285496c38340bb363f8fce55e89db74bab1c83ffd65dd499ac20fffba3.
- Acceptance: the 53 probes re-run on the SIMPLIFIED geometry with
  B2's exact matching rule — identical outcomes (51 match + Helsinki
  and Edirne-west adjudicated). Any flipped probe would have failed
  ingestion.

## Registry structure (Mai §4)

```
assets/maps/
  registry.json            (ohm_1914_europe VERIFIED; historical-basemaps REJECTED)
  licenses/                (CC0-1.0.txt, CC-BY-4.0.txt reference files)
  historical/europe_1914/
    boundaries.geojson metadata.json sources.json LICENSE
    ATTRIBUTION.md verification_report.json
```

## Gate enforcement

- `ai_clip_studio/map_registry.py`: resolve_dataset / resolve_for_year
  admit ONLY VERIFIED entries with a matching geometry checksum.
  REJECTED / UNVERIFIED / UNDER_REVIEW / missing file / checksum
  mismatch all raise RegistryError loudly. 8 tests.
- `product_renderer._map_spec_from_shot`: with no explicit dataset
  configured, historical mode consults the registry for the shot's
  year. 1914 resolves (dataset_path + provenance + attribution +
  recommended Europe framing); uncovered years (verified: 1939) leave
  the spec unset so render_map raises MissingHistoricalMapData as
  before. Registry refusals other than "no VERIFIED dataset" (tamper,
  missing file) raise MapSpecError with the reason instead of hiding
  behind the generic gate message.
- `map_renderer.render_map`: draws the registry attribution line on
  the frame (verdict condition 2) and reports it; highlight alias
  candidates extended with the OHM period NAMEs (German Reich, French
  Republic, Kingdom of Serbia, …) so highlights match exactly; every
  candidate carries the Vietnamese label.
- Tests re-based with measured justification: W2 gate tests (1914 now
  renders; 1939 still fails loudly), qa_measurements location
  transitions 1 -> 2 (map shot now carries a distinct location).

## Visual proof

`map_1914_registry_probe.png`: Europe frame (lon -12..40, lat 35..60),
period borders, Đức/Pháp/Serbia highlighted with Vietnamese labels,
attribution + boundary note on-frame. French Algeria appears at the
frame's bottom edge (part of the French Republic relation in 1914 —
historically correct, not a defect).

## Remaining map work (Ep1 resume)

- Route animation needs separate sourcing or explicitly labeled
  illustrative routes (no route geometries in the extract).
- The Ep1 map shot's highlight/label set comes from the location
  trait block; verify on the resumed render.
