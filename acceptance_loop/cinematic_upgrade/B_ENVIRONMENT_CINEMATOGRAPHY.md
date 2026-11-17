# Subagent B — Environment & Cinematography (Phases C + E)

**Directive:** Cinematic Engine Upgrade, Mai 2026-11-12 17:01.
**Scope:** `environment_v2.py`, `paint_textures.py`, `lighting.py`
(package root), `map_renderer.py`, `camera_planner.py`, environment/
camera tests. `cinematic_contracts.py` imported, never modified.
No other files edited. No GitHub push, no Master, no affiliate work,
no AI-generated video. All proofs render by code through the real
pipeline (`plan_shots` + `_render_shot`) on scripts Mai supplied
(Ep1, Zeus); proof timing is fixed (0.65 s/line, shots truncated
to 1.0 s) and labelled as such wherever it appears.

## 1. What was delivered

### P-S2 — Architectural depth + shared window grid

- `paint_textures.facade_window_layout()` is now the single shared
  contract: `grid="pitch"` (original fixed-pitch lattice, defaults
  byte-identical) and `grid="even"` (even-fraction, rows from the
  top — the 3D grid). `_facade()` derives window/door world
  positions from it and records the layout on the wall element.
  Painted windows (`paint_plaster(..., windows=True,
  window_layout=...)`) use exactly the same layout. Verified:
  5 Munich facades, 54 windows, **0 mismatches** between layout
  and 3D centres; 11/11 painted glass samples hit glass.
- Facade relief, all real 3D elements with valid attachments:
  plinth, cornice, per-window sills + lintels, door step + hood
  (hood only when stories ≥ 2), ridge chimney (recorded
  suspension: embedded 0.25 m into the apex).
- Wood now maps to `paint_planks` in `texture_for_material`;
  the size gate lives in `_face_texture` (faces < 40 px keep flat
  fill), so small colour-critical elements stay flat.
- Ground painting: `ground_texture_for()` maps ground kinds to
  the existing cobble/grass/stone/plank/plaster painters;
  `render_environment` paints the ground in z-bands tinted with
  the gradient colour (depth cue survives), skips the perspective
  grid when painted, and `textures=False` reproduces the exact
  pre-P-S1 flat behaviour. Deterministic (band seeds derive from
  kind + colour); no cache needed (rendered once per shot).

### P-S3 — Vegetation

- `_tree()`: trunk + central canopy + 3 satellite lobes
  (`overlaps` attachments, jitter from an isolated RNG so the
  shared builder stream is untouched). New `_bush()` and
  `_hedge()` builders. Palette from archetype/trait data only —
  no Broughton colours anywhere.
- Trait-led leaf colour: the first green-dominant trait colour
  becomes the generic leaf colour (forest/street trees, shrub,
  hedges). Olive colours (112, 116, 62) are never overridden.

### P-S5 — Culling + attachment (floating-geometry prevention)

- `validate_attachments()` extended: `overlaps` and `hangs_from`
  relations, unknown relations are errors, and a **loud
  grounding check** — any unattached element with bottom > 0.06 m
  and no recorded `extra["suspension"]` reason is reported.
  All 14 Ep1 + Zeus locations build with `validation == []`.
- Every pre-existing floater class fixed in the builders
  (railing posts, billboard on tower face, torch grounded,
  stalactites hang, sandbags stack, limbs overlap trunks,
  lifted houses / ceilings / smoke carry suspension reasons).
- Sight-line culling: `sight_lines_for_camera()` (one ray set per
  shot — cameras are fixed within a shot), `ray_aabb_intersect()`,
  `sightline_occlusion()` (report-only, never removes).
- `frustum_cull()`: corner + **edge-crossing** test (a corner-only
  test false-culled the spanning kerb — caught by measurement,
  fixed, tested), near-plane straddlers always kept, every cull
  reported with a reason. `render_environment(..., exclude_ids=)`
  skips culled elements and their shadows; nothing is culled
  automatically.

### P-S12 — Foreground composition (F2 kept)

- `validate_fg_composition()`: FG fully off-frame = error, FG
  overlapping a subject standing box = error (Q4: never overlap
  the standing box), FG covering > 40% of frame = error;
  10–25% edge staging band reported as data, not an error;
  without subject boxes the standing-box check is reported
  skipped, never faked.
