# Loop Test 01 — Round 11 Scorecard (independent tester)

- Draft: job `req_112d2037105e`, rendered 2026-11-15 via the standard
  flow (validate → analyze → preflight → draft). MP4: 1920×1080,
  24 fps, 62.08 s, 41,318,201 bytes. Verdict: TECHNICAL_PASS /
  CREATIVE_REVIEW_REQUIRED. Script hash `1fe762f0…` (same Loop Test 01
  script as R1–R10; Linh / Ông Ba / Bé Nam; 4 scenes). Drive draft
  `1j23t3ENMw5FtTcimvbDiJ_Mtr0RCICmS`.
- IDENTITY CHECK: the measured job's draft.mp4 is 41,318,201 bytes,
  distinct from R10 (`req_f28d511157dc`, 41,608,868). Mid-frame
  change fractions vs R10: #1 0.545 (mean diff 94.67) and #5 0.425
  (41.75) — the two establishing shots reframed by the elevation
  cap; all other content shots 0.011–0.172; end card 0.000. This is
  fresh R11 code, not a re-render of R10. Frame count 1478,
  identical structure (17 shots, same durations).
- Shot map (17 shots, same layout/durations as R8–R10): #0
  medium_close_up SC01_SH02 4.8 s (**kneel_pick**); #1 establishing
  SC01_SH01 3.21; #2 reaction 3.57; #3 medium_close_up SC02_SH02 3.8
  (**strike**); #4 object_insert SC02_SH03 1.0 (**insert**); #5
  establishing SC02_SH01 3.21 (**lift**); #6 reaction 3.55; #7
  tracking 2.8; #8 over_the_shoulder SC03_SH01 3.38 (**shield**); #9
  reaction 3.74; #10 medium SC03_SH02 4.31 (**pedestal**); #11 medium
  4.2; #12 medium SC04_SH01 4.38; #13 reaction SC04_SH02 5.15; #14
  reaction 3.58; #15 medium 3.92; #16 establishing end card 3.0.
- Reference: `acceptance_loop/cinematic_upgrade/RICKSCLIPS_REFERENCE_DOSSIER.md`
  (browser observation 2026-11-13, two Shorts) plus the approved
  static stickman reference `user/media_library/image/image.png`.
  IMPORTANT: the dossier contains NO downloadable reference frames
  (observation only, no downloads). Side-by-side evidence below uses
  the static reference image for character, and the dossier's written
  trait inventory as the anchor for camera/environment/effects/audio,
  with our delivered frames as the evidence. No reference frame was
  fabricated or approximated from memory.
- Deliberate differences are NOT scored as defects (Mai's locked
  rules): 16:9, first-person per-character voices, head ratio 0.34,
  short-phrase subtitles (not karaoke). Fingers are weighted lightly
  (open decision with Mai; the two references disagree — the dossier
  says none, the static image shows minimal fingers).

## STRICT SCORING RULE (standing, per Mai 2026-11-15 11:01)

Mai judged the R8 scores inflated: things improved, but not to the
level the numbers claimed. This scorecard therefore scores ABSOLUTE
resemblance to the reference ONLY. Progress vs a previous round earns
nothing by itself; a fixed defect earns nothing by itself; only
resemblance to the reference earns points. Each category below lists
reference traits PRESENT vs ABSENT with frame evidence, and the score
derives FROM THE ABSENT LIST. Where a score rises vs R10, the rise is
earned by resemblance visible in frames, not by the fact that a fix
landed. Where nothing changed (Character, Subtitles, Audio), the
score does not move.

Scale: 90+ matches the reference; 70–89 recognizably close; 50–69
partial; 30–49 weak; <30 mostly absent/broken. Whole numbers. No
category reaches 90. Mai is the final judge.

## Scores

| Category | R10 | R11 | Δ | Reading |
|---|---|---|---|---|
| Camera | 78 | **79** | +1 | establishing shots now frame the distant world |
| Character | 84 | **84** | 0 | unchanged; fingers the only remaining body gap |
| Animation | 77 | **78** | +1 | wander larger on every track; dwell unverified |
| Environment | 67 | **72** | +5 | sky + hills + richer surfaces + stronger TOD reach the frame |
| Effects | 70 | **72** | +2 | debris lands and cools; light play still painted |
| Subtitles | 84 | **84** | 0 | unchanged; execution complete on the approved format |
| Audio | 72 | **72** | 0 | unchanged; music absent, pronunciation unverified |

Nothing reaches 90. The stop-coding gate (≥90 in every category) is
not met.

---

## Round-11 claim verification (each claim checked against DELIVERED frames)

### 1. R10-D1 fix: distant background in #1 framing — VERIFIED (sky 260 px, clouds + hills in frame)

Method: sky-band metric (20 px row blocks from the top whose mean
B > R + 15), every 8th frame of shot #1 plus the mid-frame, both
rounds — recomputed independently, not copied from the parent's
number. (`probe1_sky_change.py`, `s_sky_change.json`)

