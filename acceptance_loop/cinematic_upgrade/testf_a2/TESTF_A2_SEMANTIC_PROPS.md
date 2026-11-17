# TESTF_A2 — Semantic Action Integrity + Semantic Prop Geometry

**Subagent A2, Semantic Production Engine Upgrade, 2026-11-12.**
**Brief:** Mai's NEXT ENGINE RECOVERY DIRECTIVE (2026-11-12 20:50) + REDIRECT
(Semantic Production Engine Upgrade, 2026-11-12 21:05, §13). Built against
ATLAS-owned `semantic_contracts.py` (import-only, never edited) and
`docs/SEMANTIC_ENGINE_CONTRACTS.md`.

**Starting point:** Subagent A's Test F work
(`testf_a/TESTF_A_ACTING.md`): bolt shape spec, `energy_glow_at` interface,
`hammer_strike`, handover staging. A's flagged item (LEFT-hand receive vs
the script's RIGHT) is fixed here.

**Headline result:** the same engine now distinguishes the three wallet
stories structurally — Hitler takes the wallet from his coat pocket
(TAKE_FROM_POCKET, never ground-staged), Zeus receives the bolt with the
RIGHT hand (RECEIVE_PROP, RIGHT), Minh picks the wallet up from the ground
(BEND_PICK, ground-staged) — proven by three code-rendered clips plus a
prop geometry sheet and a cue before/after table, all measured below.

## 1. Files changed (owned scope only)

| File | Change |
|---|---|
| `ai_clip_studio/vi_script_parser.py` | Phrase-aware `ACTION_VERBS` + span-greedy matcher; `extract_action_cues_detailed` with contract-enum provenance. Narrow scope only (map + cue functions). |
| `ai_clip_studio/action_compiler.py` | Contextual resolver (16-field `SemanticAction`); conflict detection R1–R5 + `check_cue_authorization`; total semantic→verb mapping; 5 new verbs; classification refinements; cross-language prop-mention bridge; receive prop carry-over; direction-aware destinations; provenance on every event. |
| `ai_clip_studio/prop_system.py` | Receiver-hand parameterisation; PSM branches (ground pickup, OPEN/CLOSE, paired handover, RECEIVE_PROP); `SemanticPropTracker` + staging validator; semantic prop geometry (17 builders, 10 families); kind inference for `generic` props; grip-origin convention fix (bag/cup/key); trident widening. |
| `ai_clip_studio/animation/primitives.py` | `give_to`/`hand_over` `receive_hand`; new `crouch` + `receive_prop` primitives + dispatch + completion docs; `KNEEL_PICK_GRASP_U`, `RECEIVE_REACH_U` constants. |
| `ai_clip_studio/tests/test_testf_acting.py` | Extended: 38 → 75 tests (+37 A2). |
| `ai_clip_studio/tests/test_semantic_props.py` | New: 34 tests. |
| `ai_clip_studio/tests/test_cue_extraction.py` | New: 25 tests. |

**Not changed (none needed):** `expression_library.py`, `animation/rig.py`,
`animation/locomotion.py`, `animation/silhouette.py`. **Never touched:**
`semantic_contracts.py` (import-only), the adapter, `product_*`,
`trait_derivation.py`, QA, environment, lighting, map, server, assets,
affiliate. Mai's scripts untouched.

## 2. Phrase-aware cue extraction (root-cause fix)

The old map matched single words (`cúi` → `bend_pick`, `lấy` → `take`) with
no phrase context, so "hơi cúi đầu" staged a ground pickup. The rewrite is
phrase-aware with a span-greedy matcher (longest span wins, overlap
rejection, span competition before dedup):

- `cúi đầu / cúi mặt / ngẩng đầu / nghiêng đầu` → `head_tilt`, never
  `bend_pick`.
- `bend_pick` ONLY on explicit ground-pickup phrasing: `cúi (xuống) nhặt`,
  discontinuous `cúi…nhặt` (gap refuses to cross `đầu`/`mặt`), or `nhặt` +
  ground evidence within 30 chars (`dưới đất`, `lên`, `rơi xuống`, …).
- `lấy…từ túi/ba lô`, `lấy…ra khỏi`, `móc`, `rút` → `take_out`.
- Bare `lấy`/`nhặt` → `take`; the object's source is the prop system's
  job, never an assumed ground.

**Four-text regression (all pass, `test_cue_extraction.py`):**

