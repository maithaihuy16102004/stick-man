# CYCLE_19 — BLOCK_DRAFT gate (V5 gap (f), part 3) + CLOSE/OPEN state-verb fix

Date: 2026-11-17. Owner: third-generation cinematic coding agent.

## Goal

V5's QA block mandates `MANDATORY_UNSUPPORTED_ACTION: BLOCK_DRAFT` +
`SEMANTIC_ACTION_COVERAGE: 100_PERCENT_MANDATORY`. Implement the mandate
as a general QA gate: a draft refuses while semantic actions are
unsupported. V4 declares the same mandate (V4 lines 2860/2885), so the
gate correctly applies to V4 drafts too. Zeus/Ep1 declare no mandate
and are unaffected.

## Finding that started the cycle

`doc.qa.fields` held only 10 keys; the two mandate keys (and 14
siblings) were dropped to `unsupported_fields` because QA dispatch
(`studio_script_v1.py`, context == "qa") gates capture on `_is_qa_key`
(QA_KEYS table + MIN_/TARGET_/EXPECTED_ prefixes + _CHECK/_REVIEW
suffixes). The gate could not read a mandate the parser never kept.

## Changes

1. **QA capture** (`studio_script_v1.py`): QA_KEYS += 16 keys, explicit
   enumeration (not a pattern): SCRIPT_INTEGRITY,
   SEMANTIC_ACTION_COVERAGE, HISTORICAL_MAP_VERIFICATION,
   CHARACTER_IDENTITY_CONSISTENCY, PROP_STATE_VALIDATION,
   SCENE_LOCAL_WEATHER, SCENE_LOCAL_AUDIO,
   VIETNAMESE_LANGUAGE_VALIDATION, SUBTITLE_SYNCHRONIZATION,
   NARRATION_COMPLETENESS, MAX_SPEECH_ONSET_ERROR,
   SFX_EVENT_SYNCHRONIZATION, PLACEHOLDER_GEOMETRY,
   UNAUTHORIZED_STORY_CHANGES, MANDATORY_UNSUPPORTED_ACTION,
   MASTER_APPROVAL (dual-homed with OUTPUT_KEYS). No adapter change
   (forwards `v1_qa.fields` verbatim) and no schema change
   (`qaConfig.fields` is free-form `verbatimFields`).