- `fit_foreground_to_frustum()` now records every adjustment in
  a copied `provenance["fg_fit"]` (moved ids, from/to x,
  reference camera) — never silent, input never mutated.
- F2 untouched and re-verified: full-body types cap at scale 1.0
  in `plan_shot`, in `anchor_focus_for_shot` (default), and in
  `validate_camera_sequence`.

### Semantic selection — the "street" hijack is impossible

- Selection is now **field-weighted structured selection**
  (`_select_archetype_detail`): landmarks 5, identity/geography/
  architecture 4, type 3, features/distinctive/materials 2,
  foreground/midground/background/conditions/lighting/weather/
  period 1. Names and ids are excluded. `location_keyword`
  scores ONLY when it is the sole selectable input (weight 1,
  last-resort tiebreak); otherwise it is ignored and the fact is
  recorded in provenance (`location_keyword_ignored`).
- `"đe"` is word-boundary matched (it must not match "đem").
  Bare `"olympus"` deliberately NOT a GREEK_PALACE keyword (the
  Titan battlefield mentions Olympus and must not select it).
- **FORGE** archetype added (furnace, anvil, bellows, quench,
  tool rack, 24 elements, validates clean). **SHOPHOUSE_STREET**
  added (modern Vietnamese street; MODERN_CITY's glass towers
  would be a location substitution). All 7 directive test
  locations select correctly (see tests).
- Landmarks: `select_landmarks()` reads ONLY the structured
  `landmarks` field (features text never invents one); 9
  registry kinds with grounded builders, staged by BG/MG slots,
  recorded in provenance.
- Negative constraints: `forbidden` / `negative_constraints`
  (both spellings, top-level + `fields`, case-preserving
  provenance, case-insensitive dedup) drop matching elements
  with a loud report (`dropped` + `no_match`). Verified: the
  billboard drops on "biển quảng cáo" with a full record;
  Munich's 6 forbidden phrases drop nothing (correctly) and are
  recorded as no-match. Limitation: matching covers English
  kind/material tokens + a Vietnamese synonym map; Vietnamese
  kind words outside the synonym map do not match (documented
  in code).
- `map_renderer.py`: **untouched**. Historical mode still fails
  loudly (`MissingHistoricalMapData`); no dataset downloaded,
  no license decided, no modern boundaries substituted. The
  license decision (a) remains pending with Mai.

### Lighting (minimal)

- `sun_position(light_spec)`: azimuth/elevation/direction derived
  deterministically from `light_direction` (documented
  convention: 0° = +z/behind camera, toward +x). `light_for()`
  now also returns `sun_azimuth_deg` / `sun_elevation_deg`.
  No palette, rig, or shadow-cap changes.

### Phase C — Camera Director (`camera_planner.py`)

- Transforms are **flat 7-tuples**
  `(pos, target, fov)` — required by
  `CameraValidation.is_static`'s element-wise comparison.
  New API: `camera_transform`, `orientation_basis` (orthonormal
  9-tuple), `projection_matrix` (16-tuple row-major, +Z-forward
  view space, NDC depth [0,1] — verified: near→0, far→1,
  frustum edges→±1).
- Directives: `directive_for_shot` (loud on empty source /
  static mismatch), `static_directive_for_shot` (default source
  `planner:static:<shot_id>`), `scripted_transforms` (endpoints
  from `camera_at` at t=0/1 — PAN/DOLLY/TRACKING/REVEAL/SHAKE),
  `scripted_directive_for_shot` (source required).
  `validation_for_camera` emits full `CameraValidation`.
  `validate_shot_camera_static` checks a per-frame transform
  series against `TRANSFORM_TOLERANCE`.
- **Anchored crop (the D2 fix on the camera_planner side):**
  `anchor_focus_for_shot()` freezes ONE crop per shot from
  STANDING boxes (head position for head framings, body centre
  otherwise; F2 cap by default for full-body types) and returns
  a JSON-safe frozen record; `apply_camera_anchored()` applies
  the recorded rect (refuses size mismatches loudly);
  `crop_rect_for()` reproduces `apply_camera`'s exact geometry.
  Verified: anchored output is byte-identical to `apply_camera`
  with the same shot + focus.
- `CameraPlanner.apply_camera` is kept (mechanism + pinned
  tests) with a docstring warning: never call per-frame with a
  live focus. The product_renderer call-site change is ATLAS's
  (spec in §5).
