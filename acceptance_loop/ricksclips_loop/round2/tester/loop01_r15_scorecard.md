# Loop Test 01 — Round 15 Scorecard (independent tester)

- Draft: job `req_fda6b9c59f7e`, rendered 2026-11-15 via the standard
  flow (validate → analyze → preflight → draft). MP4: 1920×1080,
  24 fps, 62.08 s, 45,005,646 bytes. Verdict: TECHNICAL_PASS /
  CREATIVE_REVIEW_REQUIRED. Script hash `1fe762f0…` (same Loop Test 01
  script as R1–R14; Linh / Ông Ba / Bé Nam; 4 scenes). Drive draft
  `1jQWdpAmdvZ07QuKnU-shxRabmuqSCZnb`.
- IDENTITY CHECK: the measured job's draft.mp4 is 45,005,646 bytes,
  distinct from R14 (`req_b1e612da5b7c`, 48,320,603). Mid-frame
  change fractions vs R14: #13 0.020, #9 0.017, #0/#14 0.016,
  #2 0.015, #3 0.009, #15 0.008, #6/#10 0.006, #7/#8 0.005,
  #4/#11/#12 0.004, #1/#5 0.000 (MAD 0.02–0.03), end card 0.000
  (MAD exactly 0.0 on all 72 frames). Frame count 1490, identical
  structure (17 shots, same durations, same per-shot frame counts).
  The changes are SMALL — R15's Loop 01 footprint is the sun margin
  plus idle-quantization pixel shifts — but they are present on 15/17
  shots, and the parent agent's flat-frame hash check (1372/1490
  frames differ; identical = end card + one action-driven window in
  #1) confirms fresh code, not a re-render of R14. The two
  near-identical mid-frames (#1, #5) sit in action-driven windows
  where no idle function runs, so no R15 change applies there.
- Shot map (17 shots, same layout/durations as R8–R14): #0
  medium_close_up SC01_SH02 4.8 s (**kneel_pick**); #1 establishing
  SC01_SH01 3.21; #2 reaction 3.57; #3 medium_close_up SC02_SH02 3.8
  (**strike**); #4 object_insert SC02_SH03 1.0 (**insert**); #5
  establishing SC02_SH01 3.21 (**lift**); #6 reaction 3.55; #7
  tracking 2.8; #8 over_the_shoulder SC03_SH01 3.38 (**shield**); #9
  reaction 3.74; #10 medium SC03_SH02 4.31 (**pedestal**); #11 medium
  4.2; #12 medium SC04_SH01 4.38; #13 reaction SC04_SH02 5.15; #14
  reaction 3.58; #15 medium 3.92; #16 establishing end card 3.0.
  Locations/TODs: #0–#2 village morning (OUTDOOR — the only
  outdoor shots); #3–#6 forge midday; #7–#10 cave afternoon;
  #11–#15 house dusk; #16 end card. There is NO outdoor dusk shot
  and NO outdoor midday shot in this script — so the R15 dusk-sky,
  lit-window, night-cloud, and moon-avoidance fixes are NOT
  exercisable on Loop 01. They were verified on Loop 02 instead
  (see `loop02_r15_coverage.md`); they earn nothing on this
  scorecard, which scores THIS draft only.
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
derives FROM THE ABSENT LIST. An invisible mechanism earns nothing.
A fix that lands on a DIFFERENT script earns nothing here.

Scale: 90+ matches the reference; 70–89 recognizably close; 50–69
partial; 30–49 weak; <30 mostly absent/broken. Whole numbers. No
category reaches 90. Mai is the final judge.

## Scores

| Category | R14 | R15 | Δ | Reading |
|---|---|---|---|---|
| Camera | 79 | **79** | 0 | unchanged; viewpoints/framing identical |
| Character | 84 | **84** | 0 | unchanged |
| Animation | 81 | **81** | 0 | idle quantization invisible on delivered frames; arc step-structure unchanged |
| Environment | 81 | **81** | 0 | sun fully in frame (mild placement nit closed); nothing else moved on this script |
| Effects | 78 | **78** | 0 | shadows/flame/sparks/debris hold exactly |
| Subtitles | 84 | **84** | 0 | unchanged; byte-identical data, pixel-identical bands |
| Audio | 72 | **72** | 0 | unchanged; music absent, pronunciation unverified |

Nothing reaches 90. The stop-coding gate (≥90 in every category) is
not met. R15 was a Loop 02 round: its visible gains (dusk sky, lit
windows, brass key, bag kind, moon avoidance) all landed on the Loop
02 script and are priced in the Loop 02 coverage re-check, not here.
On Loop 01's frames, R15 changes one mild placement nit and nothing
that reads.

---

## Round-15 claim verification (each claim checked against DELIVERED frames)

### 1. Sun visible-rect margin (R14-D1) — VERIFIED, CLOSED

Method: the R14 sun-disc probe, re-run. The R14 re-run reproduces
R14's published numbers EXACTLY (#0 233×211, centre (894,99), fill
0.953; #1 146×145, fill 0.938), calibrating the method.
(`probe1_sun.py`, `s_sun.json`, `sky_#0_R14/R15.png`,
`sky_sbs_#0.png`)

