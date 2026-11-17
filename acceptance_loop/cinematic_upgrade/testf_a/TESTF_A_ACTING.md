# Test F — Character Acting (Subagent A)

**Date:** 2026-11-12. **Scope:** the ACTING side of Zeus Test F (directive
2026-11-12 20:10 §9–§10). ATLAS assembles the final Test F video with
audio; the proofs here are silent by design. All proof video is rendered
by the tool's own code (frame-by-frame renderer, 12-joint rig, 24 fps) —
no AI video, no slideshows.

**Root causes addressed** (from the Test F inspection of job
`req_e0b777f729a5`): the bolt rendered as a brown box (no bolt art in the
engine); no Cyclops visible (see the extras-gap flag in §7 — the
parser/adapter fix is ATLAS's; this work provides the consumable Cyclops
rig, art, and primitives). The handover-insert cropping-to-legs is a
camera/staging issue, not acting (flagged in §7).

## 1. Files changed (owned files only)

| File | Change |
|---|---|
| `ai_clip_studio/animation/rig.py` | `BODY_WIDTH_SCALE["massive"] = 1.30` (general large-build variant; torso + limb widths scale together, per the locked rule); `Stickman(eye_count=2)` param, validated to (1, 2). |
| `ai_clip_studio/animation/character_art.py` | `eye_count` in `_STICKMAN_KWARGS` (trait-data path); single-eye drawing in `_draw_face`: one wider eye on the forehead (`SINGLE_EYE_W_SCALE = 1.45`, `SINGLE_EYE_H_SCALE = 1.05`, `SINGLE_EYE_DY_FRAC = -0.25`), one brow; two-eyed drawing byte-identical. `draw_character_v2` untouched. |
| `ai_clip_studio/animation/silhouette.py` | `eye_count` weight 2.0 in the identity gate (same precedent as glasses); missing `eye_count` normalises to 2. |
| `ai_clip_studio/animation/primitives.py` | `hammer_strike` primitive + hammer geometry (`hammer_head_position`, `hammer_grip_angle`, `hammer_strike_times`, cycle fractions); `give_to` reachable-meeting-point clamp (alternating projection to 0.01 px tolerance) + pose-before-clamp reorder; registry 34 → 35. |
| `ai_clip_studio/action_compiler.py` | `HAMMER_STRIKE` verb (37 verbs) + `hammer_strike` mapping + classification rules (tool/strike phrases only) + contact points. |
| `ai_clip_studio/prop_system.py` | Bolt shape spec (`bolt_shape_spec`, `bolt_polygon_vertices`); `energy_glow_at` DATA interface; HAMMER_STRIKE held-tool state handling; `tool_head` contact kind; `_contact_moment_u` first-strike fraction for HAMMER_STRIKE. |
| `ai_clip_studio/expression_library.py` | `awe` extended expression (surprised + 35% happy) + awe-specific keywords. NOT a 9th base expression. |
| `ai_clip_studio/tests/test_testf_acting.py` | **New.** 38 tests (see §5). |
| `acceptance_loop/cinematic_upgrade/testf_a/` | `testf_proof_common.py` (bolt/hammer/anvil proof drawing), `proof_anvil.py`, `proof_handover.py`, `proof_reaction.py`, this report. |

No file outside the ownership list was modified. No per-script values are
hardcoded in engine code: the Cyclops design flows through the general
trait path (`make_character_from_data` with `body_variant`/`eye_count`/
scale), the hammer/bolt/awe work is verb/prop/expression machinery, and
the Cyclops scale used in proof staging (1.35× Zeus = 756 px) is staging
only — the script declares no HEIGHT_RATIO for Cyclops, so no canonical
scale is asserted (see §7 item 8).

## 2. Cyclops character

- **Design source:** the Zeus script's CHAR_CYCLOPS trait block
  (SPECIES "One-eyed giants", BODY_TYPE "Large muscular cartoon
  bodies", DISTINCTIVE_FEATURES "Một mắt lớn ở giữa trán", beard/hair
  variation, large arms, smith apron, COUNT 3: Brontes/Steropes/Arges).
  The engine honours the traits through `make_character_from_data`:
  `body_variant="massive"` (1.30× widths), `eye_count=1`, height from
  the scale-variant mechanism (head ratio clamped to 0.34 — verified
  exactly 0.34 at heights 560/756/972).