- `validate_composition()`: builds on `validate_framing`, adds
  lead room (tracking, ≥15% of crop width ahead), eyeline (head
  framings, head_y in [0.05, 0.45] of crop height), object
  centring (object_insert, within 15% of crop centre), and
  half-cut others.
- `validate_camera_sequence()`: 180-degree rule, SRS eyeline
  match (azimuths ≥30° apart, elevations within 2°), repeated
  framing, F2.
- `plan_shot()` gains optional `camera_mode` / `camera_source`:
  default (`None`) is **byte-identical** to before (pinned test
  still passes: `movement_decision["executed"] == "STATIC"`);
  opt-in records JSON-safe `camera_directive` +
  `camera_validation` (duration `None` — filled at render, never
  invented); scripted mode without a source records an error
  and falls back to STATIC; `plan_coverage` forwards the keys
  from directives. All 9 (+2) shot types and scales unchanged.
- Sky-MAD was used only as secondary evidence in proofs (see
  §3), never as an acceptance metric.

## 2. Files changed

| File | Change |
|---|---|
| `ai_clip_studio/environment_v2.py` | Field-weighted selection, FORGE + SHOPHOUSE_STREET, landmarks, negative constraints, `_facade` layout unification + relief, P-S3 vegetation, attachment relations + grounding check, builder floater fixes, culling, FG validation, fg_fit provenance, ground painting, `exclude_ids` |
| `ai_clip_studio/paint_textures.py` | Parameterized `facade_window_layout` (pitch/even), painted-layout contract, wood → planks, `ground_texture_for` + ground painter map |
| `ai_clip_studio/lighting.py` | `sun_position` + sun keys in `light_for` |
| `ai_clip_studio/camera_planner.py` | Contracts import, Phase C director API, anchored crop, composition + sequence validation, `plan_shot` opt-in, `apply_camera` warning |
| `ai_clip_studio/tests/test_cinematic_upgrade_b.py` | **NEW** — 98 tests |
| `ai_clip_studio/tests/test_paint_textures.py` | Minimal updates for the wood mapping (2 tests) |
| `ai_clip_studio/map_renderer.py` | Untouched (loud historical failure preserved) |
| `ai_clip_studio/cinematic_contracts.py` | Untouched (import-only) |

Proof scripts (new, under
`~/workspace/acceptance_loop/cinematic_upgrade/proofs/`):
`proof_test_c.py`, `proof_test_d.py`, `proof_test_f_env.py`.
A's files (`proof_test_a/b/e.py`, `test_a/b/e/`,
`proof_common.py`) untouched.

## 3. Tests

- **New file: 98/98 pass** (`test_cinematic_upgrade_b.py`).
- **Owned suite: 346/346 pass** (new file + environment_v2,
  environment_w2, paint_textures, lighting, map_renderer,
  camera_planner, camera_composition, camera_accounting,
  camera_shots_v9, shot_director, cinematic_contracts,
  testc_phase2, engine_stage3_camera).
- **Full suite: 1720/1720 pass** (`python3 -m unittest discover
  -s ai_clip_studio/tests`, 230 s, run 2026-11-12 after all
  changes, including Subagent A's concurrent work — no
  failures in any file, owned or otherwise).

## 4. Proofs

All under `~/workspace/acceptance_loop/cinematic_upgrade/proofs/`.
Frames are real pipeline output (1920×1080, 24 fps); clips are
silent; per-frame PNGs were deleted after MP4 assembly except 3
kept frames per shot (disk discipline).

### TEST C — shot set + camera constancy (`test_c/`)

`test_c.mp4` (7 shots × 24 frames), `contact_sheet.png`,
`measurements.json`. Sky-band MAD / identical-pixel fraction
between first and last frame (secondary evidence; the 3D camera
is one fixed `PerspectiveCamera` per shot — the measured motion
is the 2D crop):

| Shot | Scale | Move field | Sky MAD | Sky ident. | Full MAD |
|---|---|---|---|---|---|
| establishing | 1.0 | TRACKING | 0.00 | 1.000 | 2.86 |
| medium | 1.0 | DOLLY_IN | 0.17 | 0.998 | 3.81 |
| close_up | 2.6 | STATIC | **44.92** | **0.154** | 37.92 |
| over_the_shoulder | 1.0 | STATIC | 0.00 | 1.000 | 4.83 |
| shot_reverse_shot | 1.6 | STATIC | 3.44 | 0.914 | 6.17 |
| reaction | 1.6 | STATIC | 1.58 | 0.969 | 5.75 |
| tracking | 1.0 | STATIC | 1.11 | 0.988 | 9.20 |

