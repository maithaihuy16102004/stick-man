# Test F — Subagent B Report: Cyclops Forge Environment + Historical Map Verification

**Agent:** Subagent B (environment/cinematography + historical map research)
**Date:** 2026-11-12
**Working tree:** `~/workspace/agent` (package `ai_clip_studio`)
**Status:** Both workstreams complete. No GitHub push. No forbidden files modified.
No writes under `assets/`. No AI-generated video — all proofs are code-rendered frames.

---

## 1. Workstream 1 — Cyclops forge environment (Test F)

### 1.1 What was built

**Forge identity (FORGE archetype, `environment_v2.py`).** Six new elements, all
P-S5-valid (attachment validation clean, `[]`):

| Element | Kind / layer | Attachment | Purpose |
|---|---|---|---|
| `firemouth_core` | fire / BG | overlaps `firemouth` | brighter core at the glow-source position — the light made visible |
| `hot_ingot` | ingot / MG | on_top of `anvil_top` | glowing workpiece on the anvil |
| `quench_steam` | steam / MG | suspension: "steam rises from the quench barrel" | quench barrel reads as hot/used |
| `coal_pile` | coal / BG | on_ground beside furnace | fuel stock |
| `bench_hammer` | hammer / MG | on_top of `bench_top` | bench tool |
| `bench_tongs` | tongs / MG | on_top of `bench_top` | bench tool |

Package now has **30 elements** (was 24): BG 14 / MG 14 / FG 2. Selected from the
REAL Zeus traits (`LOC_DIVINE_FORGE` via the V1 parser) with the T4 "street"
hijack still impossible (a defaulted `location_keyword: "street"` still selects
FORGE — regression-tested). Composition distinctness is measured, not asserted:
kinds `furnace, fire, anvil, bellows, ingot, coal, tongs, hammer` are present in
FORGE and absent from both `EUROPEAN_STREET_1900` and `SHOPHOUSE_STREET`;
no `facade / lamp_post / awning / sign_board / shopfront` kind exists in FORGE.

**Lighting — forge glow as a real light source (`lighting.py` + `environment_v2.py`).**
The FORGE archetype declares a JSON-safe point light, emitted in the package as
`point_lights: [{id: "forge_mouth_glow", position: (-3.2, 1.0, -5.75) — exactly
the firemouth centre, intensity: 1.2, falloff_k: 0.08, color: (255, 140, 40)}]`.
The existing `renderer25d` point-light physics (`1/(1+k·d²)` + Lambert cosine)
does the work — no new physics, no vignette, no fake glow sprite:

- `rig_for(light_spec, points=None)` — backward compatible; points may be
  `PointLight` objects or spec dicts (`point_light_spec_to_light`).
- `shade_with_points(base, rig, point, normal)` — ambient+key shade neutrally
  (exactly the old `shade_color`), each point light ADDS `irradiance × base ×
  (light_color/255)`. With no point lights the result is **bit-identical** to
  the old path (asserted by test). Used by all three draw functions
  (box / gable prism / blob). Textured faces keep brightness-only shading via
  the total irradiance (see §1.4).
- Ground: `_paint_ground(..., rig=rig)` subdivides each band into 8 strips
  across x when the rig has point lights, each strip tinted by
  `point_light_gain` at its ground midpoint. The SAME band texture is sliced
  (pattern scale/continuity preserved; only the tint varies). With no point
  lights the output is exactly the previous single-quad path.
- Measured effect of the forge light alone (medium viewpoint, 960×540):
  mean luminance **49.32 (stripped) → 60.53 (lit)**; floor 2 m from the mouth
  tints (70,62,56) → (97,75,59); floor 12 m away unchanged.

**Electrical-illumination response — `energy_glow` consumer (`lighting.py`).**
`render_environment(..., energy_glow={intensity, color, radius,
source_position})` appends one calibrated point light to the rig:

- `validate_energy_glow` — strict, fails loudly (missing key / wrong type /
  NaN / intensity outside [0,1] / radius ≤ 0 / bad color all raise
  `ValueError`). A malformed record must never render a wrong glow silently.
