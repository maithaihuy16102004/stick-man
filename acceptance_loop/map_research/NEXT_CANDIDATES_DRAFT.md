# Next 1914 map candidates — research shortlist (DRAFT, 2026-11-12 20:38 +07)

Prepared by proactivity research after Subagent B recommended REJECT for
`historical-basemaps_world_1914`. Nothing here is verified — each candidate
needs the same two-gate verification B just ran (license/provenance +
accuracy with ≥2 independent references) before it can enter the
production asset library. Do NOT download any candidate into the repo
until its license is verified.

## Ruled out already (do not revisit without Mai changing the rule)

- **historical-basemaps (aourednik), world_1914.geojson** — REJECTED (draft):
  license unverifiable (GPL-3.0 text does not state it covers the data;
  sources "diverse", partly anonymous ThinkQuest students, Wayback-only,
  no source URLs/versions) + confirmed THRACE-1913 defect. Evidence:
  `acceptance_loop/map_research/verification_report.json`,
  `VERIFICATION_EVIDENCE.md`. Registry draft:
  `registry_entry_DRAFT_historical-basemaps_world_1914.json`.
- **CShapes 2.0/2.1 (ETH Zürich)** — CC BY-NC-SA 4.0 (NonCommercial).
  Mai's 2026-11-12 directive: no non-commercial datasets in the
  production asset library. Accurate and dated (1886–2019, 1 July frames)
  but blocked by license, not by accuracy. Recorded in
  `agent/ai_clip_studio/data/MAP_DATASETS.md`.
- **Natural Earth 1:110m (public domain)** — modern boundaries only.
  Usable as a coastline/base reference, NEVER as the 1914 political layer.

## Lead candidate — verify first

### 1. OpenHistoricalMap (OHM) — CC0 public domain (lead)
- Data is in the public domain under a CC0 dedication "unless noted
  otherwise" (OSM Wiki: OpenHistoricalMap/License); <0.01% of elements
  carry an explicit `license=*` tag (as of Jan 2025); most coastlines /
  water bodies were imported from OpenStreetMap under CC BY-SA 2.0, so
  any coastline reuse needs that carve-out checked.
- Why it fits: time-dimensioned features (ISO 8601 / EDTF dates), a
  slider to a point in time, Overpass API + daily planet dumps +
  QLever endpoint for querying; weekly full-history planet file.
- What must be verified before use: (a) whether 1914 European state
  boundaries (German Empire, Austria-Hungary, Russian Empire, Ottoman
  Empire, etc.) actually exist as dated boundary relations for 1914 —
  coverage is community-built and was characterised as patchy;
  (b) the exact 1914 snapshot extraction method (Overpass query with
  date filter vs planet extract) and its reproducibility;
  (c) which elements in the extract carry non-CC0 `license=*` tags;
  (d) accuracy spot-checks on the same 16 polities + Thrace, against
  ≥2 independent references.
- Sources: https://www.openhistoricalmap.org — https://wiki.openstreetmap.org/wiki/OpenHistoricalMap/License — https://wiki.openstreetmap.org/w/index.php?title=OpenHistoricalMap/Reuse&oldid=2729013

## Secondary leads — check only if OHM coverage fails

### 2. Wikimedia Commons "Blank map of Europe 1914.svg" (Alphathon, CC BY-SA 2.5)
- A blank political map of Europe with 1914 borders, part of a series
  of historical political maps of Europe. CC BY-SA allows commercial use
  with attribution + share-alike — compatible in principle, but it is an
  SVG drawing, not GeoJSON polygons: using it means tracing/vectorising
  its paths into polygons and verifying each border against references.
  Treat as a drawing source to derive geometry from, not a dataset.
- Source: https://commons.wikimedia.org/wiki/File:Blank_map_of_Europe_1914.svg
  (mirror seen: AllTheTropes file page).

### 3. REGIS 1870–2020 (Springer, open-access book, 2026)
- First systematic GIS dataset of European border changes at regional
  level, 1870–2020. Open-access book, but the DATASET's own license was
  not established in the search result — verify before any use.
  Coverage is the current EU27 + UK + EFTA + ex-Yugoslavia + Albania,
  so the Russian and Ottoman east may be out of scope. Check whether it
  covers the 16 required polities for 1914.
- Source: https://link.springer.com/book/10.1007/978-3-032-14932-9 (DOI 10.1007/978-3-032-14932-9)

### 4. Atlas Pi (atlaspi.it) — public REST + MCP API, 1000+ polities, GeoJSON, cited sources
- Mentioned in the historical-basemaps README as an app built on the
  dataset: per-record confidence scores, 4500 BCE–2024. License and
  whether its 1914 geometries are independent of historical-basemaps are
  both UNVERIFIED — check before treating it as an independent source.
  Note: if its 1914 polygons derive from historical-basemaps, it inherits
  the same provenance problem and is not a second reference.
- Source: https://atlaspi.it/

## What "verified" means for the next candidate (Mai's rule, 2026-11-12)
Original data source + provenance chain, exact license version,
commercial use + modification + redistribution rights, attribution
requirements, third-party dependencies, compatibility with commercial
rendered-video distribution — all from primary evidence, not assumed.
Accuracy: the 16 polities, no modern borders, ≥2 independent references
for important boundaries, disputed/uncertain items recorded, no invented
geometry. Only then may it enter `assets/maps/` as VERIFIED.
