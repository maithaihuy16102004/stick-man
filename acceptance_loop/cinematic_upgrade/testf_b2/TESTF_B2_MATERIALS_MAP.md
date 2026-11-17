# TESTF B2 — Prop Materials, Emissive Lighting, Forge, Scene Isolation & Map Research

Subagent B2 report, 2026-11-12. Working tree `~/workspace/agent`,
package `ai_clip_studio`. This report covers the original B2 brief
(materials + emissive lighting + forge + next-candidate map
research) AND the 21:05 redirect (Semantic Engine Upgrade §6 scene
isolation + energy_glow reconciliation). ATLAS owns integration,
the full-suite run, the map verdict, and Drive delivery.

## 1. Files changed (ownership respected — nothing else touched)

| File | Change |
|---|---|
| `ai_clip_studio/lighting.py` | `validate_energy_glow` extended for A's exact producer shape (§4); `pixel_glow_to_world_glow` + `unproject_pixel` bridge; `MATERIAL_CATALOG` (8 entries) + `get_material` / `validate_material_entry` / `resolve_material` / `material_emissive_light` / `material_catalog_json`; `MATERIAL_INK` |
| `ai_clip_studio/paint_textures.py` | `paste_textured_quad` gained optional per-channel `gain` (None/unit = bit-identical old behaviour) |
| `ai_clip_studio/environment_v2.py` | Tinted-texture path in `_draw_box_element` + `_draw_gable_prism` (point lights hue-shift textured faces); `anvil_sparks` element + `spark_positions` + `_draw_sparks` + `render_environment(..., spark_frame)`; **§6 isolation**: `ScopedState`, `build_environment_scoped`, `resolve_environment_attributes`, `rain_overlay`, `render_environment(..., scoped_state, rain_frame)` |
| `ai_clip_studio/tests/test_testf_materials.py` | 33 tests: catalog (12), producer shape (10, incl. state-vocabulary mirror), pixel bridge (4), tinted textures (3), **real-producer reconciliation (4, new)** |
| `ai_clip_studio/tests/test_testf_environment.py` | +8 tests (pixel-space render raises, sparks ×6, textured-wall cooling); `test_bad_values_rejected` updated with written justification (radius 0 + 2-tuple positions now valid) |
| `ai_clip_studio/tests/test_scene_isolation.py` | **NEW, 33 tests** (§5) |
| `acceptance_loop/cinematic_upgrade/testf_b2/` | `proof_b2.py`, `proof_isolation.py`, proofs + measurements (see §7) |
| `acceptance_loop/map_research/` | **NEW files only**: `OHM_EVIDENCE_B2.md`, `ohm_1914_query.overpassql`, `ohm_1914_europe_response.json`, `ohm_member_license_query.overpassql`, `ohm_member_license_response.json`, `ohm_analyze_1914.py`, `ohm_1914_analysis.json`. B's evidence docs untouched |