- `energy_glow_to_point_light` — intensity scales linearly to
  `ENERGY_GLOW_PEAK_INTENSITY = 2.0`; falloff calibrated so irradiance at
  `radius` is exactly 5% of peak (`k = 19/r²`, verified by test to 6 decimals).
  The consumer does NOT assume a hue — the record's color is the light color.
- `add_point_light_tint` / `point_light_gain` — the additive pass for
  already-lit colours, provided for ATLAS's character-shading wiring in
  `product_renderer` (see §3).
- **ASSUMPTION (documented, per task): Agent A had NOT delivered the
  `energy_glow` producer when this consumer was written** (grep: zero hits for
  `energy_glow` in the tree on 2026-11-12). The consumer is defined against the
  exact agreed dict shape; the proof clip drives it with a synthetic record
  (values in §1.3). If A's producer uses a different shape, the validator will
  reject it loudly at integration — that is the intended behavior, not a silent
  mismatch.

**FG/BG composition (P-S12).** Foreground barrel + crate (fitted per viewpoint
with `fit_foreground_to_frustum`, reference = the shot camera), midground anvil
station, background forge mouth + walls. Validated with an anvil-station
standing box (1.8 m figure at x=0.6, z=−3.2, projected — derived, not
hardcoded pixels):

| Viewpoint | FG ok | Errors | barrelFG edge/area | crateFG edge/area | Overlap |
|---|---|---|---|---|---|
| establishing | True | [] | 0.221 / 0.023 | 0.170 / 0.018 | none |
| medium | True | [] | 0.429 / 0.036 | 0.352 / 0.020 | none |

Establishing edge fractions sit inside the 10–25% staging band; medium sits
outside it (informational only, not an error). Frustum culling: 0 culled at
both viewpoints. Note: fitting MUST use the establishing/eye-level reference
pattern (the proof script's pattern); a close camera targeted at the anvil
station puts the FG elements behind the camera and the fit cannot help — that
case is the pipeline's `frustum_cull` job, not a composition defect.

### 1.2 Files changed (Workstream 1)

- `ai_clip_studio/lighting.py` — `rig_for` points param; `validate_energy_glow`,
  `energy_glow_to_point_light`, `point_light_spec_to_light`,
  `point_light_gain`, `shade_with_points`, `add_point_light_tint`,
  `ENERGY_GLOW_PEAK_INTENSITY`, `ENERGY_GLOW_EDGE_FRACTION`; module docstring.
- `ai_clip_studio/environment_v2.py` — FORGE `point_lights` declaration;
  `build_environment` emits `point_lights` (incl. `[]` in the MAP return);
  6 new `_build_forge` elements; draw chain uses `shade_with_points`;
  `_paint_ground` rig-aware band glow (`_paint_ground_band_glow`,
  `_tint_texture_slice`, `_GROUND_GLOW_SEGMENTS = 8`);
  `render_environment(..., energy_glow=None)`.
- `ai_clip_studio/tests/test_testf_environment.py` — NEW, 25 tests.
- `ai_clip_studio/paint_textures.py` — NOT modified (no new painter needed;
  the `dark_stone` ground painter already existed).

### 1.3 Proofs (all under `acceptance_loop/cinematic_upgrade/testf_b/`)

Proof script: `proof_testf_environment.py` (re-runnable; builds from the real
Zeus script, renders, measures, encodes).

| File | Contents |
|---|---|
| `forge_establishing.png` / `forge_medium.png` | 1920×1080 stills, real Zeus traits, fitted FG, forge light on |
| `forge_pulse_clip.mp4` | **3.5 s, 1920×1080, 24 fps, h264, 84 frames, silent** — FIXED medium camera; ONLY the synthetic `energy_glow` intensity varies: 0.0 (1.0 s) → ramp → 1.0 hold (1.0 s) → ramp down → 0.0 (0.5 s). Record: color (120,180,255), radius 6.0, source (0.6,1.2,−2.5) |
| `forge_pulse_f000.png` / `f047.png` / `f083.png` | before / peak / after key frames |
| `forge_pulse_marked.png` | peak frame with the 3 measurement patches outlined |
| `forge_pulse_contact_sheet.png` / `forge_stills_contact_sheet.png` | contact sheets |
| `pulse_frames/f000–f083.png` | all 84 rendered frames (re-measurement evidence) |
| `measurements.json` | per-frame patch measurements + composition + package facts |

**Measured glow response** (phase means over the clip; "before" = frames 0–23,
"peak" = 36–59, "after" = 72–83; patches are world-anchored 60×60 px):

| Patch | Luminance before → peak (Δ) | Blue−Red before → peak (Δ) | After − before |
|---|---|---|---|
| anvil_top | 73.29 → 121.71 (**+48.42**) | −38.02 → −13.87 (**+24.15**) | 0.0 / 0.0 |
| floor_anvil | 47.43 → 58.58 (+11.15) | −13.05 → −6.80 (+6.25) | 0.0 / 0.0 |
| floor_forge_pool (control) | 60.70 → 65.26 (+4.56) | −28.23 → −26.06 (+2.17) | 0.0 / 0.0 |

Reading: the pulse brightens AND cools the anvil strongly (+48 luminance,
+24 blue shift), lifts the nearby floor moderately, and barely touches the
distant forge pool (which stays warm — the forge light is constant). After the
pulse the image returns to the before-state EXACTLY (0.0 deltas), confirming
determinism and that the response is purely the light. The effect is visible
in the contact sheet: the anvil glows blue at peak while the furnace stays warm.

### 1.4 Limits (honest)

- **No characters in these proofs.** Character shading under point lights is
  ATLAS's wiring in `product_renderer` (helpers provided, §3). The anvil/floor
  response is proven; the character response is not yet rendered anywhere.
- **Textured faces get brightness-only point shading.** `paste_textured_quad`
  scales the pre-painted texture by total irradiance (which includes point
  lights), so textured walls brighten near the light but do not hue-shift.
  Flat-fill faces (most forge elements at shot scale) get the full tint.
  Unifying this needs a tinted-texture path in `paint_textures.py` — deferred,
  not faked.
- **Fire blobs shade by their own light.** The firemouth sits at the light
  position, so it saturates toward bright amber. No separate emissive-material
  concept exists; the result reads as glowing fire, which is the desired look.
- **No heat-shimmer effect.** Shimmer would be an animated distortion; no fake
  overlay was added. The glow falloff is the real mechanism.
- **No Motion Canvas emission of point lights.** `pkg["point_lights"]` is
  JSON-safe and ready for the emitter; wiring it into `motioncanvas25d` is
  ATLAS's (the emitter already tolerates new env keys but drops some layout
  data — known fidelity gap, unchanged by this work).