| Text | Result |
|---|---|
| Hitler SC01 (verbatim) | `[walk, head_tilt, stop, take_out, open, look, put_away]` — no `bend_pick` |
| Minh/Lan `cúi xuống nhặt chiếc ví dưới đất` | `[bend_pick]` — true case preserved |
| Zeus forge | `[give, take]` — no `bend_pick` |
| Office fixture (authored neutral) | `[head_tilt, wave, take_out, smile]` — no `bend_pick` |

Guards pinned: bare `nhặt chiếc ví` → `[take]`; `cúi đầu, nhặt…lên` →
both cues; `cúi xuống nhặt đồ` → `[bend_pick]` only (span competition
blocks the bare take); the old pinned fixture
`[run, stop, bend_pick]` preserved.

**Cue records** (`extract_action_cues_detailed`, 1:1 with the cue list)
carry `source_script_hash/scene_id/shot_id/directive_id` (caller-supplied,
`None` when unknown, never invented), `action_origin =
PLANNER_INFERRED_ACTION`, `inference_reason` naming the matched pattern +
span, `authorization_status = INFERRED` (contract enums; `matched_text`
is the normalized span, offsets index the original text).

**Before/after table:** `cue_before_after.md` / `.json`. The Hitler row
compares the RECORDED old list from `jobs/req_b741afd59822/scene_package.json`
(`walk, stop, bend_pick, take, open, put_away, look`) with the new list
live; the other rows reconstruct the old decisive cues from the two old
map entries quoted verbatim in `CONTAMINATION_INVESTIGATION.md` §3 (the
full old map was not preserved — no git history — so only decisive cues
are claimed there; labelled in the output).

## 3. Contextual Vietnamese action parsing (16-field resolution)

`resolve_semantic_action` resolves one directive sentence to a frozen
`SemanticAction` (contract shape). Architecture: `_classify` supplies the
verb family; disambiguation decides the semantic type from DISCRIMINATING
context (source location for the take family, body part for the cúi family,
named hand for receives) — not keyword soup, independent of `ACTION_VERBS`.
One action per sentence (same granularity as `_classify`; the cue layer
stays multi-action). Face-only/idle/point/raise-hand sentences have no
contract type → `None`. Missing actor or scene id raises (never invented).

- **All 7 `EXAMPLE_RESOLUTIONS` rows resolve correctly**, with the
  `wrong` column unreachable, plus discriminating fields (body part,
  source location, hand).
- **19 paraphrases pass**, incl. `Minh cúi người, đưa tay nhặt chiếc ví
  lên` → BEND_PICK, `Rút điện thoại từ túi quần` → TAKE_FROM_POCKET,
  `Lấy túi` → TAKE (0.85), `Nhận thanh kiếm bằng tay trái` →
  RECEIVE_PROP/LEFT, `Nhặt chiếc ví dưới đất` → PICK_FROM_GROUND
  (no bent-posture evidence — the BEND_PICK/PICK_FROM_GROUND distinction
  is posture, both map to KNEEL_PICK).
- **Negatives pass:** `ngẩng đầu` alone → `None` (no HEAD_TILT_UP type);
  `nhận ra` → `None`; `Điện chạy nhẹ quanh cánh tay` → `None`
  (phenomenon-subject guard); `Lấy làm tiếc` → `None`.
- **Destinations are direction-aware:** bare locatives (`dưới đất`,
  `trên bàn`) are sources in take sentences and destinations only for
  placement verbs; `Cất ví vào túi` → pocket, `Đặt bút xuống bàn` →
  surface, `Bước lên xe buýt` → vehicle.
- **Hands:** explicit mention only (`NONE` when unmentioned — the record
  states story meaning; the engine default lives in event params).
- **Confidence:** 1.0 explicit, 0.85 inferred-source / take-fallback.
- `resolve_semantic_actions(package)` runs through `compile_actions` with
  a `semantic_sink` (single actor-resolution path, consistent by
  construction).

## 4. Provenance + conflict detection

Every compiled event carries the 7 provenance fields
(`source_script_hash`, `source_scene_id`, `source_shot_id`,
`source_directive_id`, `action_origin`, `inference_reason`,
`authorization_status`) plus `semantic_action_type`. Explicit directives:
`EXPLICIT_SCRIPT_ACTION`/`AUTHORIZED`; gait notes: `SAFE_SUPPORTING_ACTION`
(semantic `None`); unsupported entries: `UNSUPPORTED_ACTION`/`REJECTED`
(documented choice — explicit, never a substitution).