| Shot | R14 disc | R15 disc |
|---|---|---|
| #0 f57 (MCU, morning) | 233×211, bbox y0=0 (clipped), centre (894, 99), fill 0.953 | **233×234, bbox y0=19 (fully in frame), centre (894, 136), fill 0.992** |
| #1 f38 (establishing) | 146×145, centre (1441, 81), fill 0.938 | identical (146×145, same bbox, same halo) |
| #2/#3/#6/#9/#11 | none (correct) | none (correct) |

- The #0 disc is now a COMPLETE disc with its halo, sitting in open
  sky with clear margin above it — verified visually on the delivered
  frame as well as by the bbox. R14-D1 CLOSED.
- Sky openness is preserved exactly (full band 40, centre band 60,
  fractions 0.283/0.350 — identical to R14). The disc moved down, not
  out. (`probe1b_sky_read.py`, `s_sky_read.json`)
- Scoring consequence: none. The "large sun in open sky" trait was
  already present and priced in R14 — the clipped disc read naturally
  as a high sun. Closing a ~20 px placement nit removes a mild defect
  from the list; it adds no new resemblance, so Environment does not
  move. This is the strict rule working as Mai ordered.

### 2. Idle fixation quantization (R15-8) — NOT VERIFIED on delivered frames

The claim: idle head motion is now evaluated on the quantized gaze
grid (0.25 s holds + eased saccades), so the delivered gaze/head
motion should read as stepped fixations instead of continuous drift.
The parent's engine-level isolation probe is said to prove the
mechanism. On DELIVERED #14 frames, it does not read. Three
independent checks agree:

(a) ARC SERIES (probe4c apex-vs-ends, the validated method). The R14
re-run reproduces R14's published arc numbers EXACTLY (std 3.09, max
9.41, median step 0.33, longest hold 14, 1 run ≥5, 12 snaps, corr
0.623), calibrating the method. (`probe4c_arcs.py`, `s_arcs.json`,
`arc_series_R14/R15.csv`)

| #14 Linh arcs | R14 | R15 |
|---|---|---|
| Differential mean / std | +2.01 / 3.09 | +1.94 / 3.04 |
| Differential range | [−0.93, 9.41] | [−1.26, 9.58] |
| Left / right arc std | 3.62 / 2.80 | 3.57 / 2.73 |
| Differential snaps >3 px | 12 | 12 |
| Median step | 0.33 | **0.37** |
| Longest hold run / runs ≥5 | 14 / 1 | 16 / 2 |
| Corr differential vs centroid | 0.623 | 0.621 |
| Frames with <2 arc components | 19 | 21 |

- The lean amplitude is unchanged (std, max, snaps, correlation all
  within noise). The step-structure target is NOT met: the median
  step ROSE slightly, and the hold-run gain (14→16, one extra run
  ≥5) is within the method's known fragility (2 more frames lost
  components). The series still drifts + snaps; it does not show
  flat 6-frame holds + snaps.

(b) OVAL-TRACK DWELL (probe4b). The R14 re-run reproduces R14's
published dwell numbers exactly (#13: longest run 12, 4 runs ≥5, 8
snaps). R15: #13 longest run 12 → **9**, runs ≥5 4 → **2**, snaps
8 → **11**, median step 0.48 → 0.68; #14 runs ≥5 1 → **0**, snaps
6 → 8; #9 unchanged (8/2). The dwell structure LOOSENED slightly on
two of three tracks — the wrong direction, though small and
method-sensitive. It certainly did not tighten into holds.