- The clip is SILENT (environment proof only; no TTS/SFX in scope for B).

---

## 2. Workstream 2 — Historical map dataset verification (evidence, NOT the verdict)

Full evidence: `acceptance_loop/map_research/VERIFICATION_EVIDENCE.md`.
Draft registry record: `acceptance_loop/map_research/verification_report.json`
(`verification_status: UNDER_REVIEW`, `b_recommendation: REJECT` — ATLAS decides).

### 2.1 Candidate inspected

`aourednik/historical-basemaps`, file `geojson/world_1914.geojson`, inspected
at HEAD `4b5039e50d8d2464b065bd76ad6086cd4597108d` (read-only clone at
`~/workspace/external/historical-basemaps-study/`).
SHA-256 `5adf01da9a7c25c97d89236a90abe7c79ebe04f9dfe01f0cb975775172ad0caf`,
1,324,797 bytes.

### 2.2 License / provenance finding (decisive ground for REJECT)

- The repo `LICENSE` file is the unmodified GPL-3.0 text — but **nothing
  states it covers the geographic data** (vs the code/scripts).
- `README.md` + `CONTRIBUTING.md` contain **zero** mentions of
  license/copyright/public-domain/CC/attribution. No per-file license header.
  No `source`/`attribution`/`license`/`provenance` key in ANY of the 177
  features (verified programmatically).
- Credits (exact): "This project started as a collection of basemaps
  collected, adapted and converted from diverse sources, sometimes only
  available through the wayback machine. Among these sources, anonymous
  students from the 'ThinkQuest Team C006628'." No source list, URLs, versions,
  or licenses. No commit in the file's history names an original data source.