**Conflict mechanism** (`detect_conflicts`, rules R1–R5, contract
`ConflictRecord` + `resolve_conflict` semantics, `LEVEL_AUTHORITY`:
parser 1, compiled/renderer 3, staging 4, cues 5):

| Rule | Conflict | Winner | `fails_preflight` |
|---|---|---|---|
| R1 | `bend_pick` cue vs pocket take/put-away in scope (escapes when a genuine ground pickup is also directed) | compiled event | No |
| R2 | `rain` cue vs explicit no-rain directive text | parser | No |
| R3 | parser resolution vs forbidden compiled verb (`FORBIDDEN_SEMANTIC_COMPILATIONS`; specializations never flag) | parser | No |
| R4 | staging rests a prop on the ground while its semantic location is not `ON_GROUND` (unknown skipped) | compiled event | No |
| R5 | renderer substitutes a different primitive than compiled | unresolved (equal authority) | **Yes** |

**Semantics (contract, supersedes the pre-redirect design):**
cross-authority conflicts RESOLVE to the higher authority and do NOT raise
— the compiled event wins and the consumer must discard the losing cue via
the record. Only unresolved mandatory conflicts fail preflight.
`check_cue_authorization` (wired into `compile_actions` when `inferred_cues`
are supplied) returns records and raises `UnauthorizedStoryChange` only on
`fails_preflight` records; R1/R2 alone can never raise (they always
resolve), so the raise is defensive in the cue path — **ATLAS's preflight
must call `detect_conflicts` directly and fail on `fails_preflight`** (R5).
Cue binding prefers shot id, falls back to scene id; unbound records are
skipped, never guessed. R3 cannot fire inside `compile_actions` itself
(the resolver derives from the same classification) — it is a cross-module
check for independently supplied semantic actions.

**Real-package verification:** Ep1 SC01 resolves
WALK/HEAD_TILT_DOWN/STOP/TAKE_FROM_POCKET/OPEN/LOOK_AT/CLOSE/PUT_AWAY/
BREATHE; a stale `bend_pick` cue yields an R1 record (winner COMPILED_EVENT);
new cues yield zero conflicts; Zeus SC08_SH02 = GIVE + RECEIVE_PROP.

## 5. Compiler: total mapping, new verbs, refinements

**`SEMANTIC_TO_COMPILER_VERB` is TOTAL: 32/32 entries** (asserted in tests;
every value ∈ `ACTION_TYPES`; no mapping produces its own type's forbidden
verb). New verbs: CROUCH (`crouch`), RECEIVE_PROP (`receive_prop`), OPEN /
CLOSE (reuse the two-hand open/close execution; object articulation is the
prop/environment's job), BOARD (`walk_to` approach; the step-up is staging's
concern — ATLAS).

**Classification refinements** (order-sensitive, all pinned by tests):
- OPEN/CLOSE rules (bare `mở` deliberately excluded — `mở rộng` is a
  camera verb); RECEIVE_PROP rules with `_RECEIVE_EXCLUSIONS` (`nhận ra`,
  `nhận thấy`, … veto); CROUCH rules after BEND_PICK (pickups/flinches
  never become crouches); BOARD rules; HAND_OVER += `trao tay`,
  `chuyển giao`, `bàn giao`.
- Bare `quỳ` REMOVED from KNEEL_PICK (kneeling alone is a posture, not a
  pickup; `quỳ xuống nhặt` still fires). Verified: no `quỳ` in either real
  script.
- **TAKE_FALLBACK:** `lấy` + object noun → PICK_UP (closes the bare-`lấy`
  gap: `Lấy bút trên bàn` was UNCLEAR); exclusions (`lấy làm`, `lấy vợ`,
  …) veto.
- **Split take-from-pocket check:** take verb preceding a from-pocket
  marker in token order → TAKE_OUT (`Rút điện thoại từ túi quần` fixed;
  `lấy túi` correctly stays TAKE).
- **Phenomenon-subject guard:** sentences starting with a phenomenon
  phrase (`điện`, `ánh sáng`, `tia sét`, …) route to ENVIRONMENT, fixing
  the real Zeus misclassification `Điện chạy nhẹ quanh cánh tay` → RUN.
