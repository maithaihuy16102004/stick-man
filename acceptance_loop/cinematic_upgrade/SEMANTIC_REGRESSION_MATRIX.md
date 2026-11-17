# Semantic Regression Matrix (§16) — Results

Date: 2026-11-12/13. Module: `ai_clip_studio/tests/test_semantic_regression_matrix.py`
(49 tests, all passing). Fixture: `ai_clip_studio/tests/fixtures/unseen_garden_key.studio.md`
("Chiếc chìa khóa trong vườn" — a technical fixture authorized by the §16/§17
directives, NOT a Mai-supplied story; it lives under `tests/fixtures/`, never
in `examples/`).

The matrix exists because a keyword verb map once silently rewrote a script's
story (the Hitler wallet-on-the-ground contamination). Every family below pins
a semantic distinction with paraphrases, negative tests, and — where the
distinction reaches the screen — render-level or state-machine evidence.
No family hardcodes a Hitler/Zeus/Minh/Lan outcome: the paraphrase sentences
are fresh, and the two real scripts enter only as regression pins (their
compiled counts must not drift without explanation).

## Per-family results

| Family | Distinction | Evidence | Result |
|---|---|---|---|
| 1 | Head-tilt vs bend-pick | 9 paraphrases + LOOK_AT control + forbidden-pair sweep over all 3 packages | PASS |
| 2 | Pocket vs ground | 7 paraphrases with source_location; tracker timeline (IN_POCKET → drop → ON_GROUND → HELD_RIGHT); render rest kinds (pocket / ground); PSM drop staging (hand → ground → hand) | PASS |
| 3 | Table vs receive | 6 paraphrases + 4 negatives (figurative/abstract "nhận" → None) | PASS |
| 4 | Crouch vs pickup | 6 cases (khom người né, ngồi xổm → CROUCH; reflexive duck → REACT) | PASS |
| 5 | Open vs close | 8 paraphrases; container state OPEN@2.5 / CLOSED@3.5 | PASS |
| 6 | Give vs receive | 5 paraphrases (GIVE vs formal HAND_OVER); handover tracker (holder giver → None in transit → receiver); 2 "trao đổi" negatives | PASS |
| 7 | Left vs right hand | 4 paraphrases; compiled receive hand "l" (fixture) / "r" (Zeus) | PASS |
| 8 | Prop ownership | 3-way chain 0 violations; grasp-less handover, non-holder handover, post-release handover each exactly 1 violation | PASS |
| 9 | Scene-local weather | Fixture rain scene 2 only; Ep1 scene 6 only; Zeus none; trait-block WEATHER drives the renderer flag | PASS |
| 10 | Scene-local costume | Per-scene overrides, no leak to scene 3; scene mapping wins; invalid garments rejected; map_character override is call-local | PASS |
| 11 | Scene-local lighting | Garden environment identical before/after a forge build; forge light differs | PASS |
| 12 | Multi-shot narration | Ep1 lines 8/9 span ≥2 shots each; one frozen interval per line (9/9 exactly-once); phrase windows tile | PASS |
| 13 | Multi-character prop | PSM transform follows giver → transit → receiver, no duplicate, no stale position | PASS |
| 14 | Unknown mandatory props | "telescope" and "generic" kinds fail preflight; umbrella passes (legacy shape exists); geometry builder raises for umbrella/generic | PASS |
| 15 | Conflicting directives | Pocket-take + ground-pickup raises ForbiddenPropTransition; drop between makes it legal; injected contradiction fails preflight prop_states; fixture drop+pickup passes | PASS |
| 16 | Cross-project isolation | Compile order does not change results; packages share no mutable state; cue records carry their own script hash | PASS |
| TEST E | Unseen script end-to-end | Fixture: preflight 4/4, 11 events / 1 unsupported (READ), graph validates, every directive consumed once, graph events carry the pocket take (no KNEEL_PICK) and the ground pickup (KNEEL_PICK), first-person throughout | PASS |

## Bugs the matrix found and fixed (all general rules)

1. **Resolver paraphrase gaps.** "gục đầu" (head drooping), "khom người né/tránh",
   "khom lưng né/tránh", "nắm chặt/lấy/tay" (grip) were unresolved. Added as
   full phrases only — bare "gục", "khom người", "nắm" stay unresolved (posture
   notes and figurative uses are not actions).
2. **RELEASE destinations.** The vocabulary lacked RELEASE_PROP/PLACE_ON_SURFACE
   while the transition table used them, so "đặt bút xuống" (set the pen down)
   tracked as IN_POCKET while the renderer surfaces RELEASE. Vocabulary 32→34
   types, EXAMPLE_RESOLUTIONS 7→9 rows, destination-aware disambiguation
   (drop phrases → RELEASE_PROP; surface phrases → PLACE_ON_SURFACE; bare
   put-down defaults to surface at 0.85 — pocketing needs explicit "vào túi").
