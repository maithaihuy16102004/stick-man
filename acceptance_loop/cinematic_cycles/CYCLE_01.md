# CYCLE_01 — Defect 1: close-up framing head-crop (shots 44 + 48)

Date: 2026-11-17. Owner: cinematic-detail coding agent. Status: VERIFIED.

## What changed (all general systems, no per-script/per-character code)

### 1A. Insert head-straddle guard — shift-only, drawn-space head discs
`ai_clip_studio/product_renderer.py`:
- `_insert_head_straddle_guard(frozen, prop_xy, heads, frame_w, frame_h, keep_out=())`:
  one shift via `_exclude_heads_from_crop`; accepts only if the shift clears
  all straddles AND preserves keep-out heads; reverts to the input crop
  (recorded `reverted: True`) if a bystander head would enter; keeps the
  best-effort shift and reports `remaining` honestly otherwise. It NEVER
  zooms out (an earlier step-down design was rejected: it broke the
  hero-insert contract `applied_scale >= 3.4` and re-included bystanders).
- Helpers `_head_disc_status` ('out'/'in'/'straddle'), `_straddling_heads`.
- Wired at both framing sites: the pass-2 deferred-framing site
  (keep_out = bystander heads) and the stills/frame-0 path (standing-box
  head discs). Records `_insert_anchor["head_straddle_guard"]`, refreshes
  `applied_scale` + `screen_share_w`, appends crop_notes (including
  UNRESOLVED + "(reverted)" wording when applicable).

### 1A-deep. Drawn-space head projection — the decisive root cause
`ai_clip_studio/animation/character_art.py`:
- New `project_drawn_point(pt, *, hip, ground_ref, elevation_deg=None,
  view="profile", squash=0.0)`: the exact projection `draw_character_v4`
  applies (3/4 x-compression 0.80, elevation cos foreshortening toward the
  ground line, squash clamp [-0.25, 0.35]), single source of truth.
  `draw_character_v4`'s `_project` now delegates to it.
  **Pixel-identity verified**: 5 draw configs hashed before/after the
  refactor — ALL IDENTICAL (profile/32/0 `832f644333de119d`,
  three_quarter/32/0.2 `6e5e456ff2cb66f9`, profile/9.5/0 `1dc59240ea29a4e6`,
  front/32/-0.1 `5e9639cf49708213`, profile/0/0 `c93b9ae1bfb46b23`).
- `draw_character_v4` returns `dict(J)` + `"head_drawn"` (rig map never
  mutated). Telemetry records `head_drawn` per character.
  `_median_bystander_heads` prefers `head_drawn`, falls back to the rig
  joint; `include_holders=True` returns holders too (for the guard).
  Root cause: at 32° elevation the drawn head sits ~70 px below the rig
  head (measured rig 675.4 -> drawn 746.1; with squash 0.2 -> 824.9), so
  every rig-space guard believed heads were clear while painted chins
  were cut. Deliberately NOT changed: `safe_frame` anchoring still uses
  unprojected standing boxes (conservative extra headroom; changing it
  would reframe every shot).

### 1B. Article-less English support phrases
`ai_clip_studio/action_compiler.py`: `_DESTINATION_SUPPORT_PHRASES`,
`_SOURCE_SUPPORT_PHRASES`, `_REST_SUPPORT_PHRASES` gained article-less
variants ("from desk", "on table", ...). The PICK_UP
`SC08_SH02_ACT01` ("takes PROP_006 from desk") now carries
`source_support: "table"` (verified in the real compile path).
With no desk in this scene's environment the engine honestly records
`missing:table` (see 1E + remaining gaps).

### 1C. Red-lacquer pen barrel
`ai_clip_studio/product_renderer.py`: `_PEN_BARREL = (165, 55, 50)`; both
pen branches (held-tip and rest) draw ink underlay width 11 + barrel
width 7. The bare near-black barrel was invisible on the dark background.

