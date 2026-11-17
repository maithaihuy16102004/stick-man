# License Verdict — OpenHistoricalMap 1914 extract: VERIFIED (conditional)

Date: 2026-11-12 21:35 (+07). Verdict owner: ATLAS (licensing verification).
Evidence: Subagent B2, `acceptance_loop/map_research/OHM_EVIDENCE_B2.md`
+ raw API responses + analysis JSON. ATLAS independently re-verified
the decisive facts below before deciding: response hashes, relation
and probe counts, per-element license tags, the CC0 dedication wording
(fetched live from the OSM Wiki), and the Svilengrad adjudication
(Cambridge IJMES article, doi:10.1017/S0020743823000788).

## Dataset

- Source: OpenHistoricalMap (openhistoricalmap.org), via Overpass API
  `https://overpass-api.openhistoricalmap.org/api/`
- Query: the documented "Country boundaries at a given date (start of
  WWI)" example, unchanged, date filter 1914-07-28, bbox lat 35–60 /
  lon −12–40 (`ohm_1914_query.overpassql`).
- Response: `ohm_1914_europe_response.json`, 47,121,777 bytes,
  SHA-256 `c61c0cf1c0f6cd6667fe27e74cf7b3aa7a39330ae344a1f13c1855339554d134`,
  OSM base `2026-11-12T14:19:31Z`, Overpass API 0.7.62.11.
- Member-license response SHA-256
  `29543f8ab06eea7760168544f96281de796abd397e04d8d31bced40bbabba5ff`.

## Verdict: VERIFIED — pinned extract only, with conditions

`verification_status: VERIFIED` for THIS pinned extract. The verdict
does not cover any other OHM query, any re-query (the database is
editable; re-running the query reproduces the method, not necessarily
the data), or any coastline/water import. The MissingHistoricalMapData
gate opens for this dataset ONLY after registry ingestion (§5) is
complete. Until then the gate stays in force and Ep1 stays blocked.

## Grounds

### (a) License — explicitly stated, per-element verified

ATLAS verified firsthand on the OSM Wiki License page
(https://wiki.openstreetmap.org/wiki/OpenHistoricalMap/License):

- "OpenHistoricalMap data is in the public domain under a Creative
  Commons CC0 dedication, unless noted otherwise. This means you can
  generally reuse the data however you want, for any purpose, without
  any restrictions."
- Carve-out, same page: "A small fraction of our data comes from
  copyrighted sources. We only accept copyrighted material that comes
  with an open license, such as Creative Commons Attribution 4.0. Each
  affected element has a `license=*` tag indicating the relevant
  license." Plus the coastline note: most coastlines/waters/streams
  were imported from OpenStreetMap under CC BY-SA 2.0.
- The API response itself carries the notice: "The data included in
  this document is from www.openhistoricalmap.org. The data is made
  available under CC0."

Per-element check on the actual extract (recomputed by ATLAS from the
raw member-license response): 312 tagged member ways — 273 CC BY 4.0
variants (`CC-BY-4.0` 194, `CC BY 4.0` 41, `CC-BY 4.0` 20,
`Creative Commons BY 4.0 International` 18) and 39 CC0 variants
(`CC0` 24, `CC0-1.0` 15). ZERO ShareAlike, ZERO NonCommercial, ZERO
NoDerivatives. One relation carries `CC0-1.0`. All 273 CC BY 4.0 ways
carry source/attribution tags (IGN CNIG Spain, Kartverket Norway,
Slovenia surveying authority, …).

Conclusion: the extract is NOT pure CC0. The CC BY 4.0 segments permit
commercial use, modification, and redistribution with attribution +
license notice. Attribution is a condition of this verdict (§4), not
an afterthought. No NC dataset enters the production library.

### (b) Accuracy — 16/16 coverage, 0 defects in 53 probes

ATLAS recomputed from `ohm_1914_analysis.json`: 35 relations, 53
probes, 51 direct matches + 2 adjudicated, 0 defects.

- All 16 required polities present as dated relations spanning
  1914-07-28 with period names (German Reich, Austria-Hungary,
  Russian Empire, French Republic, Kingdom of Serbia, Tsardom of
  Bulgaria, Ottoman Empire, United Kingdom of Great Britain and
  Ireland, …). Balkan relations start 1913-08-10 (Treaty of
  Bucharest) — the post-Balkan-Wars settlement.
- The Thrace defect that killed historical-basemaps is ABSENT:
  Edirne city, Edirne-east, Thrace interior, both Bosphorus banks,
  Istanbul, Bursa, Ankara all fall inside the Ottoman Empire
  relation. The rejected file put all five Thrace probes in Bulgaria.
- Helsinki hits the Russian Empire (no separate Grand Duchy polygon):
  a modeling difference, not an error — Finland was an autonomous
  grand duchy WITHIN the Russian Empire 1809–1917 (2 refs, R8/R9).
  A distinct Finland label is a presentation decision.
- Edirne-west (26.2, 41.7) hits Bulgaria: CORRECT. The point is
  Svilengrad/Cisr-i Mustafa Paşa, surrendered to Bulgaria by the
  September 1913 peace agreement (Treaty of Constantinople, 29 Sept
  1913). ATLAS independently confirmed via the Cambridge IJMES
  article: "Following the conclusion of the peace agreement in
  September 1913, the Ottomans had to surrender Cisr-i Mustafa Paşa
  to Bulgaria" + "Bulgarian rule was established twice over the town,
  in October 1912 and in October 1913." B's Ottoman expectation for
  that point was imprecise; the core Thrace finding stands.
- Caucasus capitals hit the Russian Empire (no anachronistic
  sovereign Georgia/Armenia/Azerbaijan). No modern-only polity names.

## Conditions

1. **Pinned extract only.** Registry ingestion pins the query, the
   OSM base timestamp, and the response SHA-256. A re-query is a new
   dataset requiring re-verification.
2. **Attribution record required.** Registry `ATTRIBUTION.md` names
   OpenHistoricalMap + the CC BY 4.0 source authorities, and the map
   renderer MUST carry a credit line on the map frame (per OHM's own
   guidance: fine print / legend / credits). No attribution, no
   render.
3. **Coastlines from this extract only.** Coastlines derive from the
   boundary relations' own outer rings. NO separate OSM coastline /
   water import (CC BY-SA 2.0 carve-out) without its own separate
   verification.
4. **Known limitations recorded in the registry entry:**
   self-intersection unchecked (no geometry library on VM); the
   Spain–Portugal "Modern border" ways (modern IGN CNIG survey line,
   unverified vs 1914 — outside the Ep1 frame, but recorded);
   border-line precision between probes unverified; no route
   geometries (routes need separate sourcing or explicitly labeled
   illustrative routes); Finland modeled within the Russian Empire;
   live-database drift (see condition 1).
5. **Gate discipline.** Ingestion must produce: clipped + simplified
   `boundaries.geojson` (909,141 vertices is far more detail than a
   stylized frame needs), `metadata.json`, `sources.json`, `LICENSE`,
   `ATTRIBUTION.md`, `verification_report.json`, geometry checksum,
   and a `registry.json` entry with `verification_status: VERIFIED`.
   Only then does the renderer accept this dataset.

## Next candidates

Per the ordering rule, Wikimedia SVG / REGIS / Atlas Pi were NOT
pursued — OHM verified. They remain fallbacks if ingestion fails.
No dataset author was contacted (per Mai: not yet).
