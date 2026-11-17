# CYCLE_08 — V5 unblocker: SUBJECT may name locations + full V5 baseline

Date: 2026-11-17. Owner: cinematic-detail coding agent (3rd
generation). Status: VERIFIED (tests + validate_v5.py end-to-end).

## The blocker

V5 SC01_SH02 SUBJECT lists `CHAR_001, LOC_015` (an establishing
shot names the mountain it reveals). The parser's V1E018 SUBJECT
check allowed only CHARACTER/PROP, so the adapter refused the
whole document. ONE hard error, whole first video blocked.

## The fix (general)

- **Parser** (`studio_script_v1.py`): SUBJECT tokens may resolve
  to a declared CHARACTER, PROP, **or LOCATION** (block id or
  NAME, via the existing `location_ids`/`location_names` maps).
  Error message updated. Unresolvable subjects still error.
- **Adapter** (`studio_script_v1_adapter.py`): new
  `subject_locations` field on every shot directive — the
  declared LOCATION ids named in SUBJECT, order-preserving,
  deduplicated. Locations never join the cast:
  `_subject_counterpart` only resolves `char_display` tokens,
  and downstream consumers (camera planner, plan_shots) treat
  `subject` as an opaque label. Verified on V5: SC01_SH02
  carries `subject_locations: ["LOC_015"]`, subject verbatim,
  and no phantom cast member.
- **Validator** (`acceptance_loop/validate_v5.py`): the LOC_015
  loop now reads `v1_locations` (the 16 declared locations);
  `pkg["locations"]` is the 21-entry per-scene name list of
  strings and crashed the script.

## Tests

- Parser: SUBJECT naming a location by id, by name, and mixed
  with a character all parse clean; the unresolvable-subject
  error case still errors.
- Adapter: `subject_locations == ["LOC_015"]` for the mixed
  subject; `[]` when no location is named; the location appears
  in neither the cast names nor the character list.
- **122 tests OK** (`test_studio_script_v1` +
  `test_studio_script_v1_adapter`).

## V5 baseline numbers (validate_v5.py + direct probes, 2026-11-17)

All counts below are MEASURED on the canonical V5 file after
this fix. Nothing here is a claim about a render.

- **Parse: 0 errors.** Adapter: 21 scenes / 54 shot_directives /
  75 synthetic shots / 54 lines (49 narration + 5 dialogue, 0
  narrator) / 14 characters / 16 declared locations / 24 props.
  Speakers: Tôn Ngộ Không, Tiên quan, Tiên nữ, Như Lai.
- **LOC_015 FORBIDDEN is forwarded**: "Do not use images of
  Marble Mountains in Da Nang." + "Do not present a real
  location as verified mythological prison." (gap c has its
  data).
- **MEME_MODE gap confirmed**: `v1_meta.meme_policy` is
  `CONTEXTUAL`, 2/min, although V5 declares MEME_MODE: NONE
  (gap a).
- **Location overrides unparsed**: SC05_SH02/SC14_SH02
  `location_override` is null (gap b).
- **Costumes: resolver finds NOTHING.** `resolve_package_costumes`
  returns 0 chars / 0 transitions / 0 gaps. V5 declares costume
  VARIANTS as COSTUME bullets inside CHAR_001's block (WK01-WK06
  prose) and ZERO COSTUME_CHANGE lines; only 3 action-bullet
  mentions carry costume state ("Reveal newly equipped WK05
  costume", "Reveal Wukong wearing WK04 official costume",
  "CHAR_001 costume becomes WK06"). There is NO per-shot costume
  schedule in V5 for the pipeline to consume; inventing one
  would be substitution. Needs a general rule (costume-bullet
  parsing + costume-become sentences) or a script-side schedule
  decision -- reported to parent, not silently worked around.
- **Actions: 39 compiled / 171 unsupported; 16/54 shots covered.**
  Categories: NO_ACTOR 119, UNCLEAR 46, ENVIRONMENT 3 (correct
  routing), COSTUME_STATE 3 (correct routing). Root causes
  diagnosed (gap f):
  1. `v1_first_person.primary_character` is None (the adapter
     reads only a document-level field; V5 puts FIRST_PERSON on
     CHAR_001's NARRATION_ROLE), so the first-person elision
     fallback in `resolve_sentence_roles` is dead.
  2. V5 action sentences use English prose names ("Wukong",
     46 sentences) and bare verb fragments ("stands on grass",
     "jumps") with no resolvable mention; V4 named CHAR_001
     explicitly. V5 declares NO aliases. The general fixes are
     primary-character resolution from NARRATION_ROLE + a
     single-character shot-subject fallback + English collective
     nouns ("Monkeys gather/cheer" -> the troop group).
  3. 46 UNCLEAR are "Reveal ..." presentation sentences with no
     action mapping; they need a general REVEAL/presentation
     treatment tied to the existing reveal-shot staging, not
     per-sentence patches.
- **SFX: 65 cues, 52 rendered, 13 unrendered** (SFX 14/24,
  AMBIENCE 18/21, BGM 20/20). All 13 lack synthesis mappings
  (gap h, Round-28 pattern). Includes the "Near silence."
  ambience cue, which must map to near-silence, not a
  substitute sound.

## Files

- `ai_clip_studio/studio_script_v1.py` (SUBJECT location rule)
- `ai_clip_studio/studio_script_v1_adapter.py`
  (`subject_locations`)
- `ai_clip_studio/tests/test_studio_script_v1.py`
- `ai_clip_studio/tests/test_studio_script_v1_adapter.py`
- `acceptance_loop/validate_v5.py` (LOC_015 loop fix)