2. **Verdict module** (new `ai_clip_studio/block_draft_gate.py`,
   stdlib-only): `ROUTED_CATEGORIES` (MAP, CAMERA, ENVIRONMENT, AUDIO,
   DIALOGUE, COSTUME_STATE), `MANDATE_KEYS`, `qa_fields_of(package)`
   (tries `v1_qa` then `qa`), `gate_mandate(qa_fields)` (first
   matching key), `evaluate_block_draft_gate(qa_fields, unsupported)`
   -> `{active, trigger, blocked, uncovered, n_unsupported,
   n_uncovered, n_routed}`, `format_block_message(verdict, limit=10)`.
   Design decisions (do not relitigate without new evidence):
   gate active iff MANDATORY_UNSUPPORTED_ACTION == "BLOCK_DRAFT"
   (exact, case-insensitive, stripped) OR SEMANTIC_ACTION_COVERAGE ==
   "100_PERCENT_MANDATORY" (exact); any other value or absence ->
   inactive; NO bypass flag ("never lower QA standards to force a
   PASS"); coverage = compiled OR routed; unknown categories fail
   closed (block); the verdict is one pure function shared by
   preflight and pipeline so they can never disagree.
3. **Enforcement** (`production_errors.py`): new code
   `BLOCK_DRAFT_UNSUPPORTED_ACTION` + `enforce_block_draft_gate(
   package, unsupported, *, stage)` raising ProductionError (fatal,
   fix_script, diagnostic = formatted list, suggested resolution
   naming gap closure or QA-block relaxation, source ids from the
   first uncovered entry); added to `__all__`. Docstring evolution
   paragraph: the script may now decide the strict reading itself;
   unmandated scripts keep warn-and-list.
4. **Preflight** (`preflight.py`): new check `unsupported_action_gate`
   appended LAST in `_semantic_preflight_checks_inner` (after
   actor_resolution), reusing the same compile. Inactive -> pass
   with uncovered count; active+clear -> pass; blocked -> fail with
   `[BLOCK_DRAFT_UNSUPPORTED_ACTION]` + count + first entry.
   Check count 6 -> 7. Two pinned sets updated:
   `test_preflight_semantic.py` name set,
   `test_semantic_regression_matrix.py`
   `test_preflight_passes_all_six_checks` -> `..._seven_checks`.
5. **Pipeline** (`product_flow.py`): `enforce_block_draft_gate` wired
   at BOTH `check_compile_outcome` sites, inside the existing try
   blocks: stage 2b (`semantic_conflicts`, fail-fast before TTS,
   conditional on `_cue_records` as the existing check is) and stage
   7a (`action_compile`, authoritative, after TTS, before render).
   `run_product_job` does NOT call `run_preflight`, so a
   preflight-only check would be bypassable via direct draft calls;
   the 7a enforcement is the guarantee. TTS runs before 7a, so the
   gate fires after TTS but before the render (the dominant cost).
6. **CLOSE/OPEN state-verb fix** (`prop_system.py`, found by the V5
   preflight verification in this cycle): `_NO_LOCATION_VERBS` no
   longer includes generic OPEN/CLOSE. Opening/closing a lid, door,
   or chest does not presuppose holding the object; the module's own
   PROP_TRANSITIONS fallthrough already calls OPEN "a state verb".
   Only the wallet verbs (OPEN_WALLET/CLOSE_WALLET, inherently
   hand-held) and the HOLD verbs keep the held requirement.
   Container-state recording (`cont_changes`) is independent and
   unaffected. Root cause chain: CYCLE_17 coverage growth compiled
   "Lão Quân closes furnace lid" (SC16_SH01_ACT02, CLOSE, actor
   CHAR_009, prop lò_bát_quái) and CYCLE_14 declared-rest seeding
   made the furnace's ON_SURFACE location definitive, arming a
   raise that previously could not fire. This was a latent
   tracker/script tension revealed by coverage, not a regression
   in this cycle's gate code. Residual noted, not fixed here: the
   preceding sentence "Wukong is placed inside furnace"
   (SC16_SH01_ACT01) compiles to RELEASE with actor CHAR_001 --
   passive-voice misclassification, Cycle-20 territory; it does
   not block preflight.

## Verification

- New `ai_clip_studio/tests/test_block_draft_gate.py`: 16 tests OK
  (113.278s): verdict matrix (inactive/absent/other values;
  case+whitespace tolerance; routed-never-block; UNCLEAR/NO_ACTOR/
  unknown block; mixed lists; format overflow), `qa_fields_of`
  shapes, parser capture fixture (all 16 keys in `doc.qa.fields`,
  none dropped, adapter forwards), enforcement raise (code/stage/
  diagnostic) + inactive no-op, preflight wiring on REAL scripts
  with mandate injection only: Ep1 (all routed) mandated ->
  active-and-clear PASS; Zeus (31 UNCLEAR) mandated -> FAIL with
  list; both unmandated -> PASS with "no BLOCK_DRAFT mandate".
- `test_semantic_props.py`: 47 tests OK, including 4 new/kept
  CLOSE/OPEN tests: CLOSE/OPEN on a declared surface prop legal
  (single-event and after a definitive RELEASE, the exact V5
  shape); CLOSE_WALLET still raises "requires a held prop".
  Lesson: a declared seed alone is NOT definitive -- the first
  event-driven revision is silent by CYCLE_14 design; the raise
  needs a prior location-setting event. The first wallet test
  (single event) failed on this; the two-event shape fixed it.
- V5 QA capture probe (inline parse of the real V5 file): 26/26 QA
  keys in `doc.qa.fields`, 0 QA-block keys dropped. (8 header-block
  keys remain in `unsupported_fields`, expected and out of scope.)
- V5 preflight (real V5 file): 6/7 PASS; only
  `unsupported_action_gate` FAILS with exactly the 9 UNCLEAR
  entries (first: SC03_SH02_ACT05 "Crimson shoulder scarf
  identifies new king"). Before the CLOSE/OPEN fix, `prop_states`
  also failed on the furnace; after the fix it passes ("21
  scene(s), no prop-state contradiction").
- E2E draft proof `acceptance_loop/probe_block_draft.py` (log:
  `acceptance_loop/probe_block_draft.log`): PROBE PASS. Mandated
  job `block_draft_gate_proof_01`: FAILED at action_compile with
  `[BLOCK_DRAFT_UNSUPPORTED_ACTION]`, 0 frames, no MP4
  (`production_error.json` present; TTS ran before 7a as designed
  -- the 2b fail-fast is conditional on cue records, which the
  minimal script lacks; V5 has 65 cues so 2b fires there before
  TTS). Control job `block_draft_gate_control_01` (identical
  script, no QA mandate): CREATIVE_REVIEW_REQUIRED + draft.mp4
  (150,292 bytes) + 36 frames. The probe sentence "Anh Minh leans
  forward." is UNCLEAR with a resolvable actor, so the actor check
  passes and only the gate refuses.
- Regression slice (parser x4, preflight, semantic regression,
  product_flow, error propagation, prop_support_rest,
  renderer_geometry_props, shield, two_hand): 421 tests in
  842.721s, 2 failures -- both STALE CYCLE-18 PINS in
  `test_error_propagation.py`, not gate regressions: the two
  "Match cut sang Zeus..." sentences now route to CAMERA
  (Cycle-18 transition-phrase rules) instead of counting as
  CONSTRAINT, so Zeus counts moved VOCABULARY_GAP 28->27,
  CONSTRAINT 6->4, ROUTED 15->18 (events 120, total 49
  unchanged; verified entry-by-entry). Pins updated with a
  dated comment; the "Match cut" spot check moved to ROUTED.
  Re-run of `test_error_propagation`: 15 tests OK (154.383s).
  Full log: `acceptance_loop/cycle19_slice.log`.

## Consequences (flag to parent)

- Any V5/V4 draft launched after this gate lands REFUSES until the
  action gaps close (V5: 9 UNCLEAR; V4: 7 UNCLEAR). A trial-render
  relaunch will hit BLOCK_DRAFT fast with a clear list. This is
  correct per the mandate, not a launcher bug. The launcher
  (`wukong_480p_launch.py`) also proceeds past preflight only if
  every failing check is `prop_kinds`, so it stops at preflight
  too.
- Cycle 20 must close the 9 V5 UNCLEAR gaps (LEAN/LAND/EXPAND/
  REMOVE + movers, dual expansion, prop-motion/strike, eyes-narrow,
  scarf-identifies) for the gate to pass honestly. No bypass flag
  exists by design.

## Files

- `ai_clip_studio/block_draft_gate.py` (new)
- `ai_clip_studio/studio_script_v1.py` (QA_KEYS +16)
- `ai_clip_studio/production_errors.py` (code + enforcement + __all__)
- `ai_clip_studio/preflight.py` (unsupported_action_gate check)
- `ai_clip_studio/product_flow.py` (2 enforcement calls + import)
- `ai_clip_studio/prop_system.py` (_NO_LOCATION_VERBS fix)
- `ai_clip_studio/tests/test_block_draft_gate.py` (new, 16 tests)
- `ai_clip_studio/tests/test_preflight_semantic.py` (7-name set)
- `ai_clip_studio/tests/test_semantic_regression_matrix.py` (seven-check pin)
- `ai_clip_studio/tests/test_semantic_props.py` (4 CLOSE/OPEN tests)
- `ai_clip_studio/tests/test_error_propagation.py` (Zeus pins
  updated for the Cycle-18 CAMERA routing; stale-pin fix found
  by this cycle's slice)
- `acceptance_loop/probe_block_draft.py` + `probe_block_draft.log`
- `acceptance_loop/cycle19_slice.log`