3. **Discontinuous patterns.** "đặt/để … lên bàn/kệ" and "mở … thư/sách" now
   resolve; the matcher supports multi-word later elements. "trao … cho" (give
   with a split object) now resolves to HAND_OVER/GIVE; "trao đổi" (exchange)
   is explicitly excluded by a guard in `_has_discontinuous`.
4. **OPEN/CLOSE vocabulary.** "mở cổng/thư/sách/phong bì", "đóng cổng" added.
5. **Abstract receives excluded.** "nhận một phần quyền cai quản/trách nhiệm/
   nhiệm vụ" no longer compile to RECEIVE_PROP with no prop. Bare "quyền" is
   NOT excluded ("nhận quyền trượng bằng tay phải" still receives the scepter).
6. **Zeus count change, explained:** 61→62 events, 49→50 semantic = +1 HOLD
   ("nắm chặt"), +1 PLACE_ON_SURFACE ("đặt cốc lên bàn"), −1 abstract receive.
   Ep1 unchanged at 52/41.
7. **Prop-term pollution (root cause).** `_prop_index` extracted match terms
   from every raw V1 field value (INTERACTION verb lists, OWNER) with only a
   length filter, so "tay đung đưa" resolved to the LETTER and a left-hand
   receive resolved to the KEY. Fix: field allowlist {TYPE, COLOR, MATERIAL,
   DESCRIPTION, NAME, KIND} + a stopword set (classifiers, prepositions,
   pronouns, body parts, colours/materials, common verbs) applied to all
   extracted tokens; the curated kind vocabulary stays unfiltered.
8. **Latent compiler crash.** The target-resolution loop called `len()` on an
   int; it crashed whenever two name keys matched one sentence (any two-word
   character name). Fixed.
9. **RECEIVE_PROP hand param.** Events defaulted hand "r" for every verb, so a
   left-hand receive staged at the right hand. The event now carries the
   sentence's own hand mention (else the shot-level receive_hand, default "l").
10. **Contradictions compiled silently.** The SemanticPropTracker (which raises
    on definitive contradictions) was only built at render time. Now built in
    preflight (prop_states check) and at product-flow stage 2b (fail fast,
    before TTS). Per-scene scoping is deliberate; cross-scene carry-over is
    undeclared (known gap).
11. **Weather text signal.** `_scene_is_rainy` now also reads the trait-block
    WEATHER field ("Mưa rào" rains even when the action prose never says
    "mưa"), matching the renderer's own weather read.
12. **Preflight prop_kinds tightened.** "generic" (the unclassified fallback)
    now fails preflight alongside truly unknown kinds — a script prop that
    resolved to "generic" has no renderable identity.
13. **PSM release staging.** PUT_AWAY/RELEASE events had no held marker before
    the release moment, so a dropped prop sat at its rest position (or hid)
    while still in the hand. The branch now adds an ATTACHED_TO_HAND marker at
    the event start (with the same no-preceding-grasp diagnostic the OPEN
    branch uses).
14. **Drop rest assignment.** `_assign_prop_rests` only consulted the tracker's
    INITIAL location, so a drop-then-pickup shot rested the prop in the pocket
    and the dropped prop never appeared on the ground. A shot containing a
    RELEASE_PROP drop now rests the prop on the ground.

## Known honest gaps (not hidden, not fixed by this matrix)

- READ has no compiler verb ("Bà Tư đọc thư, mỉm cười" is the fixture's one
  unsupported sentence; the smile rides the shot's expression record).
- One action per sentence: a second action in the same sentence (e.g. an
  expression) is not separately compiled.
- Two-hand receive records BOTH but stages at the left hand (single-hand
  engine default).
- Cross-scene prop carry-over is undeclared; preflight prop-state checks are
  per-scene.
- A shot that both takes a prop out of a pocket AND drops it needs per-span
  rests; the rest assignment is one rest per prop per shot.
- Place-on-surface without a desk anchor falls back to the kind-based rule.
- The gate-opening event attaches the key as the instrument (legitimate: the
  key stays in hand while opening); the key is not a container kind, so no
  container-state harm follows.
- Bare "nhặt" (no bend directed) is PICK_FROM_GROUND, staged without the
  kneel; only explicit bend phrasing ("cúi xuống nhặt", "quỳ xuống nhặt")
  is BEND_PICK. This is the intended distinction, pinned by families 1–2.

## Verification

- Matrix module: 49/49.
- Neighbors re-run after the fixes: 213/213 (action_compiler, semantic_props,
  preflight_semantic, cue_extraction, semantic_wiring, scene_graph,
  semantic_contracts, testf_acting) + 300/300 (engine_stage3 ×4, w4_rendering,
  product_flow, renderer_geometry_props, renderer_losing_cues,
  unified_timeline, planner_graph, plan_shots_v2, mp4_verifier,
  unauthorized_story_change, prop_kinds, energy_glow_wiring,
  sfx_anchors_item11, phase_g, audio_v1_wiring, p8_audio, motioncanvas_spec).
- Full suite: **2195/2195 green** (`full_suite_post_matrix.log`, 355.0s,
  104 modules) — run after the matrix landed, including all 14 engine fixes.