Reading: scale-1.0 shots are background-static (full-frame MAD
is character motion only). The **close-up's sky MAD of 44.92
with only 15.4% identical sky pixels is the head-tracking gap,
measured**: the per-frame crop follows the walking/bending head
and drags the background with it. SRS/reaction show the same
defect at smaller amplitude (small head motion → small crop
shift). This is exactly what the ATLAS crop-freeze spec (§5.1)
closes; the anchored API that enables it is delivered and
tested, but the renderer still calls the per-frame path, so no
pass is claimed here.

Sequence validation over the real 17 F9 directives:
**4 repeated-framing issues** (SC01_SH03, SC04_SH01, SC06_SH03,
SC06_SH04 — consecutive directives resolving to the same
viewpoint); no 180° flips, no SRS eyeline mismatches, no F2
violations. Whether the repeats are deliberate same-angle cuts
is a planner question for ATLAS (see §5.4) — the validator
reports, it does not judge intent.

### TEST D — Munich 1914 (`test_d/`)

`test_d.mp4` (2 pipeline shots × 24 frames),
`munich_establishing.png`, `munich_medium.png`,
`facade_texture_sample.png`, `contact_sheet.png`,
`measurements.json`.

| Check | Result |
|---|---|
| Archetype / score | EUROPEAN_STREET_1900 / 14 |
| Elements / layers | 217 (FG 5, MG 6, BG 206) |
| Attachment validation | clean; period errors none |
| Window-grid unification | 5 facades, 54 windows, 0 mismatches |
| Painted glass agreement | 11/11 |
| Daylight (establishing) | mean lum 101.5, sky 140.0, floor 90 → OK |
| Daylight (medium) | mean lum 96.4, sky 122.4 → OK |
| Frustum cull (establishing) | 217 kept, 0 culled |
| Frustum cull (medium) | 213 kept, 4 culled (3 chimneys + lamp head, above frame) |
| FG validation (establishing) | clean |
| FG validation (medium) | 1 error: `lampFG_head` fully above frame (see §6) |
| Ground textured ≠ flat | yes, both viewpoints |
| Negative constraints | 0 dropped, 6 recorded no-match (verbatim) |
| Pipeline shots | close_up 2.6×, establishing 1.0×, no violations |

Viewed: facades sit on the ground (T2 floating-facade class
addressed), cobblestone ground reads, window grids regular,
FG lamp/railing frame the edges.

### TEST F environment — Cyclops forge (`test_f_env/`)

`forge_establishing.png`, `forge_medium.png`,
`forge_pipeline_still.png`, `contact_sheet.png`,
`measurements.json`.

| Check | Result |
|---|---|
| Archetype / score | FORGE / 15 |
| Hijack case (+ `location_keyword: "street"`) | FORGE, keyword ignored: true |
| Elements / layers | 24, FG present; validation clean |
| Viewpoints | 24/24 kept both; FG clean both |
| Luminance | 48.9 / 49.6 (dark forge + warm glow, by design) |
| Pipeline still (scene 8, tracking, 1.0×) | forge renders, no violations |

Viewed: stone walls, furnace with glowing mouth + stack +
smoke, anvil, workbench, tool rack, barrels. The forge is
unmistakably not a European street — including through the
real pipeline path, where the adapted traits carry the
defaulted `"street"` keyword.

## 5. Cross-boundary specs for ATLAS

### 5.1 Product renderer crop call site (P0 — the D2 fix)

**File:** `ai_clip_studio/product_renderer.py`, `_render_shot`
frame loop. Verified current lines (2026-11-12): live-head
focus ≈ L4705–4707
(`focus = (joints_now[actor]["head"][0],
joints_now[actor]["head"][1])`), `CameraPlanner.safe_frame`
call L4712, `CameraPlanner.apply_camera` L4732 (+ split-screen
L4742). The `_head_box` / `_mcu_box` / `_tight_head_box`
helpers also use live `J["head"]`; `_full_box` already uses
the standing extent (F2).

