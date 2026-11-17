# Subagent A — Locomotion & Acting (Cinematic Engine Upgrade, Phases A + D)

**Date:** 2026-11-12. **Owner:** Subagent A (Character Motion and Acting).
**Scope:** `animation/rig.py`, `animation/primitives.py`,
`expression_library.py`, `action_compiler.py`, `prop_system.py`, new
modules under `animation/`, character-motion tests. No other files
were modified. No Master, no GitHub push, no Creative PASS claim.
Proofs are silent motion proofs rendered by the tool's own code
(`character_art.draw_character_v4` + ffmpeg), not episode drafts.

## 1. What was built

One shared canonical locomotion engine, parameterized per character
(directive D1). The proven planted-foot core (`primitives._locomote`)
is untouched in its geometry; profiles parameterize it.

### New: `ai_clip_studio/animation/locomotion.py`

- `profile_to_gait(profile, run, terrain)` — the single bridge from
  `cinematic_contracts.GaitProfile` to the gait dict `_locomote`
  consumes. Posture → lean, `arm_pose` → arm mode, `head_stability` →
  bob/sway damping, `body_mass` → ease scaling, `fatigue` → lean/bob/
  arm decay. `terrain="mud"` starts from the mud gait; slope/stairs/
  sand fall back to the flat gait with the requested terrain recorded
  visibly (see Limits).
- `GAIT_PRESETS` — canonical (= `CANONICAL_GAIT`), civilian (alias),
  elderly (step 0.22, cadence 60, stooped, restrained arms, fatigue
  0.3), soldier (step 0.30, cadence 100, military, swing arms), giant
  (step 0.29, cadence 55, mass 3.0, regal). Parameters only; giant
  SCALE comes from the renderer's existing scale-variant mechanism
  (height 972 px), never from the gait.
- `resolve_gait_profile` — name / GaitProfile / None → profile.
- `duration_for_distance` — segment duration so the CRUISING speed
  equals the profile's effective speed: travel time accounts for the
  ease profile's 1/(1−0.15) cruising factor plus the anticipation +
  settle allowance (mass-scaled). The planning/measurement loop
  closes: planned cadence == measured cadence (see §4).
- `plan_locomotion` + `VALID_TRANSITIONS` + `state_at` — the 9
  `LocomotionState`s with enforced transitions. A direction change
  between travel segments requires an intervening TURN segment or a
  declared cut; otherwise it raises. Accepts enum names and values.
- `check_facing_continuity` — facing flips only mid-turn
  (`turn_u > 0`) or at a declared cut time.
- `check_facing_vs_travel` — facing must match travel direction,
  sustained over ≥3 consecutive frames (a single-frame hip shift is
  the anticipation crouch, not backwards travel — see §5).
- `sample_primitive`, `footfall_times` (shared with Phase G audio:
  footstep SFX times), `knee_angle`.
- `measure_locomotion` — all 8 `LocomotionMetrics` in normalized
  character-space units (fractions of character height). Requires ≥3
  footfalls (a standstill still yields 2). Cadence is the steady-state
  rate from interior inter-footfall intervals (see §5). Callers must
  pass the travel portion (anticipation/settle excluded): the settle's
  foot gather would otherwise add a spurious strike and shorten the
  stride, and standstill time would dilute the cadence.

### New: `ai_clip_studio/animation/silhouette.py`

Data-level identity gate: `identity_signature` (shape features only —
template, body variant, hat, hair, moustache, glasses, cane, costume,
height; colour recorded separately and NEVER scored),
`shape_distance` (weighted; hat 3.0, hair/costume/template 2.0,
moustache/glasses/cane/body 1.0, height 4.0 × relative difference),
`distinguishable` (threshold 3.0, names the differing features),
`pairwise_report`, `grayscale_features`. Pixel-level silhouette IoU
needs the renderer — spec S5, not implemented here.

### `animation/rig.py` (surgical)

- `GAIT_DEFAULT` / `GAIT_RUN` gained explicit `step_length_frac` /
  `stride_length_frac` keys. `stride_frac` is kept as the legacy alias
  and ALWAYS equals the step length (it was always the step: strikes
  are `step` apart, same-foot strikes `2*step` apart).
