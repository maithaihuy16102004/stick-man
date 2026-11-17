# OpenHistoricalMap 1914 — Verification Evidence (B2)

Candidate (a) from `NEXT_CANDIDATES_DRAFT.md`, researched 2026-11-12 by
Subagent B2. Evidence only — **ATLAS decides the verdict**. This file
does NOT rewrite B's `VERIFICATION_EVIDENCE.md` (historical-basemaps,
REJECTED — that verdict stands and is not re-litigated here). B's
probe set and references R1–R7 are reused verbatim where noted.

**Ordering rule applied:** OHM coverage SUCCEEDED (16/16 required
polities as dated relations; §5), so candidates (b) — Wikimedia 1914
SVG, REGIS, Atlas Pi — were NOT pursued, per the brief's ordering
rule. Nothing was downloaded into the repo or `assets/`; all files
below live under `acceptance_loop/map_research/` (research-only).

## 1. Candidate + extraction

- **Source:** OpenHistoricalMap (OHM), a charter project of
  OpenStreetMap U.S. Live database queried via its Overpass API.
- **Endpoint** (OpenStreetMap Wiki, `OpenHistoricalMap/Overpass`,
  oldid 2910113, fetched 2026-11-12):
  `https://overpass-api.openhistoricalmap.org/api/`
- **Query** (saved verbatim as `ohm_1914_query.overpassql`; the
  documented "Country boundaries at a given date (start of WWI)"
  example from the same wiki page, unchanged):

  ```
  [out:json][timeout:240];
  relation(35,-12,60,40)["admin_level"="2"](if:
    t["start_date"] <= "1914-07-28" &&
    (!is_tag("end_date") || t["end_date"] > "1914-07-28"));
  out geom;
  ```

  Bbox `(35,-12,60,40)` = lat 35–60, lon −12–40 (south, west, north,
  east). Relations are returned with COMPLETE member geometry, so
  the extract spans beyond the bbox (Russian Empire to ±180°; see
  §4). The query was executed once via the public API (POST,
  36.2 s, HTTP 200).
- **Response:** `ohm_1914_europe_response.json`, 47,121,777 bytes,
  SHA-256
  `c61c0cf1c0f6cd6667fe27e74cf7b3aa7a39330ae344a1f13c1855339554d134`.
  `osm3s.timestamp_osm_base`: `2026-11-12T14:19:31Z`. Generator:
  `Overpass API 0.7.62.11 87bfad18`. This is a live-database
  snapshot: re-running the saved query reproduces the method, not
  necessarily byte-identical data (the database is user-editable).
  Registry admission (ATLAS) must pin an extract + hash.
- **Second query** (`ohm_member_license_query.overpassql`): the same
  relation filter, recursed to member ways carrying a `license=*`
  tag (`way(r)["license"]; out tags;`). Response:
  `ohm_member_license_response.json`, 148,475 bytes, SHA-256
  `29543f8ab06eea7760168544f96281de796abd397e04d8d31bced40bbabba5ff`,
  OSM base `2026-11-12T14:20:59Z`.
- **Analysis script:** `ohm_analyze_1914.py` (stdlib only; ring
  stitching + ray-casting point-in-polygon, holes respected; same
  no-shapely limitation B recorded). Output:
  `ohm_1914_analysis.json` (35 relation records, 53 probe results,
  coverage table).

## 2. License evidence (quoted exactly)

### 2.1 The CC0 dedication (License page, fetched live 2026-11-12)

Source: https://wiki.openstreetmap.org/wiki/Open_Historical_Map/License
(page crawled 2026-11-12 14:20 UTC; wording identical across the
current page and oldid 2801912):

> "OpenHistoricalMap data is in the public domain under a Creative
> Commons CC0 dedication, unless noted otherwise. This means you
> can generally reuse the data however you want, for any purpose,
> without any restrictions."

> "This public domain status extends to facts that we have
> individually sourced from works that are themselves copyrighted,
> for example, a `start_date=*` tag gleaned from a passing mention
> in a still-copyrighted newspaper article."

### 2.2 The license-tag carve-out (same page, exact text)

> "A small fraction of our data comes from copyrighted sources. We
> only accept copyrighted material that comes with an open license,
> such as Creative Commons Attribution 4.0. Each affected element
> has a `license=*` tag indicating the relevant license."

> "As of January 2025, elements explicitly tagged with licenses
> amount to less than 0.01% of the database contents. Besides this
> content, most coastlines, bodies of waters, and streams were
> imported from OpenStreetMap under the Creative Commons
> Attribution-ShareAlike 2.0."