(c) VISUAL STRIPS GOVERN. Dense 12-frame strips of Linh's face
(#14 f30–41, fixed crop) were built for both rounds
(`linh14_dense_f30_41_R14/R15.png`). They read IDENTICALLY: the
same near-still head, the same arc shapes, the same mouth animation,
the same blink at f41. No stepped-vs-drifting difference is visible
at this zoom or at full-frame distance. The gaze translation
amplitude is likewise unchanged (probe4_gaze stds within 0.1 on all
tracks; framing rings within ~30 px).

- VERDICT: the quantization mechanism may be correct in isolation,
  but on delivered frames the motion reads the same as R14 — neither
  more stepped nor more fixated. An invisible mechanism earns
  nothing. R4-A5 residual: OPEN, unchanged in kind. Filed as new
  defect R15-D1: the fix needs frame-first investigation (instrument
  the call path; check whether other continuous motion sources
  dominate the delivered pixels) rather than another amplitude tweak.
  The #13 dwell loosening is recorded honestly as a watch item; it is
  too small and method-sensitive to cost a point on its own.

### 3. TOD + window pools — HOLD EXACTLY (no R15 change expected on this script)

Identical boxes, R15 vs R14: dusk wall mid 3.374/80.4, wall left
2.814/64.5, window glass 1.758/117.4, forge wall 1.477/50.7, forge
floor 1.445/58.4, cave wall 2.709/44.3, cave floor 2.313/44.7,
village wall 1.366/91.1 — ALL identical except dusk floor R/B
+0.019 (one box-edge pixel). Cave−forge gap 1.232, dusk−forge gap
1.897 — unchanged. Pool boxes identical to 0.0 on all five boxes.
The R14 re-run reproduces R14's published values exactly,
calibrating the method. The dusk pink band (R15-2) does not apply
here: Loop 01 has no outdoor dusk shot, and the enclosed dusk
interior is correctly untouched. (`probe2_tod.py`, `probe2b_pools.py`)

### 4. Shadows, richness, flame, debris — HOLD

- SHADOWS: the R15−R14 diff map on #1 f38 is nearly empty in the
  ground band (624 changed px, largest darkened patch 117 px) —
  the R14 soft directional shadows are preserved. Visual read of
  #1 f38 confirms soft dark patches at the feet, correctly
  directional. (The probe's between-round design cannot re-prove
  absolute presence; the near-identity with R14's verified frames
  plus the visual read carries the hold.) Contact-shadow colour on
  Loop 01 samples WARM, not blue — the blue-ellipse artifact is a
  Loop 02 archetype issue (L02-D15), not present here.
  (`probe6_shadows.py`, `diff14_shot1_f38.png`)
- RICHNESS: ridge 43 peaks / profile std 17.0, field stds 8.59/8.96
  — IDENTICAL to R14 on all three metrics (R14 re-run reproduces
  R14 exactly). (`probe7_richness.py`)
- FLAME: warm-px range 5,919–9,721, std 916.0, 83/91 distinct
  signatures, mean-R std 10.41 — IDENTICAL to R14 (pool mean-R std
  7.52→7.53, negligible). The flame still lives. (`probe8_flame.py`)
- DEBRIS: warm-mask series within 19 px of R14 at every sampled
  frame (mostly ≤11; f60/f65/f80 exact) — same land/persist/cool/
  expire behaviour. (`probe3_debris.py`)

### 5. Subtitles — VERIFIED (data byte-identical; rendered bands pixel-identical)

`subtitles.json` BYTE-IDENTICAL to R14's (md5 match): 7 cues,
28 phrases, max **30 chars**, min window 0.294 s. Rendered
caption bands: near-white mask IoU vs R14 is **1.0000** on
#1/#8/#13 (identical pixel counts: 3476/4811/4485).
`mp4_verification`: passed, 0 failures. R2-S1: HOLDS FIXED.

### 6. Audio — VERIFIED on sync/levels/SFX ONLY; pronunciation UNVERIFIED

Voice stems BYTE-IDENTICAL to R14's (`dialogue.wav`,
`narration.wav` — md5 match). Mix levels identical: peak
**−1.5 dB**, RMS **−22.3 dB**; end-card tail −68.7 dB (R14:
−61.3 — still silent). Foley: 91 placements, 0 unresolved.
3 distinct voices (Meta Shortwave stand-ins, NOT VieNeu —
`voices_manifest.json`). NO music stem exists (script BGM: NONE,
awaiting Mai's decision). NO LISTENING was performed:
pronunciation, naturalness, and mix-by-ear are UNVERIFIED, and no
voice verdict is implied anywhere in this scorecard.
R12-D2 STILL OPEN: `mix.wav`, `foley.wav`, `footsteps.wav`,
`ambience.wav`, and both pre-foley mixes differ at the sample
level while voices, lengths, and levels are identical — exactly
the R12/R13/R14 pattern. R2-U1: PARTIAL (beds hold; no music).

### 7. Loop 02 cross-reference (verified, priced in coverage — not here)

The R15 fixes exercisable only on Loop 02 were verified on the
Loop 02 R15 render (`req_80be4e5ca4dd`) in `loop02_r15_coverage.md`:
dusk pink sky band (sky profile +36 R toward the horizon), lit
dusk windows (warm fraction 0.0009→0.301, no blowout), brass key
(12,487 brass px, median (203,160,72)), bag kind (tan fraction
0→0.378), moon/head avoidance (clear on all four night shots,
old-vs-new #14 f64 compared), night-cloud haze PARTIAL (sky
distance halved, saucer shape remains). None of this moves the
Loop 01 scores above: the strict rule prices what THIS draft
shows. The Loop 02 majors (birds-eye billboard, wrong ECU
subject, non-persisting sit, occluding trunk) remain open and
are carried as R16 work.

---

## R14 holds re-check

- **#9 viewpoint flip (R9-D1): HOLDS.** Cameras unchanged (identity
  probe; wall MAD 0.0). All 13 eligible shots keep real per-shot
  viewpoints.
- **Scarf fit (R9-D3): HOLDS.** Yellow-mask bbox vs head disc:
  0.94–0.95r wide, gaps +2/+3/+14/+14 px across the three sampled
  shots (R14: 0.95r, +5 px on its sample) — same band, no float.