- `_classify` now returns `(action_type, category, notes, match_info)`
  (mechanism/phrase/detail); `_contact_points` gains OPEN/CLOSE prop
  contact, RECEIVE_PROP `character_hand` with `target_hand`, CROUCH
  two-feet ground contact. `_classify` has exactly 2 callers, both inside
  the compiler (safe).

**Cross-language prop-mention bridge** (`_prop_index`): props described in
English with kind `generic` (the Zeus package shape) now match Vietnamese
mentions — an English kind-noun in the prop's own name/description/kind/id
adds that kind's full vocabulary (longest-match selection keeps this safe).
New kind vocabularies: hammer, trident, helmet, chain, stone; plus `vở`,
`notebook`, `cặp sách`, `chén` (found by the drift guard, §7). Measured on
the real Zeus job: HAMMER_STRIKE → `prop_forge_hammer`, HAND_OVER →
`prop_lightning` (both were `None` before).

**Receive prop carry-over:** a RECEIVE_PROP sentence naming no prop inherits
the shot's earlier HAND_OVER prop (backward-only, noted on the event).
Zeus SC08_SH02's receive now carries `prop_lightning`.

**Known gap (ATLAS-owned, flagged with evidence):** the Zeus HAND_OVER
event's actor resolves to CHAR_ZEUS (the receiver) because CHAR_CYCLOPS is
excluded from the character map as a VOICE:NONE extra — the extras gap.
The PSM transfer then interpolates from the wrong giver hand at the
package level. The proof uses named actors and is unaffected; the adapter
fix is ATLAS's.

## 6. Prop state machine + tracker + ground rule

**PSM branches added:** ground pickup (BEND_PICK/KNEEL_PICK — **the old
`_build` had NO branch here: ground pickups left the prop WORLD_STATIC
while the character grasped air**); OPEN/CLOSE (container detail markers);
paired HAND_OVER + RECEIVE_PROP (TRANSFERRED stays open until the receive
completes — no double-transfer swing); RECEIVE_PROP (receiver/giver hands
from params/held state). `_contact_moment_u`: KNEEL_PICK → 0.50,
RECEIVE_PROP → 0.60. `transform_at` does NOT raise on the ground rule
(enforcement = tracker + validator + R4).

**`SemanticPropTracker`** enforces `PROP_TRANSITIONS` per prop:
initial locations back-propagated from the first location event's required
from-state (unique from-state, else HELD via `_infer_from`, always
recorded as inferred); inferred states revisable with warning; definitive
contradictions RAISE `ForbiddenPropTransition` only when the event carries
a semantic type (legacy events warn + assume — preserves old job records);
hold/use verbs NEVER raise (warn + revise); container states
(CLOSED/OPEN/NOT_APPLICABLE) switch at event end; `transfer_in_progress`,
`holder_at`, `location_at`/`container_at`/`lifecycle_at` queries.

**Ground rule:** `ground_rest_allowed` is strict — definitive `ON_GROUND`
only; unknown is never ground. `validate_staging_against_semantics`
raises ONE `ForbiddenPropTransition` listing EVERY mismatch
(ground→ON_GROUND, pocket→IN_POCKET, surface→ON_SURFACE).

**Real-job smoke (after all edits):** Ep1 52 events/19 unsupported,
Zeus 61/95 (same 156-sentence total as the job record; 5 more sentences
resolve via the new verbs/fallback), ZERO tracker warnings, ZERO
`ForbiddenPropTransition` on either real job. Wallet/letter start
IN_POCKET; bolt/hammer start HELD_RIGHT; the Zeus paired transfer runs
GIVE HELD→IN_TRANSIT → RECEIVE_PROP IN_TRANSIT→HELD_RIGHT.

## 7. Semantic prop renderer

**Geometry** (`prop_system.py`): specs of composed polygon/polyline/rect
parts (circles pre-converted so rotation is exact), material slots,
grip/contact/attachment points, state-dependent geometry, articulated
subparts. Conventions: local coords, **origin at GRIP**, +y down,
clockwise-positive rotation (same as `bolt_polygon_vertices`).
**10 families, 17 builders** (musical_instruments / furniture /
everyday_objects are taxonomy-reserved with no builders — unknown kinds
raise). Builders reuse single sources of truth: bolt wraps
`bolt_shape_spec`; hammer uses `hammer_head_position`/`HAMMER_*`; pen uses
`pen_tip_position`/`PEN_*`.

