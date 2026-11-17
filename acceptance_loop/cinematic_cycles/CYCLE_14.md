# CYCLE_14 — V5 gap (d): prop INITIAL_STATE / SUPPORTED_STATES

Date: 2026-11-17. V5 declares INITIAL_STATE + SUPPORTED_STATES
(+ INITIAL_LOCATION) on all 24 props; the parser dropped all
three into `unsupported_fields` and the QA block requires
PROP_STATE_VALIDATION. This cycle wires them generally: parse,
validate, classify, seed the semantic tracker, and scale the
draw. Nothing here names a V5 prop; the vocabulary is English
prose state words with folded word-boundary matching.

## What was built

1. NEW `ai_clip_studio/prop_state_specs.py` (stdlib-only, no
   package imports): the single interpreter.
   - `fold_state` (NFKD + Đ/đ→d mapping — the naive fold drops
     Đ, the CYCLE_03 trap; pinned by test), `parse_supported_
     states` (comma/semicolon lists), `initial_state_matches`
     (folded equality, word-boundary containment either way,
     rest-synonym equivalence: "Available" ~ "Resting";
     "reopened" does NOT match "open").
   - `classify_initial_state` → `{rest, scale, worn,
     conditions}`: rest "world"/"held"/"hidden"/None (hidden
     beats worn beats held beats world); scale from size words
     (giant 2.0, large 1.5, small 0.5, miniature 0.35 —
     documented staging constants); worn flag; conditions
     recorded (cracking, burning, inscribed, ...) for future
     consumers — nothing consumes them yet. Unrecognised
     states ("Stored", "Unplaced") classify unknown: today's
     behaviour, never a guessed stage position.
   - `declared_fields(prop)` convenience reader.
   - V5 coverage: 22/24 initials classify (2 honestly
     unknown); all 24 membership pairs pinned in tests.
2. Parser: `INITIAL_STATE`, `SUPPORTED_STATES`,
   `INITIAL_LOCATION` added to `PROP_KEYS` (single dispatch
   site). Fields flow to the adapter verbatim
   (`package["props"][*]["fields"]` + `v1_props`) with NO
   adapter change. The parser stays import-free: membership
   validation lives in preflight, not the parser.
3. Tracker seeding (`prop_system.SemanticPropTracker`):
   `_build` seeds declared initials for EVERY prop (including
   eventless ones — a per-shot tracker sees one shot's events)
   via `_set_initial` (first-writer-wins): world→ON_GROUND,
   held→HELD_BOTH (no hand claimed), hidden→IN_POCKET.
   `_build_prop` starts the running location at the seeded
   initial, so a TAKE's from-state is the script's stated
   rest. The first event-driven revision from a declaration
   is SILENT (`loc_declared` flag + `declared` kwarg on
   `_resolve`): a declaration describes the story start, the
   event describes now — time passing, not a contradiction;
   the gap flag on the transition records the assumption.
   Later revisions warn, and definitive contradictions still
   raise exactly as before. New query `initial_declared(pid)`.
4. Preflight: NEW check `prop_state_validation` (distinct
   from the existing `prop_states` contradiction check):
   every prop declaring BOTH states must start in a supported
   state; undeclared/half-declared props skip; mismatches
   fail with the prop id. The parser/adapter/schema need no
   change for this (schema `fields` is verbatim).
5. Renderer initial scale (`product_renderer.py`):
   `_prop_base_scale` built in `_render_shot` setup from
   declared fields; multiplies the shrink scale in the behind
   loop, the front loop (shield override + spin inherit it),
   and the inscription fit. Factor 1.0 keeps the default draw
   path pixel-identically.

## Verification

- Tests: 171 OK (`test_prop_state_specs` 18 incl. all 24 V5
  pairs, `test_semantic_props` incl. 9 new tracker tests,
  `test_preflight_semantic` incl. check-set update + 4 new
  validation tests, `test_studio_script_v1` incl. capture
  test) + 183 OK regression slice (`test_product_flow`,
  `test_action_system_round27`, `test_prop_kinds`,
  `test_renderer_geometry_props`, `test_prop_support_rest`,
  `test_constraint_specs`, `test_studio_script_v1_adapter`).
  One test-file bug found and fixed mid-cycle: the naive
  NFKD fold dropped Đ (fixed in `fold_state`, pinned).
- V5 end-to-end: parse 0 errors, all 24 props carry all 3
  fields; preflight `prop_state_validation` PASS (24/24),
  `prop_states` PASS (no contradictions with seeding).
- Frame probe (`acceptance_loop/probe_prop_states.py`, job-3
  package + synthetic fields): stone declared "Intact" draws
  WORLD_STATIC, 3646 px at the ground rest in shot 1
  (bbox 76×77); stone declared "Absent" = 0 px vs control;
  ledger declared "Giant ledger" draws ~2× (88,585 px diff).
  PROBE: PASS. Eye checks:
  `prop_state_probe/stone_world_1/shot_001/f0006.png` (rock
  on the ground at the actor's side) and
  `prop_state_probe/ledger_giant/shot_044/f0006.png` (ledger
  doubled, still gripped). Shot 0 stages the stone but paints
  nothing (its crop excludes the rest position — framing, not
  a staging defect).

## Honest limits / follow-ups

- INITIAL_LOCATION is captured + forwarded, NOT consumed:
  the machine's rests are shot-environment-relative, and a
  LOC id resolves to no stage coordinates without the
  location's environment. Future environment-aware staging
  may use it; the machine does not need it today. Location-id
  validity is not validated (not in the QA block).
- Declared-held props with no staging events and no hold
  history stay pocketed (today's behaviour): the machine has
  no hold seed without events. The `worn` flag is recorded
  but no wear anchor exists yet (hat-as-prop work).
- Condition visuals (cracking/broken/burning/inscribed as
  STATE) are recorded, not rendered: state TIMELINES need
  action-compiler coverage (gap (f)) + phenomenon staging
  (defect batch). The inscription texture (CYCLE_12) is
  spec-driven and unaffected.
- `location_at` after a hold verb still returns the declared
  initial (hold verbs record no timeline change — pre-existing
  tracker semantics). Only the initial + running state were
  in scope.
- DISCOVERED during verification (CYCLE_15): 8 V5 props
  resolve to kind `generic` (broom, wine bottle, talisman,
  pillars, palm, banquet table, soldier weapons, sky horse)
  — `prop_kinds` fails on V5. New drawable kinds required;
  the pillar + palm are the CYCLE_12 inscription surfaces.

## Files

- NEW `ai_clip_studio/prop_state_specs.py`
- NEW `ai_clip_studio/tests/test_prop_state_specs.py`
- `ai_clip_studio/studio_script_v1.py` (PROP_KEYS)
- `ai_clip_studio/prop_system.py` (tracker seeding)
- `ai_clip_studio/preflight.py` (prop_state_validation)
- `ai_clip_studio/product_renderer.py` (base scale)
- `ai_clip_studio/tests/test_semantic_props.py`
- `ai_clip_studio/tests/test_preflight_semantic.py`
- `ai_clip_studio/tests/test_studio_script_v1.py`
- `acceptance_loop/probe_prop_states.py` (probe)