**Required behaviour:**

1. BEFORE the frame loop, compute the anchor ONCE per shot
   from STANDING boxes via
   `camera_planner.anchor_focus_for_shot(shot_dict,
   standing_subjects, standing_others, frame_w, frame_h)` —
   standing boxes derived from the standing pose (ground_y,
   character height, head radius), never from per-frame joints.
   For head framings the standing head position is
   `(standing_cx, ground_y − char_height + head_r)`.
2. Freeze the returned `(safe_shot, safe_focus)` and the
   `frozen_crop` record for ALL frames of the shot. Inside the
   loop, apply ONLY `apply_camera_anchored(img, frozen_crop)`
   (or the equivalent recorded rect). Do not recompute
   `safe_frame` per frame. Do not pass live joint boxes.
3. Full-body shot types keep `max_scale=1.0`
   (`anchor_focus_for_shot` defaults to the F2 cap; keep the
   existing `_max_scale = 1.0` behaviour for those types).
4. Record in the shot report: `crop_anchor` (the frozen
   record), `crop_frozen: True`, plus a `CameraDirective`
   (via `static_directive_for_shot`, or a scripted directive
   when §5.3 applies) and `CameraValidation` (via
   `validation_for_camera` with the frozen `crop_rect`).
5. Split-screen (L4742) freezes one crop per pane, same rule.
6. Acceptance: re-run TEST C; the close-up sky MAD must fall
   to the establishing-shot regime (≈0) while the character
   still moves within the frozen frame. Do not weaken the
   check by masking the whole frame — the sky-band + identical
   -pixel measures in `proof_test_c.py` are the regression
   test for this fix.

### 5.2 `location_keyword: "street"` defaults

The default is live in real data: EVERY adapted scene in both
scripts carries `render_traits.location_keyword == "street"`
(adapter `_location_keyword` → `trait_derivation.
derive_location_traits`, "street for anything unrecognised";
also `gemini_planner.py:263` and `product_renderer.py`
fallbacks). Environment selection now ignores it whenever
real traits exist, so the forge hijack cannot recur through
`build_environment`. But any OTHER consumer of
`location_keyword` still sees a meaningless "street" for a
palace, a cave, or a forge. Spec: the adapter/planner should
emit `location_keyword: None` (or omit the key) when no
keyword was actually derived, and downstream code must treat
a missing keyword as "unknown", never as "street". Do not
change `derive_location_traits`' documented fallback
vocabulary without checking its other consumers (ATLAS owns
that file).

### 5.3 Scripted camera modes — renderer execution

`plan_shot` can now record scripted directives
(`SCRIPTED_PAN/DOLLY/TRACKING/REVEAL/SHAKE`) with endpoints
from `camera_at`, and `scripted_directive_for_shot` builds the
dataclass. The current product renderer executes STATIC and
records the limitation (correct per the P0 redirect). If/when
a scripted mode is to be EXECUTED: the renderer must evaluate
`camera_at` per frame between the directive's start/end
transforms, record the executed directive source in the shot
report, and validate the series with
`validate_shot_camera_static` only for static shots (scripted
shots validate against their own endpoints instead). No
scripted execution is claimed in this delivery.

### 5.4 `plan_shots` structural note (ATLAS-owned, Phase B)

Two observations from real data, for the Phase B refactor:
(a) the 4 repeated-framing pairs in the F9 directives (§4,
TEST C) — consecutive directives with identical resolved
viewpoints; (b) shot `camera_movement` fields in the real plan
(e.g. TRACKING on an establishing shot, DOLLY_IN on a medium)
that the renderer records as STATIC-executed — the movement
vocabulary on the plan side and the executed behaviour should
be reconciled in one place so a "TRACKING" establishing shot
is either a real scripted directive (§5.3) or STATIC in the
plan too. No change made here (ATLAS owns `plan_shots`).

### 5.5 Motion Canvas spec (ATLAS-owned, Phase H)

The environment packages now carry everything the emitter
needs for P-S2/P-S3/P-S5/P-S12 fidelity: `window_layout` on
walls, relief elements, multi-lobe vegetation, landmark tags
(`extra["landmark"]`, `extra["tags"]`), `fg_fit` provenance,
and `landmarks` / `negative_constraints_applied` provenance.
The 3D-gated R2 items (P-S6 house-generator meshes, P-S7
vegetation meshes, P-S8 sight-line culling in 3D, P-S9 ink
outlines) remain Phase S-B work gated on Windows smoke-test
frames — not claimed here.