- **Single eye:** the first render showed two defects, both fixed from
  the frames: (1) a uniform 1.30× eye swallowed the face (reference
  eyes are already tall ovals) → width 1.45×, height 1.05×; (2) the
  centred eye merged with the moustache band → the eye sits on the
  forehead (−0.25r, per the script's own "giữa trán"), clear of the
  moustache and below the hairline. The two-eyed face is unchanged
  (verified pixel-identical behaviour in the existing character tests).
- **Distinctness:** data-level identity distance Cyclops–Zeus 4.04
  (threshold 3.0; differing: body_variant, eye_count, height_px);
  rendered-mask silhouette IoU vs Zeus and vs Cronus both < 0.78
  (the Phase F max), measured at half scale with non-blank masks
  asserted.

## 3. Anvil work — `hammer_strike` primitive

General repetitive-work primitive: raise (ease-out) → hold (settle dip)
→ strike (ease-in, lean +0.18) → recover (rebound overshoot). The hand
is driven from the strike point minus the strike grip vector, so the
hammer's striking face lands exactly on the surface at every strike
moment; feet never move. The grip angle articulates through the cycle
(cocked up-back on the raise, strike angle at contact) — the first
render showed the fixed-angle hammer head sitting on the face during
the raise; the articulating angle fixed it (verified on frames).
Out-of-reach strike points MISS honestly (IK clamp, tested).
`hammer_strike_times(duration, cycles)` gives the contact times for
audio anchors (SFX_009 HAMMER_METAL_CONTACT — see §7 item 6).
Classification: "nâng búa / đập búa / rèn kim loại / hammer / strike
the anvil…" → HAMMER_STRIKE; bare "rèn"/"lò rèn" excluded so "bước vào
lò rèn" stays WALK (tested). The Zeus script compiles SC08_SH01 to
HAMMER_STRIKE and SC08_SH02 to HAND_OVER (read-only integration test
on the real script file).

## 4. Handover + bolt + energy glow

- **Bolt shape:** `bolt_shape_spec` — a closed jagged polygon (8
  vertices by default: 4 spine segments, zigzag elbows, ribbon tapering
  to sharp tips), origin at the GRIP point (u = 0.60 of the spine),
  grip at the transform position, angle 0 = vertical. NOT a box: the
  test asserts ≥6 vertices, a reflex vertex, and off-corner vertices.
  No colours in the spec — the renderer owns the palette.
- **Handover:** `give_to`/`hand_over` unchanged in contract, with two
  engine fixes found by measurement: (1) the reachable-meeting-point
  clamp (alternating projection onto both reach circles to 0.01 px —
  a 2-pass clamp left 21.9 px, a 12-pass clamp 1.5 px, on the thin
  reach lens of the mixed-height staging); (2) pose-before-clamp
  reorder (the lean set inside `give_to` moved the shoulder ~14 px
  after the clamp read it, leaving 8.7 px). Proof B end gap: **2.69 px**
  (TEST E standard < 5 px); isolated-primitive gap < 5 px in both the
  170 px and the 320 px (thin-lens) stagings. No teleports
  (max 17.6 px/frame, 422 px/s < 1200 px/s limit), no chain
  violations, holder = Zeus at end, contact checks satisfied.
- **Grip:** hand targets sit exactly on the bolt grip point
  (contact 0.035 px in the first proof run), `hand_grips="grip"` mode
  active throughout. LIMIT (stated plainly): individual finger wrap
  is NOT visually resolved — the bolt ribbon is wider than the hand
  and the product draw order paints the prop on top of the hands, so
  the hand reads as grasping the shaft edge. Visible finger wrap needs
  a hands-over-prop draw pass in the product renderer (ATLAS/B
  decision, §7 item 11). The grip is mechanically proven, not visually
  faked.
- **Receiver hand:** the script says Zeus receives with the RIGHT
  hand; `give_to`/`hand_over`/PSM hardcode the receiver's LEFT hand.
  The proof shows engine behaviour honestly. Parameterising the
  receiver hand is a product decision (§7 item 7).

### Energy glow interface (DATA only — lighting is B's)

`PropStateMachine.energy_glow_at(pid, t, joints)` returns `None` or:

```python
{"prop_id": str,            # prop id
 "intensity": float,        # 0..1, ramps 0->1 over ramp_sec from the
                            # start of the current continuous held run;
                            # a handover does NOT restart the ramp;
                            # release + re-grasp starts a new run.
                            # Steady envelope only -- no flicker is
                            # synthesised; flicker is the lighting
                            # stage's choice.
 "color": (r, g, b),        # from the prop's energy data
 "radius": float,           # radius_px * intensity (px)
 "source_position": (x, y), # world position of the glow centre:
                            # bolt -> shape-spec bbox centre rotated by
                            # the transform angle; other props -> the
                            # transform position
 "state": str,              # current prop state
 "holder": str | None}      # current holder character id
```

A prop carries energy only when its prop dict declares
`"energy": {"color": (r,g,b) | "#hex", "radius_px": float,
"ramp_sec": float}` (defaults: radius 240.0 px, ramp 0.4 s,
`ENERGY_RAMP_SEC`; default colour `(170, 205, 255)`). No record is
emitted while WORLD_STATIC / RELEASED / APPROACHING. The script's bolt
light is blue ("Ánh sáng xanh") — the colour comes from prop/script
data, not from engine code. No lighting code exists in `prop_system`.

## 5. Walk + approach

No new gait. Zeus's approach uses the canonical profile through
`walk_to` + `duration_for_distance`. Unit test (Phase A methodology,
2.0 heights, steady-state window): cadence 60–100 steps/min,
foot sliding < 0.01 heights, left/right symmetry > 0.95, no facing
violations. Proof B's approach walks 130 px and stops inside combined
arm reach with a clear gap between the bodies (the first staging had
Zeus walk through the Cyclops — restaged, verified on the sheet).

## 6. Reaction — `awe`

`awe = surprised + 35% happy` (wide eyes + raised brows + open mouth,
softened toward happy's uplift): eye_h 1.168, mouth_open 0.653,
mouth_curve 0.282 — between the two bases on every parameter. Awe is
astonishment WITHOUT fear (never collapses to worried). Keywords are
awe-specific only ("awe", "awestruck", "ngỡ ngàng", "trầm trồ",
"thán phục"…); surprised-family words stay with the base (base wins
ties). Interpolation is the existing smoothstep blend through
`interpret_params` → param dict (extended labels are NOT valid
`expression_at` keyframes — that path raises, by design). Proof C:
eye_h 1.00 → 1.17, monotonic, zero transition violations, blinks
scheduled (seeded, deterministic).

## 7. Proofs (all code-rendered, silent, 1920×1080, 24 fps)

| Proof | File | Duration | Measured results |
|---|---|---|---|
| (a) Anvil | `proof_anvil/testf_anvil.mp4` (+ frames/, measurements.json, sheet) | 3.33 s, 81 frames, 4 strikes | Exact-time contact error **0.0 px** at all 4 strikes (0.50/1.33/2.17/3.00 s); nearest-frame error **0.0 px** (frame-aligned strikes); max foot displacement **0.0 px**. |
| (b) Handover + grip | `proof_handover/testf_handover.mp4` (+ frames/, measurements.json, sheet) | 3.49 s, 84 frames | End gap **2.69 px**; gap at transfer-u 104 px (mid-convergence by design — hands meet at the event end); no teleports; no violations; glow holders CHAR_A → CHAR_B; glow I=1.00, r=260 px at hold. |
| (c) Reaction | `proof_reaction/testf_reaction.mp4` (+ frames/, measurements.json, sheet) | 2.50 s, 61 frames | eye_h 1.00 → 1.17 monotonic; transition violations []; bolt gripped throughout; glow I=1.00. |

Each proof was inspected frame-by-frame (contact sheets + full-res
crops); the eye resize, forehead placement, grip-angle articulation,
hold-freeze, and restaging fixes above all came from what the frames
showed. Proof staging is minimal flat staging (sky/ground/anvil block);
environment art is B's.

## 8. Tests

- **New:** `ai_clip_studio/tests/test_testf_acting.py` — **38 tests,
  all passing** (bolt geometry 6, Cyclops character 7, hammer strike
  8, handover + bolt 4 incl. thin-lens, energy glow 4, walk approach
  1, awe 5, compiler 3).
- **Targeted regression (files touched):** 411 tests run, **all OK**
  (38 new + 373 existing across character_v3, character_art,
  silhouette, expression_library, expression_transitions,
  action_compiler, action_compiler_locomotion, locomotion_engine,
  prop_system, prop_chain, animation_primitives, animation_v5–v8,
  coverage_audit, phase_g, camera_accounting, p8_audio,
  gemini_planner_traits, primitives_recovery). Full suite NOT run
  (ATLAS runs it at integration, per the task).
- **Known expected failure (ATLAS's file, not mine):**
  `test_trait_derivation` 56/57 — `test_primitives_match_registry`
  fails ONLY on `'hammer_strike'` missing from
  `trait_derivation.PRIMITIVE_NAMES`. Fix: add it (count 34 → 35).
  See wiring item 1.

## 9. Known limits

1. Glow interface defined; the lighting response is B's. Proofs show
   glow VALUES in the frame label; no glow is drawn.
2. Finger wrap not visually resolved (see §4). Mechanical grip proven.
3. Receiver hand is LEFT in the engine; the script says RIGHT (§4).
4. Cyclops scale in proofs is staging (1.35×), not canonical — the
   script declares no HEIGHT_RATIO for Cyclops.
5. Cyclops COUNT is 3 in the script; the engine renders one character
   per cast entry — group instantiation is a pipeline/casting
   question, not acting.
6. The hammer has no product-renderer kind yet (§10 item 4); proof
   drawing follows the `draw_hammer` pattern in `testf_proof_common.py`.
7. Hammer strike contact is exact at the strike moment by
   construction (hand driven from the strike point); an out-of-reach
   strike point misses honestly rather than faking contact.
8. The anvil in proof A is a minimal staging block, not environment
   art (B's forge).

## 10. What ATLAS must wire at integration

1. `trait_derivation.PRIMITIVE_NAMES` += `"hammer_strike"` (34 → 35) —
   fixes the one sync-test failure.
2. `trait_derivation._body_variant`: map script BODY_TYPE text
   ("large muscular", "massive", …) to the new `"massive"` variant,
   and emit a general `eye_count` field from SPECIES /
   DISTINCTIVE_FEATURES ("one-eyed", "một mắt") through
   `derive_render_traits` → adapter cast entries →
   `make_character_from_data`. The engine already honours both. (The
   Zeus script's "Large muscular cartoon bodies" currently needs this
   mapping; Cyclops otherwise falls back to `sturdy` only if "cơ bắp"
   appears.)
3. Parser/adapter extras-gap fix (ROOT CAUSE of Cyclops invisibility,
   verified): `studio_script_v1.py` sets `is_extra` for VOICE:NONE
   characters and the adapter excludes extras from the visible cast —
   all 10 VOICE:NONE Zeus characters (incl. CHAR_CYCLOPS) are
   excluded; the package cast has 4 of 14. A character with ACTION
   directives / scene presence must enter the visible cast regardless
   of voice.
4. `product_renderer`: add `"bolt"` to PROP_KINDS + a `_draw_prop`
   branch consuming `bolt_shape_spec` / `bolt_polygon_vertices`
   (grip point = transform position, angle 0 = vertical) + decide the
   bolt fill palette; add a `"hammer"` kind + branch (hammer geometry
   in `primitives.py`; drawing follows `draw_hammer` with
   `hammer_grip_angle`). Keep the adapter kind-set sync test green.
5. Lighting stage (B): consume `energy_glow_at` records (§4) for the
   bolt's illumination response.
6. Audio anchors (ATLAS/Phase G): SFX_009 HAMMER_METAL_CONTACT anchors
   to `hammer_strike_times(duration, cycles)`; add HAMMER_STRIKE to
   `TRIGGER_ACTION_MAP` as needed.
7. Product decision: parameterise the receiver hand (script: right;
   engine: left).
8. Cyclops scale: if Mai wants a canonical Cyclops scale it must come
   from script/trait data; the engine honours any `scale_ratio` the
   adapter emits.
9. Cyclops group: 3 distinct Cyclopes (Brontes/Steropes/Arges) is a
   casting question.
10. The handover insert shot cropping to legs is a camera/staging
    issue (B/ATLAS); the handover work assumes the shot frames both
    characters (A-S7 staging rule still unimplemented pipeline-wide).
11. Visible finger wrap on wide props needs a hands-over-prop draw
    pass in the product renderer (see §4).