- Bolt: 8-vertex closed zigzag (reflex turn, spine alternates sides — NOT
  a box); lit by default (halo part 1.35× + `emissive` slot); unlit has
  core only. Grip at origin; contacts grip/tip_top/tip_bottom/glow_center.
- Wallet: closed 3 parts (110px) vs open 6 parts (148.5px, fold + card
  slots + bill), driven by `open_u`.
- Hammer: articulation `{joint, angle_param: grip_angle_rad, subparts:
  [handle, head]}`, `strike_face` contact.
- Trident/helmet/sword/staff/shield/crown/ring/hat/cup/key/letter/book:
  parametric geometry as designed (multi-line polylines split into
  separate parts — no zigzag connectors).
- **Grip-origin fix (found by tests):** bag/cup/key had grips offset from
  the origin; all 17 kinds now put the grip at (0,0).
- **Trident widening (found by visual inspection):** spread 34 → 0.22×
  length, longer prongs, thicker shaft — it now reads as a trident.

**Materials:** `resolve_materials(spec, catalog)` → (resolved, missing);
missing slot raises `MissingMaterialError` unless `engineering_preview`
(magenta placeholder + reported). Material shape: `{fill (required),
outline, width, emissive, glow_color, glow_radius_px}`. B2 owns the
catalog; the slot interface is this shape. Glow is DATA only (emissive
slot + `energy_glow_at`); lighting renders it.

**Placeholders:** `draw_prop_placeholder` requires `engineering_preview=True`
explicitly (else `ValueError`); production paths must raise
`UnsupportedPropError`. No silent brown boxes anywhere in this system.

**Kind inference** (found by proof (ii)): props with kind `generic`
recover their kind from their own name/description/id text (longest phrase
wins), recorded on the spec as `kind_inferred`. Explicit non-generic kinds
are authoritative and never inferred over; unmatchable `generic` props
raise. Zeus: bolt/hammer/trident/helmet infer; **chain/stone/boulder raise
(no builders — flagged for ATLAS/B)**. A drift-guard test pins the
inference table as a subset of the compiler's `PROP_KIND_NOUNS`
(deliberate deltas: bare `túi`, `glass` excluded; bare `chìa` excluded —
verb collision with `chìa tay`).

## 8. Receiver hand + new primitives

- `give_to`/`hand_over` take `receive_hand="l"|"r"` (validated,
  `ValueError` otherwise); PSM `_build`/`transform_at` honor it;
  `contact_report` measures the named hand when `target_hand` is present.
  Default `"l"` preserved (existing pin intact).
- Measured: right-hand handover gap **0.0px** (unit) / **2.69px** (proof
  staging, < 5px standard); thin-lens (320px) gap 0.0px; PSM transform at
  transfer end = receiver's right hand exactly.
- `crouch`: descend 0–30%, hold, rise; feet planted via IK (drift 0.0px),
  hip drop 72.1px, exact return, zero horizontal root motion.
- `receive_prop`: reach to target by 60% (0.0px at a reachable target),
  hold + 25% pull-in toward the waist; lazy start capture (a preceding
  `hand_over` makes the reach a no-op — by design). Out-of-reach targets
  miss honestly (IK residual, same as `hammer_strike`).
- Both in `PRIMITIVES` + dispatch + `PRIMITIVE_COMPLETION` docs.
  **Wiring:** `trait_derivation.PRIMITIVE_NAMES` needs both names (ATLAS;
  `test_primitives_match_registry` currently fails on exactly these two).

## 9. Proofs (code-rendered only, every proof inspected visually)

All under `testf_a2/` (scripts + outputs). Palette is STAGING ONLY,
labelled on every output. Motion/geometry/state all come from the engine
(resolver → compiler → primitives + PSM → geometry specs); staging
positions/facing/sizes are labelled proof choices.

### (a) Prop geometry sheet — `prop_geometry_sheet.png` (+ `.json`)

8 cells: bolt lit/unlit, wallet closed/open, trident, helmet, hammer, pen.
Grip (origin) marked red, contacts blue. All 6 instances read correctly;
labels state family/parts/slots/bbox. Two fixes came out of inspection
(trident widening, grip-dot layering) — see §7.

### (b-i) Pocket take — `proof_pocket_take/proof_pocket_take.mp4` (3.40s, 82f)