## 6. Failures, limits, and honest observations

1. **Head-tracking gap still live in the renderer** (TEST C
   close-up sky MAD 44.92). The fix is specified in §5.1; the
   camera_planner side is done. Not a pass.
2. **FG head cut at closer cameras.** At the generic medium
   viewpoint the tall FG lamp's head projects above the frame
   top; the fit clamps X only (W2 design, pinned). The
   validator correctly reports it. Vertical FG fit or shorter
   FG lamps are follow-up staging decisions — not silently
   fixed here.
3. **No battlefield archetype.** The Titan battlefield still
   selects TRENCH (pre-existing, via "battlefield" in the type
   text) and the Metis grove still selects MEDITERRANEAN_ISLAND
   (pre-existing). Both were the same before this change;
   adding archetypes is out of the directive's 7-location scope.
4. **Interior has no FG elements** (pre-existing). FG
   validation on interiors reports no FG elements; no
   interior FG staging was invented.
5. **Door/window overlap (pre-existing, shared).** The bottom
   -centre window rect overlaps the door rect in both the
   painted layer and the 3D elements (door drawn after the
   window in both). The shared layout reproduces the overlap
   faithfully; changing grid semantics would break pinned
   facade behaviour, so it is documented, not redesigned.
6. **Constraint matching vocabulary.** See §1 (negative
   constraints): English tokens + synonym map. A Vietnamese
   kind word outside the map will not match; such constraints
   are recorded as no-match, never silently dropped.
7. **Culling is conservative by design.** Near-plane
   straddlers are always kept; an off-frame element's shadow
   can still fall in-frame (excluding it changes pixels —
   correct, the shadow is a real effect).
8. **No Motion Canvas frames.** The VM Chrome/WebGL block is
   unchanged; all proofs use the 2D code renderer. The 5s
   Windows smoke test remains the gate for Phase S-B.
9. **1914 map decision still pending** with Mai (decision
   (a)); `map_renderer.py` untouched.
10. **SRS staging observation (not my scope):** the TEST C
    reverse-shot frame shows both characters; whether that
    matches the intended SRS grammar is a staging/planner
    question, noted only.

## 7. Interface questions for ATLAS

1. **Standing-box source for §5.1:** is there already a
   standing-pose box helper in the renderer I should have
   referenced (I used `_full_box`'s standing extent as the
   model), or should the freeze compute boxes from
   `ground_y` + `height_px` + `head_ratio` directly?
2. **Directive duration plumbing:** `plan_shot` records
   `duration_s: None` for directives (filled at render).
   Confirm the render path will construct the real
   `CameraDirective` with the timeline duration, or say the
   accounting dict is the durable form.
3. **Repeated-framing intent (§5.4a):** are the 4 repeated
   viewpoint pairs deliberate? If yes, the sequence validator
   should accept an explicit `allow_repeat` flag on the
   directive rather than ATLAS/anyone weakening the check.
4. **FG vertical fit (§6.2):** should `fit_foreground_to_
   frustum` gain a vertical clamp, or should FG lamp heights
   be staged per shot type? My recommendation: keep the fit
   X-only (pinned W2 behaviour) and stage shorter FG lamps;
   the validator already flags the rest.
5. **Q1 dual-path check:** the environment package additions
   (§5.5) are additive and JSON-safe; confirm the Motion
   Canvas emitter tolerates the new `extra` / provenance keys
   or say which keys need stripping at the emitter boundary.

## 8. Rules observed

- `cinematic_contracts.py` imported, never modified; 0.34 head
  ratio untouched; character art untouched (approved, locked).
- No FLAG-FOR-MAI item decided; no license decided; no dataset
  downloaded; no reference imagery copied/integrated.
- No freelance test scripts: Ep1 + Zeus only, both Mai-supplied.
- First-person / no-narrator rule untouched (parser/adapter
  not in scope; Ep1 validation still 0 narrator lines per the
  :8788 check at consolidation — re-verified implicitly by the
  successful adapt + render in proofs).
- No push, no Master, no affiliate code touched.
- Subagent A files untouched; shared `proof_common.py`
  untouched; A's proof outputs untouched.