- **R8-D1 head clearance (#0): HOLDS, clean.** Stone-colour
  detector, all 115 frames: max **0 px**. Positive control on
  R8's own #0 frames reads **980–2,172 px**, reproducing R8-D1.
- **Insert claw (#4): HOLDS.** Face-colour px max 99 (R14: 128 —
  speckle, no heads).
- **Spark burst + aperiodicity (#3): HOLDS.** Ambient max 99 px,
  pulse peaking f23 at 1,740 px (R14: 1,756 — mask-edge), 41/41
  distinct signatures.
- **Burst debris (#3): HOLDS (series within 19 px).** See §4.
- **F9 fixed-within-shot cameras: HOLDS.** Wall MAD exactly 0.0
  across #11, #9 side wall, and #3 forge wall patches.
- **Bun headroom (#3): HOLDS.** Bun top y45–59 in all 91 frames,
  identical to R14.
- **Framing bands: HOLD.** Head ring sizes match R14 within ~30 px
  on all tracks (#14: 13061→13029, 2931→3041, 6760→6760; #13:
  9305→9237, 3487→3496, 9787→9832 — arc/idle rasterization, not
  framing).
- **Staging variety: HOLDS.** 0 pairs below MAD 20 (min 24.89;
  R14: 24.80).
- **Walk travel: HOLDS.** #7 red-centroid travel +313.3 px (R14:
  +313).
- **Acting beats: HOLD (visual).** Lift #5, shield #8/#9, pedestal
  #9/#10, hammer contact #3 + burst + debris, kneel #0 clean.
  Blink coverage was NOT fully re-audited (as in R14); a blink is
  visible in the dense gaze strip (f41) and life signs confirmed
  visually.
- **Floor light pool: HOLDS.** Pool rug values identical to R14
  (§3).
- **TOD selectivity: HOLDS.** Gaps and controls identical (§3).

---

## Per-category evidence (present vs absent, score from the absent list)

### Camera — 79

Reference traits (dossier): hard cuts; static shots; mostly medium +
full; face close-ups for expression; object inserts with no character;
~5–6 s shots; (from @giaothucngay30 study) fixed-camera-by-cut.

- PRESENT: hard cuts throughout ✓; camera fixed within every shot
  (wall MAD 0.0) ✓; REAL per-shot viewpoints on ALL 13 eligible
  shots, changing by cut ✓; framing at labelled scales, head sizes
  matching R14 ✓; OTS #8 reads ✓; object insert frozen with
  no character ✓; end card correct ✓; no identical staging (0 pairs
  MAD < 20) ✓; establishing shots frame the distant world ✓.
- ABSENT: the ~5–6 s reference rhythm — content average 3.8 s, 0
  sub-2 s content shots but nothing over 5.15 s (deliberate, needs
  Mai's call) ✗; shot-mix balance — 5 large-scale reactions + 2 MCUs
  make the draft more close-up-heavy than the reference's
  medium+full dominance ✗ (minor).
- Score: 79. Unchanged — nothing in this category moved, so the
  score does not move. The sun margin is priced under Environment,
  where it belongs.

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
  in closeups (#0 Bé Nam hand, #10 presenting hand, #9/#12 hands,
  walk hands) ✗ (light weight — open decision; static ref has
  minimal fingers, dossier has none); outline is navy, fill warm
  cream, vs the ref's near-black + pure white ✗ (trivial);
  head-ratio variation by character ✗ (deliberate lock, not scored).
- Score: 84. Unchanged — nothing in this category moved, so the
  score does not move.

### Animation — 81

Reference traits (dossier): NO walk cycles — pose holds, shifts,
slides; speed from cutting; readability over cycle complexity.
(Loop traits: contact correctness, acting beats, life signs.)

- PRESENT: walk travels (#7 +313 px red-centroid; #1 walk-across
  reads) ✓; feet plant with shadows, no visible ice-skating ✓;
  hammer contact + burst + debris ✓; lift holds (stone at chest,
  #5) ✓; shield holds ✓; pedestal placement holds (#9/#10) ✓;
  kneel clean (0 intrusions) ✓; no prop-on-face anywhere ✓;
  blinks/expression changes fire ✓; gaze alive for ALL heads ✓;
  DWELL STRUCTURE on the oval tracks (present, slightly loosened —
  §2b) ✓; THE HAPPY ARCS LEAN WITH GAZE AND HOLD — differential
  std 3.04, max lean 9.6 px, distinct arc shapes, a 12-frame visual
  hold in the dense strip ✓ (§2); head sway + mouth animation ✓.
- ABSENT: arc dwell STEP-structure is soft — the shape series
  still drifts + snaps rather than showing flat holds + snaps
  (median step 0.37, hold runs near-identical), and the R15
  quantization produced no visible change in the delivered motion
  ✗ (mild residual, unchanged in kind — R15-D1); finger-grasp
  readability (splayed fingers during grasps) ✗ (light);
  walk-cycle micro-readability (knee-bend side, arm-leg phase)
  unmeasured in detail — planting reads OK, phase not audited ✗
  (unknown, not scored as a gap).
- Score: 81. Unchanged — the quantization is measurable nowhere
  that matters (arc statistics within noise, dwell slightly
  looser, strips identical), and no item left the absent list, so
  no point is earned. The flame flicker is priced under Effects,
  where it belongs.

### Environment — 81

Reference traits (dossier): DETAILED, almost photographic 3D
backgrounds; three depth layers (blurred FG, characters, distant
city/towers/clouds/moon/sun); STRONG time-of-day palettes (deep blue
night, pink-orange sunset with a large sun); light/shadow/reflection
in the 3D background; soft flat shadow under feet.

- PRESENT: four distinct, readable locations ✓; THREE DEPTH
  LAYERS complete in kind ✓; A LARGE SUN IN OPEN SKY with a halo
  on #0 (233 px, now FULLY in frame) and #1 (146 px) — the
  dossier's large sun, in kind ✓ (§1); A PEAKED RIDGE — 43 profile
  peaks ✓; FG branches in BOTH corners ✓; skyline WITH DETAIL —
  chimneys + windows ✓; bumpy, irregular foliage silhouettes ✓;
  clouds with a flat shaded base edge ✓ (partial); crop-row banding
  ✓; sky reads with clouds and sun in frame ✓; pedestal reads as a
  pedestal ✓; furnace flame attached ✓; SELECTIVE TOD — gaps 1.23/
  1.90, midday control un-warmed, dusk dims ✓ (§3); dusk window
  glass glows pink ✓; window light pools ✓ (§3, hold); soft
  shadows ✓; no floating artifacts, no skyline leaks, no disc
  indoors ✓.
- ABSENT: photographic/detailed 3D backgrounds — walls are still
  flat painted fills with repetitive patterns ✗ (MAJOR — the
  defining reference trait); distant-layer KIND still partly
  primitive — mid-row hills are smooth domes, clouds are flat
  discs, skyline flat grey with windows, right FG branch
  beam-straight at zoom ✗ (major); STRONG tod palettes — dusk
  reads warm evening, not pink-orange sunset; no sunset shot, no
  moon shot in this script ✗ (major — Loop 02's dusk now reads
  sunset, but THIS draft has no such shot); fields still read flat
  at a glance ✗; trees still angular ✗ (minor).
- Score: 81. Unchanged — the sun margin closes a mild placement
  nit but adds no new resemblance trait; every layer is still
  painted and the palettes are still earthy where the reference
  is vivid. The Loop 02 dusk gains are real but belong to the
  other script's coverage, not to this draft's score.

### Effects — 78

Reference traits (dossier): light/shadow/reflection living in the 3D
background; photographic light play. (Loop traits: spark burst,
gating, glow integration.)

- PRESENT: contact spark burst — pulse, decay, aperiodic field ✓
  (§holds); gating holds (pulse only at contact) ✓; insert glow
  with halo + wall spill, no leg wash ✓; pedestal glow ramp ✓;
  SOFT DIRECTIONAL SHADOWS ON DELIVERED OUTDOOR FRAMES ✓ (§4,
  hold); FLAME FLICKER — 83/91 distinct signatures ✓ (§4, hold);
  furnace flame with bright core ✓; floor light pool that lands
  with the glow and releases, characters unbleached ✓; BURST
  DEBRIS — embers fly, land, glow on the floor, cool, and expire
  ✓ (§4, hold); WINDOW LIGHT POOLS — warm light with a spatial
  gradient tied to the window source ✓ (§3, hold); sun halo ✓ (§1).
- ABSENT: dimensional light play beyond one room — no
  reflections, no volumetric light, no moon; environmental
  shadow play is modest (short soft patches at feet, no long
  shadows thrown across the environment) ✗ (major); no other
  effect families (smoke, dust, water) ✗ (minor — the script
  doesn't call for them).
- Score: 78. Unchanged — every effect holds exactly as in R14 and
  none is new on this draft.

### Subtitles — 84

Reference traits (dossier): karaoke word-by-word, bold white + thick
black outline, centred lower, 1–2 words at a time. (Short-phrase
format is a DELIBERATE difference — the karaoke style itself is not
scored; execution of the approved format is.)

- PRESENT: all phrases ≤30 chars ✓; one font size on frames and in
  data (rendered bands pixel-identical to R14, IoU 1.0000 on all
  three sampled shots) ✓; boundaries exact (span errors −0.005 s,
  gaps 0.0 within cues, continuous) ✓; no overflow ✓; bold white +
  thick black outline, centred lower — matching the reference's
  text LOOK ✓; readable over every background sampled ✓; data
  byte-identical to R14 ✓.
- ABSENT: karaoke word-by-word emphasis ✗ (exempt by Mai's rule —
  noted, not scored); text density — 30-char phrases fill more of
  the lower frame than the reference's 1–2 words, so the image
  breathes less ✗ (minor, a consequence of the approved format).
- Score: 84. Unchanged — nothing in this category moved, so the
  score does not move.

### Audio — 72 (verified axes only; pronunciation UNVERIFIED)

Reference traits (dossier): single narrator (FORBIDDEN by Mai's
first-person rule — not scored); light background music; sparse SFX.

- PRESENT: sync exact — verification passed, 0 failures ✓; levels
  healthy (peak −1.5 dB, RMS −22.3 dB) ✓; both SFX present ✓;
  4 ambience beds present in the mix ✓; 3 distinct voices, 0 reuse
  ✓; end card silent after the line tail (tail RMS −68.7 dB) ✓;
  foley footsteps placed (91) ✓; voice stems byte-identical to R14
  ✓.
- ABSENT: MUSIC — no music stem on disk (script BGM: NONE, awaiting
  Mai's BGM decision); the reference has light background music
  throughout ✗ (moderate); PRONUNCIATION, naturalness, and
  mix-by-ear: UNVERIFIED — no listening was performed, and the
  voices are Meta Shortwave stand-ins, not VieNeu ✗ (a whole axis
  unmeasured — this caps the score regardless of the verified axes);
  SFX density — 91 foley placements + 4 beds is busier than the
  reference's sparse implied sounds ✗ (light — a style difference,
  unruled).
- Score: 72. Unchanged — the verified axes are identical to R14's.
  The score stays capped by the missing music and the unmeasured
  voice axis. NO voice verdict is implied anywhere in this
  scorecard.

---

## Defect status vs the previous scorecard

| Defect | R14 | R15 | Evidence |
|---|---|---|---|
| R2-C1 identical shots | HOLDS | **HOLDS** | 0 pairs MAD < 20; min 24.89 |
| R2-C2 framing mismatch | HOLDS | **HOLDS** | head sizes match R14 within ~30 px |
| R2-C3 FG splitting | HOLDS | **HOLDS** | visual: FG frames without splitting |
| R2-C4 insert claw | HOLDS | **HOLDS** | §holds: face px max 99, no heads |
| R2-C5 edge cuts | HOLDS | **HOLDS** | bun 45 px+; kneel head clear |
| R2-C6 pacing | UNCHANGED | **UNCHANGED** | same durations; needs Mai's call |
| R3-H1 beard/apron | HOLDS | **HOLDS** | visual: beard/apron read in #9/#10 |
| R2-H2 static brows | HOLDS | **HOLDS** | visual: slants + expression changes |
| R3-H5 hat dome gap | HOLDS | **HOLDS** | visual: join clean in #9/#10 |
| R2-H3 splayed fingers | UNCHANGED | **UNCHANGED** | claw hands in #0/#9/#10; open decision |
| R2-H4 ground lines | HOLDS | **HOLDS** | visual: soft shadows only |
| R2-A1 walk-in-place | HOLDS | **HOLDS** | #7 +313 px red-centroid |
| R2-A2 / R5-A2 hammer gap | HOLDS | **HOLDS** | visual: hammer + burst + debris |
| R2-A3 lift/shield | HOLDS | **HOLDS** | lift #5; shield #8/#9 |
| R2-A4 unsupported | UNCHANGED | **UNCHANGED** | not re-audited; no R15 item touched it |
| R2-V1 cave/pedestal | HOLDS | **HOLDS** | #9: stone presented; cave articulated |
| R2-V2 floating artifacts | HOLDS | **HOLDS** | visual: no sky bar / floaters / leaks |
| R2-V3 dotted seam | HOLDS | **HOLDS** | visual: clean floors |
| R2-V4 no time-of-day | PARTIAL | **PARTIAL (unchanged on Loop 01; Loop 02 dusk now reads sunset — see coverage)** | §3: gaps identical; dusk interior still warm evening |
| R2-F1 glow integration | HOLDS | **HOLDS** | halo + spill + pool + debris, no wash |
| R2-F2 SFX_002/shield | HOLDS | **HOLDS** | SFX in mix; shield intact |
| R2-U1 no ambience/music | PARTIAL | **PARTIAL** | 4 beds hold; no music stem |
| R2-S1 subtitle slack | HOLDS | **HOLDS** | §5: max 30 ch, bands pixel-identical |
| R4-L1 blink synchrony | NOT RE-AUDITED | **NOT RE-AUDITED** | blink visible in dense strip f41 |
| R4-H6 weak child brow | HOLDS | **HOLDS** | visual: slanted brows in strips |
| R4-A5 gaze lock / sway | PARTIAL (soft arc step-structure) | **PARTIAL (UNCHANGED: quantization invisible on delivered frames; #13 dwell slightly looser)** | §2: arc stats within noise, strips identical |
| R6-D1 hammer over face | HOLDS | **HOLDS** | visual: face clear; #0 audit 0 px |
| R6-D2 insert camera pan | HOLDS | **HOLDS** | insert changes glow-only |
| R6-D3 spark/contact timing | HOLDS | **HOLDS** | §holds: pulse f20–26 only |
| R6-D4 hat-brim layering | HOLDS | **HOLDS** | visual: no overlap |
| R7-D1 props over own face | HOLDS | **HOLDS** | visual + §holds clean |
| R7-D2 kneel bottom cut | HOLDS | **HOLDS** | head bottom clear |
| R7-D3 shield scale-pop | HOLDS | **HOLDS** | shield reads stable in #8/#9 |
| R7-D4 frozen spark streaks | HOLDS | **HOLDS** | §holds: burst + aperiodic, 41/41 |
| R8-D1 stone on cheek | HOLDS | **HOLDS** | §holds: 0 px, control 980–2,172 |
| R9-D1 #9 camera unmoved | HOLDS | **HOLDS** | §holds: viewpoint unchanged |
| R9-D2 env/tod changes invisible | CLOSED | **CLOSED** | §1/§3: R15 changes show where they apply |
| R9-D3 floating neck bar | HOLDS | **HOLDS** | §holds: 0.94–0.95r readings |
| R10-D1 sky dressing out of frame | HOLDS | **HOLDS** | §1: sky reads; openness identical |
| R11-D1 gaze dwell unverified in pixels | CLOSED | **CLOSED** | §2: arcs lean + holds read in strips |
| R11-D2 distant layer primitive | OPEN, narrowed | **OPEN, narrowed (Loop 02: night clouds still saucers)** | §4: ridge/fields identical; clouds still discs |
| R12-D1 FG foliage amorphous blobs | CLOSED | **CLOSED** | both FG corners keep branches |
| R12-D2 bed synthesis non-deterministic | OPEN | **OPEN** | §6: mix/bed bytes differ per render |
| R13-D1 cast shadows invisible | CLOSED | **CLOSED** | §4: shadows preserved |
| R13-D2 dusk skyline state unexercised | OPEN | **PARTIALLY CLOSED (dusk street lit — Loop 02; night huts still dark — L02-D16)** | coverage §2 + L02-D16 |
| R14-D1 #0 sun disc clipped | NEW, mild | **CLOSED** | §1: disc fully in frame, y0=19 |
| R15-D1 idle quantization invisible on delivered frames | — | **NEW, mild** | §2: arc/dwell stats + strips unchanged; #13 dwell slightly looser |
| R15-D2 blue ellipse artifact (Loop 02) | — | **NEW, mild (L02-D15)** | coverage §7: puddle-read ellipse, detached in #0 f60 |
| R15-D3 night hut windows dark (Loop 02) | — | **NEW, mild (L02-D16)** | coverage: hut windows (42,69,116) both renders |

**Severe:** none. **Medium:** none open on Loop 01 (Loop 02 majors
L02-D1/L02-D2 remain — see coverage).
**Mild:** R2-C6 (residual: rhythm), R2-H3, R2-A4, R2-V4 (partial),
R2-U1 (residual: no music), R4-A5 (residual: soft arc step-structure,
quantization invisible), R11-D2 (narrowed), R12-D2, R13-D2 (residual:
night huts), R15-D1, R15-D2, R15-D3.
**Systemic (not single defects):** environment flatness (flat 2D fills
vs photographic 3D reference — still the largest remaining gap);
weak tod strength on THIS script (selectivity fixed, but no
sunset-strength palette is exercisable here); light that does not yet
live in the environment at reference depth; gaze readability at
full-frame distance (arcs lean, step-structure soft, quantization
invisible).
**Confirmed good:** kneel contact clean (0 px); insert clean; spark
burst + aperiodicity; real per-shot viewpoints on ALL eligible shots
changing by cut; establishing shots frame a layered distant world
with a large fully-in-frame sun, a peaked ridge, a detailed skyline,
and FG branches in both corners; soft directional shadows at the feet;
a flickering flame with core, halo, and pulsing floor pool;
subtitle cap + pixel-identical bands; bun headroom; framing bands;
staging variety; walk travel; acting beats (lift/shield/pedestal);
audio sync/levels/SFX/beds; 3 distinct voices; gaze alive for all
heads with dwell on oval tracks AND arc lean + holds on the arcs;
scarf tucked; dusk window glass glows pink; window light pools with a
real gradient; burst debris lands, glows, cools, and expires; no
skyline leaks; sky openness preserved; selective TOD with a moving
cave−forge gap.

### R15 verdict paragraph

Round 15 is the round the OTHER script got better: on Loop 02, the
dusk street's windows light up warm, the sunset sky turns genuinely
pink, the brass key finally reads brass, the mail bag is a bag, and
the moon steps out from behind the characters' heads. On Loop 01,
the round is nearly invisible — the sun now sits fully inside the
opening frame, and everything else holds exactly where R14 left it.
The one Loop 01 mechanism that was supposed to read — the quantized
idle fixation — does not: the gaze arcs drift and snap exactly as
before, the dwell tracks loosened a touch, and the face strips are
indistinguishable between rounds. That is the honest strict-rubric
result: no category on this draft gained resemblance, so no score
moves. What remains is the strength of the palettes on this script,
the richness of the paint itself, light that behaves like light
across the whole environment, and a gaze hold-structure that reads
on delivered pixels rather than only in isolation probes — plus the
two Loop 02 framing-system gaps, the birds-eye billboard and the
wrong-subject close-up, which no round has touched yet.

---

## Round-16 fix list (most impactful first)

1. **Pose persistence across timeline-shot segments (L02-D8).**
   The sit beat vanishes between segments of one directive shot; the
   R16 design (carry the last POSE_HELD completion pose forward)
   exists. Verify on delivered #12→#13 frames, and make the sit
   itself read (seat, bent knees) rather than sink.
2. **Birds-eye character path (L02-D1) + ECU prop-action framing
   (L02-D2).** The two Loop 02 majors: a top-down character view,
   and close-ups that frame the scripted prop action instead of the
   subject's face. Both are framing-system gaps. New action
   primitives (key-into-lock) belong here too.
3. **Gaze/idle step-structure, frame-first (R15-D1 / R4-A5).** The
   quantization did not read on delivered frames. Instrument the
   call path with a spy before re-tuning; find what continuous
   motion still dominates the delivered pixels. Do not ship another
   amplitude tweak on isolation evidence alone.
4. **Staging/attachment system (L02-D11, L02-D7, L02-D3 worn half).**
   Foreground that occludes the subject, props that float instead of
   sitting in hands, a bag that hangs instead of being worn. Verify
   on delivered #3/#15/#1 frames.
5. **Night sky + window residuals (L02-D5, L02-D16, L02-D15).**
   Clouds beyond flat discs (haze dimmed them; shape remains),
   hut windows lit at night, the blue pavement ellipse removed or
   re-anchored.
6. **Identity dressing (L02-D12, L02-D13, L02-D9).** Kitchen
   dressing + forest without the village skyline; Bà Tư smaller
   with a bent back; Chú Sáu's straw hat.
7. **Decisions awaiting Mai (do not act unilaterally):** pacing
   toward 5–6 s (R2-C6); BGM/music stem (R2-U1); fingers (R2-H3);
   karaoke vs short-phrase subtitles (already ruled: short-phrase —
   no action).

---

## Method notes / limits

- Job identity verified by file size + frame-change fractions before
  scoring; the R14 job was measured only as a comparison, never as
  the scoring baseline. The parent agent's flat-frame hash check
  (1372/1490 differ) is cited as the parent's check, not the
  tester's own measurement; the tester's own probe0 identity run
  shows the same structure (15/17 mid-frames changed, end card
  MAD 0.0).
- The R14 probes were adapted by job-ID substitution
  (`probe0–probe9`, `probe_lo2_r15.py` in `r15_probes/`). Every
  adapted probe's R14 re-run reproduces R14's published numbers
  exactly (sun discs, TOD boxes, pool boxes, sky fractions, ridge/
  field metrics, flame series, arc series, dwell series, spark
  series), calibrating the methods. Two adapted probes crashed on
  script artifacts of the rename (probe5_holds in its subtitle
  section, after all its checks had printed; probe9_audio on a
  renamed dict key) — every fact those sections would have supplied
  is covered by probe5b_holds2, md5 comparisons, and direct file
  reads, stated here plainly.
- Sun disc: warm-bright connected component in the top-260 px band
  (R>220, G>200, R−B>20); a disc requires fill ≥0.9 and w≈h. Halo =
  ring mean luminance minus far-sky mean.
- TOD: identical boxes across rounds govern. Pool boxes are the
  tester's own R12 boxes.
- Gaze: eye-row method ONLY for the centroid/dwell series; arc
  method (probe4c) uses a ±1.0r band, the lower 2/3, and the two
  largest dark components; differential = apex_x − ends_x. The
  arc method is KNOWN FRAGILE (component switching: 19→21 frames
  lost components this round); absolute px stds are
  method-sensitive at the 1–3 px level; VISUAL STRIPS GOVERN where
  methods disagree. The dense strips in this round are fixed-crop
  12-frame sequences built by the tester
  (`linh14_dense_f30_41_R14/R15.png`), not detector output.
- Shadows: probe6 measures BETWEEN-ROUND differences; absolute
  presence on R15 frames is established by near-identity with
  R14's verified frames plus a visual read, stated plainly in §4.
- Head intrusion: stone-colour detector (140,136,128), validated by
  positive control on R8 frames (980–2,172 px, reproducing R8-D1).
- Walk travel: same red-centroid mask as R14 (+313.3 px).
- Blink coverage was NOT fully re-audited (as in R14). Brow slants
  were NOT re-measured by PCA; confirmed visually in face strips.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard. Voices are
  Meta Shortwave stand-ins, not VieNeu.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
  Probe outputs live in `round2/tester/r15_probes/` (this
  scorecard's evidence: `probe0_identity.py`, `probe1_sun.py`,
  `probe1b_sky_read.py`, `probe2_tod.py`, `probe2b_pools.py`,
  `probe3_debris.py`, `probe4_gaze.py`, `probe4b_dwell.py`,
  `probe4c_arcs.py`, `probe5_holds.py`, `probe5b_holds2.py`,
  `probe6_shadows.py`, `probe7_richness.py`, `probe8_flame.py`,
  `probe9_audio.py`, `probe_lo2_r15.py`, `s_identity.json`,
  `s_sun.json`, `s_sky_read.json`, `s_tod.json`, `s_pools.json`,
  `s_gaze.json`, `s_dwell.json`, `s_arcs.json`,
  `arc_series_R14/R15.csv`, `s_holds2.json`, `s_shadows.json`,
  `s_richness.json`, `s_flame.json`, `s_loop02_r15.json`, sky
  crops + side-by-sides, TOD/pool box crops, R15−R14 diff maps,
  1× gaze strips, dense gaze strips); the only files written are
  this scorecard, the Loop 02 coverage re-check, the probe scripts,
  and probe outputs under that directory.

Camera 79, Character 84, Animation 81, Environment 81, Effects 78, Subtitles 84, Audio 72.