- `walk_pose(phase, stride, amp, profile=None)` — identical output
  with no profile (verified by test against the legacy formula). With
  a profile, thigh amplitude derives from the step length, arms from
  `arm_pose`, bob from `head_stability`, lean from posture.
- `Stickman.__init__` gained `gait_profile=None` (stored as given, no
  contract import in the rig). `walk_to`/`run_to`/`walk_mud` read it
  when no explicit profile is passed.

### `animation/primitives.py` (surgical, default path byte-identical)

- `_locomote` reads `step_length_frac` (fallback: `stride_frac`); a
  single `_arms(cyc)` helper implements the four arm modes (swing =
  the proven contralateral swing, exactly as before; task, carrying,
  restrained) in the anticipation, travel and settle branches;
  anticipation/settle scale with `ease_scale`; head sway scales with
  `sway_scale`. With no profile, every default is the legacy value.
- `walk_to` / `run_to` / `walk_mud` / `detour_walk` / `board_vehicle`
  accept `profile=None` (explicit profile > character's carried
  `gait_profile` > legacy gait dict). A mud profile in `walk_to`
  delegates to `walk_mud`.
- New `seated_idle` primitive (breathing + head drift while seated;
  never touches foot/hand targets) + `PRIMITIVES` + completion entry
  + `compile_actions` dispatch. Dispatch also passes `profile`
  through for `walk_to`/`run_to`/`walk_mud`.
- NOTE: adding `seated_idle` to the registry trips the sync test in
  `test_trait_derivation.py` (see §6, spec S1 — one line, ATLAS-owned
  file, not edited here).

### `expression_library.py` (additive)

- `blink_times_for(duration, seed, ...)` — deterministic blink
  schedule (feeds `blink_envelope`/`params_at`; faces never freeze).
- `validate_transitions(timed_transitions, cut_times, beat_times)` —
  major changes (base expression changes, extended labels resolved
  first) must align to a cut/beat within 0.12 s; major + `micro`
  alignment and unresolvable states are violations. Returns
  violations; never re-times anything.
- `schedule_transitions(requests, ...)` — snaps major changes to the
  nearest cut/beat anchor within tolerance, warning on every snap and
  on every unsnapped change. Existing API untouched.

### `action_compiler.py` (additive, no event-count change)

- `locomotion_state` param on WALK/RUN/MARCH/WALK_MUD/TURN/STOP/IDLE/
  WAIT events (MARCH → WALK; STOP → STOP_WALK).
- `gait_profile` param passed through verbatim from character data
  when present (dormant until trait derivation supplies it — spec S3).
- Event counts and types verified unchanged with and without gait
  data (test). Compile-time direction-reversal detection is NOT
  implemented: events carry no staging geometry, so reversal
  enforcement lives in `plan_locomotion` + the facing guards (spec S4).

### `prop_system.py` (additive)

- `check_chain_order(events, initial_holders)` — grasp → use →
  handover/release order violations (use/handover/release without a
  preceding grasp, use by a non-holder). The state machine's runtime
  tolerance (diagnostics) is unchanged; this fails loudly for proofs.
- `verify_chain(psm, samples, events)` — teleports per prop
  (`sampled_max_jump`), contacts at each event's CONTACT MOMENT (not
  always the midpoint: handover at the event end, grasp at the grasp
  fraction, sustained actions mid-event — see §5), state sequences,
  order violations.
- `_contact_moment_u` — the per-action contact-moment rule.

## 2. Tests

New files (84 tests, all passing):

| File | Tests | Covers |
|---|---|---|
| `tests/test_locomotion_engine.py` | 45 | step/stride separation, presets, walk_pose legacy+profile, state machine, facing guards, measurement loop closure (all 4 presets + short walks), profile primitives, seated idle |
| `tests/test_expression_transitions.py` | 18 | blink schedule, transition validation, scheduling/snapping |
| `tests/test_silhouette.py` | 8 | colour-only indistinguishability, hat/costume/height differentiation, pairwise report |
| `tests/test_prop_chain.py` | 11 | chain order rules, full chain verification on real primitives |
| `tests/test_action_compiler_locomotion.py` | 5 | locomotion_state params, gait passthrough, event-count invariance |

