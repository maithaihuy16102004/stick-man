# CYCLE_04 — Redirect #1c: ensemble / crowd system (MANY varied bodies)

Date: 2026-11-17. Owner: cinematic-detail coding agent (2nd generation
wrote the code; 3rd generation finished tests + probe + this note).
Status: VERIFIED.

## The order

Mai (2026-11-17 12:38): crowds/extras must render as MANY varied bodies
— Wukong's monkey troop showed only 1 monkey. General fix: the
ensemble/crowd system.

## What changed (all general systems, no per-script/per-character code)

### New module `ai_clip_studio/ensemble_system.py`
- `ensemble_kind` / `is_ensemble`: `"pair"` / `"ensemble"` / None from
  declaration DATA only. Structured fields (NAME/ROLE/BODY_TYPE/SPECIES/
  AGE) carry collective markers; free-text fields (appearance/costume/
  features/traits) only unambiguous collective language; body-plural
  nouns only in BODY_TYPE/DISTINCTIVE_FEATURES. `đàn`/`bầy` count only
  as a `"dan <word>"` / `"bay <word>"` phrase inside ONE structured
  field (a bare name "Dan" and the surname "Đoàn" never count; field
  boundaries never join). Pair markers are checked on structured +
  body text only, so costume "twin blades" never declares a pair.
  Background-extras groups (ROLE or `is_extra`) are ensembles.
- `ensemble_count`: pair = 2 always; declared numeric COUNT (clamped
  1..9); else adaptive by shot scale (wide/establishing 7, medium 5,
  close-up 3); extreme close-up / inserts stage the lead only (1).
  Mixed-age declarations stage at least one body per named age class.
- `ensemble_age_classes`: elder/child/adult named in the declaration,
  in cycle order (elder first); "young" never counts inside
  "young adult"; Vietnamese age words included.
- `ensemble_member_specs`: one spec per satellite (lead excluded).
  Deterministic function of (character id, shot index, member index):
  wedge offsets alternating flanks, every row BEHIND the lead plane;
  pair stages one side-by-side body; close framings tighten the wedge
  (edge shoulders, not a second row). Satellites vary in template
  (age class / gender), stature, build, suit tone (HSL shift of the
  lead's jacket colour, muted fallbacks when none), hair tone, and
  gaze/blink seed. Never clones.
- `extras_group_char` / `extras_group_key`: package-style char dicts
  for v1_extras entries (raw declarations, not render traits).

### Renderer wiring `ai_clip_studio/product_renderer.py`
- `_ensemble_staging(package, shot, names, ...)`: two sources, one
  mechanism — (1) cast ensembles already staged gain satellites
  around the lead's slot; (2) extras groups named by the shot's
  compiled events gain a lead body plus satellites (previously
  their events animated nothing visible). Runs AFTER all
  staging/clearance passes, BEFORE metrics/chars, so every later
  system treats the new bodies as ordinary staged characters; the
  lead keeps carrying the group's compiled events. Map shots stage
  nobody (the D2 rule is honoured). The lead's art is untouched
  (satellites are copies with varied overrides).

## Why general
Detection keys off generic collective/variety words (English +
Vietnamese) in structured script fields; counts come from the COUNT
field or the shot scale; every varying value is a deterministic
function of (character id, shot index, member index). No script text,
character name, or shot id appears in any decision. The Wukong troop
is only the verification vehicle.

## Detection audit on the real Wukong V4 package
- CHAR_002 "Bầy khỉ" → ensemble (7/5/3 by shot scale). CHAR_008
  "Tiên nữ" → ensemble (BODY_TYPE "Slender human ensemble", four
  colour variations). CHAR_010 "Thiên binh" → ensemble ("Adult
  ensemble", "faces not cloned"). CHAR_014 "Hắc Bạch Vô Thường" →
  pair ("Always a PAIR: one black figure, one white figure").
  CHAR_001 and all other singles → None. All four detections match
  genuine declarations; no false positives found.
- Side effect (honest): the pair staging gives CHAR_014 its second
  body — the VT01 one-body gap (defect batch item 9) is PARTLY
  closed. The black-vs-white contrast is a costume matter, not
  addressed here; the satellite's suit is an HSL shift of the
  lead's, not the scripted contrasting robe.

## Tests
- `ai_clip_studio/tests/test_ensemble_system.py` (NEW): **59 tests
  OK** — detection incl. all false-positive guards (bare "Dan",
  "Đoàn" surname, field-boundary join, costume "twin blades",
  description-only collective), counts (adaptive/suppressed/
  declared/clamped), age classes (cycle order, young-adult
  exclusion, Vietnamese words), colour shift, member specs
  (determinism, wedge geometry, close-up tightening, variety,
  pair offset, suit fallback), extras-group builders, and
  `_ensemble_staging` integration (cast expansion, lead untouched,
  suppression, dedup, extras lead + satellites, extras without
  events, determinism).
- Module added to `acceptance_loop/r26_modules.txt` (suite list).

## Frame evidence (troop probe, fresh code, job-5 package + recompiled actions)
Driver: `~/workspace/acceptance_loop/probe_troop.py`. Head count =
connected components of face-fill pixels containing dark feature
pixels (eyes/brows/mouth) inside the bbox; the same algorithm runs
on the OLD job-5 flat frames at the same global timestamps.
- Shot 17 SC03_SH02 establishing: **8 heads by eye** (Wukong + 7
  troop bodies, varied heights/builds/suit tones, tails visible) in
  `probe_troop/shot_17/shot_017/f0039.png`. Algorithm: 11 blobs = 9
  head blobs (two partially-occluded heads split) + 2 known
  foot/ground artifacts also present in the old control. Old
  control: 2 heads (Wukong + 1 monkey).
- Shot 20 SC04_SH01 medium: **6 heads by eye and by algorithm**
  (Wukong + 5, incl. 2 small children, varied sashes) in
  `probe_troop/shot_20/shot_020/f0032.png`. Old control: 2 heads.

## Files
- `ai_clip_studio/ensemble_system.py` (new module, 2nd generation)
- `ai_clip_studio/product_renderer.py` (`_ensemble_staging` + wiring)
- `ai_clip_studio/tests/test_ensemble_system.py` (new, 59 tests)
- `acceptance_loop/r26_modules.txt` (suite list entry)

## Known limits (honest)
- The wedge clusters the group tightly; in the establishing shot two
  heads are partly occluded by neighbours (all 8 still read). Wider
  spread is a tuning follow-up, not attempted here.
- Extras-group staging is covered by unit/integration tests only:
  the Wukong V4 package has an empty `v1_extras`, so no rendered
  frame exercises that path yet. A script with extras groups is
  needed for frame proof.
- Environment archetype fidelity (generic town backdrop for Hoa Quả
  Sơn in shot 17) is defect-2 / cinematic-A work, not this cycle.