| | R10 | R11 |
|---|---|---|
| Sky band, #1 (all 11 samples) | 0 px | **260 px** |

The delivered #1 mid-frame (f38) was read at 100%: a blue sky band
fills the top ~260 px, white blob clouds sit fully in frame, and
three large shaded hill domes rise behind the treeline and cottage.
R10's #1 at the same frame shows a thin sky sliver and a flat
horizon wall. The dressing reaches the delivered frame this time.
R10-D1: FIXED.

HONEST LIMIT: the distant layer is present but primitive — the
hills read as smooth grey-green domes with soft shading, the clouds
as flat white blobs, and the fields remain flat planes with speckle.
No city, towers, sun, or moon. The layer exists where the reference
has a rich distant world; its richness is still absent (see
Environment, R11-D2).

### 2. Background richness — VERIFIED VISIBLE at full-frame distance

Read at 100% on delivered frames (no crops, no code paths):

- #1 village: fields carry soft tonal rows + speckle + flowers; the
  road is speckled packed earth; hedges read as lobed foliage; the
  hills are shaded masses (gradient + flank shadow read at full
  frame, no strata/tower artifacts). The horizon is no longer a
  flat wall.
- #5 forge establishing (reframed by the cap): three brick walls
  with clear per-brick value variation + dark bricks, stone-tiled
  floor with variation, furnace + flame, anvil + sparks, workbench,
  crates, blurred FG cubes at both edges. The room stages as a
  room; R10's version was ground-filled.
- #11 house: plaster walls show a vertical light falloff and
  speckle; dado rail + dotted trim, wainscot, pilasters, window
  mullions all read; wood-grain floor, rug, blurred FG post.
- #3 forge: brick courses with per-brick variation read at full
  frame (see the f40 read below).
- #9/#10 cave: stepped slab articulation, boulder masses, warmer
  afternoon walls.

LIMIT: the richness is tonal variation on flat fills, not the
reference's photographic/detailed 3D backgrounds. Walls are still
painted panels (brick pattern, beige speckle), fields are flat
planes, trees are angular. The degree improved; the kind is still
absent (see Environment).

### 3. Stronger TOD — VERIFIED (gaps nearly doubled again; window glass follows the sky)

Method: IDENTICAL boxes, R10 vs R11, same shot/frame indices, boxes
chosen independently by this tester from reading the delivered
frames. Every box verified by crop inspection to be plain
wall/floor/glass in BOTH rounds (`tod_crops_sheet.png`). Cameras
are unchanged on #3/#9/#11 between R10 and R11, so the identical-box
discipline is clean here (no R10 caveat). (`probe2_tod.py`,
`s_tod.json`)

| Box | R10 R/B | R11 R/B | Δ | R10 lum | R11 lum |
|---|---|---|---|---|---|
| Dusk wall mid #11 f50 | 2.372 | 2.955 | +0.583 | 84.3 | 77.9 |
| Dusk wall left #11 f50 | 1.896 | 2.321 | +0.425 | 57.9 | 53.6 |
| Dusk floor #11 f50 | 3.265 | 4.232 | +0.967 | 45.7 | 42.2 |
| Dusk window glass #11 f50 | 1.051 | 2.033 | +0.982 | 89.9 | 70.1 |
| Cave wall A #9 f44 | 2.187 | 2.640 | +0.453 | 49.3 | 45.3 |
| Cave floor #9 f44 | 1.643 | 2.074 | +0.431 | 37.9 | 36.5 |
| Forge wall #3 f45 (midday control) | 1.541 | 1.510 | −0.031 | 54.5 | 51.7 |
| Forge floor #3 f5 (control) | 1.425 | 1.411 | −0.014 | 54.1 | 52.7 |
| Village hedge/field #2 f40 (morning control) | 1.373 | 1.368 | −0.005 | 96.3 | 95.0 |

Cross-tod wall gaps: cave−forge 0.646 → **1.130**; dusk−forge
0.831 → **1.445**. The controls (midday forge, morning village)
are flat, so the warming is a real tod effect, not a global shift.
The window glass change is dramatic and visible in the frame read:
R10's panes are fixed pale blue-grey; R11's are warm brown,
matching the dusk sky.

CAVEAT (stated plainly): the dusk-floor box contains an identical
small foot/rug intrusion in both rounds — same content, so the
comparison holds. The village box is hedge/field, not wall
(misnamed on first pick; content identical both rounds, valid as a
no-change control).

