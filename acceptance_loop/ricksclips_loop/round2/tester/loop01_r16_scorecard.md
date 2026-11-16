# Loop 01 — R16 Scorecard (independent tester)

**Jobs:** R16 `req_91d34c59d0c3` (Drive draft `1CgTSaNFb144ZAET7E0YwqUiwEEJPyd9Q`,
1490 frames) vs R15 `req_fda6b9c59f7e`. Both TECHNICAL_PASS /
CREATIVE_REVIEW_REQUIRED. All evidence below is from DELIVERED frames
(`frames/shot_NNN/`) and delivered audio/subtitle files, plus the
probes in `r16_probes/`. No test counts, QA verdicts, or render-pipeline
telemetry are used as quality evidence.

**Rubric (Mai 2026-11-15 11:01, restated 22:36):** ABSOLUTE resemblance to
RicksClips reference frames ONLY, per category 0–100, gate ≥ 90. Never
progress-vs-previous-round. Never technical pass rates. Each score derives
FROM THE ABSENT LIST. Mai is the final judge; no self-declared 90%.

**Reference material:** the approved static stickman image
(`~/workspace/user/media_library/image/image.png`, viewed: big round white
head, thick near-black outline, oval eyes, small mouth, thin stick limbs,
minimal fingers, small oval feet, ground shadow strokes) and the RicksClips
dossier trait inventory (`acceptance_loop/cinematic_upgrade/
RICKSCLIPS_REFERENCE_DOSSIER.md`, browser observation 2026-11-13). No
downloadable reference frames exist; none are fabricated here.

