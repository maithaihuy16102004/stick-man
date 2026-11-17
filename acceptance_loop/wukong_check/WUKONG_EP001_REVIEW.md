# Wukong EP001 — script review: SFX, crawl pop-ups, voice, action coverage

Date: 2026-11-16 (late). Script: `agent/examples/wukong_ep001.studio.md`
(pasted by Mai 23:22, saved verbatim; all QA-block counts verified:
21 scenes / 76 shots / 67 lines / 14 characters / 16 locations /
22 props / 19 explicit SFX).

## 1. Parser: markdown dialect now accepted (was: 25 errors, 0 scenes)

The script uses `## CHARACTER:` / `## SCENE:` / `### SHOT:` headings.
The V1 parser treated every `#` line as a comment, so nothing parsed.
Fix (general, `studio_script_v1.py`): markdown-heading recognition,
`---` separators, `NARRATION_CONTINUATION` + `SYNC_ANCHOR` continuation
shots (synthesized TRIGGER), EXPRESSION bullet lists, `Mandatory:`
label stripping in action bullets, per-position TRANSITION rule
(scene transition = last declaration), ENVIRONMENT bullet lists.
Result: **0 errors, 0 warnings.** Tests:
`test_studio_script_v1_markdown.py` (9 tests incl. the Wukong fixture).

## 2. Voice / audio review (Mai: "giọng đọc phải có cảm xúc, không như NPC")

VM engine: `/opt/hatch/bin/tts` (Meta Shortwave), fixed speed 100,
text verbatim, NO emotion/style parameter exists in the CLI.
Punctuation is the only prosody lever. VieNeu-TTS (declared by the
script) is NOT installed on this VM; real VieNeu runs only on Mai's
Windows machine.

BUG FOUND + FIXED (`tts_cli_provider.py`): every character declares
`VOICE: NONE`, and the dedup key `(gender, script_id)` collapsed all
four male speakers onto ONE voice (ronan) with no warning. Placeholder
ids (NONE/AUTO/empty) are now treated as absent, so each speaker gets
its own pool slot and reuse is honestly warned. Post-fix assignment:
Ngộ Không -> ronan, Bồ Đề -> MAI_03, Tiên quan -> ronan (reuse),
Tiên nữ -> paloma, Như Lai -> MAI_03 (reuse). Regression test in
`test_p8_audio.py`.

AUDITION: `acceptance_loop/wukong_check/audition_20261116/` — 12 clips
through the exact pipeline path (same CLI flags + provider RMS
normalisation; cache-aware so a real job reuses these bytes).
Ngộ Không in BOTH male voices (L001/L034/L063/L066 x ronan/MAI_03);
other speakers in assigned voices (L016/L030/L040/L054).
Mai's ears decide the casting before any full render.

## 3. Explicit SFX: 7 of 19 render, 12 render silent

The audio stage maps cue TYPE text to ffmpeg-lavfi synth kinds by
keyword; cues with no honest synthesis are reported unmapped, NEVER
substituted. Verified against `_CUE_KEYWORDS`:

RENDER: SFX_002 stone cracking (stone_crack), SFX_006 metal resonance
(metal_strike via "metal"), SFX_007 brush on paper (paper_rustle),
SFX_014 metal impact (metal_strike), SFX_017 cloud flight wind
(wind_bed), SFX_018 mountain impact (impact), SFX_019 footsteps
(footstep).

SILENT (no keyword): SFX_001 stone strain, SFX_003 water splash,
SFX_004 raft creak, SFX_005 head taps, SFX_008 horse neigh, SFX_009
water pouring, SFX_010 fruit bite, SFX_011 cup contact, SFX_012 gourd
opening, SFX_013 staff clash ("clash" is not a keyword; "clang" is),
SFX_015/016 furnace lid close/open.

TRIGGER timing: EVT_* tokens match no action verb, so cues fall back
to their owning shot's start (recorded fallback), not the action
moment.

AMBIENCE: 21 scene cues; parts map independently. Wind/footsteps/
murmuring/rumble parts render; waterfall, ocean, furnace-fire,
battle, insects, birds, cheering parts are unmapped (silent).
BGM: every scene cue renders as a generic sine pad; the BGM_STYLE
text ("Chinese-inspired orchestral folk") is descriptive only.

## 4. SFX gaps proposed (need NEW synth recipes, not just cue text)

Adding cue text alone creates no sound. These moments have a physical
or magical beat but SFX: NONE, and no synthesis kind exists for them:

- SC07_SH02 somersault + cloud manifest: whoosh / magic shimmer.
- SC07_SH03 cloud flight: wind (SC18_SH02 has it; SC07_SH03 does not).
- SC12_SH01 monkeys cheer: crowd cheer (explicitly unmapped today).
- SC13_SH05 magical immobilisation: shimmer / stillness sting.
- SC17_SH01 staff deflects weapons: clash (SC15_SH02 has the cue).
- SC19_SH02/SH03 the five-finger reveal: low sting (story's biggest
  reveal is currently silent).
- SC20_SH03 claws dirt: scrape. SC20_SH04 season lapse: time wind.
- SC08_SH03 staff spin + shrink: shimmer (SH02 has the resonance).
- SC18_SH01 laugh: no laugh synthesis (meme catalog excluded:
  MEME_MODE NONE + serious-scene guards).

Deliberately silent (correct, do not add): reflective close-ups
SC01_SH04, SC04_SH02, SC20_SH05/SH06; pointing/gaze-only shots.

## 5. Crawl pop-up candidates (Gemini decides at plan time)

Rule: only real places/things with an exact-name photograph; mythic
objects get no pop-up (no honest photo exists).

- STRONG: L061 "núi Ngũ Hành" -> Marble Mountains, Da Nang (exact
  real name). L004 "Hoa Quả Sơn" -> Huaguoshan, Lianyungang.
- MEDIUM: L049 "lò Bát Quái" -> Taoist alchemy furnace (museum
  photos exist).
- SKIP: Như Ý Kim Cô Bổng, sổ sinh tử, cân đẩu vân, tiên đan,
  pháp thiếp, Thiên Đình (fictional/mythic; a generic photo would
  mislead). Vườn đào / Đông Hải: too generic.

Requires the crawl product_flow wiring (slice 5, still open) + a run
with enrich_v1 on for Gemini to place them.

## 6. Action coverage: 6% — the render-blocking finding

`compile_actions` on the adapted package: **8 events / 121
unsupported; 68 of 76 shots have zero action events.**
Baselines, same measurement: Loop 02 = 33 events / 6 unsupported
(85%); Zeus = 80 / 88 (48%).

Causes: (a) missing verbs/primitives (push, jump, climb, somersault,
spin, transform, fly, bow, laugh, eat, drink, sweep...); (b) one
sentence -> at most one event, but Wukong packs 2-4 actions per
sentence; (c) "looks at camera" sentences are vetoed whole as CAMERA
directives, discarding their gestures too.

Effect if rendered now: characters still move (staging walks, idle,
gaze, blinks, expressions, lip-sync), but the scripted ACTION — the
fights, flights, transformations, staff work — is missing in 68/76
shots. The QA key MANDATORY_UNSUPPORTED_ACTION: BLOCK_DRAFT is NOT
enforced anywhere in code; the pipeline would render with warnings.

Recommendation: Mai listens to the audition + casts the voice; ATLAS
renders an SC01-only proof (4 shots) for her eyes; then Mai decides
whether to expand the action + SFX systems (general work, benefits
all scripts) before the full 540s render.