### 2.3 The API response's own copyright notice (exact text)

From `ohm_1914_europe_response.json`, `osm3s.copyright`:

> "The data included in this document is from
> www.openhistoricalmap.org. The data is made available under CC0."

### 2.4 Per-element license tags in THIS extract (measured)

Per-element check performed on the actual extract (Mai's directive:
per-element license checks, not a blanket assumption):

| Level | Elements | With `license=*` | Values found |
|---|---|---|---|
| Relations (35) | 35 | 1 | `CC0-1.0` (España, id 2860486) |
| Member ways | 312 tagged | 312 | CC BY 4.0 variants: 273; CC0 variants: 39; **0** CC BY-SA, **0** NC, **0** ND |

License-value spellings among the 312 member ways (verbatim):
`CC-BY-4.0` 194, `CC BY 4.0` 41, `CC0` 24, `CC-BY 4.0` 20,
`Creative Commons BY 4.0 International` 18, `CC0-1.0` 15.
All 273 CC BY 4.0 ways carry source/attribution tags (examples:
IGN CNIG Spain, Kartverket Norway, Surveying and Mapping Authority
of Slovenia). No `CC BY-SA 2.0` tag appears on any relation or
member way in this extract — the coastline carve-out (§2.2) does
not surface inside the 1914 boundary set as tagged elements.

**Consequence for ATLAS's verdict:** the extract is NOT pure CC0.
273 boundary segments require CC BY 4.0 attribution (commercial
use permitted; attribution + license notice required). Registry
admission must carry an attribution record naming the CC BY 4.0
sources. Whether attribution-via-credits satisfies the commercial
path is ATLAS's license decision, not B2's.

**Not checked:** license tags on member NODES (nodes in boundary
relations do not normally carry license tags; unchecked — GAP).
License tags on elements OUTSIDE this extract are irrelevant to
this extract but would matter for any wider query.

### 2.5 License conclusion (evidence summary, NOT the verdict)

Unlike historical-basemaps (no data-license statement anywhere),
OHM states its dedication explicitly, in three independent places
(License page, FAQ, API copyright notice), with a per-element
tagging mechanism that was verified to work on the real extract.
The carve-out is real and quantified above (273 CC BY 4.0 ways),
not hypothetical. No NonCommercial or ShareAlike element was found
in the boundary set.

## 3. Provenance chain

| Signal | Measured |
|---|---|
| Relations with `wikidata=*` | 35/35 (every polity links to a Wikidata item, e.g. España Q29) |
| Relations with `source=*` | 3/35 (sparse at relation level) |
| Member ways with `source:*` / `source` | Widespread, with URLs + dates (see examples) |
| Relation date tags | 35/35 have `start_date`; 32/35 have `end_date` (Andorra, Gibraltar, San Marino open-ended); 0 undated |

Member-way source examples (verbatim from
`ohm_member_license_response.json`): 1850 Mitchell maps via
Wikimedia Commons; `Spezialkarte der österreichisch-ungarischen
Monarchie` sheets (1898–1912) via easteurotopo.org / NYPL; Natural
Earth Data; U.S. Department of State LSIB v11.3.1 (2024); IGN CNIG
Límites (Spain); Kartverket Administrative enheter (Norway);
Slovenia National border record. Provenance is per-element and
checkable — the opposite of the rejected dataset's anonymous
"diverse sources".

**Caveat (recorded, not hidden):** some 1914 Spain/Portugal
relation members are ways named `Modern Portgual - Spain border`
(sic) sourced to modern IGN CNIG survey data. Whether the modern
survey line equals the 1914 line is UNVERIFIED; containment probes
for Madrid/Lisbon/Coimbra pass, but line precision at the border
was not checked against a 1914 source. ATLAS to confirm or flag.

## 4. Geometry sanity (measured, stdlib-only)

| Metric | Value |
|---|---|
| Relations returned | 35 |
| Member ways with geometry | 7,312 (outer 7,254; inner 58 — way roles are ONLY outer/inner) |
| Vertices | 909,141 |
| Relations stitched to closed rings | 35/35 (0 incomplete, 0 unclosed chains) |
| Coordinate range in extract | lon −180–180, lat −1.5–83.7 (full-geometry return; NOT clipped to the query bbox) |
| Self-intersection check | UNCHECKED — no shapely/fiona/geopandas on this VM (same limitation as B) |
| Route/line features | 0 (boundaries only; route animation needs separate data — same gap as the rejected file) |