Verbatim sentences → HEAD_TILT_DOWN / TAKE_FROM_POCKET / OPEN. Cues
`[head_tilt, take_out, open]`, no `bend_pick`. Tracker initial IN_POCKET;
`ground_rest_allowed` False at EVERY sampled instant; wallet minimum
clearance to the ground **241.5px**; `open_u` ends 1.00; `verify_chain`
0 violations, no teleports (max jump 11.1px). **Drawing rule found here:**
a pocketed prop is hidden while its semantic location is IN_POCKET (the
first render showed the wallet through the chest) — the product renderer
must apply the same rule (see wiring list).

### (b-ii) Right-hand handover — `proof_handover_right/proof_handover_right.mp4` (4.49s, 108f)

GIVE + RECEIVE_PROP, RIGHT hand, paired transfer (GIVE HELD→IN_TRANSIT →
RECEIVE IN_TRANSIT→HELD_RIGHT). Handover gap at end **2.69px**; bolt to
right-hand gap max **0.0px**; no violations/teleports (max jump 10.5px);
glow holder switches CYCLOPS → ZEUS with NO re-ramp (intensity stays 1.00).
**Two staging bugs found and fixed during this proof:** (1) calling
`zeus_idle` during the walk/handover snaps Zeus back to the walk start
(idle re-asserts construction-time root_x — measured 880→753 in one frame,
121px gap); the loop now mirrors A's structure. (2) Probing the meeting
point with the real `hand_over` fn poisons its lazy start capture — the
probe uses a throwaway fn at the handover positions. **Stated limits:**
giver hand pinned at the meeting point through receive+hold (no withdraw
staged); bolt drawn on top of hands (finger wrap needs the hands-over-prop
pass); glow record is DATA in the label (lighting is B's).

### (b-iii) Ground pickup — `proof_ground_pickup/proof_ground_pickup.mp4` (1.80s, 44f)

BEND_PICK, cue `[bend_pick]`. Tracker initial ON_GROUND;
`ground_rest_allowed` True at start, False at end; wallet rest gap to the
ground **0.0px**; wallet–hand gap after grasp max **0.0px**; 0 violations,
no teleports. The wallet lies visibly on the ground, is grasped at the
kneel, and is carried at the waist — the true case, preserved.

### (c) Cue before/after table — `cue_before_after.md` / `.json`

See §2. The decisive rows: Hitler old `bend_pick YES` → new `no`, new
`take_out YES`; Minh/Lan `bend_pick` under BOTH extractors; office old
`bend_pick YES` → new `no` + `take_out YES`.

## 10. Tests

**Owned files, all green (198/198 in the 8-file run):**

| File | Tests |
|---|---|
| `test_cue_extraction.py` (new) | 25 (4 texts, guards, provenance, 7 normative, 19 paraphrases, 5 negatives) |
| `test_semantic_props.py` (new) | 34 (geometry, materials, placeholders, tracker, ground rule, staging, kind inference + drift guard) |
| `test_testf_acting.py` (extended) | 75 (38 A + 37 A2: provenance, conflicts R1–R5, totality, receiver hand, crouch/receive, new verbs, mention bridge) |
| `test_action_compiler` + `_locomotion` | 31 |
| `test_prop_system` + `test_prop_chain` | 28 |
| `test_vi_script_parser` | 5 |

**Dependency-directed run (26 files importing the changed modules): 590
tests, 584 pass, 6 fail/error — ALL diagnosed, NONE in owned files, NONE
a defect in this work:**

| Failure | Cause | Owner / action |
|---|---|---|
| `test_qa_measurements.test_real_rendered_reports` (ERROR) | `MissingHistoricalMapData` — the map gate; pre-existing, Ep1 blocked on the map | ATLAS (map ingestion) |
| `test_trait_derivation.test_primitives_match_registry` | `PRIMITIVE_NAMES` lacks `crouch`/`receive_prop` | ATLAS: one-line wiring (see §12) |
| `test_phase_g.test_without_compiled_events_old_behaviour_kept` (5.8 ≠ 7.0) | Lead duration changed because the cue fix removed the contaminated `bend_pick` lead shot; 5.8 = 3.57+2.23 exactly (arithmetically correct for the new plan). The semantic-anchor test itself PASSES. | ATLAS: re-base AFTER head_tilt wiring (plan will shift again) |
| `test_w4_rendering` ×3 (KeyError 4, furniture {} at 7/10) | Stale shot indices from the contaminated-cue plan. Verified: office staging is INTACT at new indices 5 (SC03_SH02, seated) and 8 (SC03_SH01); shot 4 is now a map_panel (skipped); put-away is shot 1. | ATLAS: re-base AFTER head_tilt wiring |

Full log: `targeted_tests.log`. The full suite was NOT run (ATLAS runs it
at integration, per the brief).

## 11. Limits (honest)

1. **One action per sentence** in the resolver (same granularity as
   `_classify`); multi-action sentences resolve to the higher-priority
   one. The cue layer preserves both.
2. **No HEAD_TILT_UP / POINT / RAISE_HAND / face-only semantic types** in
   the contract vocabulary — those resolve to `None` (expression/stance
   records, not story actions).
3. **R3 is inert inside `compile_actions`** (same-classification
   derivation); it is a cross-module check for ATLAS-supplied independent
   actions. **R1/R2 can never raise** via `check_cue_authorization`
   (they resolve); preflight must check `fails_preflight` on
   `detect_conflicts` output for R5.
4. **Contradiction scope:** the check sees only what it is given
   (compiled events + directive texts + supplied staging/renderer
   records). It cannot catch contradictions against environment/audio
   state no level reports (e.g. the job-level rain bed — ATLAS's audio
   work). Unbound cue records are skipped, never guessed.
5. **Tracker legacy tolerance:** events without a semantic type warn +
   assume instead of raising (preserves old job records). Definitive
   raises require semantic-typed events.
6. **`transform_at` does not enforce the ground rule** (enforcement =
   tracker + validator + R4 + the renderer's visibility rule).
7. **Finger wrap NOT visually resolved** (bolt wider than the hand, prop
   drawn on top of hands — needs the hands-over-prop draw pass in the
   product renderer).
8. **Empty prop families** (musical_instruments, furniture,
   everyday_objects) + **no chain/stone/boulder builders** — those props
   raise explicitly; they need builders or adapter kinds before a render
   can draw them.
9. **Kind inference is a fallback, not the design:** the adapter should
   assign semantic kinds; inference exists because the current packages
   say `generic`. It is recorded on every spec it touches.
10. **`head_tilt` cue is currently DROPPED by the adapter** (not in
    `SUPPORTED_CUES`) — bow-head staging is lost until ATLAS wires it
    (scenes 1, 4, 6 affected in Ep1). The cue work is done; the wiring is
    not.
11. **Extras gap (package-level):** the Zeus handover's giver resolves to
    Zeus, not the Cyclops (§5). The proof bypasses it with named actors.
12. **`product_flow.py:1419` swallows compiler errors** into
    `_compile_error` and continues with empty events — an
    `UnauthorizedStoryChange` raised by the compiler path would currently
    be swallowed there; ATLAS must fail the job distinctly (see §12).
13. **BOARD stages as an approach** (`walk_to`); the step-up is staging's
    concern. **OPEN/CLOSE reuse wallet execution** for generic opens;
    object articulation belongs to prop/environment.
14. **Receive carry-over is backward-only** (giver sentence must precede
    the receiver sentence in directive order — the natural order; a
    receive-first shot keeps `prop_id None`).
15. **Proof staging limits:** giver hand pinned (§9-ii); walk approach in
    proof (ii) is staging, not a compiled event; the compiled events were
    time-shifted by the walk duration (content untouched).

## 12. Wiring list for ATLAS (exact integration points)

1. **`SUPPORTED_CUES` (adapter + product_flow mirror): add `head_tilt`.**
   Until then the bow-head cue is dropped (`v1_dropped_cues`) and Ep1
   scenes 1/4/6 lose head-tilt staging. Also add
   `trait_derivation.ACTION_CUE_TO_PRIMITIVE["head_tilt"] = "head_tilt"`
   + renderer dispatch.
2. **`trait_derivation.PRIMITIVE_NAMES` += `crouch`, `receive_prop`**
   (same pattern as `hammer_strike`). Fixes
   `test_primitives_match_registry`.
3. **Adapter: per-shot cue extraction + pass cue records to
   `compile_actions(inferred_cues=...)`; consume `semantic_sink` and
   `conflict_sink`.** Currently the adapter extracts cues per SCENE and
   filters by SUPPORTED_CUES; the compiler path accepts the records and
   returns ConflictRecords. Consumers must DISCARD losing cues via the
   records (a losing `bend_pick` must never reach staging).
4. **Adapter: semantic prop kinds.** Assign real kinds (`bolt`, `hammer`,
   …) instead of `generic` so geometry needs no inference; add
   chain/stone/boulder builders (or kinds + builders) before the Zeus
   render draws those props.
5. **Adapter: extras-gap fix.** VOICE:NONE characters with ACTION/scene
   presence (CHAR_CYCLOPS) must enter the visible cast / character map so
   handover actors resolve correctly (measured: giver currently = Zeus).
6. **Product flow: fail the job on `UnauthorizedStoryChange` distinctly.**
   `product_flow.py:1419` currently wraps `compile_actions` in try/except
   and continues with empty events — a contradiction raise would be
   swallowed. Distinguish it from `_compile_error`.
7. **Product renderer: consume the geometry system.** Add `bolt`/`hammer`
   (+ all 17 kinds) to PROP_KINDS; `_draw_prop` consumes
   `geometry_for_prop` specs + the material catalog (B2 fills the catalog
   to the §7 shape) + palette; draw at the PSM transform (origin = grip);
   apply the **visibility rule: hide a prop while its semantic location
   is IN_POCKET and it is not yet grasped** (proof (i) rule); consult
   `ground_rest_allowed` before ground-staging any prop; hands-over-prop
   draw pass for finger wrap (limit §11.7).
8. **Product renderer: discard losing cues.** The staging rewire must
   consume ConflictRecords (from `detect_conflicts` / `conflict_sink`)
   and drop the losing level's instruction. The old cue-consumption sites
   (`product_renderer.py` bend_pick/ground staging) must not re-invent
   ground staging from a losing cue.
9. **Preflight: call `detect_conflicts` (all levels) +
   `validate_staging_against_semantics`; fail on any `fails_preflight`
   record.** Wire `UnauthorizedStoryChange` as a preflight failure.
10. **Lighting: consume `energy_glow_at`** (+ the `emissive` material
    slot / `glow_color` / `glow_radius_px` on specs). Reconcile with B2's
    bridge (producer values are pixel space; the 3D path needs 3-tuple
    world records — confirm at integration).
11. **SFX: anchor HAMMER_STRIKE** via `hammer_strike_times` (A's item);
    RECEIVE_PROP contact fraction is `RECEIVE_REACH_U` (0.60),
    KNEEL_PICK grasp is `KNEEL_PICK_GRASP_U` (0.50) — shared constants in
    `animation/primitives.py`.
12. **Scene-graph builder: consume `resolve_semantic_actions` /
    `SemanticAction` records + `SEMANTIC_TO_COMPILER_VERB`** (total
    mapping) for the canonical graph.
13. **Re-base `test_phase_g` (old-behaviour pin) + `test_w4_rendering`
    (shot indices) AFTER items 1–2** — the plan will shift again once
    `head_tilt` is wired; re-basing now would re-base twice. New-plan
    facts for the re-base: 21 shots; lead 5.80s (3.57+2.23); office
    staging at shots 5/8; put-away at shot 1; map panels at 3/4/15.
14. **Camera/staging (A-S7, still open):** handover insert cropping is a
    camera/staging decision, not an engine one.

## 13. Changelog note (honesty)

The pre-redirect design had the contradiction check RAISE on any
cross-authority cue conflict (an early smoke result recorded "RAISED OK").
The redirect's contract semantics SUPERSEDE that: conflicts resolve by
authority and only unresolved mandatory conflicts fail preflight. All
code, tests, and this report follow the contract semantics; the earlier
smoke result is obsolete and is not claimed anywhere in §9–§10.

## 14. Deliverables

- This report: `testf_a2/TESTF_A2_SEMANTIC_PROPS.md`
- Proofs: `prop_geometry_sheet.png/.json`, `proof_pocket_take/`,
  `proof_handover_right/`, `proof_ground_pickup/` (MP4 + frames +
  measurements.json + sheet each), `cue_before_after.md/.json`
- Proof scripts: `proof_geometry_sheet.py`, `proof_pocket_take.py`,
  `proof_handover_right.py`, `proof_ground_pickup.py`,
  `proof_cue_table.py`, `testf_a2_proof_common.py`
- Test log: `targeted_tests.log` (590 tests, 6 diagnosed failures
  outside owned files)