### 1E. Fallback paper never hosts a visible rest
`ai_clip_studio/product_renderer.py`: `_furniture_anchors` now labels
`paper_source` ("environment"|"fallback"); `_assign_prop_rests` applies
the "surface" rest only on a real environment paper (a missing key
counts as real, for hand-built anchors). A fallback paper is a
write-pose contact point, never a drawn surface: without a real paper
the prop stays pocketed instead of floating mid-air (shot 48's brush
hovered ~165 px above the desk-less floor).

## Why general
Every mechanism keys off general inputs: head discs from the draw
projection, support phrases from the classifier's phrase tables, prop
rest rules from kind + anchor provenance. No shot id, character id,
script text, or prop id appears in any fix. The Wukong shots are only
the verification vehicle.

## Tests (all green, final code)
- 168 tests OK across 11 modules: `test_ecu_exclusion_round17`,
  `test_hero_prop_insert`, `test_prop_support_rest`, `test_w4_rendering`,
  `test_drawn_projection`, `test_renderer_geometry_props`,
  `test_action_compiler`, `test_prop_kinds`, `test_prop_small_sizes`,
  `test_prop_chain`, `test_lift_arc_round8` (268.6 s).
- New tests: `TestHeadStraddleGuard` (9 tests, incl. drawn-space median
  preference/fallback), `TestProjectDrawnPoint` + `TestHeadDrawnJoint`
  (`test_drawn_projection.py`, incl. painted-bbox-centre match within
  0.5 px), 2 article-less phrase tests, `paper_source` labelling test,
  fallback-paper rest test, pen barrel colour pin update.

## Frame evidence
- Probes: `~/workspace/acceptance_loop/probe_insert_recompile.py`
  (recompiled actions, final code), `probe_insert_staging2.py`
  (medium staging, shot 48).
- Shot 44 (SC07_SH02, object_insert, scale 3.4, guard shifts=2,
  remaining=[]): pixel scan of ALL 83 frames = **0 frames** with
  face-coloured pixels in the top 4 rows. Pre-fix comparison:
  `probe_insert_diag_prefix/shot_44/shot_044/f0012.png` shows the
  half-face cut; post-fix f0012/f0040/f0064 show no cut head.
- Shot 48 (SC08_SH02, object_insert, scale 5.0, guard shifts=1,
  remaining=[]): pixel scan of ALL 149 frames = **0 frames** with
  face-coloured pixels in the top 4 rows.
- `probe_insert_recompile/shot_48/shot_048/f0032.png`: red brush +
  white nib clearly readable, desk slab at right, no head in frame.
- `probe_insert_staging2/shot_48/shot_048/f0000.png`: no floating
  brush; pen rests at the hip (pocket). f0012: pickup lean reads.

## Remaining gaps (honest)
- The brush resting ON a real desk is blocked on the environment
  builder: shot 48's location (Âm phủ) yields `GENERIC_NEUTRAL` with
  no desk/paper elements. Furniture emission from LOCATION traits is
  queued under defect 2 / cinematic-A environment work.
- The ledger (sổ_sinh_tử) stays pocketed until defect 3 gives it a
  real drawable kind (book) and the environment provides a paper.
- Diêm Vương's U-shaped face mark (visible in staging f0000) is
  defect 7's verification target; not diagnosed here.

## Effects of the three redirects (recorded per instructions)
- REDIRECT #1 (2026-11-17 12:38): revised priority is (a) subtitles-off,
  (b) crawl-only pop-ups, (c) crowd/ensemble system, then (d) defect
  batch, then (e) cinematic A/B/C. Defect 1 was finished cleanly first
  per the redirect's own instruction. Designs for (a) and (b) are
  mapped (burn-in sites at product_renderer.py ~11419/~11614;
  `resolve_shot_popups`/`fetch_reference` variant contract); the
  crowd design sketch derives ensemble specs from general script
  fields (BODY_TYPE/SPECIES/AGE words) with deterministic satellite
  staging. No redirect-#1 code is in this cycle.
- REDIRECT #2 (2026-11-17 12:41, action soulfulness): queued after
  redirect #1 items; mandates frame-sequence verification. Noted.
- REDIRECT #3 (2026-11-17 12:48, VieNeu provider): queued after
  redirect #1/#2 items; venv + upstream clone untouched. Noted.