Integration notes (not defects): the extract must be clipped to
the Europe map frame and simplified (909k vertices is far more
detail than a stylized 1914 map frame needs) at registry-ingestion
time. Ring stitching was done by endpoint joining; all rings
closed exactly (shared-node coordinates match bit-for-bit).

## 5. Historical accuracy vs independent references

Method: B's probe set loaded VERBATIM from
`geometry_check_1914.json` (36 points) + `reprobe_1914.json`
(17 points) — no re-typed coordinates. Matching rule: the
containing relation's `name:en` (fallback `name`) must contain a
token from the auditable `POLITY_TOKENS` table in
`ohm_analyze_1914.py`. OHM `name` tags are endonyms
(Российская империя, Βασίλειον τῆς Ἑλλάδος, دولتْ علیّه عثمانیّه…);
`name:en` exists on 33/35 relations (missing only on `British
Occupation of Cyprus` and `Liechtenstein`, whose names are already
English-readable).

### 5.1 Coverage: 16/16 required polities present as dated relations

| Polity | OHM relation (`name:en`) | Dates spanning 1914-07-28 |
|---|---|---|
| German Empire | German Reich (Deutsches Reich) | 1890-07-01 → 1918-11-11 |
| Austria-Hungary | Austria-Hungary | 1908-10-06 → 1918-10-31 |
| Russian Empire | Russian Empire | 1914-04-17 → 1916-09-20 |
| France | French Republic | 1890 → 1918-11-22 |
| Belgium | Belgium | 1839-06-08 → 1920-01-10 |
| Netherlands | Kingdom of the Netherlands | 1848-10-14 → 1949-04-23 |
| Luxembourg | Luxembourg | 1840-09-12 → 1940-07-29 |
| Switzerland | Switzerland | 1874-09-23 → 1967-10-03 |
| Italy | Italy (+ Italian Islands of the Aegean) | 1870-09-20 → 1920-07-16 |
| Serbia | Kingdom of Serbia | 1913-08-10 → 1918-11-24 |
| Montenegro | Kingdom of Montenegro | 1913-05-30 → 1918-11-28 |
| Romania | Kingdom of Romania | 1913-08-30 → 1918 |
| Bulgaria | Tsardom of Bulgaria | 1913-08-10 → 1919-11-27 |
| Greece | Kingdom of Greece | 1913-08-10 → 1919 |
| Ottoman Empire | Ottoman Empire | 1913-05-30 → 1918-10-30 |
| United Kingdom | United Kingdom of Great Britain and Ireland | 1801-01-01 → 1922-12-04 |

Note the Balkan dates: Serbia/Bulgaria/Greece start 1913-08-10
(Treaty of Bucharest) — the relations encode the post-Balkan-Wars
settlement, not the May 1913 lines. 19 further relations also
matched (Andorra, Cyprus, Malta, Denmark, Gibraltar, Channel
Islands, Liechtenstein, Monaco, Norway, Portugal, Albania, Morocco,
Tunisia, San Marino, Sweden, Spain, Aegean Islands).

### 5.2 Probe results: 51/53 direct matches; 2 adjudicated (0 defects)

Full table in `ohm_1914_analysis.json` (`probe_results`). The two
non-matches were investigated individually against ≥2 independent
references each:

**A. Helsinki — MODELING DIFFERENCE, not an error.** Probe hits
the Russian Empire relation; OHM has no separate Grand Duchy of
Finland polygon. Two references confirm Finland was an autonomous
grand duchy WITHIN the Russian Empire 1809–1917, ruled by the
Russian Emperor as Grand Duke:

- R8 — Wikipedia, "Grand Duchy of Finland":
  https://en.wikipedia.org/wiki/Grand_Duchy_of_Finland —
  "Status: Autonomous grand duchy within the Russian Empire";
  "existed from 1809 to 1917 as an autonomous state within the
  Russian Empire."
- R9 — Va-PoReg Country Report Finland (Kailitz et al. 2026,
  Hannah Arendt Institute):
  https://www.va-poreg.de/download/reports/Finland.pdf —
  "Finland became part of the Russian Empire after the Finnish
  War of 1808-1809. The Romanov Emperor of Russia became also
  the Grand Duke of Finland."

B's rejected file modeled Finland separately with SUBJECTO
`Russia` — same subordination, different representation. If Ep1
needs a distinct Finland label, that is a presentation decision,
not an OHM accuracy defect.

**B. Edirne-west (26.2, 41.7) — OHM CORRECT, B's expectation was
imprecise.** Probe hits Bulgaria. The point is Svilengrad
(41.767°N 26.200°E). Two independent references confirm Svilengrad
was Bulgarian in 1914 under the Treaty of Constantinople:

- R10 — Wikipedia, "Svilengrad":
  https://en.wikipedia.org/wiki/Svilengrad — "The city was
  finally returned to Bulgaria at the end of September 1913,
  after the Treaty of Constantinople."
- R11 — International Journal of Middle East Studies 55 (2023),
  275–298, doi:10.1017/S0020743823000788 — "Following the
  conclusion of the peace agreement in September 1913, the
  Ottomans had to surrender Cisr-i Mustafa Paşa to Bulgaria";
  "Bulgarian rule was established twice over the town, in
  October 1912 and in October 1913."

**Thrace verdict (the defect that killed historical-basemaps):**
Edirne city, Edirne-east, Thrace interior, Bosphorus west bank,
Bosphorus east bank, Bursa, Ankara ALL fall inside the Ottoman
Empire relation in OHM. The rejected file put all five Thrace
probes in Bulgaria (May 1913 Enos–Midia line); OHM reflects the
September 1913 settlement (R6 + R7, reused from B's evidence:
Treaty of Constantinople, 29 Sept 1913 — "Bulgaria acknowledged
Ottoman gains of Adrianople (modern Edirne), Kırklareli and
Didymoteicho and the surrounding territory").

**Istanbul:** hits the Ottoman relation in OHM. B's file had NO
hit (Bosphorus coastline gap). Fixed.

**Caucasus:** Tbilisi, Yerevan, Baku hit the Russian Empire
relation (governorates) — correct for 1914. B's file modeled
sovereign Georgia/Armenia/Azerbaijan (DISPUTED/anachronistic).
OHM has no such anachronism in this extract.

**Modern-only names:** no relation is named for a modern-only
polity (no Poland, Czechoslovakia, Yugoslavia, Republic of
Turkey, Austria, Hungary, Czech Republic, Slovakia as `name:en`).
The 1914 names are period-appropriate throughout.

### 5.3 Uncertain items (explicitly recorded)

1. Self-intersection unchecked (no shapely). Ring closure was
   verified; ring validity was not.
2. The Spain–Portugal "Modern border" ways (§3 caveat).
3. Border-line precision between probes was NOT verified — only
   containment at 53 points. A border could deviate between
   probes and still pass. The Ep1 map frame (Serbia + Munich
   corridor) probes all pass; frame-edge precision is ATLAS's
   call at registry time.
4. Live-database drift: the extract is pinned by timestamp + hash
   here, but OHM is editable; a re-query may differ.

## 6. What the extract does NOT contain (renderer implications)

- No route geometries (same as the rejected file). The
  Munich→Serbia route line needs separate sourcing.
- No label points beyond `label`/`admin_centre` members (23 + 10
  members, not evaluated for label placement).
- No per-polity styling, no Serbian highlight, no Vietnamese
  labels (renderer-side work; `name:vi` tags exist on some
  relations but were not evaluated).
- No clipping to the Ep1 map frame; no simplification.

## 7. B2 assessment (ATLAS decides the verdict)

Evidence supports OHM as a VERIFIED-candidate dataset for the
commercial path, subject to ATLAS's decisions on: (1) the CC BY
4.0 attribution obligation for 273 member ways (credits record
required); (2) pinned-extract + hash registry ingestion with
clipping/simplification; (3) the Spain–Portugal modern-geometry
caveat (§3) and the unchecked items (§5.3). No accuracy defect
was found in 53 probes; the Thrace defect that rejected
historical-basemaps is absent; the license is explicitly stated
and per-element verifiable. B2 does NOT issue the verdict — the
MissingHistoricalMapData gate stays in force until ATLAS rules.

## 8. Evidence files (all under `acceptance_loop/map_research/`)

- `ohm_1914_query.overpassql` — the exact query (re-runnable).
- `ohm_1914_europe_response.json` — raw API response (47.1 MB,
  SHA-256 in §1). Research-only; never a production asset.
- `ohm_member_license_query.overpassql` — member-license query.
- `ohm_member_license_response.json` — 312 licensed member ways.
- `ohm_analyze_1914.py` — stitching + probe analysis (stdlib).
- `ohm_1914_analysis.json` — relation inventory, coverage table,
  53 probe results with raw hit names.
- This file: `OHM_EVIDENCE_B2.md`.

References R1–R7: see B's `VERIFICATION_EVIDENCE.md` §5 header
(Euratlas R1; Alsace-Lorraine R2/R3; Bosnia R4/R5; Treaty of
Constantinople R6/R7). R8–R11 are defined in §5.2 above. No
dataset author was contacted (per Mai: not yet).