Existing owned-area tests re-run: 257/257 pass
(`test_action_compiler`, `test_animation_primitives`,
`test_animation_v5/v6/v7/v8`, `test_cinematic_contracts`,
`test_expression_library`, `test_primitives_recovery`,
`test_prop_system`, `test_scale_variant`, `test_testc_phase2`).

Full suite: see §6 (1 known failure, trait-registry sync, spec S1).

## 3. Proofs (rendered, 1920×1080 / 24 fps / H.264, silent)

Scripts under `acceptance_loop/cinematic_upgrade/proofs/` (they call
the existing renderer; flat staging only — no environment art, which
is Subagent B's area):

| Test | Script | Video | Sheet | Measurements |
|---|---|---|---|---|
| A — canonical walk, 11.70 s | `proof_test_a.py` | `test_a/test_a.mp4` | `test_a/test_a_sheet.png` | `test_a/measurements.json` |
| B — variants, 14.40 s | `proof_test_b.py` | `test_b/test_b.mp4` | `test_b/test_b_sheet.png` | `test_b/measurements.json` |
| E — prop chain, 12.95 s | `proof_test_e.py` | `test_e/test_e.mp4` | `test_e/test_e_sheet.png` | `test_e/measurements.json` |

All three contact sheets were viewed. TEST A: planted feet, visible
front-on turn, walk-back facing correct. TEST B: four distinct
silhouettes, giant at 1.8× scale. TEST E: approach → sit → pen →
write → sign → document transfer reads end to end; hands meet at the
handover (0.46 px gap).

## 4. Measurements

All lengths in character heights (H). Travel-portion measurements
(anticipation/settle excluded).

### TEST A — canonical walk (profile: step 0.29, stride 0.58, cadence 80)

| Walk | Step | Stride | Cadence | Head disp. | Sliding | Stance | Knee cont. | Symmetry |
|---|---|---|---|---|---|---|---|---|
| 1: 900 px right | 0.290 | 0.579 | 80.0 | 0.001 | 0.006 | 0.88 s | 14.8°/fr | 0.997 |
| 2: 600 px left | 0.290 | 0.579 | 80.0 | 0.001 | 0.003 | 0.79 s | 16.2°/fr | 0.997 |

Facing continuity: 0 violations. Facing-vs-travel: 0 violations.
Expression transitions: 0 violations (neutral → thinking, cut-aligned
at the turn). Bone-length checks: 0 violations / 24 sampled frames.
Footfalls: 18 (available for Phase G footstep sync). Blinks: 3
(deterministic schedule, seed 7).

### TEST B — variants, one engine

| Variant | Profile step/cad. | Step | Stride | Cadence | Head disp. | Sliding | Stance | Knee cont. | Symmetry |
|---|---|---|---|---|---|---|---|---|---|
| adult | 0.29 / 80 | 0.290 | 0.579 | 80.0 | 0.001 | 0.002 | 0.67 s | 15.7°/fr | 0.997 |
| elderly | 0.22 / 60 | 0.219 | 0.438 | 60.0 | 0.003 | 0.005 | 1.09 s | 6.9°/fr | 0.995 |
| soldier | 0.30 / 100 | 0.300 | 0.600 | 102.9 | 0.001 | 0.003 | 0.50 s | 19.2°/fr | 1.000 |
| giant (H=972) | 0.29 / 55 | 0.289 | 0.579 | 55.4 | 0.005 | 0.004 | 1.01 s | 10.5°/fr | 0.983 |

Soldier cadence 102.9 vs profile 100 (+2.9%) is frame quantization on
a 2.4-step walk (1 frame at 24 fps = 7% of a 0.6 s interval), not an
engine error. All facing guards clean for all four variants.
Silhouette pairs (threshold 3.0): adult–elderly 11.0, adult–soldier
7.0, adult–giant 5.7, elderly–soldier 9.0, elderly–giant 9.7,
soldier–giant 5.7 — all distinguishable. The giant's path was 700 px
vs 400 px for the others so it takes a comparable number of steps
(2.5); measurements are in normalized units.

### TEST E — prop chain (12.95 s, 311 frames)

Chain-order violations: 0. State-machine diagnostics: 0. Teleports:
none (pen max 953 px/s, paper max 509 px/s; bound 1200 px/s). Pen-tip
max excursion outside the paper during WRITE/SIGN: 0.0 px. Holder at
end: receiver. States — pen: WORLD_STATIC → APPROACHING → GRASPED →
ATTACHED_TO_HAND → IN_USE → ATTACHED_TO_HAND; paper: WORLD_STATIC →
APPROACHING → GRASPED → ATTACHED_TO_HAND → TRANSFERRED.

| Event | Contact moment | Measured | Tolerance | Result |
|---|---|---|---|---|
| E1 HOLD_PEN | grasp (0.40) | 0.0 px | 60 px | PASS |
| E2 WRITE | mid-event | 0.0 px | 10 px | PASS |
| E3 SIGN | mid-event | 0.0 px | 10 px | PASS |
| E4 PICK_UP paper | grasp (0.45) | 0.0 px | 40 px | PASS |
| E5 HAND_OVER | event end | 0.46 px | 60 px | PASS |

## 5. Findings from measurement (fixed during this work)

1. **Cadence estimation.** The first span-based cadence overshot by
   ~30% (105 vs 80): anticipation/settle consume time without
   footfalls, and the two slice-start strikes coincide. Fixed two
   ways: `duration_for_distance` now plans cruising speed (ease
   factor + anticipation/settle allowance), and `measure_locomotion`
   estimates steady cadence from interior positive intervals only
   (first/last dropped as ease-contaminated). Long and 2-step walks
   now measure their profile cadence under one uniform rule.
2. **Facing guard false positive.** The anticipation crouch shifts
   the hip back ~3 px for one frame; the guard first flagged it as
   backwards travel. The guard now requires ≥3 consecutive opposing
   frames (a real backwards walk persists; a crouch does not).
3. **Handover contact moment.** Hands converge linearly in `give_to`
   and meet only at the event end; a midpoint contact check fails a
   correct handover (157 px apart mid-event). `verify_chain` now
   checks each action at its contact moment.
4. **Handover reach.** With the receiver 350 px away, the meeting
   point was beyond the receiver's arm reach and the IK clamp left a
   33 px hand gap. At 300 px apart the gap is 0 px. Staging rule in
   spec S7.
5. **Knee continuity 7–21°/frame is swing speed, not popping.**
   Verified by inspection: the knee angle ramps smoothly through the
   swing (157°→106° over 10 frames). Present identically on the
   legacy no-profile path (pre-existing). Test bound 25°/frame.
6. **Foot sliding 0.001–0.006 H is a tolerance artifact.** Planted
   feet never move in x by construction (space-based strikes); the
   residual is the 4 px contact tolerance catching lift-arc ends.

## 6. Failures / limits (honest)

1. **Full suite: 1 known failure** —
   `test_trait_derivation.TestSyncWithEngine.test_primitives_match_registry`
   expects `PRIMITIVE_NAMES` (in ATLAS-owned `trait_derivation.py`)
   to equal the `PRIMITIVES` registry (33 entries). `seated_idle`
   makes 34. Fix is spec S1 (one line + count 33→34). Not edited
   here: the file is outside my ownership. All other tests pass:
   full suite 1622 tests, 1621 pass, 1 failure (this one, verified in
   isolation). An earlier mid-work run showed 1620 tests / the same
   single failure.
2. **Terrain:** only `mud` has engine behaviour. `slope`, `stairs`,
   `sand` fall back to the flat gait; the requested terrain is
   recorded in the gait dict so the gap stays visible. `walk_mud`
   with a profile works (step capped at 0.15 H).
3. **Stride is reported, not driven.** The engine spaces strikes by
   `step_length`; `stride_length` is measured and reported but does
   not independently drive the gait (asymmetric gaits unsupported).
   See question Q2.
4. **Back-knee geometry cap in `kneel_pick`** (pre-existing,
   unchanged): ~33° back knee is a proven geometric cap, not an
   unfixed bug.
5. **Handover meeting height** follows the giver's `root_y`
   (pre-existing `give_to` behaviour): a seated giver hands over at a
   higher relative height. Reads acceptably in TEST E; flagged, not
   changed.
6. **Pixel-level silhouette IoU** not implemented (needs the
   renderer) — spec S5. The data-level gate is implemented and all
   TEST B pairs pass it.
7. **Proofs are silent, flat-staged motion proofs.** No audio (footfall
   times are provided for Phase G), no environment art, no camera work
   (Subagent B / ATLAS areas). No episode content was rendered.
8. **No compile-time reversal detection** (see §1, action_compiler):
   enforcement is at plan time (`plan_locomotion`) and measurement
   time (facing guards).

## 7. Cross-boundary specs for ATLAS (exact)

- **S1 — `trait_derivation.py`:** add `"seated_idle"` to
  `PRIMITIVE_NAMES` (frozenset near line 80). **Test:**
  `test_trait_derivation.py::test_primitives_match_registry`, change
  `len(PRIMITIVE_NAMES) == 33` to `34`. Unblocks the 1 suite failure.
- **S2 — `product_renderer.py` (character construction):** read the
  character trait `gait_profile` (preset name or profile dict),
  resolve with `animation.locomotion.resolve_gait_profile`, and set
  `char.gait_profile` when building the character (or pass
  `profile=` explicitly at each `walk_to`/`run_to`/`walk_mud` call
  from the event's `required_pose.params["gait_profile"]`).
  `walk_to`/`run_to` already read `char.gait_profile`; no engine
  change needed.
- **S3 — `trait_derivation.py` / adapter:** derive `gait_profile`
  from character traits (elderly → `"elderly"`, soldier/military →
  `"soldier"`, giant-scale → `"giant"`, default: absent = canonical).
  The compiler passthrough (§1) is dormant until traits supply it.
- **S4 — `product_renderer.py` `plan_shots` (Phase B):** emit, per
  shot, the locomotion direction (+1/−1) and cut boundaries, and call
  `animation.locomotion.plan_locomotion` over each continuous
  locomotion segment (with `cut_before` at shot boundaries) to
  validate direction changes. Locomotion shots are normally framed
  full-body (coordinate with Subagent B's `camera_planner.py`).
- **S5 — `qa_gates.py`:** pixel silhouette IoU — render each
  character alone against a flat background, grayscale + threshold,
  pairwise mask IoU; characters whose IoU is above the threshold
  ATLAS sets fail the identity gate. The data-level gate
  (`animation/silhouette.py`) already covers unit tests and proofs.
- **S6 — audio timeline (Phase G):** place footstep SFX at
  `animation.locomotion.footfall_times(frames, fps, ground_y)` —
  footstep at foot contact, never at scene start. The function
  returns `[{t, foot, x}]` sorted by time.
- **S7 — staging / `plan_shots`:** handover partners must stand
  within combined arm reach of the meeting point (measured: 350 px
  apart → 33 px hand gap from the IK clamp; 300 px apart → 0 px).
  Either stage partners closer or move the meeting point; do not
  widen contact tolerances to hide a reach gap.
- **S8 — `character_art.py`: NO CHANGE NEEDED.** Silhouette
  differentiation works with the existing hat/hair/costume/moustache/
  glasses/cane fields (all TEST B pairs distinguishable, head ratio
  0.34 untouched). New per-script variants are trait data, not art
  changes.

## 8. Interface questions for ATLAS

- **Q1.** The contract's canonical default `arm_pose` is `"task"`,
  but the legacy no-profile path uses `"swing"`. I preserved legacy
  behaviour exactly. Should the product flow always pass a profile
  (so all renders use task arms, per the reference), or should the
  legacy default change? Decision needed before episode renders.
- **Q2.** `GaitProfile` permits `stride_length < 2 × step_length`
  (asymmetric gaits). The engine currently drives strikes by step
  only. Is asymmetric-gait support wanted (stride as an independent
  input), or should stride be constrained to `2 × step`? Currently
  stride is measured/reported, not driven.
- **Q3.** `schedule_transitions` keeps a major change's requested
  time (with a warning) when no cut/beat anchor is within tolerance.
  Should the planner treat that warning as a hard failure, or is a
  warned unsnapped change acceptable in a draft?
- **Q4.** Should `plan_locomotion` be called per shot or per
  episode? Recommended: per continuous locomotion segment, with
  `cut_before` at shot boundaries (spec S4). Confirm the call site.
