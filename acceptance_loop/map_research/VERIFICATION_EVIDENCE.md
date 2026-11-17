# Historical Map Dataset — Verification Evidence

**Candidate:** `world_1914.geojson` from `aourednik/historical-basemaps`
**Researched by:** Subagent B (environment/cinematography + historical map research)
**Date:** 2026-11-12
**Status:** DRAFT evidence for ATLAS. **B recommends REJECT for the commercial production path** (see §7).
ATLAS owns the license verdict and the registry entry; this document is evidence, not the verdict.

---

## 1. Repository inspected

| Item | Value |
|---|---|
| Repository URL | https://github.com/aourednik/historical-basemaps |
| Inspection clone (read-only) | `~/workspace/external/historical-basemaps-study/` |
| HEAD commit inspected | `4b5039e50d8d2464b065bd76ad6086cd4597108d` ("Update README.md", 2026-11-02 23:38:51 +0100) |
| File inspected | `geojson/world_1914.geojson` (1,324,797 bytes, 184 lines) |
| SHA-256 of file | `5adf01da9a7c25c97d89236a90abe7c79ebe04f9dfe01f0cb975775172ad0caf` |
| Latest commit touching the file | `1c2afda` "fix: Align Finnish borders 1914-1930 with historical developments" |
| Other commits touching the file | `6b2937c` "DWH3-299: Name corrections .", `514abfd`/`e922bdd`/`78e4de5` "Austrian Empire…", `5c19d4a` "Hong Kong", `0f08e20` "Tuʻi Tonga", `1e1daeb` "Khanates", `3536c53` "1914, 1920, Empire of Japan", `89db540` geometry rewind fix, `26b84ea` (2021-09-26) "Great lakes, folder reorganization" |
| Repo contents | 212 files: `geojson/`, `svg/`, `index.json`, `LICENSE`, `README.md`, `CONTRIBUTING.md`, `lib/`, `scripts/`, `examples/`, `img/` |
| `index.json` 1914 entry | `{"year": 1914, "filename": "world_1914.geojson", "countries": [...]}` — a filename index only; no source, version, or license fields |

**No commit in the file's history names an original data source.** The history shows incremental fixes
(name corrections, border alignments) but no import commit with a source attribution. See §3 GAP-1.

---

## 2. License evidence (quoted exactly)

### 2.1 The LICENSE file

The repository root contains a `LICENSE` file (35,147 bytes) whose header reads:

> GNU GENERAL PUBLIC LICENSE
> Version 3, 29 June 2007
>
> Copyright (C) 2007 Free Software Foundation, Inc. <http://fsf.org/>

It is the standard, unmodified GPL-3.0 license text. **Nothing in the file states what it applies
to** — it does not mention the GeoJSON data, the SVG files, or the code separately.

### 2.2 No data-license statement anywhere in the repo

Grep of `README.md` + `CONTRIBUTING.md` for `license | copyright | public domain | creative
commons | attribution` returned **zero matches**. There is:

- no statement that GPL-3.0 covers the geographic data (as opposed to the repository's code/scripts);
- no separate data license (no CC0, CC BY, ODbL, or public-domain dedication);
- no per-file license header in `geojson/world_1914.geojson`;
- no `source`, `attribution`, `license`, or `provenance` key in ANY feature's properties
  (verified programmatically over all 177 features; properties are only
  `NAME`, `ABBREVN`, `SUBJECTO`, `BORDERPRECISION`, `PARTOF`).

### 2.3 The author's draft warning (README.md, line 7, exact text)

> This historical boundaries project aims at providing ready-to-use base maps for mapping historical
> data. It is __work in progress__: verify the maps by comparison to other sources before using in
> academic work. If you see errors, report them in the "issues" section.

### 2.4 Credits (README.md, lines 110–112, exact text)

> ## Credits
>
> This project started as a collection of basemaps collected, adapted and converted from diverse
> sources, sometimes only available through the wayback machine. Among these sources, anonymous
> students from the "ThinkQuest Team C006628".

No per-source list, URL, version, or license is given for any of the "diverse sources".

### 2.5 CONTRIBUTING.md caveats (exact text)

> Maps are in WGS 84 geographic projection EPSG:4326. Coordinates are recorded in LatLon. Some show
> a 20 km shift. This must yet be corrected.

> Precision: please keep in mind that these files are intended for maps at the scale of a continent
> or the whole world. They should remain generalized enough to achieve file size below 3 MB.

### 2.6 License conclusion (evidence summary, NOT the verdict)

- A GPL-3.0 text is present, but **no evidence in the repo states that it covers the data**.
- The data's own provenance is described only as "diverse sources", partly anonymous, partly
  Wayback-Machine-only. The license status of those underlying sources is **unestablished**.
- Per the project rule ("Do not assume a GPL repository automatically guarantees every included
  dataset is correctly licensed" and "If licensing cannot be verified, reject"), the licensing
  evidence is **INSUFFICIENT for commercial use**. ATLAS's LicenseValidator must decide; the
  missing evidence is named in §7.

---

## 3. Provenance chain

| Link | Status | Evidence |
|---|---|---|
| Repository author/curator | ESTABLISHED | GitHub user `aourednik` (André Ourednik); repo README + commit history |
| Original data source(s) for `world_1914.geojson` | **GAP-1 — MISSING** | No source named in README, CONTRIBUTING, commit messages, `index.json`, or feature properties. README says only "diverse sources" (§2.4). |
| Source URLs + versions | **GAP-2 — MISSING** | None recorded anywhere in the repo for the 1914 file. |
| ThinkQuest Team C006628 material | **GAP-3 — UNVERIFIABLE** | Named in Credits as one source, described as "anonymous students"; no URL, no version, no license. ThinkQuest was a student web-competition archive; the material's license status cannot be established from the repo. |
| Wayback Machine sources | **GAP-4 — UNVERIFIABLE** | Mentioned only as "sometimes only available through the wayback machine"; no URLs captured. |
| Transformation history | PARTIAL | Commit history shows incremental edits (name corrections, Finnish/Austrian border fixes); the original import/conversion step is not in the inspected history (earliest found commit `26b84ea` is a reorganization, not data creation). |
| Third-party dependencies of the data | UNKNOWN | Cannot be established without the source chain. The repo's `lib/`/`scripts/` are code dependencies, not data provenance. |

**No link in the chain was filled by inference.** Every missing link is recorded above as a GAP.

---

## 4. Geometry sanity (measured, stdlib-only — no shapely/fiona/geopandas on this VM)

Script: `verify_1914_geometry.py` (this directory). Output: `geometry_check_1914.json`.
Re-probes: `reprobe_1914.json` (17 additional points, re-run 2026-11-12, reproduced exactly).

| Check | Result |
|---|---|
| File size | 1,324,797 bytes |
| SHA-256 | `5adf01da9a7c25c97d89236a90abe7c79ebe04f9dfe01f0cb975775172ad0caf` |
| CRS (file header) | `urn:ogc:def:crs:OGC:1.3:CRS84` (lon/lat, WGS 84) |
| Features | 177 |
| Polygons | 483 |
| Rings | 485 |
| Vertices | 35,608 |
| Geometry types | `MultiPolygon` only |
| Longitude range | [−180.0, 180.0] |
| Latitude range | [−90.0, 83.5791] |
| Unclosed rings | 0 |
| Degenerate rings (< 4 points) | 0 |
| Duplicate consecutive points | 1 |
| Self-intersection | **UNCHECKED** — no geometry library available on this VM; recorded as unchecked, not assumed valid |
| Route / line / point features | **0** — the file contains country polygons only. No route geometries exist; any route animation must come from script data or an explicitly illustrative route, never from this file |
| `BORDERPRECISION` | 3 for every inspected polity feature |
| Features with NULL `NAME` | **33** — one Antarctica polygon (bbox [−180, −90, 180, −63.2]) + 32 unnamed island polygons (Scottish isles, Greek isles, Isle of Man, Faroes, etc.). The renderer MUST handle NULL names (skip label, still fill polygon) |
| Russian Empire features | 2 (antimeridian split — expected, not an error) |
| Serbia geometry | Present as a polygon feature; a Munich→Serbia route corridor does NOT exist as geometry in this file |

### Point-in-polygon method

Ray-casting point-in-polygon with bounding-box prefilter, holes respected. 36 signature points in the
first round + 17 re-probe points. First round: **31/36**. The 5 first-round misses were
investigated individually (see §5.3 and §5.4): 3 were coastal-probe artifacts (resolved by inland
re-probes, 6/6 correct), 1 was a Bosphorus strait/coastline gap, and 1 cluster is the confirmed
Thrace defect.

---

## 5. Historical accuracy vs independent references

References used (all fetched 2026-11-12; URLs verbatim):

- **R1 — Euratlas Periodis** (scholarly historical atlas, C. Nussli):
  https://www.euratlas.net/history/europe/ — 21 centennial maps with gazetteer. NOTE: Euratlas
  images are "No commercial use" — used here ONLY as a reading/comparison reference, never
  redistributed. Its maps are centennial (1900, 2000), so the 1900 map predates the Balkan Wars
  and does NOT show the post-1913 Thrace settlement; it is a reference for the general
  empire-level picture only.
- **R2 — Wikipedia, "Alsace–Lorraine"**: https://en.wikipedia.org/wiki/Alsace%E2%80%93Lorraine —
  "a territory of the German Empire between 1871 and 1918… formally ceded by France under the
  Treaty of Frankfurt (1871)."
- **R3 — Wikipedia, "Annexations of Alsace–Lorraine"**:
  https://en.wikipedia.org/wiki/Annexations_of_Alsace%E2%80%93Lorraine — confirms the 1871
  cession (Bas-Rhin, Haut-Rhin, Moselle) and 1871–1918 German administration.
- **R4 — Wikipedia, "Bosnian Crisis"**: https://en.wikipedia.org/wiki/Bosnian_crisis —
  "erupted on 5 October 1908 when Austria-Hungary announced the annexation of Bosnia and
  Herzegovina… In April 1909, the Treaty of Berlin was amended to reflect the fait accompli."
- **R5 — Wikipedia, "Austro-Hungarian rule in Bosnia and Herzegovina"**:
  https://en.wikipedia.org/wiki/Bosnia_and_Herzegovina_in_Austria-Hungary — "Condominium of
  Bosnia and Herzegovina… 1878–1918… In 1908, Austria-Hungary… formally annex[ed] the occupied
  zone."
- **R6 — Wikipedia, "Treaty of Constantinople (1913)"**:
  https://en.wikipedia.org/wiki/Treaty_of_Constantinople_(1913) — signed 29 September 1913;
  "Bulgaria acknowledged Ottoman gains of Adrianople (modern Edirne), Kırklareli and Didymoteicho
  and the surrounding territory"; "The Ottomans however were able to recover Eastern Thrace during
  the Second Balkan War."
- **R7 — Springer, İçduygu & Sert, "The Changing Waves of Migration from the Balkans to Turkey"**
  (scholarly chapter, citing Anderson & Hershey 1918):
  https://link.springer.com/chapter/10.1007/978-3-319-13719-3_5 — "Bulgaria acknowledged Ottoman
  gains of Edirne, Kırklareli, and Demotika (Didimoteicho) and the surrounding territory."

### 5.1 Per-polity verification table (16 required polities)

| # | Polity (required) | Feature NAME in file | Probe points → result | Verdict | References |
|---|---|---|---|---|---|
| 1 | German Empire | `German Empire` | Berlin ✓, Munich ✓, Strasbourg ✓, Königsberg ✓, Poznań ✓ | CONSISTENT — Alsace-Lorraine inside Germany (R2, R3); East Prussia + Prussian Poland inside Germany; no modern-Germany border | R1, R2, R3 |
| 2 | Austria-Hungary | `Austro-Hungarian Empire` | Vienna ✓, Budapest ✓, Prague ✓, Kraków ✓, Sarajevo ✓ | CONSISTENT — Bosnia inside Austria-Hungary per 1908 annexation (R4, R5); Galicia inside; no modern Austria/Hungary/Czech borders | R1, R4, R5 |
| 3 | Russian Empire | `Russian Empire` (2 features) | St. Petersburg ✓, Moscow ✓, Warsaw ✓ | CONSISTENT — Congress Poland inside Russia (no Poland feature exists); Finland modeled as `Grand Duchy of Finland` with SUBJECTO `Russia` ✓ | R1 |
| 4 | France | `France` | Paris ✓; Strasbourg NOT in France ✓ | CONSISTENT — post-1871 border (R2, R3) | R1, R2, R3 |
| 5 | Belgium | `Belgium` | Brussels ✓ | CONSISTENT | R1 |
| 6 | Netherlands | `Netherlands` | Amsterdam ✓ | CONSISTENT | R1 |
| 7 | Luxembourg | `Luxembourg` | Luxembourg City ✓ | CONSISTENT | R1 |
| 8 | Switzerland | `Switzerland` | Bern ✓ | CONSISTENT | R1 |
| 9 | Italy | `Kingdom of Italy` | Rome ✓ | CONSISTENT — period-appropriate name | R1 |
| 10 | Serbia | `Serbia` | Belgrade ✓ | CONSISTENT — geometry present. Route corridor: NO route geometries in file (§4) | R1 |
| 11 | Montenegro | `Montenegro` | Cetinje ✓ | CONSISTENT | R1 |
| 12 | Romania | `Romania` | Bucharest ✓ | CONSISTENT | R1 |
| 13 | Bulgaria | `Bulgaria` | Sofia ✓; **Edirne ✗, Edirne-east ✗, Edirne-west ✗, Thrace interior ✗, Bosphorus west bank ✗** | **DEFECT — Eastern Thrace overreach** (see §5.2). Sofia correct; the Bulgaria polygon extends into territory that was Ottoman in 1914 | R6, R7 |
| 14 | Greece | `Greece` | Athens ✓, Thessaloniki ✓ | CONSISTENT — Thessaloniki Greek since 1913 (post-Balkan-Wars settlement reflected) | R1, R6, R7 |
| 15 | Ottoman Empire | `Ottoman Empire` | Bursa ✓, Ankara ✓, Bosphorus east bank ✓; **Edirne ✗, Thrace interior ✗, Bosphorus west bank ✗** | **DEFECT — Eastern Thrace missing** (see §5.2). Anatolian + east-bank geometry correct | R6, R7 |
| 16 | United Kingdom | `United Kingdom of Great Britain and Ireland` | London ✓, Dublin ✓ | CONSISTENT — period-appropriate name incl. Ireland (pre-1922) | R1 |

**Modern-only names verified ABSENT** (10/10): Poland, Germany, Austria, Czechoslovakia,
Yugoslavia, Republic of Turkey, Turkey, Czech Republic, Slovakia, Hungary. No modern
Germany/Austria/Poland borders exist in the file.

**Additional polities probed (context, not required):** Albania present, Tirana ✓ (independence
proclaimed 1912 — consistent); Denmark, Norway, Sweden, Spain, Portugal present, inland probes ✓
(see §5.3).

### 5.2 CONFIRMED DEFECT — Eastern Thrace assigned to Bulgaria, not the Ottoman Empire

Five probe points in Eastern Thrace all fall inside the `Bulgaria` polygon, when in 1914 they
belonged to the Ottoman Empire:

| Probe | Coordinates (lon, lat) | File says | History says |
|---|---|---|---|
| Edirne / Adrianople | 26.55, 41.68 | Bulgaria | Ottoman Empire |
| Edirne-east | 26.8, 41.7 | Bulgaria | Ottoman Empire |
| Edirne-west | 26.2, 41.7 | Bulgaria | Ottoman Empire |
| Thrace interior | 27.5, 41.3 | Bulgaria | Ottoman Empire |
| Bosphorus west bank (European Constantinople) | 28.9, 41.05 | Bulgaria | Ottoman Empire |

**Two independent references agree** (R6 + R7, quoted in §5 header): the Treaty of Constantinople,
signed 29 September 1913 after the Second Balkan War, has "Bulgaria acknowledged Ottoman gains of
Adrianople (modern Edirne), Kırklareli and Didymoteicho and the surrounding territory." The
Ottomans had recovered Eastern Thrace during the Second Balkan War (July 1913). The file's
Bulgaria/Ottoman border therefore appears to reflect the **First** Balkan War outcome (Treaty of
London, May 1913, Enos–Midia line) rather than the September 1913 settlement that defined the
1914 situation.

**Scope note:** this defect is OUTSIDE the Hitler Ep01 map's required focus (Serbia + the Munich
route corridor). It does not affect the Ep1 scene's required geography. It MUST still be recorded
in `known_limitations`, and the geometry must NOT be silently "fixed" by inventing a border — any
correction must come from the upstream author or a verified alternative dataset.

**Disposition for ATLAS:** if this dataset were ever admitted, the Thrace polygon pair
(Bulgaria/Ottoman) would need an explicit `DISPUTED/INCORRECT — DO NOT RENDER AS 1914` flag, or the
map frame must exclude Eastern Thrace. B does not recommend admission (§7).

### 5.3 Coastal-probe artifacts (investigated, NOT defects)

Three first-round misses were probe-placement artifacts on generalized coastlines, resolved by
inland re-probes (all 6/6 correct, `reprobe_1914.json`):

| First-round miss | Inland re-probe | Result |
|---|---|---|
| Copenhagen (12.57, 55.68) — no hit | Zealand (11.9, 55.5), Jutland (9.5, 56.0) | Denmark ✓✓ |
| Stockholm (18.07, 59.33) — no hit | Inland (16.5, 59.0), Uppsala (17.64, 59.86) | Sweden ✓✓ |
| Lisbon (−9.14, 38.72) — no hit | Inland (−8.0, 39.0), Coimbra (−8.43, 40.21) | Portugal ✓✓ |

The Istanbul probe (28.98, 41.01) hit NO polygon — it falls in the Bosphorus strait gap between
the generalized coastline polygons. Consistent with the file's stated continent-scale
generalization (§2.5), not a separate defect; the west-bank/east-bank probes in §5.2 carry the
Thrace finding.

### 5.4 DISPUTED / modeling caveat — Caucasus (does not affect the 16 required polities)

Tbilisi → `Georgia`, Yerevan → `Armenia`, Baku → `Azerbaijan`, each as a separate feature with
SUBJECTO equal to itself (sovereign-looking). In 1914 these territories were Russian Empire
governorates (Tiflis, Erivan, Baku) with the southern Caucasus partly Ottoman. The file mixes
political and cultural regions — the README's own title scope is "countries and cultural regions".
Recorded as a **modeling choice / DISPUTED**, not a rendering blocker for European maps, but a
Caucasus frame from this file would overstate the sovereignty of Georgia/Armenia/Azerbaijan in 1914.

### 5.5 UNCERTAIN items (explicitly recorded)

- **U1 — Exact border-line precision:** the author warns of a "20 km shift" in some coordinates
  (§2.5) and continent-scale generalization. Point tests validate polygon *membership*, not
  border-line accuracy. Border geometry should be treated as approximate at city scale.
- **U2 — Self-intersection / topology:** UNCHECKED (no geometry library on this VM). Ring closure
  and degeneracy were checked (0/0); overlaps/gaps between neighbours were NOT checked.
- **U3 — Non-European regions:** not verified. Only the 16 required European polities + the
  context probes above were checked. The file is a world file; its Africa/Asia/Americas borders
  were not assessed.
- **U4 — Valid date within 1914:** the file is named `world_1914` with no month/day qualifier.
  The Thrace defect (§5.2) shows the file is not a consistent snapshot of any single 1914 date
  for that border. `valid_from`/`valid_to` cannot be asserted more precisely than "1914 (year)".

---

## 6. What the file does NOT contain (renderer implications)

1. **No route geometries** (0 line/point features). Route animation must use script-supplied
   waypoints or an explicitly labeled illustrative route — never an invented "documented" route.
2. **No city/location markers.** Munich, Belgrade, etc. must be placed from script/location data.
3. **No labels beyond NAME.** Vietnamese labels must come from the pipeline's label renderer +
   script data, not from the file.
4. **33 NULL-name polygons** must render without a label (§4).
5. **No attribution/source metadata** inside the file (§2.2) — attribution, if the dataset were
   used, would have to be constructed from repo-level facts only, which is itself part of the
   licensing gap.

---

## 7. Recommendation (B recommends; ATLAS decides)

**B RECOMMENDATION: REJECT for the commercial production path.**

Two independent grounds, either sufficient on its own:

**(a) License / provenance unverifiable (decisive).** The GPL-3.0 text in the repo does not state
that it covers the geographic data; the README/CONTRIBUTING contain no license statement at all;
the data derives from unnamed "diverse sources", partly anonymous students, partly Wayback-Machine
material, with no source URLs, versions, or licenses anywhere in the chain (§2, §3). Per Mai's
rule — "Do not assume a GPL repository automatically guarantees every included dataset is
correctly licensed. If licensing cannot be verified, reject and research another candidate" —
this dataset cannot enter the commercial asset library on the available evidence.

**Missing evidence that could change this:** (i) a written statement from the repository author
that the GeoJSON data is released under a named license permitting commercial use, modification,
and redistribution (or a public-domain dedication), covering the 1914 file specifically; or
(ii) identification of the original source dataset(s) with a verifiable commercial-compatible
license covering the geometries used; or (iii) a replacement candidate dataset with a clean,
documented license chain (e.g., an explicitly CC0/CC BY/ODbL historical-boundaries dataset whose
license is stated to cover the data).

**(b) Confirmed historical defect.** The Bulgaria/Ottoman border in Eastern Thrace contradicts the
Treaty of Constantinople (29 September 1913), confirmed by two independent references (§5.2).
The author's own draft warning and 20 km shift caveat (§2.3, §2.5) reinforce that this file is
not a verified 1914 snapshot. The defect is outside the Ep1 focus, but a dataset admitted to a
"historical storytelling engine suitable for commercial YouTube production" must not carry a
known wrong border without an explicit flag — and the geometry must not be hand-fixed by
inventing borders.

**Accuracy summary if ATLAS weighs a scoped exception:** presence/names of all 16 required
polities are correct; 31/36 first-round probes + 6/6 coastal re-probes correct; the only
confirmed errors are the Thrace cluster (§5.2) and the Caucasus modeling caveat (§5.4). B's
position remains REJECT on ground (a) regardless of the accuracy picture.

**Next research step for ATLAS (not done by B):** research an alternative 1914-boundaries
candidate with a documented data license (candidates NOT evaluated by B; do not treat this as an
endorsement of any specific source). The `MissingHistoricalMapData` gate stays in force until a
VERIFIED dataset enters the registry — the Ep1 re-render remains correctly blocked on the map
until then.

---

## 8. Evidence files

| File | Contents |
|---|---|
| `verify_1914_geometry.py` | Stdlib geometry + point-probe script (re-runnable) |
| `geometry_check_1914.json` | 177 features, ranges, ring checks, 36 first-round probes (31/36) |
| `reprobe_1914.json` | 17 re-probe points: 6 coastal re-probes, 8 Thrace/Ottoman probes, 3 Caucasus probes |
| `verification_report.json` (DRAFT) | Registry-shaped draft for ATLAS to finalize; `verification_status: UNDER_REVIEW`, `b_recommendation: REJECT` |

All measurements in this document are reproducible from the inspection clone at
`~/workspace/external/historical-basemaps-study/` at HEAD `4b5039e50d8d2464b065bd76ad6086cd4597108d`.