**Deliberate differences, NOT scored as defects:** 16:9 (reference is 9:16
Shorts); first-person per-character voices (reference's single external
narrator is forbidden by Mai's prerequisite rule); head ratio 0.34 locked
(reference reads ~0.20–0.25 and varies); short-phrase subtitles, one 64px
font (reference karaoke is ruled out). Fingers weighted lightly (open
decision; dossier says none, static image shows minimal fingers).

## Scores

| Category | R14 | R15 | **R16** | Gate |
|---|---|---|---|---|
| Camera | 79 | 79 | **79** | 90 |
| Character | 84 | 84 | **84** | 90 |
| Animation | 81 | 81 | **82** | 90 |
| Environment | 81 | 81 | **81** | 90 |
| Effects | 78 | 78 | **78** | 90 |
| Subtitles | 84 | 84 | **84** | 90 |
| Audio | 72 | 72 | **72** | 90 |

**No category reaches 90.** R16 was principally a Loop 02 round (pose
persistence, birds-eye, ECU, walk lean — verified on Loop 02 frames, see
`loop02_r16_coverage.md`). On Loop 01's delivered frames, the only visible
R16 change is the gaze/idle step structure (Animation +1, see below); every
other Loop 01 hold probe reproduces R15 exactly (sun, TOD, pools, debris,
flame, richness — `holds_r16.log`). The strict rule from R15 applies: Loop 02
systems do not move Loop 01 scores until they appear in Loop 01's frames.

## Camera — 79 (unchanged)

Reference traits: hard cuts between STATIC shots; no pan/tilt/dolly inside a
shot; mostly medium + full shots, face close-ups for expression, object
inserts for explanation; ~5–6 s average shot length.

PRESENT (frame evidence):
- Static-within-shot camera: wall patch diff exactly 0 across all 85 pairs
  of shot #14 (`rimdiff.json`, wall_max 0 both rounds); no drift in any
  viewed shot.
- Hard cuts; shot variety exceeds the reference in kind: establishing,
  medium, MCU, reaction, OTS (#8), tracking (#7), object insert (#4).
- Per-shot viewpoint change by cut (no zoom-as-angle): verified in prior
  rounds; holds unchanged in R16.
- Object insert reads: shot #4 (stone insert) unchanged from R15.

ABSENT (the score derives from these):
- No true 3D parallax: backgrounds are 2.5D layers; the reference's
  photographic 3D depth (blurred FG pillar, distant city/towers) is only
  approximated — FG blur elements exist but are inconsistent across shots.
- Tracking shot #7 is static-by-design (characters walk toward a fixed
  camera; no camera travel). Deliberate per the camera contract, but the
  reference's sense of camera travel is absent.
- Pacing slightly fast: ~4.4 s average shot length vs the reference ~5–6 s
  (dossier gap #4, unchanged).
- No rack focus / depth-of-field shift within shots; no dissolve (reference
  has one dissolve per video — minor).

R16 change: none visible on Loop 01. Birds-eye (62°) and ECU systems are
proven on Loop 02 only.

## Character — 84 (unchanged)

Reference traits: big round WHITE head, thick black outline; eyes 2 small
black dots or closed curves/slants; mouth small line or open oval; EYEBROWS
carry expression (short thick strokes); thin black stick limbs, NO fingers,
feet small black ovals; 1–2 flat costume colours + ONE role accessory; flat
fills, no shading on characters.

PRESENT (frame evidence):
- Head: big round cream-white disc, thick near-black outline, in every
  viewed frame (#14 f0, #7 f34, #1 f134). Outline weight even.
- Eyes: oval dots / closed happy curves (^ ^ in #14); mouth small line or
  open oval. Brows present as short angled strokes (Linh #14, Bé Nam #7) —
  the dossier's "no eyebrows" gap is closed in the current design.
- Costume: 1–2 flat colours + one accessory per character — Linh red scarf +
  bun, Ông Ba grey beard, Bé Nam orange hat (#7 f34, viewed).
- Feet: small dark ovals; soft ground shadow under feet (#7 f34).
- Identity dressing holds: scarf, bun, beard, hat all read at full-frame
  distance.

ABSENT:
- Hands read as dark mitten blobs in closeup (#14 f0: Linh's hand on the
  stone; #7 f34: hands are small dark wedges). No articulated fingers at
  shot scale; grip readability comes from contact + pose only. (Weighted
  lightly per the open fingers decision.)
- Ông Ba's beard reads as a flat grey "bib" semicircle under the chin
  (#7 f34, #14 f0) — detached from the face rather than wrapping the jaw.
- Costume detail is flat: no folds, seams, or texture on the tops; the
  reference's single accessory reads, but the clothing itself is a flat
  slab.
- No blink observed in sampled strips (#14 dense strip f30–41: eyes stay in
  the held happy expression across all 12 frames; #19 strip: Bé Tí's eyes
  open throughout). Expression changes happen by cut/hold, not by
  in-shot blinks or brow animation.
- Head-ratio variation by character is absent (locked 0.34 for all; the
  reference varies ~0.20–0.25 by role). Locked by Mai — noted, not scored
  as a defect beyond the resemblance gap it creates.

R16 change: none. No character-art code changed in R16.

## Animation — 82 (+1)

Reference traits (dossier: locomotion): NO full walk cycle observed —
characters hold poses, shift between poses, or slide; movement is suggested
by pose, dialogue, and cuts. Iteration target is READABILITY (knee-bend,
arm-leg phase, foot planting, pose holds), not cycle complexity.

PRESENT (frame evidence):
- **Stepped head holds (NEW in R16, verified on delivered frames):** shot #14
  rim-diff series shows clear dwell/jump alternation — dwell pairs
  15K–130K, step pairs 1.7M–5.2M (`rimdiff_R16.csv`); the dense strip
  f30–41 shows the head clustered in 2–3 distinct poses with jumps between
  them, vs R15's smooth frame-to-frame drift (`rimdiff_dense30_41_R16.png`
  vs `..._R15.png`). Median diff 280K vs R15 1.84M (6.5× down). The head now
  reads as HELD POSES with saccades, matching the reference's pose-shift
  quality. (Exact-frozen criterion not met — see R15-D1 below.)
- Walk readability: front-view depth walks in #7 show alternating legs,
  arm swing, planted feet with ground shadows (#7 f34, viewed).
- Hammer strike + crack + emit beat in #3 unchanged and readable (debris
  series identical to R15; spark pulse 1740 px @ f23).
- Gaze arcs: median step 0.37 → 0.18 (probe4c), steadier gaze; longest
  hold run 16 → 8 (fragile method — not weighted).
- Pose-to-pose transitions by cut; no sliding/ice-skating in viewed walks.

ABSENT:
- Head motion is still a free-running sine, not speech-locked: the nod
  quantizes to the gaze grid but does not follow phrases/syllables. The
  mouth animates with speech while the head follows its own clock.
- Dwell floor: during head dwells the delivered frames are NOT pixel-frozen
  (1/85 exact-zero pairs vs the claimed 20/85; dwell floor ~50–130K/pair
  from unisolated micro-motion — breathing/scarf/jaw). Sub-visible in the
  strips, but the pixel-frozen criterion fails (R15-D1 PARTIAL).
- Front-view walks show no visible forward lean or depth articulation (the
  R16-4 lean fix is side-view only; Loop 01's walks are front-view).
- Gesture set is narrow: point, hold, shield, raise-hand, nod. No
  shrug/turn/reach variety in Loop 01's shots; hands rarely articulate.
- No squash/stretch, anticipation overshoot, or follow-through on the
  strike/emit beats beyond the debris/spark particles.
- Sit/crouch boundary: Loop 01's SIT_AT_DESK is unaffected by the R16-1
  hold fix (only `sit_down` persists); seated-at-desk characters with no
  events in a shot still stand (known same-class gap, not visible in
  Loop 01's delivered frames).

Why +1: one absent trait — stepped, held head poses between saccades —
moved to present-in-kind on delivered frames, visible in strips and
measured in the series. The dwell-floor residual and the free-running nod
keep the gain to a single point.

## Environment — 81 (unchanged)

Reference traits: flat 2D characters on DETAILED, almost-photographic 3D
backgrounds; three depth layers (blurred FG, characters MG, distant BG);
strong time-of-day palettes; light/shadow/reflection in the BG, characters
flat with a soft shadow under the feet.

PRESENT (frame evidence):
- Three layers read in viewed shots: FG blur/vignette edges (#7 f34 side
  vignettes), characters MG, distant walls/sky BG.
- TOD palettes measured identical to R15 (probe2_tod: all boxes d = 0.0;
  cave–forge wall gap 1.232, dusk–forge gap 1.897 — the R15 calibration
  reproduces exactly).
- Window-light pools identical (probe2b: all dR = 0.0); sun disc identical
  (#0 233×234 @ y0 19, fill 0.992; #1 146×145 — probe1).
- Ridge/field richness identical (probe7: 43 peaks, std 17.0).
- Enclosed archetypes (forge, cave, interior) read as enclosed: no sky/sun
  leak, warm pools, block walls (#7 f34).

ABSENT:
- Background detail density is below "almost photographic": walls are flat
  fills + speckle noise, ground is a repeating texture, dressing props
  (crates, lamps, rugs) are sparse and flat-shaded.
- No atmospheric depth in exteriors: distant layers do not haze or
  desaturate with distance.
- FG blur layer is inconsistent: present as vignette/edge blur in some
  shots, absent in others; no blurred FG object (pillar/foliage) framing
  the subject in most shots.
- Light direction on characters does not strictly match BG light (flat
  character shading — matches the reference's own flatness, but the BG
  light itself is flatter than the reference's 3D light/shadow).
- Cloud shapes (Loop 02 saucers) and weak archetypes (kitchen, forest)
  are Loop 02 gaps — see coverage; they do not affect the Loop 01 score.

R16 change: none. All environment hold probes are bit-identical to R15.

## Effects — 78 (unchanged)

Reference traits (inferred from dossier + prior rounds): sparse but
readable SFX moments; hero props sometimes 3D/textured; light/shadow and
reflection live in the background.

PRESENT (frame evidence):
- Spark pulse on the hammer strike: 1740 px @ f23, 41 distinct signatures
  (probe5b, identical to R15).
- Debris series identical to R15 across all sampled frames (probe3).
- Flame: 5919–9721 warm px, 83/91 distinct signatures, meanR std 10.41
  (probe8, identical to R15).
- Stone glow/emit beat reads in #3 (unchanged).
- Contact shadows under feet in all viewed shots; cast-shadow scan sane
  (probe6).

ABSENT:
- Spark/debris counts are low vs a rich reference beat: 14 sparks, 6 debris
  pieces; the burst reads as a puff, not an energetic impact.
- Flame is a flat warm shape with a flickering signature count, not a
  layered flame with core/tongues/smoke.
- No smoke, dust, impact frames, speed lines, or motion smear on fast
  actions (the run in #3 has no smear or dust trail).
- No water, rain, or reflection effects (not required by this script, but
  absent from the system's demonstrated range).
- Hero props are flat-drawn, not 3D/textured (the fire stone is a flat grey
  rock with a glyph, #7 f34).

R16 change: none. All effects hold probes are identical to R15.

## Subtitles — 84 (unchanged)

Reference traits: word-by-word karaoke, bold white with thick black outline,
centred lower frame, 1–2 words at a time. (Karaoke ruled out by Mai; the
standing rule is short phrases ≤ 30 chars, max 2 lines, one 64px font.
Scored against readability + sync, not karaoke.)

PRESENT (frame evidence):
- 7 cues / 28 phrases, max 30 chars, min window 0.294 s (probe5b); subtitle
  file bit-identical to R15 (`identity.json`, subs_same = True).
- Sync measured: all 7 lines' subtitle spans within 0.005 s of plan,
  continuous, zero phrase gaps (`mp4_verification.json` — sync numbers
  only, not quality evidence).
- Readable in every viewed frame: bold white + black outline, centred lower
  frame, never overflows, never covers faces (#14 f0, #7 f34, #19 f55).
- Phrases split at natural breaks; no cut-off final line.

ABSENT:
- No speaker distinction: narration and dialogue share one style/colour;
  the viewer cannot tell who speaks from the subtitle alone.
- No emphasis styling: no bold/colour/size change for shouted or key words.
- Single size/weight everywhere; no adaptation to shot scale (the same 64px
  in a wide establishing shot and a tight reaction).
- Karaoke word-highlight is absent by rule (not scored as a defect).

R16 change: none. Subtitles are bit-identical to R15.

## Audio — 72 (unchanged)

Scope: sync, levels, timing, and SFX presence ONLY. Pronunciation,
naturalness, and acting are UNVERIFIED — the tester cannot listen. Voice
verdict awaits Mai's listening to the audition packs.

PRESENT (measured, not heard):
- All 7 voice files bit-identical to R15; dialogue/narration/footsteps
  stems bit-identical (`identity.json`).
- Sync measured: all 7 lines' onsets within 0.024 s of plan, coefficients
  0.986–0.994, tails present (`mp4_verification.json` — sync only).
- Both SFX present at plan (±0.005 s): metal strike 12.335 s, stone crack
  11.58 s, peaks −14.4/−18.4 dB.
- Mix peak −1.5 dB, RMS −22.3 dB, tail −69.3 dB (probe5b); no clipping, no
  dead tail.

ABSENT / UNVERIFIED:
- Pronunciation UNVERIFIED (cannot listen). Voice naturalness, emotion, and
  per-character distinction are unverified by this tester.
- Voices are VM stand-ins (Meta Shortwave via the TTS CLI), NOT VieNeu-TTS.
  Timbre and acting vs the reference's dramatic narration are unverified.
- NO background music (script BGM: NONE; BGM decision still open with Mai).
  The reference has light background music throughout.
- Ambience bed is NON-DETERMINISTIC (R12-D2, confirmed this round): with
  identical inputs (same script, voices, timeline), `ambience.wav` and
  `foley.wav` differ between the R15 and R16 runs (md5), while
  dialogue/narration/footsteps are bit-identical; the SFX peak differs
  (−14.4 vs −14.9 dB) at identical onsets. The bed sounds the same in kind
  but is not reproducible run-to-run. This is a reliability gap, scored
  here as an absent trait (deterministic, mix-stable bed).
- SFX are sparse and synth-simple (2 cues); no layered foley (cloth,
  footsteps detail, room tone variation per location).
- No ducking detail: the bed level does not audibly adapt per scene (levels
  only measured globally).

R16 change: none audible/measured except the R12-D2 confirmation (the bed
differed between two runs of identical inputs — evidence of the pre-existing
gap, not a new regression).

## R16 items — verdicts on delivered frames

| Item | Verdict | Evidence |
|---|---|---|
| R16-1 pose persistence (L02-D8) | **VERIFIED** (Loop 02) | See coverage: An's head +102 px vs Sau +9 px in #13; persists into #14; controls correct. |
| R16-2a birds-eye (L02-D1) | **VERIFIED** (Loop 02) | See coverage: face-fill 0.87 → 0.00, hat red 0 → 0.57, extent 6.2 → 4.0 diameters. |
| R16-2b ECU key-into-lock (L02-D2) | **VERIFIED in kind** (Loop 02) | See coverage: brass 0 → 8K px, wood ~10 → 354K px, shackle beat measured; Bà Tư intrusion is a new mild residual (R16-D1). |
| R16-3 gaze/idle steps (R15-D1) | **PARTIAL** (Loop 01 #14) | Step structure visible + measured (see Animation), but the exact-frozen claim (20/85 pairs at 0, median ~118K) does NOT reproduce on delivered frames: 1/85 at 0, median 280K, dwell floor ~50–130K/pair. The visible behaviour is fixed; the pixel-frozen criterion is not met. |
| R16-4 walk lean ("đi bị ngửa") | **VERIFIED** (Loop 02) | See coverage: left-run torso proxy −108 → +110 px (clean sign flip, frac forward 0.0 → 1.0); rightward walk/run unchanged and correct. No visible effect on Loop 01 (front-view walks). |

## Holds / regressions

- Sun, sky-read, TOD, pools, debris, shadows, richness, flame: all hold
  probes reproduce R15 exactly or within noise (`holds_r16.log`). The R15
  column of every adapted probe reproduces R15's published numbers exactly
  (sun 233×234/fill 0.992, TOD gaps, ridge 43 peaks/std 17.0, flame
  5919–9721/83 signatures, spark pulse 1740 @ f23) — the harness is
  calibrated.
- probe9_audio crashed on a harness KeyError (`R13_audio` — stale key after
  adaptation). Audio identity/determinism was covered instead by
  `probe_identity.py` (stem md5s + wav stats). No render regression is
  implied by the harness crash.
- probe4c_arcs (method-fragile gaze proxy): median step 0.37 → 0.18,
  longest hold run 16 → 8, snaps 12 → 11. Consistent with steadier gaze;
  not weighted (the rim-diff method governs for gaze).
- No regressions observed in any viewed Loop 01 frame.

## Fix order for R17

1. **Staging / attachment (R16-5):** L02-D11 FG-trunk occlusion, L02-D7
   floating props, L02-D3 worn bag, R16-D1 ECU face intrusion, R16-O1
   prop/head clearance. One system: keep FG elements and non-subject faces
   out of the subject box; ground/attach props to hands/bodies.
2. **Night residuals + identity (R16-6):** L02-D5 cloud shape, L02-D16 hut
   windows, L02-D15 blue ellipse, L02-D12 kitchen dressing + forest
   distinctness, L02-D13 elder scale/stoop, L02-D9 straw hat + stocky build.
3. **R12-D2 determinism:** seed the ambience bed + foley synth so identical
   inputs give identical stems.
4. **R15-D1 dwell floor:** isolate the ~50–130K/pair micro-motion during
   head dwells (breathing/scarf/jaw) — only if pixel-frozen dwells are
   required; the visible step behaviour already reads.
5. **Framing refinements (minor):** ECU lock fill (lock is 116 px / 6% of
   frame width); birds-eye subject size (establishing crop not
   elevation-aware).

## Probe index (`r16_probes/`)

`probe_rimdiff.py` + `rimdiff.json/.csv` + overlays/strips ·
`probe_identity.py` + `identity.json` · `probe_sit.py` + `sit.json` ·
`probe_birdseye.py` + `birdseye.json` · `probe_ecu.py` + `ecu.json` ·
`probe_walklean.py` + `walklean.json` (band-median lean INVALID —
subtitle-contaminated; travel numbers valid) · `probe_lean2.py` +
`lean2.json` + `lean_strip_19.png` (torso-colour method — governs) ·
`probe_defects.py` + `defects.json` · `probe_followup.py` +
`followup.json` · adapted holds `probe1_sun…probe_lo2_r16` +
`holds_r16.log` + `s_*.json`.