- Author's draft warning (exact): "It is __work in progress__: verify the maps
  by comparison to other sources before using in academic work."
- Precision caveat (exact): "Some show a 20 km shift. This must yet be
  corrected." Files are generalized for continent/world scale (< 3 MB).
- **Result: data licensing is UNVERIFIABLE from repo evidence.** Per Mai's
  rule ("Do not assume a GPL repository automatically guarantees every
  included dataset is correctly licensed. If licensing cannot be verified,
  reject"), B recommends REJECT. Missing evidence that could change this is
  named in the evidence doc §7 (author's written data-license statement, or
  identification of the original sources with a verifiable commercial-
  compatible license, or a replacement candidate with a clean license chain).

### 2.3 Historical accuracy (measured, ≥2 independent references)

Geometry (stdlib-only script `verify_1914_geometry.py`, output
`geometry_check_1914.json`; re-probes in `reprobe_1914.json`): 177 features,
483 polygons, 35,608 vertices, `MultiPolygon` only, lon [−180,180],
lat [−90,83.58], 0 unclosed / 0 degenerate rings, 1 duplicate consecutive
point, **self-intersection UNCHECKED** (no geometry library on the VM —
recorded as unchecked), **0 route/line/point features** (no route geometries
exist — routes must come from script data or an explicitly illustrative
route), **33 NULL-name features** (Antarctica + unnamed isles — renderer must
handle NULL names), Russian Empire split in 2 features (antimeridian).

Point-in-polygon probes (ray casting, holes respected): **31/36 first round**;
the 3 coastal misses resolved by inland re-probes (6/6). All 16 required
polities present with period-appropriate names; all 10 modern-only names
absent (no Poland/Germany/Austria/Czechoslovakia/Yugoslavia/Turkey/etc.).
Signature features confirmed: Strasbourg → German Empire (Alsace-Lorraine,
1871–1918), Sarajevo → Austro-Hungarian Empire (Bosnia, annexed 1908),
Warsaw/Poznań/Kraków → the three partition powers, Thessaloniki → Greece,
Dublin → United Kingdom of Great Britain and Ireland.

**CONFIRMED DEFECT — Eastern Thrace:** Edirne, Edirne-east/west, Thrace
interior, and the Bosphorus WEST bank all fall in the **Bulgaria** polygon;
in 1914 they were Ottoman Empire per the Treaty of Constantinople
(29 September 1913) — confirmed by TWO independent references (Wikipedia
treaty article + the Springer scholarly chapter by İçduygu & Sert, citing
Anderson & Hershey 1918). The file's border reflects the May 1913 Treaty of
London line instead. The defect is OUTSIDE the Ep1 map focus (Serbia + Munich
route) but must be recorded in `known_limitations`; the geometry must NOT be
hand-fixed by inventing borders. **Caucasus caveat:** Tbilisi/Yerevan/Baku
appear as sovereign Georgia/Armenia/Azerbaijan; in 1914 they were Russian
governorates (file mixes political + cultural regions — DISPUTED/modeling
choice, does not affect the 16 required polities).

References (all fetched 2026-11-12): Euratlas Periodis
(reading reference only — its images are non-commercial, never redistributed),
Wikipedia Alsace–Lorraine + Annexations + Bosnian Crisis + Austro-Hungarian
rule in Bosnia and Herzegovina + Treaty of Constantinople (1913), Springer
chapter 10.1007/978-3-319-13719-3_5. Full URLs + quotes in the evidence doc.

### 2.4 B recommendation

**REJECT for the commercial production path**, on two independent grounds:
(a) license/provenance unverifiable (decisive); (b) the confirmed Thrace
border defect + the author's own draft/precision warnings. Accuracy is
otherwise good (16/16 polities, 31/36 + 6/6 probes), but ground (a) alone
bars admission. The `MissingHistoricalMapData` gate correctly stays in force
until a VERIFIED dataset enters the registry — the Ep1 re-render remains
blocked on the map until then, by design. ATLAS owns the verdict, the
registry entry, and any alternative-candidate research (B evaluated no
alternative; none is endorsed).

---

## 3. What ATLAS must wire at integration

1. **Registry + LicenseValidator verdict** — finalize
   `map_research/verification_report.json` into `assets/maps/registry.json`
   (states: UNVERIFIED / UNDER_REVIEW / VERIFIED / REJECTED). B's evidence
   supports REJECT; the verdict is ATLAS's. If a future dataset is admitted:
   NULL-name handling in map labels, Thrace-defect disposition (flag or
   exclude), no route geometries in the file (routes from script data only).
2. **Per-frame `energy_glow` records** — Agent A's prop data must emit one
   record per frame (`{intensity, color, radius, source_position}`) for the
   bolt; `product_flow`/`product_renderer` passes it to `render_environment`
   per shot frame. The consumer validates loudly; any shape drift fails at
   integration, visibly. The synthetic proof values (color (120,180,255),
   radius 6.0, source at the anvil station) are placeholders, NOT production
   values — A owns the true source position (the bolt in hand) and envelope.
3. **Character shading under point lights** — in `product_renderer`, after the
   character's own fill is computed, apply `lighting.add_point_light_tint`
   (or `point_light_gain`) with the shot rig (package `point_lights` + the
   frame's `energy_glow` light) at each character's world position with an
   appropriate normal. B did not touch `product_renderer` (forbidden).
4. **Motion Canvas emitter** — `pkg["point_lights"]` is JSON-safe; emit as
   Three.js point lights in the 25D scene spec (ATLAS-owned emitter). The
   existing fidelity gap (emitter drops window-layout/landmark data) is
   unchanged; point lights would be a new emission, not a fix to that gap.
5. **Drive delivery** — upload the Test F B proofs + the map verification
   evidence to the CINEMATIC_ENGINE_UPGRADE folder per Mai §12 (ATLAS owns
   Drive delivery; B did not upload).
6. **NOT B's to fix (flagged, not touched):** the full-suite failure
   `test_trait_derivation.test_primitives_match_registry` — Agent A's new
   `hammer_strike` primitive in `animation/primitives.py` is missing from the
   trait-derivation sync list (`PRIMITIVE_NAMES`, still 34). A/ATLAS sync item;
   zero involvement of environment/lighting code (verified by grep).

## 4. Tests run

| Suite | Result |
|---|---|
| NEW `test_testf_environment.py` | **25/25 OK** (selection, composition distinctness, build/attachments, point-light emission, energy-glow contract, shading math, P-S12 composition, render determinism + glow monotonicity) |
| Targeted: `test_environment_v2`, `test_environment_w2`, `test_lighting`, `test_paint_textures`, `test_camera_composition` | **110/110 OK** (no regressions) |
| Full suite `python3 -m unittest discover -s ai_clip_studio/tests` | **1831/1832 pass, 1 failure** — `test_trait_derivation.test_primitives_match_registry` (Agent A's `hammer_strike` sync gap, §3 item 6; unrelated to this work). Log: `testf_b/full_suite_testf_b.log`. Note: the first full-suite run was interrupted by a runtime restart mid-run (no result); the re-run completed cleanly with the count above. |
| `youtube_16x9/tests` | **11/11 OK** |

## 5. Deliverables checklist

- [x] This report: `acceptance_loop/cinematic_upgrade/testf_b/TESTF_B_ENVIRONMENT_MAP.md`
- [x] `acceptance_loop/map_research/VERIFICATION_EVIDENCE.md`
- [x] `acceptance_loop/map_research/verification_report.json` (DRAFT, UNDER_REVIEW, B recommends REJECT)
- [x] `acceptance_loop/map_research/verify_1914_geometry.py`, `geometry_check_1914.json`, `reprobe_1914.json`
- [x] Forge stills, pulse clip (3.5 s, 1920×1080, 24 fps), key frames, marked frame, contact sheets, per-frame measurements, proof script — all under `acceptance_loop/cinematic_upgrade/testf_b/`
- [x] Code: `lighting.py`, `environment_v2.py`, `tests/test_testf_environment.py` (only owned files modified)
- [x] No push, no `assets/` writes, no script modifications, no forbidden-file modifications