Forbidden files (prop_system, animation/*, product_flow,
product_renderer, semantic_contracts, map_renderer, server,
assets/, affiliate) were read for inspection only, never edited.
`semantic_contracts.py` is imported, never modified. No push, no
Drive upload, no script modifications, no author contact.

## 2. Tests run (targeted only — full suite is ATLAS's at integration)

288/288 OK across 11 modules (single combined run, 2026-11-12):

| Module | Tests |
|---|---|
| `test_scene_isolation` (new) | 33 |
| `test_testf_materials` | 33 (29 + 4 reconciliation) |
| `test_testf_environment` | 33 |
| `test_semantic_contracts` (ATLAS's, untouched) | 24 |
| `test_lighting` | 14 |
| `test_paint_textures` | 32 |
| `test_environment_v2` | 24 |
| `test_environment_w2` | 20 |
| `test_camera_composition` | 20 |
| `test_testf_acting` (A's) | 38 |
| `test_prop_system` | 17 |

Baseline before B2's changes was 135/135 on the then-existing
subset; no regressions. The full suite was NOT run (per brief).

## 3. Material catalog — interface spec (ATLAS/A2 wiring contract)

Location: `lighting.py`, `MATERIAL_CATALOG`. A2's geometry consumes
entries via `resolve_material(spec)`; B2 owns the catalog values
and the emissive response.

**Entry fields** (all entries carry all fields):

| Field | Type / units | Meaning / default |
|---|---|---|
| `base_color` | RGB triple, 0–255 | Flat fill colour |
| `outline` | RGB triple | Ink outline; always `MATERIAL_INK = (20, 34, 43)` (locked reference ink #14222B; equality with `product_renderer.INK_RGB` pinned by test) |
| `emissive_color` | RGB triple | Glow tint; `(0, 0, 0)` = non-emissive |
| `emissive_intensity` | float 0..1, normalized | 1.0 = peak light intensity (`ENERGY_GLOW_PEAK_INTENSITY = 2.0`); 0.0 = dark |
| `emissive_radius` | float, WORLD units | 5%-edge falloff radius for the material's own light; 0.0 = none |

**Entries:**

| Name | base_color | emissive_color | I | r |
|---|---|---|---|---|
| leather | (146, 94, 48) | (0,0,0) | 0.0 | 0.0 |
| steel | (150, 156, 162) | (0,0,0) | 0.0 | 0.0 |
| gold-emissive | (232, 190, 60) | (255, 210, 90) | 0.6 | 2.5 |
| paper | (240, 234, 214) | (0,0,0) | 0.0 | 0.0 |
| wood | (122, 74, 43) | (0,0,0) | 0.0 | 0.0 |
| stone | (140, 136, 128) | (0,0,0) | 0.0 | 0.0 |
| cloth | (96, 116, 148) | (0,0,0) | 0.0 | 0.0 |
| bronze | (176, 124, 64) | (0,0,0) | 0.0 | 0.0 |

Only gold-emissive emits. `resolve_material` accepts: a catalog
name; a dict `{"base": <name>, ...overrides}`; or a complete
standalone entry dict (unknown keys rejected loudly).
`material_emissive_light(material, position)` returns None for
non-emissive entries, else a calibrated `PointLight`.
`material_catalog_json()` exports tuples→lists for the frontend /
Motion Canvas path.

**Namespace warning:** the prop material names (`stone`, `wood`)
are a DIFFERENT namespace from `paint_textures` environment
texture names — same words, different meanings. Do not conflate.

**Flicker:** deliberately NOT implemented. A's producer emits a
steady envelope; the lighting stage honors it exactly. Flicker is
a deferred lighting-stage choice, never a producer behaviour.

## 4. Energy-glow reconciliation (B's assumed shape vs A's producer)

**The gap found:** B's `validate_energy_glow` required a 3-element
world-space `source_position` and radius > 0. A's producer emits a
2-tuple pixel position, extra keys (`prop_id`, `state`, `holder`),
and radius = `radius_px * intensity` (0 at intensity 0). The old
validator would have crashed on real producer output at the start
of every held run.

**Reconciliation (in `lighting.py`, backward compatible):**

- Validator accepts 2-element (pixel) or 3-element (world)
  `source_position`, reports `position_space: "pixels"|"world"`.
- Tolerates + carries through `prop_id`/`state`/`holder`; `state`
  must be a known prop state (`ENERGY_GLOW_PROP_STATES`, 7, mirror
  of `prop_system.PROP_STATES`, pinned by test).
- `radius` may be 0, never negative. Color accepts RGB triple or
  `"#rrggbb"`.
- `energy_glow_to_point_light`: non-held state / intensity 0 /
  radius 0 → zero-intensity `PointLight` (same type, contributes
  nothing); pixel-space records raise `ValueError` directing to
  the bridge.
- `pixel_glow_to_world_glow(record, camera, frame_size,
  plane_depth)` is the ONLY sanctioned pixel→world crossing:
  exact inverse of `PerspectiveCamera.project` at a stated
  camera-space depth; radius converts as
  `radius_px * depth / focal`; world records pass through
  unchanged.

**Verified against the REAL producer** (4 new tests calling
`PropStateMachine.energy_glow_at` with A's construction pattern,
not hand-built dicts):

- t=1.0 record validates: pixels space, `prop_id`/`holder`
  CHAR_A / state TRANSFERRED (handover start), intensity 1.0,
  radius 260.0, color (120, 180, 255).
- t=0.65 mid-ramp validates: 0 < intensity < 1,
  radius = 260 × intensity.
- t=0.1 → None (pre-grasp); t=1.2 holder CHAR_A at full intensity
  (handover does not re-ramp); t=2.5 holder CHAR_B.
- End-to-end: producer record → bridge → `render_environment`
  (real Zeus forge, 960×540): mean luminance rises (round-trip
  re-projection within 2 px of the producer position).

**Wording note for ATLAS:** the producer docstring calls
`source_position` "world x, y", but the values live in the
joints-dict coordinate space (pixels in the 2D renderer — staging
(500, 700), GROUND_Y 920). The validator's pixel tagging + bridge
are correct for the 2D path. The Motion Canvas path must supply
3-tuple world records (validator already accepts them); confirm
the 3D producer contract at integration — do not assume the 2D
pixel shape transfers.

**What ATLAS must supply at the bridge call:** `plane_depth` via
`camera.depth_of(holder_ground_position)`, and pixel coordinates
translated by the crop offset if the shot canvas is cropped. The
bridge refuses to invent a depth.

## 5. Scene-local isolation (§6) — mechanism, proofs, numbers

**Mechanism** (`environment_v2.py`, importing `StateScope`,
`SCOPE_INHERITANCE`, `resolve_scoped_attribute` from
`semantic_contracts` — no invented scope interface):

- `ScopedState`: one store per job. `begin_project` /
  `begin_scene` / `begin_shot` walk the script; `set(scope, key,
  value, entity_id)` writes PROJECT/SCENE/SHOT (current entity)
  or EVENT/CHARACTER/PROP (keyed by scene + entity).
- `resolve` = entity value first, else the contract chain
  SHOT → SCENE → PROJECT via `resolve_scoped_attribute`.
  `resolve_with_source` returns the winning scope for provenance
  (agrees with `resolve` exactly, pinned by tests).
- **Reset rules:** scene CHANGE deletes the outgoing scene's SHOT
  entries; project CHANGE deletes the outgoing project's
  scene/shot/entity entries. SCENE + entity values survive a
  scene change keyed under their scene — unreachable from the new
  scene, readable ONLY via explicit `carry_over` /
  `carry_over_entity` (logged, missing-source raises). Re-entering
  the same id is a no-op. (Design correction made during testing:
  an earlier version deleted entity entries on scene change,
  which made carry-over impossible by construction; fixed and
  covered by tests.)
- **Guards fail loudly:** `begin_scene` without a project,
  `begin_shot` without a scene, `set` without position, entity
  `set` without `entity_id` → `ValueError`. Setting `None`
  unsets.
- `build_environment_scoped(store, traits, ...)`: store-resolved
  weather/time-of-day/mood win over trait fields; provenance
  records per-attribute source (`scoped_resolution`) + scope
  position. Requires a current scene.
- `render_environment(..., scoped_state, rain_frame)`: the
  deterministic rain overlay (`rain_overlay`, seeded, frame-
  animated, ~166 streaks at 1920×1080) draws ONLY when the store
  resolves rain for the current shot — explicit `rain` key wins
  (even False: a dry interior shot in a rainy scene), else rain
  tokens (`rain`, `mưa`) in resolved `weather`. Overcast dims the
  light (cold mood) but draws NO streaks. `scoped_state=None`
  never draws rain. The transparent layer pass never draws rain
  (ATLAS composites `rain_overlay` over the final frame for
  layered renders).

**Proofs** (`proof_isolation.py`, real Ep1/Zeus script traits,
one shared store; measurements in
`isolation_measurements.json`):

| Scene | Archetype | Mood | Point lights | Measured |
|---|---|---|---|---|
| SC01 Munich (trait Overcast) | EUROPEAN_STREET_1900 | cold | — | dry, mean lum 101.96 |
| SC06 trench (SCENE rain) | TRENCH | cold | — | **4,580 rain-streak px** vs dry |
| SC07 Munich again (new scene id) | EUROPEAN_STREET_1900 | cold | — | **byte-identical to SC01** (the leak regression, closed) |
| SC08 forge + bolt glow | FORGE | — | forge_mouth_glow | 976,012 px differ vs no-glow |
| SC09 Olympus | GREEK_PALACE | — | — (no forge light) | mean lum 151.38 |

Sequence clip `isolation_sequence.mp4` (96 frames, 4.0 s,
1920×1080, 24 fps, hard cuts): Munich segment static (0 px diff),
trench rain moving (mean 8,885.9 px/frame vs first), forge sparks
moving (mean 773.5), Olympus static (0). Staging composites
(Munich dry + figure, trench rain + figure) are labeled 2D
composites. Contact sheet: `isolation_contact_sheet.png`.

**Environment-side enforcement boundary:** this closes the
environment/render half of the proven job-level rain leak. The
audio half (product_flow's `any()` rainy flag → full-timeline rain
bed) is ATLAS-owned; ATLAS must rewire it to per-scene resolution
from the same store. Until then, rain audio can still leak even
though rain visuals cannot.

## 6. Forge continuation + emissive proofs (original brief §1–2)

Forge now has **31 elements** (BG 14 / MG 15 / FG 2, 19 kinds)
including the new controlled `sparks` element (14 sparks,
seed 20261112, 18-frame lifetime, hot→ember streaks with 2-frame
trails; `spark_positions` pure + deterministic). Distinctness vs
street archetypes: 18 forge-only kinds, 21 street kinds absent,
1 shared kind (`chimney`). All §7 contents present: furnace +
firemouth glow point light, anvil + hot ingot, stone walls,
workbench + tools (hammer, tongs, rack), quench steam, coal, FG
crates, background depth. No street substitution.

**Pulse clip v2** (`forge_pulse2_clip.mp4`, 84 frames, 3.5 s,
fixed medium camera, sparks frozen so deltas are light-only),
driven by a synthetic A-shaped record through the bridge at the
anvil-station depth (plane_depth 7.382; pixel (1063.4, 520.2) →
world (0.6, 1.2, −2.5), radius 260 px → 1.509 world units):

| Patch | Luminance before → peak (Δ) | Blue−Red Δ | After − before |
|---|---|---|---|
| anvil_top | 74.86 → 87.63 (+12.77) | +2.00 | 0.0 |
| floor_forge_pool | 60.70 → 61.00 (+0.30) | +0.27 | 0.0 |
| floor_anvil | 47.43 → 48.45 (+1.02) | +0.83 | 0.0 |

The effect is strong near the source and controlled at distance
(5%-edge falloff) — this is the calibrated behaviour, not a weak
result; B's earlier +48/+24 pulse used the assumed world-space
shape directly. The anvil_top patch contains the hot ingot, so
its warm baseline is expected; before/peak/after comparability
holds because only the glow varies. Marked frame:
`forge_pulse2_marked.png`.

**Sparks clip** (`forge_sparks_clip.mp4`, 48 frames, 2.0 s):
per-frame differing pixels vs frame 0 cycle with the 18-frame
lifetime (0, 754…969…, 0, …); frame-9 determinism re-render
byte-equal. **Swatch sheet** (`material_swatch_sheet.png`,
regenerated with fixed 3-line labels after the first version's
labels overlapped between columns): all 8 catalog entries with
base/emissive values. **Staging composites**
(`staging_cyclops_anvil.png`, `staging_handover_glow.png`):
Cyclops (1 eye, massive, 1.35× staging scale) + Zeus + bolt from
engine geometry with catalog colors; environment carries the
converted glow; characters NOT glow-tinted (ATLAS wiring pending)
— labeled on the images. Pre-existing blemishes noted honestly:
the quench-steam blob reads as a floating balloon and the coal
ellipse as a dark hole; both predate B2 and were not redesigned.

## 7. Proof + measurement inventory (`testf_b2/`)

`measurements.json` (pulse/sparks/staging/distinctness),
`isolation_measurements.json` (§5), `material_swatch_sheet.png`,
`forge_establishing_sparks.png`, `forge_medium_sparks.png`,
`forge_pulse2_clip.mp4` + `forge_pulse2_f000/f047/f083.png` +
`forge_pulse2_marked.png` + `forge_pulse2_contact_sheet.png` +
`pulse2_frames/`, `forge_sparks_clip.mp4` +
`forge_sparks_contact_sheet.png` + `spark_frames/`,
`staging_cyclops_anvil.png`, `staging_handover_glow.png`,
`isolation_munich_dry.png`, `isolation_trench_rain.png`,
`isolation_munich_again.png`, `isolation_forge_glow.png`,
`isolation_olympus.png`, `isolation_staging_munich.png`,
`isolation_staging_trench.png`, `isolation_sequence.mp4` +
`isolation_seq_frames/`, `isolation_contact_sheet.png`,
`forge_stills_contact_sheet.png`, `proof_b2.py`,
`proof_isolation.py`. All clips 1920×1080, 24 fps, h264, silent
(ffprobe entries in the measurement JSONs).

## 8. Map research — OpenHistoricalMap (evidence only; ATLAS decides)

Full two-gate evidence: `acceptance_loop/map_research/OHM_EVIDENCE_B2.md`.
Summary of measured findings (NOT a verdict — the
MissingHistoricalMapData gate stays in force until ATLAS rules):

- **License (quoted exactly in the evidence file):** CC0 public
  domain dedication "unless noted otherwise", from the OHM
  License page (fetched live), the FAQ, and the API response's
  own copyright notice. Carve-out: <0.01% of elements carry
  `license=*` tags; coastlines imported under CC BY-SA 2.0.
- **Per-element check on the real extract:** 35 boundary
  relations (1 tagged `CC0-1.0`) + 312 tagged member ways — ALL
  CC0 (39) or CC BY 4.0 variants (273, four spellings). ZERO
  CC BY-SA / NC / ND. The extract is therefore NOT pure CC0:
  273 ways require CC BY 4.0 attribution (credits record needed).
  Member NODES unchecked (gap). Provenance: wikidata on 35/35
  relations; rich `source:*` on member ways (Mitchell maps,
  Spezialkarte, Natural Earth, LSIB, national surveys).
- **Coverage: 16/16** required polities as dated relations
  spanning 1914-07-28 (documented WWI Overpass query, saved
  re-runnable; OSM base 2026-11-12T14:19:31Z; 47.1 MB response,
  SHA-256 in the evidence file). All 35 relations stitched to
  closed rings; 7,312 ways, 909,141 vertices.
- **Accuracy: 51/53 probes direct matches; 0 defects.** The two
  adjudicated cases: Helsinki inside the Russian Empire
  (modeling difference — Grand Duchy was within the Empire
  1809–1917, 2 refs) and Edirne-west = Bulgaria (OHM CORRECT —
  the point is Svilengrad, returned to Bulgaria by the Treaty of
  Constantinople, 2 refs; B's Ottoman expectation for that point
  was imprecise). The Thrace defect that rejected
  historical-basemaps is ABSENT (Edirne city, interior, both
  Bosphorus banks all Ottoman); Istanbul hits Ottoman (B's file
  had no hit); Caucasus capitals hit the Russian Empire (no
  anachronistic sovereign states). Gaps: self-intersection
  unchecked; Spain–Portugal "Modern border" ways unverified
  against 1914; border precision between probes unchecked; live-
  database drift (pin extract + hash at registry time); no route
  geometries.
- **Ordering rule:** OHM coverage succeeded → Wikimedia SVG /
  REGIS / Atlas Pi NOT pursued. No author contacted (per Mai).

## 9. Limits (honest)

1. No character glow tint — characters in staging composites are
   untinted; product_renderer wiring is ATLAS's (§10).
2. Sparks are ambient only; hammer-strike spark bursts keyed to
   contact moments are ATLAS's (event-driven `spark_frame` /
   burst API, not built).
3. Flicker deliberately unimplemented (§3).
4. Rain overlay is a 2D screen-space effect; the Motion Canvas
   path needs its own rain/point-light emission (not built).
5. The bridge needs ATLAS-supplied `plane_depth` + crop-offset
   translation per shot; wrong depth = wrong world position
   (loud failure only for missing/invalid inputs, not for a
   plausible-but-wrong depth).
6. Isolation store is single-position (one current project/scene/
   shot); parallel/cached rendering must not share one store
   across concurrent shots without ATLAS's sequencing.
7. Map verdict, registry ingestion, clipping/simplification,
   route data, and the audio-side rain rewire are all ATLAS's.
8. Forge steam blob + coal ellipse blemishes predate B2 (§6).

## 10. Exactly what ATLAS must wire at integration

1. **A2 geometry ↔ materials:** A2's prop geometry slots consume
   `MATERIAL_CATALOG` via `resolve_material` (§3 field names /
   units / defaults). No geometry changes by B2.
2. **Per-frame glow:** product_renderer converts each frame's
   `energy_glow_at` record via `pixel_glow_to_world_glow`
   (supply `plane_depth` + crop offset, §4) and passes world
   records to `render_environment(energy_glow=...)`; character
   shading via `add_point_light_tint` / `point_light_gain`.
3. **Isolation store:** scene-graph builder owns one `ScopedState`
   per job — `begin_*` walk + SCENE-scope weather/lighting/
   costume/prop attributes from the graph; `build_environment_scoped`
   + `render_environment(scoped_state=...)` per shot; explicit
   `carry_over` ONLY where the graph declares cross-scene
   continuity. Rewire product_flow's job-level rain flag to
   per-scene resolution from the same store (audio half of the
   leak).
4. **Rain in layered renders:** composite `rain_overlay(size,
   frame)` over the final frame (the transparent pass never draws
   it).
5. **Motion Canvas:** emit point lights (package `point_lights` +
   converted glow records) and rain state into the 25D spec;
   confirm the 3D glow record shape (3-tuple world) with A2.
6. **Map:** verdict on OHM (evidence file §8) + registry
   ingestion (pinned extract, clipping, simplification,
   CC BY 4.0 attribution record, `name:en` label sourcing) or
   next-candidate direction. Gate stays closed until then.
7. **Full suite + regression** (B2 ran targeted tests only).
