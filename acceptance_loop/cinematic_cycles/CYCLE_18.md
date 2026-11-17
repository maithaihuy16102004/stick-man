# CYCLE_18 — V5 gap (f) part 2: verb gaps, weak role-title map, prop-head routing, document-evidenced proper names

Date: 2026-11-17. V5 compiled 157 events / 53 unsupported
(46 UNCLEAR) after CYCLE_17, and 23 compiled events staged
the WRONG actor: within-shot carry handed "Wukong ..."
sentences to the previous sentence's actor, because the
prose name "Wukong" matches no declaration ("Tôn Ngộ
Không"). This cycle closes the verb gaps, adds the weak
role-title/kind-word map, routes display/phenomenon/
prop-head sentences, cleans prop-term hygiene, resets carry
at shot boundaries — and, found by the frame probe, adds
the document-evidenced proper-name rule that fixes the
wrong-actor events generally, with no name hardcoded.

## What was built

1. Weak role-title/kind-word map (`_ROLE_TITLE_SYNONYMS`,
   `_weak_actor_map`, `_disambiguate_weak`): sentence-initial
   role/kind words resolve to the declared character whose
   ROLE / BODY_TYPE / SPECIES carries the word. Guards:
   plurality-aware indexing (singular -> individual, plural
   -> group, collectives as written), shot-scope
   disambiguation, sentence-initial position only, silent
   when ambiguous. Merges `characters` + `v1_characters`
   per identity (the adapter forwards BODY_TYPE only on v1
   records, species only on flat records). "Master" ->
   CHAR_003, "Monkeys" -> CHAR_002, "Official" -> CHAR_007
   (shot-scoped). "sư" alone and "yêu" deliberately absent.
2. Verb-gap rules: SLASH += attack*; IMMOBILIZE +=
   restrained/pinned/trapped; TRANSFORM += return-to-form /
   revert / turn-back-into; HANDS_ON_HIPS += pose*; GESTURE
   += explain*/dismiss*; WRITE += cross-out; RECEIVE_PROP
   += accept*; HEAD_TILT += lowers-eyes/gaze; RAISE_HAND +=
   bare raise/lift + heft; LOOK_AT += discover*/find*/
   compare*/match*; WALK += step-forward/follow*; REACH +=
   feed*. Exclusion guards: `_RAISE_HAND_EXCLUSIONS`
   (voice, eyebrow, questions, ...), `_LOOK_EXCLUSIONS`
   (match cut), `_WALK_EXCLUSIONS` ("as follows", "the
   following"). Discontinuous patterns: tests-weight ->
   RAISE_HAND, returns-to-form -> TRANSFORM;
   `_has_discontinuous` generalized to multi-word first
   elements ("He returns the form." stays UNCLEAR).
3. Display/phenomenon/meta routing: `_DISPLAY_VERBS` +=
   reveal*/establish* (+ Vietnamese); a display-verb
   sentence with no specific non-character phrase routes to
   CAMERA (framing instruction), never UNCLEAR.
   `_PHENOMENON_SUBJECTS` += English fire/flame/smoke/
   lightning/rain/wind/shadow/fog/storm/time vocabulary
   plus phrase-only verb-doubling nouns ("fire grows",
   "ground shakes"); bare "fire"/"water"/"wave"/"light"/
   "ground"/"dust" deliberately not listed bare. CAMERA +=
   transition-to/through, fade-to-black/out/in, cut-to,
   dissolve, match-cut (specific phrases only);
   ENVIRONMENT += interior/exterior location.
4. Prop-head veto (`_PROP_HEAD_EXCLUSIONS`,
   `_PROP_HEAD_PHRASE_EXCLUSIONS`, `_PROP_STRIKE_VERBS`):
   sentences whose head word doubles as a verb or collides
   with a rule phrase ("Ring the bell", "Shield the child",
   "Ngòi bút ...") are vetoed from prop-head routing, after
   the sway check (sway stays CARRY) and after the
   phenomenon/inanimate vetoes, skipped for CRACK sentences
   and strike-verb sentences (those stay UNCLEAR for the
   Cycle-19 prop-strike work). "Ring travels toward Wukong"
   stays UNCLEAR: "ring" is excluded as a verb double.
5. Prop-term hygiene: `_PROP_TERM_STOPWORDS` += English
   body parts, colours/materials, descriptors ("hand",
   "divine", ... — the documented body-part exclusion was
   Vietnamese-only). `PROP_KIND_NOUNS` += all 15 newer
   kinds (peach/raft/gourd/furnace/cloud/plaque/pill/broom/
   bottle/talisman/pillar/palm/table/spear/horse); bare
   "bầu", "đan", "phù", "giáo" deliberately omitted.
   "His exposed hand grips a small rock" -> HOLD + stone
   (never the palm); "divine iron pillar" -> pillar.
6. Carry reset: `state["last_actor"] = None` at the top of
   each shot iteration in `compile_actions`. An earlier
   veto attempt (carry fires only if the carried actor is
   in the shot subject list) was reverted: it broke the
   CYCLE_17 pin `test_carry_beats_subject`. Within-shot
   carry still beats the shot-subject fallback; across
   shots, the new shot's own mentions/subject/elision
   decide.
7. Document-evidenced proper names (found by the frame
   probe, which caught CHAR_004 staging Wukong's beats):
   `_proper_name_tokens` collects words capitalized in a
   mid-sentence position >= 2 times and never lowercase
   there, excluding every word the resolver already knows
   (char_map keys, weak-map keys, pronouns, skip words).
   `_sentence_subject_head` finds the sentence-initial
   subject head after prefix words (articles/descriptors/
   connectives — never possessives, demonstratives, or
   collective markers, so "His eyes" and "Các Titan" keep
   their carry). In `resolve_sentence_roles`, a named head
   never inherits carry: in first-person mode it resolves
   to the primary character (first-person prose names its
   narrator in the third person; supporting characters are
   introduced by resolvable names/roles), otherwise it
   only blocks carry and the shot-subject / primary
   fallbacks decide. Object-state types stay actorless.
   V5 evidences exactly one name: "wukong" (9 mid-sentence,
   0 lowercase). V4 evidences none; Zeus/Ep1 evidence only
   names their char_map already resolves.
8. Probe methodology fix (`probe_cycle18.py`): the first
   probe version compiled without a timeline, so events
   carried phantom sequential times from t=0 and the
   renderer clipped them all away past shot 0 (0 consumed
   events on SC08_SH01 — a probe artifact, not a renderer
   defect). The probe now plans first, builds explicit
   spans from the plan, and recompiles against them, as
   the pipeline's measured timeline does. Lesson recorded
   in the probe docstring: probes must respect the
   renderer's own event-selection rules (shot_id match +
   time-window clipping).

## Verification

- Tests: 36 in `test_cycle18_action_gaps` (23 original:
  weak map, display/phenomenon/meta, prop-head veto
  guards, verb gaps, prop-term hygiene, deferred gaps
  pinned; 13 new: proper-name evidence set, subject-head
  prefixes, carry-break matrix incl. object-state and
  no-evidence backward compat, end-to-end compile on an
  invented prose name "Binho" never derivable from its
  declarations). Regression slice: 355 OK across 18
  modules in 1422s (`cycle18_slice2.log`), including the
  six-check preflight fix (`test_preflight_passes_all_six_
  checks`: CYCLE_14 added `prop_state_validation` without
  updating the stale five-check expectation).
- Four-script diff (`cycle18_diff.py`, live vs
  proper-names-disabled = exact pre-fix behavior):
  V4 0 deltas, Zeus 0, Ep1 0; V5 28 deltas, all actor-only
  (types/counts unchanged: 177 events / 34 unsupported),
  all to CHAR_001 — 23 Wukong-initial sentences plus 5
  pronoun/fragment continuations that had inherited the
  poisoned carry. Correct non-protagonist Wukong-object
  sentences unchanged ("Master taps Wukong's head",
  "Monkeys retreat behind Wukong", "Như Lai appears before
  Wukong", "He gestures ... to summon Wukong").
- V5 measurement: UNCLEAR 46 -> 9, events 157 -> 177,
  unsupported 53 -> 34 (CAMERA 12, ENVIRONMENT 10, UNCLEAR
  9, COSTUME_STATE 3), 54 distinct shot_ids with events.
- Frame probe (`probe_cycle18.py`, synthetic 3.0s timeline
  + plan + spans + build_scene_graph): 9/9 checks PASS.
  SC03_SH02: 80 frames, 47,362 px motion, all 4 events
  consumed (LOOK_AT/WALK/SIT_DOWN/CHEER). SC08_SH01: 80
  frames, 48,138 px motion, all 4 events consumed
  (PRESENT/RAISE_HAND/GESTURE/LOOK_AT). Eye checks:
  cave frame shows 7 monkey heads + Wukong at left;
  palace frame shows the Dragon King presenting while
  Wukong hefts the weapon — the beat that used to stage
  on the wrong character. Probe-plan artifacts noted
  below, not presented as pipeline findings.

## Honest residuals (not hidden, not fixed here)

- Remaining V5 UNCLEAR 9: scarf-identifies (SC03_SH02),
  "He removes official hat" (SC11_SH03, no REMOVE type),
  "His eyes narrow" (SC13_SH03, no eye-narrow expression),
  "Wukong expands staff to normal size" (SC15_SH01, no
  EXPAND type), "Ring travels/strikes Wukong" (SC15_SH03,
  prop-motion/strike), "Wukong lands ..." x2 (SC16_SH03,
  SC18_SH02, no LAND type), "Wukong leans forward"
  (SC19_SH02, no LEAN type). Cycle-19 work: LEAN/LAND/
  EXPAND/REMOVE types + movers, dual expansion, prop-
  motion/strike + hit-react, eyes-narrow, costume-
  identification sentences. "Both exchange attacks" still
  compiles to a single SLASH (half-staging, pinned).
- "Erlang blocks ..." / "Erlang transforms ..." stay
  CHAR_001: "Erlang" has no mid-sentence capitalized
  evidence in V5, so the proper-name set cannot see it.
  Needs declaration-side aliases or a general alias
  mechanism — not a vocabulary patch.
- "Celestial official approaches with new appointment"
  stays CHAR_002 (weak-map ambiguity + carry; "official"
  is shared). Phrase-level role matching ("celestial
  official") is future work.
- "She explains invitation list" stays CHAR_001 (pronoun
  carry; no gender/coreference tracking). Pre-existing,
  unchanged by this cycle.
- Probe frames carry probe-plan artifacts: a broom staged
  in the cave shot, satchel/gourd carried across shots,
  troop bodies overlapping in a wedge (known CYCLE_04
  limit), Dragon King without whiskers/scales (defect
  batch). Framing findings need pipeline confirmation at
  closeout; none of these were fixed from the probe.
- The first probe run (FAIL, 6/9 checks) is preserved in
  `cycle18_probe.log`: it caught both the wrong-actor
  defect and the span artifact. The passing run is
  `cycle18_probe2.log`.

## Files

- `ai_clip_studio/action_compiler.py` (weak map, verb-gap
  rules, display/phenomenon/prop-head routing, prop-term
  hygiene, carry reset, proper-name rule)
- NEW `ai_clip_studio/tests/test_cycle18_action_gaps.py`
  (36 tests)
- `ai_clip_studio/tests/test_semantic_regression_matrix.py`
  (six-check preflight expectation)
- `acceptance_loop/probe_cycle18.py` (probe, span-fixed)
- `acceptance_loop/cycle18_diff.py` (4-script diff)
- `acceptance_loop/cycle18_census.py` (proper-name census)
