# CYCLE_17 — V5 gap (f) part 1: first-person primary resolution

Date: 2026-11-17. V5 compiled 39 events / 171 unsupported
(119 NO_ACTOR, 16/54 shots covered) because the primary
character was None everywhere: the adapter read only a
document-level `primary_character`, while V5 declares its
narrator three other ways. This cycle wires all of them
generally, plus the shot-subject fallback, plus the
object-state guard that keeps phenomenon sentences out of
character actors.

## What was built

1. Parser: `PROTAGONIST` + `STORY_MODE` captured (all four
   sites per the MEME_MODE lesson: HEADER_KEYS, PROJECT_KEYS,
   header regex, both dispatch sites; STORY_MODE is an alias
   of STORYTELLING_MODE). `doc.protagonist` + line, meta
   entry, schema `meta` def + required entry, V1E018
   validation mirroring PRIMARY_CHARACTER (must match a
   declared CHARACTER). `NARRATION_ROLE` added to
   CHARACTER_KEYS (fields verbatim, no dataclass arm: the
   adapter scans fields).
2. Adapter `_detect_first_person`: primary precedence is
   explicit PRIMARY_CHARACTER > NARRATION_ROLE: FIRST_PERSON
   character (the narrator — pronouns refer to the narrator,
   never to a non-narrating protagonist) > PROTAGONIST id.
   A NARRATION_ROLE narrator enables first-person mode;
   PROTAGONIST alone never enables (a third-person story may
   name its lead). `adapt_document` resolves the primary
   through the character-identity lookup, so event actor_ids
   are in identity form (char_map values), not raw id/name
   form — fixing the latent name-form mismatch generally.
3. Compiler `_first_person_info`: honours the adapter's
   computed `enabled` flag (the exact FIRST_PERSON_ROLEPLAY
   mode match stays as the fallback for older meta shapes).
   First truthy primary wins across blocks: a later block
   that enables the mode but names no primary must never
   erase the resolved identity (a dormant overwrite wart
   that STORY_MODE capture would otherwise have armed).
4. Shot-subject fallback: `_shot_subject_ids` resolves a
   shot's SUBJECT (ids/names, comma-separated; LOCATION ids
   never resolve) via char_map; `resolve_sentence_roles`
   tries the single-character subject after carry_actor and
   before primary elision. Multi-character subjects never
   fire it. Wired at both compile call sites (exchange +
   main).
5. Object-state guard: CRACK/ACTIVATE/EMIT skip every
   fallback (generic/carry/subject/elision) — the stone
   cracks and the light emerges without a character actor.
   An explicit subject-slot mention still resolves
   ("Wukong cracks the stone" stays transitive).

## Verification

- Tests: 18 new (`test_first_person_primary`: parser
  capture + V1E018, precedence matrix, enablement matrix,
  identity resolution, elision compile, `_first_person_info`
  matrix, subject fallback order, object-state guard,
  subject-id resolution) + 262 regression OK across
  parser/adapter/markdown/Round-27/semantic/preflight/
  product_flow (280 total). V4/Zeus/Ep1 compile counts
  unmoved (no primary declared anywhere there).
- V5 measurement: 39 → 157 events, 171 → 53 unsupported,
  NO_ACTOR 119 → 0, shots covered 16/54 → 54/54.
  Remaining unsupported: 46 UNCLEAR (REVEAL sentences —
  cycle 18), 4 ENVIRONMENT (correct routing, incl. the 3
  phenomenon sentences the guard restored), 3
  COSTUME_STATE (correct routing).
- Frame probe (`acceptance_loop/probe_primary_elision.py`,
  synthetic 3.0s timeline + plan_shots + build_scene_graph):
  SC01_SH01's LOOK_AT event (actor CHAR_001) is consumed
  by the renderer (`action_event_ids` includes it) and the
  shot moves (179,151 px diff f0006→f0030). PROBE: PASS.

## Honest residuals (not hidden, not fixed here)

- "Master ..." sentences resolve to CHAR_001 (elision wins:
  SC07 subjects name multiple characters, and "Master"
  matches no char_map key). Fix: cycle 18 weak role-title
  map (ROLE words as weak mention keys). Printed by the
  probe as KNOWN RESIDUAL.
- "Magical cloud appears beneath him" compiles to APPEAR
  actor CHAR_001 (was NO_ACTOR): inanimate-subject
  classification is cycle-18 work (prop-name subjects
  route to phenomenon). No per-script vocabulary patch
  was applied.
- HOLD prop resolution matched "His exposed hand grips a
  small rock" to the PALM prop (description word "hand")
  instead of the stone ("rock"). Real prop-matching
  defect, cycle-18 investigation (precedence between
  description-word and kind-noun matches).
- The probe frame shows 8 props staged in SC01_SH01 and
  an extreme-close-up crop landing on legs. The plan's
  props list comes from the SYNTHETIC timeline (fake spans
  leak time-overlap prop assignment); probe-path framing
  findings need pipeline confirmation (standing lesson).
  Both are flagged for the closeout-draft verification,
  not fixed from the probe.

## Files

- `ai_clip_studio/studio_script_v1.py` (PROTAGONIST,
  STORY_MODE, NARRATION_ROLE, validation)
- `ai_clip_studio/studio_script_v1_adapter.py`
  (`_detect_first_person`, identity resolution)
- `ai_clip_studio/action_compiler.py` (`_first_person_info`,
  subject fallback, object-state guard)
- `docs/studio_script_v1.schema.json` (meta protagonist)
- NEW `ai_clip_studio/tests/test_first_person_primary.py`
- `acceptance_loop/probe_primary_elision.py` (probe)