AT-A-GLANCE TEST (the R11 order's bar): the dusk house and
afternoon cave ARE warmer and dimmer than the midday forge, and the
difference is visible comparing full frames — but the absolute look
is still "warm brown room", not the reference's pink-orange sunset
or deep-blue night. No strong palette read appears anywhere. The
separation improved; the reference-strength palette remains absent.
R2-V4: improved, still PARTIAL.

### 4. Burst debris — VERIFIED (lands, persists with glow, cools, expires)

Method: warm mask (R>170, R−B>40) in the anvil floor band
x450–750, y880–1000, shot #3, all 91 frames, both rounds. The R10
floor pool is dim (lum ~45–80) and mostly fails this mask, so the
mask separates bright embers from the pool. (`probe3_debris.py`,
`s_debris.json`)

| Frame | R10 warm px | R11 warm px | Δ |
|---|---|---|---|
| f10 / f20 / f25 | 201 / 512 / 135 | 201 / 512 / 135 | 0 |
| f30 | 179 | 184 | +5 |
| f35 | 122 | **1,046** | +924 |
| f40 | 96 | **979** | +883 |
| f45 | 94 | **1,043** | +949 |
| f50 | 228 | 371 | +143 |
| f55 | 180 | 293 | +113 |
| f60 / f65 / f70 | 60 / 62 / 294 | 60 / 62 / 294 | 0 |

The shape is exactly landing + persist + cooling: zero excess
before f30 (burst itself identical), ~900 px excess at f35–f45,
fading f50–f55, gone by f60. Visuals confirm: the f30 crop shows
4–5 glowing ember dots in flight around the anvil (R10: streaks
only); the f40 crop shows landed embers with warm halos on the
floor at the anvil base. At FULL frame, #3 f40 shows 3–4 small
glowing spots at the anvil base — small, but they read as embers
on the floor without zooming. The strike no longer vanishes
without a trace.

LIMIT: 6 small embers for ~1 s. No reflection, no volumetric
light, no shadow play — the rest of the light-play absence stands
(see Effects).

### 5. Gaze readability at full-frame distance — PARTIAL (wander larger; dwell structure NOT verified in pixels)

Method: the VALIDATED eye-row method ONLY — band x ±0.80r, y
[cy−0.25r, cy+0.20r] around head centres derived from delivered-frame
face-colour blobs; dark = R+G+B<250; offset = eye-centroid x minus
head-centre x per frame; std over all frames. Ring-alignment
validation at each mid-frame: 2,950–13,038 dark px in the head-ring
annulus per head (aligned). The R8 band/component detectors, the
background gaze script, tight single-eye boxes, and whole-face
diffs were NOT used. My R10 re-run reproduces R10's published
numbers exactly (Linh #14 2.81, #13 1.83, #9 2.28), so the method
is calibrated. (`probe4_gaze.py`, `s_gaze.json`)

Per-head std (px), left-to-right tracks:

| Shot | Linh R10 | Linh R11 | Ông Ba R11 | Bé Nam R11 |
|---|---|---|---|---|
| #2 | 3.88 | 4.26 | — | 4.67 |
| #6 | 2.37 | 2.40 | 5.26 | — |
| #9 | 2.28 | 2.44 | 5.65 | 4.11 |
| #13 | 1.83 | 1.96 | 6.40 | 5.82 |
| #14 | 2.81 | 3.23 | 4.39 | 4.22 |

ALL 13 tracks rise vs R10. The amplitude increase is verified in
substance. Linh #13 still reads below the 2 px bar (1.96) — but
her 1× strip shows her open ovals clearly shifting across cells,
so the numeric underread (established method sensitivity) does not
overturn the visual evidence, as in R10.

1× STRIPS (100%, no zoom — the R11 criterion): the Linh #14 strip
shows her happy arcs at different positions across the 5 cells
(f43 lower, f85 shifted right), and the Bé Nam #9 / Linh #13
strips show their ovals clearly translating. BUT the R11 strips
differ from the R10 strips only slightly — the same subtle
character, a few px larger. The ovals read as distinct looks; the
arcs remain the subtle case (symmetric curves translate less
readably than ovals).

DWELL STRUCTURE — NOT VERIFIED (R11-D1, mild finding): a dense
12-frame strip (f30–41) shows no obvious hold-then-jump structure,
and the step analysis of the validated centroid series shows no
hold signature: steps <0.5 px are 21/85 in BOTH rounds, longest
hold-run is 3 frames in BOTH rounds (a 0.25 s dwell should give
~6-frame runs), and the median step ROSE (0.92 → 1.24 px) where
holds should lower it. Possible cause: the composed gaze also
moves with head sway (base gaze), masking the wander hold — but
that is a mechanism hypothesis, not pixel evidence. What the
pixels show is a somewhat larger wander, not demonstrated
fixations. The R11 dwell claim therefore does NOT survive
independent pixel verification as stated; the amplitude gain does.
R4-A5: residual NARROWED, not closed. Full-frame arc readability
remains subtle.

### 6. Subtitles — VERIFIED (cap, lines, font hold)

`subtitles.json`: 28 phrases, max **30 chars**, min window 0.294 s,
font_px **64** on all 7 cues. `mp4_verification`: passed, 0
failures; 7/7 lines measured, max onset error **0.0233 s**; both
SFX present, onset error 0.0 s. Frames: single line, centred
lower, bold white + thick black outline; no overflow. Identical
to R10 on every measured axis. R2-S1: HOLDS FIXED.

### 7. Audio — VERIFIED on sync/levels/SFX ONLY; pronunciation UNVERIFIED

Levels measured on `audio/mix.wav`: peak **−1.5 dB**, mean
**−22.3 dB** — identical to R10 (same mix). 91 foley placements;
3 distinct voices (Meta Shortwave stand-ins, NOT VieNeu);
end card silent (tail RMS −65.3 dB after 58.60 s). NO music stem
exists (script BGM: NONE, awaiting Mai's decision). NO LISTENING
was performed: pronunciation, naturalness, and mix-by-ear are
UNVERIFIED, and no voice verdict is implied anywhere in this
scorecard. R2-U1: PARTIAL (beds hold; no music).

---

## R10 holds re-check

- **#9 viewpoint flip (R9-D1): HOLDS.** Mid-frame change vs R10
  only 0.030 — the camera is unchanged from R10's flipped view.
  Visual read: angled viewpoint, dark side wall, stepped slabs,
  capped boulder, Bé Nam smaller/farther. All 13 eligible shots
  keep real per-shot viewpoints.
- **Scarf fit (R9-D3): HOLDS, identical numbers.** Yellow-mask
  bbox vs head disc: 0.95r wide on all three sampled frames, gaps
  +2/+14/+5 px — exactly R10's readings. Visuals confirm the band
  tucks under the chin in #3/#9/#11.
- **R8-D1 head clearance (#0): HOLDS, cleaner.** Stone-colour
  detector (140,136,128), largest coherent component inside any
  head disc, all 115 frames: max **0 px** (R10: 31 px speckle).
  Positive control on R8's own #0 frames reads **980–2,172 px**,
  reproducing R8-D1 — the detector is valid and R11 is genuinely
  clean.
- **Insert claw (#4): HOLDS.** All 24 frames: face-colour px max
  121 (speckle, no heads; R10: 119).
- **Spark burst + aperiodicity (#3): HOLDS.** Warm-bright mask,
  R9 ROI/method, f0–40: ambient max 99 px, pulse peaking f23 at
  1,756 px (R10: 1,325 — the increase is flying debris dots
  passing through the ROI in f20–30; gating f20–26 only and
  41/41 distinct signatures hold).
- **F9 fixed-within-shot cameras: HOLDS.** Wall MAD exactly 0.0
  across #11, #9 side wall, and #3 forge wall patches.
- **Bun headroom (#3): HOLDS.** Bun top y45–59 in all 91 frames,
  identical to R10.
- **Staging variety: HOLDS.** 0/120 mid-frame pairs below MAD 20
  (min 24.76; R10: 21.64).
- **Walk travel: HOLDS.** #7 red-centroid travel +315 px f0→end.
  (Different mask from R10's +126 px; the two numbers are not
  directly comparable — travel, not the exact figure, is the
  claim.)
- **Acting beats: HOLD (visual).** Lift #5 f38 (stone at chest),
  shield #9/#10 (disc at Ông Ba's chest), pedestal #10 (stone
  presented), hammer contact #3 + burst + debris. Blink coverage
  was NOT fully re-audited (as in R10); a blink is visible in the
  dense gaze strip (f40–41) and life signs confirmed visually.
- **Floor light pool: HOLDS.** The pool mechanism is unchanged;
  the debris series shows the pool window (f45–60) still behaves
  (R10 control values identical at f60+).

---

## Per-category evidence (present vs absent, score from the absent list)

### Camera — 79

Reference traits (dossier): hard cuts; static shots; mostly medium +
full; face close-ups for expression; object inserts with no character;
~5–6 s shots; (from @giaothucngay30 study) fixed-camera-by-cut.

- PRESENT: hard cuts throughout ✓; camera fixed within every shot
  (wall MAD 0.0) ✓; REAL per-shot viewpoints on ALL 13 eligible
  shots, changing by cut ✓; framing at labelled scales ✓; OTS #8
  reads ✓; object insert frozen with no character ✓; end card
  correct ✓; no identical staging (0/120 pairs MAD < 20) ✓;
  establishing shots now FRAME the distant world — #1 shows
  sky/clouds/hills, #5 stages the whole forge room ✓ (§1).
- ABSENT: the ~5–6 s reference rhythm — content average 3.8 s, 0
  sub-2 s content shots but nothing over 5.15 s (deliberate, needs
  Mai's call) ✗; shot-mix balance — 5 large-scale reactions + 2 MCUs
  make the draft more close-up-heavy than the reference's
  medium+full dominance ✗ (minor).
- Score: 79. The +1 prices only the establishing framing now
  functioning as the reference's establishing shots do. The rhythm
  gap still caps the category.

### Character — 84

Reference traits (dossier + static image): big round white head, thick
outline; dot/closed-curve/oval eyes; brows carry expression; small
mouth; thin stick limbs; NO fingers (dossier) / minimal clear fingers
(static image — conflicting anchors); small oval feet; soft shadow;
1–2 flat colours + ONE accessory; flat fills.

- PRESENT: round white head + thick outline — near-match to the
  static reference ✓; oval eyes + small mouth ✓; brows carry
  expression (slants visible in every face strip; expression changes
  fire) ✓; thin stick limbs ✓; oval feet + soft shadows ✓; distinct
  palettes + one accessory each (bun/scarf, beard/apron, hat) ✓;
  child scale ✓; beard/apron/hat reads ✓; ground strokes gone ✓;
  scarf wraps the neck ✓ (§holds).
- ABSENT: fingerless stick hands — 3 splayed fingers read claw-like
  in closeups (#10 presenting hand, #9/#12 hands, walk hands) ✗
  (light weight — open decision; static ref has minimal fingers,
  dossier has none); outline is navy, fill warm cream, vs the ref's
  near-black + pure white ✗ (trivial); head-ratio variation by
  character ✗ (deliberate lock, not scored).
- Score: 84. Unchanged — nothing in this category moved, so the
  score does not move.

### Animation — 78

Reference traits (dossier): NO walk cycles — pose holds, shifts,
slides; speed from cutting; readability over cycle complexity.
(Loop traits: contact correctness, acting beats, life signs.)

- PRESENT: walk travels (#7 +315 px red-centroid; #1 walk-across
  reads) ✓; feet plant with shadows, no visible ice-skating ✓;
  hammer contact + burst + debris ✓; lift holds (stone at chest,
  #5 f38) ✓; shield holds ✓; pedestal placement holds (#10) ✓;
  kneel clean (0 intrusions) ✓; no prop-on-face anywhere ✓;
  blinks/expression changes fire ✓; gaze alive for ALL heads with
  mutual convergence, wander larger on every track ✓ (§5); head
  sway + mouth animation ✓.
- ABSENT: gaze READABILITY at full-frame distance — the wander is
  larger but the dwell structure is unverified in pixels and the
  arcs remain subtle un-zoomed ✗ (mild residual, narrowed);
  finger-grasp readability (splayed fingers during grasps) ✗
  (light); walk-cycle micro-readability (knee-bend side, arm-leg
  phase) unmeasured in detail — planting reads OK, phase not
  audited ✗ (unknown, not scored as a gap).
- Score: 78. The +1 prices the measurably larger wander only; the
  strict ruler holds back more because the dwell readability gain
  is not demonstrated in the delivered pixels.

### Environment — 72

Reference traits (dossier): DETAILED, almost photographic 3D
backgrounds; three depth layers (blurred FG, characters, distant
city/towers/clouds/moon/sun); STRONG time-of-day palettes (deep blue
night, pink-orange sunset); light/shadow/reflection in the 3D
background; soft flat shadow under feet.

- PRESENT: four distinct, readable locations ✓; three depth layers
  in several shots (blurred FG post #1, blurred FG crates #5, FG
  columns framing shots, FG post #11/#12) ✓; DISTANT BACKGROUND
  NOW VISIBLE in the establishing frame — sky, clouds, shaded
  hills ✓ (§1, R10-D1 closed); pedestal reads as a pedestal ✓;
  furnace flame attached ✓; hedges read as foliage, road textured,
  trees branch, cave articulated, interior dressing reads — ALL at
  full-frame distance ✓ (§2); surface richness reads at full frame
  (brick/stone variation, plaster falloff, shaded hills) ✓ (§2);
  tod ORDERING correct with gaps nearly doubled again
  (cave−forge 1.13, dusk−forge 1.45) and window glass following the
  sky ✓ (§3); soft shadows ✓; no floating artifacts / dotted seam
  (visual) ✓.
- ABSENT: photographic/detailed 3D backgrounds — walls are still
  flat painted fills with repetitive patterns (brick panels, beige
  speckle, flat fields) ✗ (MAJOR — the defining reference trait);
  distant-layer RICHNESS — hills are smooth domes, clouds flat
  blobs, no city/towers/sun/moon ✗ (major, improved from absent to
  primitive, R11-D2); STRONG tod palettes — separation nearly
  doubled again but still no deep-blue/pink-orange read at a
  glance ✗ (major, improved); fields still read as flat planes
  with speckle ✗; trees still angular ✗ (minor).
- Score: 72. The largest rise in the round, earned because a whole
  missing layer (the distant background) now reaches the frame and
  the surfaces + tod visibly improved — but the reference's
  defining trait, rich photographic backgrounds, is still absent
  in kind. The strict ruler prices the missing kind, not the
  improved degree.

### Effects — 72

Reference traits (dossier): light/shadow/reflection living in the 3D
background; photographic light play. (Loop traits: spark burst,
gating, glow integration.)

- PRESENT: contact spark burst — pulse, decay, aperiodic field ✓
  (§holds); gating holds (pulse only at contact) ✓; insert glow
  with halo + wall spill, no leg wash ✓; pedestal glow ramp ✓;
  furnace flame with bright core ✓; floor light pool that lands
  with the glow and releases, characters unbleached ✓; BURST
  DEBRIS — embers fly, land, glow on the floor, cool, and expire
  ✓ (§4).
- ABSENT: dimensional light play — no reflections, no volumetric
  light, no shadow play; the burst is still flat 2D streaks +
  small dots, and the light is still painted on (floor pool,
  ember glows) rather than living in the environment ✗ (major);
  no other effect families (smoke, dust, water) ✗ (minor — the
  script doesn't call for them).
- Score: 72. The +2 prices the debris — the burst now leaves a
  physical trace. The missing dimension still caps the category.

### Subtitles — 84

Reference traits (dossier): karaoke word-by-word, bold white + thick
black outline, centred lower, 1–2 words at a time. (Short-phrase
format is a DELIBERATE difference — the karaoke style itself is not
scored; execution of the approved format is.)

- PRESENT: all phrases ≤30 chars ✓; one font size on frames and in
  data (64 px) ✓; boundaries exact (span errors −0.005 s, gaps 0.0
  within cues, continuous) ✓; no overflow ✓; bold white + thick
  black outline, centred lower — matching the reference's text LOOK
  ✓; readable over every background sampled ✓.
- ABSENT: karaoke word-by-word emphasis ✗ (exempt by Mai's rule —
  noted, not scored); text density — 30-char phrases fill more of
  the lower frame than the reference's 1–2 words, so the image
  breathes less ✗ (minor, a consequence of the approved format).
- Score: 84. Unchanged — nothing in this category moved, so the
  score does not move. Execution of the approved format is complete;
  the remaining distance is the format's own density vs the
  reference's sparse karaoke.

### Audio — 72 (verified axes only; pronunciation UNVERIFIED)

Reference traits (dossier): single narrator (FORBIDDEN by Mai's
first-person rule — not scored); light background music; sparse SFX.

- PRESENT: sync exact — 7/7 lines, max onset error 0.0233 s,
  0 verification failures ✓; levels healthy (peak −1.5 dB,
  RMS −22.3 dB) ✓; both SFX present, onset error 0.0 s ✓;
  4 ambience beds present in the mix ✓; 3 distinct voices, 0 reuse
  ✓; end card silent after the line tail (tail RMS −65.3 dB) ✓;
  foley footsteps placed (91) ✓.
- ABSENT: MUSIC — no music stem on disk (script BGM: NONE, awaiting
  Mai's BGM decision); the reference has light background music
  throughout ✗ (moderate); PRONUNCIATION, naturalness, and
  mix-by-ear: UNVERIFIED — no listening was performed, and the
  voices are Meta Shortwave stand-ins, not VieNeu ✗ (a whole axis
  unmeasured — this caps the score regardless of the verified axes);
  SFX density — 91 foley placements + 4 beds is busier than the
  reference's sparse implied sounds ✗ (light — a style difference,
  unruled).
- Score: 72. Unchanged — the mix is identical to R10's on every
  measured axis. The score stays capped by the missing music and
  the unmeasured voice axis. NO voice verdict is implied anywhere
  in this scorecard.

---

## Defect status vs the previous scorecard

| Defect | R10 | R11 | Evidence |
|---|---|---|---|
| R2-C1 identical shots | HOLDS | **HOLDS** | 0/120 pairs MAD < 20; min 24.76 |
| R2-C2 framing mismatch | HOLDS | **HOLDS** | head-width bands hold per shot type; establishing 106–154 px (R10: 85–138, reframe shift), mcu/med/ots/react/track identical to R10 |
| R2-C3 FG splitting | HOLDS | **HOLDS** | visual: FG frames without splitting in #1/#5/#11 |
| R2-C4 insert claw | HOLDS | **HOLDS** | §holds: no hand in 24 frames |
| R2-C5 edge cuts | HOLDS | **HOLDS** | bun 45 px+; kneel head clear |
| R2-C6 pacing | UNCHANGED | **UNCHANGED** | same durations; content avg ~3.8 s vs ref ~5–6 s; needs Mai's call |
| R3-H1 beard/apron | HOLDS | **HOLDS** | visual: beard/apron read in #9/#10 |
| R2-H2 static brows | HOLDS | **HOLDS** | visual: slants + expression changes in face strips |
| R3-H5 hat dome gap | HOLDS | **HOLDS** | visual: join clean in #9/#10 |
| R2-H3 splayed fingers | UNCHANGED | **UNCHANGED** | claw hands in #9/#10; open decision |
| R2-H4 ground lines | HOLDS | **HOLDS** | visual: soft shadows only, all locations |
| R2-A1 walk-in-place | HOLDS | **HOLDS** | #7 +315 px red-centroid; #1 walk reads |
| R2-A2 / R5-A2 hammer gap | HOLDS | **HOLDS** | visual: hammer at workpiece + burst + debris |
| R2-A3 lift/shield | HOLDS | **HOLDS** | lift #5 f38; shield #9/#10 |
| R2-A4 unsupported | UNCHANGED | **UNCHANGED** | not re-audited; no R11 item touched it |
| R2-V1 cave/pedestal | HOLDS | **HOLDS** | #10: stone presented; cave articulated |
| R2-V2 floating artifacts | HOLDS | **HOLDS** | visual: no sky bar / floaters |
| R2-V3 dotted seam | HOLDS | **HOLDS** | visual: clean floors |
| R2-V4 no time-of-day | PARTIAL | **PARTIAL (improved)** | §3: gaps 1.13/1.45; still no strong palette read |
| R2-F1 glow integration | HOLDS | **HOLDS** | halo + spill + pool + debris, no wash |
| R2-F2 SFX_002/shield | HOLDS | **HOLDS** | SFX in mix; shield intact |
| R2-U1 no ambience/music | PARTIAL | **PARTIAL** | 4 beds hold; no music stem |
| R2-S1 subtitle slack | HOLDS | **HOLDS** | §6: max 30 ch, boundaries exact |
| R4-L1 blink synchrony | NOT RE-AUDITED | **NOT RE-AUDITED** | blink visible in dense strip; full count not repeated |
| R4-H6 weak child brow | HOLDS | **HOLDS** | visual: slanted brows in strips |
| R4-A5 gaze lock / sway | FIXED (residual) | **PARTIAL (residual narrowed)** | §5: std up all tracks; dwell unverified; arcs subtle |
| R6-D1 hammer over face | HOLDS | **HOLDS** | visual: face clear; #0 audit 0 px |
| R6-D2 insert camera pan | HOLDS | **HOLDS** | insert changes glow-only |
| R6-D3 spark/contact timing | HOLDS | **HOLDS** | §holds: pulse f20–26 only |
| R6-D4 hat-brim layering | HOLDS | **HOLDS** | visual: no overlap |
| R7-D1 props over own face | HOLDS | **HOLDS** | visual + §holds clean |
| R7-D2 kneel bottom cut | HOLDS | **HOLDS** | head bottom clear |
| R7-D3 shield scale-pop | HOLDS | **HOLDS** | shield reads stable in #9/#10 |
| R7-D4 frozen spark streaks | HOLDS | **HOLDS** | §holds: burst + aperiodic, 41/41 distinct |
| R8-D1 stone on cheek | HOLDS | **HOLDS** | §holds: 0 px, control 980–2,172 |
| R9-D1 #9 camera unmoved | FIXED | **HOLDS** | §holds: viewpoint unchanged from R10 flip |
| R9-D2 env/tod changes invisible | CLOSED | **CLOSED** | §1–3: R11 changes show on delivered frames |
| R9-D3 floating neck bar | FIXED | **HOLDS** | §holds: identical 0.95r readings |
| R10-D1 sky dressing out of frame | NEW mild | **FIXED** | §1: sky 260 px, clouds + hills in frame |
| R11-D1 gaze dwell unverified in pixels | — | **NEW, mild finding** | §5: no hold signature; median step rose |
| R11-D2 distant layer primitive | — | **NEW, mild finding** | §1–2: hills smooth domes, clouds flat blobs |

**Severe:** none. **Medium:** none open.
**Mild:** R2-C6 (residual: rhythm), R2-H3, R2-A4, R2-V4 (partial,
improved), R2-U1 (residual: no music), R11-D1, R11-D2.
**Systemic (not single defects):** environment flatness (flat 2D fills
vs photographic 3D reference — still the largest remaining gap,
though narrowed: the distant layer now exists); weak tod strength
(improved, still subtle vs reference-strength palettes); glow-only/
flat effects (pool + debris added, reflections/volumetrics/shadow
play absent); gaze readability at full-frame distance (wander larger,
dwell unverified, arcs subtle).
**Confirmed good:** kneel contact clean (0 px); insert clean; spark
burst + aperiodicity; real per-shot viewpoints on ALL eligible shots
changing by cut; establishing shots frame the distant world; subtitle
cap; bun headroom; framing bands; staging variety; walk travel;
acting beats (lift/shield/pedestal); audio sync/levels/SFX/beds;
3 distinct voices; gaze alive for all heads, larger on every track;
scarf tucked; TOD gaps nearly doubled again + window glass follows
the sky; floor light pool lands and releases; burst debris lands,
glows, cools, and expires.

### R11 verdict paragraph

Round 11 is the round the world finally opens up: the establishing
shot shows a sky with clouds and hills behind the village instead of
a blank wall, the forge room stages in full, the walls carry visible
variation, the dusk window glows warm instead of flat blue-grey, and
the hammer strike leaves real embers cooling on the floor. Measured
strictly against the reference, the camera, the characters, and the
acting are recognizably close and the world is catching up — but the
world is still painted, not photographic: smooth dome hills, flat
fields, repetitive walls, and daylight that whispers where the
reference shouts. And one claim did not survive pixel verification:
the gaze holds its positions no more demonstrably than before — the
eyes wander a little further, but the fixations do not show. What
remains is now concentrated in the richness of the world and the
strength of its light.

---

## Round-12 fix list (most impactful first)

1. **Background richness toward photographic (systemic
   Environment).** Wall/floor material variation beyond repetitive
   flat patterns, fields with real relief/vegetation structure,
   hills and treeline with variation and detail, angular trees
   reworked — the largest remaining resemblance gap. The R11
   dressing proved geometry + tone read; the next step is surface
   and distant-layer richness toward the reference's detailed 3D
   backgrounds. Verify at 100% on #1/#5/#11.
2. **Stronger time-of-day toward reference-strength palettes
   (R2-V4).** The dusk house must read pink-orange and the night
   deep blue AT A GLANCE, not merely warmer by the numbers. The
   gaps doubled twice and the look is still brown-warm. Verify by
   identical boxes AND by full-frame reads against the dossier's
   palette words.
3. **Dimensional light play (systemic Effects).** Reflections,
   shadow play, volumetric light — light that lives in the
   environment rather than being painted on it. Debris proved the
   burst can leave a physical trace; extend the same thinking to
   light itself.
4. **Gaze dwell: verify on pixels or increase excursion (R11-D1,
   R4-A5 residual).** Either demonstrate the hold structure in
   delivered pixels with a sway-compensated measurement (the
   validated centroid series shows no hold signature), or increase
   eye travel so fixations read as distinct looks at 100% —
   especially the happy arcs, which remain the subtle case while
   the ovals already read. Verify at 100% viewing distance, not on
   2× strips.
5. **Decisions awaiting Mai (do not act unilaterally):** pacing
   toward 5–6 s (R2-C6); BGM/music stem (R2-U1); fingers (R2-H3);
   karaoke vs short-phrase subtitles (already ruled: short-phrase —
   no action).

---

## Method notes / limits

- Job identity verified by file size + frame-change fractions before
  scoring; the R10 job was measured only as a comparison, never as
  the scoring baseline.
- Sky band: 20 px row blocks from the top, mean B > R + 15. All 11
  samples agree (260 px R11, 0 px R10) — the metric is stable.
- TOD: identical boxes across rounds govern; cameras unchanged on
  #3/#9/#11 between R10 and R11, so no camera-change caveat applies
  this round. Every box verified by crop inspection. The dusk-floor
  box carries an identical small intrusion in both rounds; the
  village box is hedge/field, not wall (valid no-change control).
  My R10 forge-wall reading (1.541) matches R10's own R10 reading
  (1.541) — same box, same method, cross-round calibration holds.
- Gaze: eye-row method ONLY (band ±0.80r / [−0.25r, +0.20r], dark
  sum<250, fill-centroid head centres, ring-validated). My R10
  re-run reproduces R10's published stds exactly, calibrating the
  method. Absolute px stds are method-sensitive at the 1–3 px level
  (see R9 §2 note); visual strips govern where methods disagree —
  applied here to Linh #13 (1.96 px, strip shows clear oval
  wander). The dwell step analysis uses the SAME validated
  centroid series (not a banned method); its noise floor is the
  stated reason the hold structure may be masked — the finding is
  "not demonstrated in pixels", not "code is wrong".
- Head intrusion: stone-colour detector (140,136,128), validated by
  positive control on R8 frames (980–2,172 px, reproducing R8-D1).
- Insert: face-px count only (121 max, speckle); the loose navy
  mask was not used (known to catch brightened background).
- Walk travel: red-centroid mask differs from R10's; the +315 px
  figure is not directly comparable to R10's +126 px. Travel, not
  the exact figure, is the claim.
- Blink coverage was NOT fully re-audited (as in R10). Brow slants
  were NOT re-measured by PCA; confirmed visually in face strips.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard. Voices are
  Meta Shortwave stand-ins, not VieNeu.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
  Probe outputs live in `round2/tester/r11_probes/` (this
  scorecard's evidence: `probe1_sky_change.py`, `probe2_tod.py`,
  `probe3_debris.py`, `probe4_gaze.py`, `probe5_holds.py`,
  `s_sky_change.json`, `s_tod.json`, `s_debris.json`, `s_gaze.json`,
  `s_holds.json`, `s_subs_audio.json`, TOD box crops, debris crops,
  1× gaze strips, dense gaze strips); the only files written are
  this scorecard, the probe scripts, and probe outputs under that
  directory.

Camera 79, Character 84, Animation 78, Environment 72, Effects 72, Subtitles 84, Audio 72.
