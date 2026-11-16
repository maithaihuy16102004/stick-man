# Loop Test 01 — Round 13 Scorecard (independent tester)

- Draft: job `req_2bf9db5b8327`, rendered 2026-11-15 via the standard
  flow (validate → analyze → preflight → draft). MP4: 1920×1080,
  24 fps, 62.08 s, 41,953,695 bytes. Verdict: TECHNICAL_PASS /
  CREATIVE_REVIEW_REQUIRED. Script hash `1fe762f0…` (same Loop Test 01
  script as R1–R12; Linh / Ông Ba / Bé Nam; 4 scenes). Drive draft
  `127OqiDMABxRr6U2vzlzAUajnKV0Rpi3e`.
- IDENTITY CHECK: the measured job's draft.mp4 is 41,953,695 bytes,
  distinct from R12 (`req_e07ea01471d1`, 41,548,512). Mid-frame
  change fractions vs R12: #4 0.201 (insert TOD bake), #6 0.151,
  #5 0.143, #1 0.081, #0 0.053, #3 0.052, #2 0.044, #7 0.029,
  #13 0.027, #14 0.023, #9 0.021, #11 0.020, #10/#12 0.017,
  #8/#15 0.002, end card 0.000. Frame count 1478, identical
  structure (17 shots, same durations, same per-shot frame counts).
  This is fresh R13 code, not a re-render of R12.
- Shot map (17 shots, same layout/durations as R8–R12): #0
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
  fabricated or approximated from memory. Dossier traits re-checked
  this round: three depth layers (blurred FG, characters, distant
  city/towers/clouds/moon/sun); "sunset pink–orange–purple with a
  large sun"; "light/shadow/reflection live in the 3D background;
  characters are nearly flat with only a soft flat shadow under the
  feet"; light music; sparse SFX.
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
derives FROM THE ABSENT LIST. Where a score rises vs R12, the rise is
earned by resemblance visible in frames, not by the fact that a fix
landed. Where nothing changed (Camera, Character, Subtitles, Audio),
the score does not move. An invisible mechanism earns nothing: R13's
cast shadows never reach a delivered frame (§3) and are priced at
zero.

Scale: 90+ matches the reference; 70–89 recognizably close; 50–69
partial; 30–49 weak; <30 mostly absent/broken. Whole numbers. No
category reaches 90. Mai is the final judge.

## Scores

| Category | R12 | R13 | Δ | Reading |
|---|---|---|---|---|
| Camera | 79 | **79** | 0 | unchanged; framing identical |
| Character | 84 | **84** | 0 | unchanged |
| Animation | 79 | **81** | +2 | arcs now lean + hold; step-structure soft |
| Environment | 75 | **78** | +3 | within-layer detail + stronger dusk; still painted |
| Effects | 74 | **74** | 0 | cast shadows invisible; pools hold; flicker absent |
| Subtitles | 84 | **84** | 0 | unchanged; byte-identical data, pixel-identical bands |
| Audio | 72 | **72** | 0 | unchanged; music absent, pronunciation unverified |

Nothing reaches 90. The stop-coding gate (≥90 in every category) is
not met.

---

## Round-13 claim verification (each claim checked against DELIVERED frames)

### 1. Richness within layers — VERIFIED (visible in #1/#0; right FG + hills + dusk-window state are the limits)

Read at 100% on delivered frames (no crops, no code paths), with
zoomed crops only to confirm what the full frame shows:

- #1 establishing (f38): the FG foliage LEFT corner now shows a
  dark bark BRANCH limb silhouetted against the sky inside a
  bumpy, tone-varied canopy mass — it reads as tree branches, not
  a blob (`fg_skyline_R13.png` vs R12's smooth disc). The RIGHT
  corner is improved (irregular edge, small stub) but still reads
  substantially as an amorphous dark mass — R12-D1 NARROWS to the
  right corner, it does not close. The skyline now carries
  READABLE DETAIL: chimneys (brick + grey) and windows (blue-grey
  panes, 2 per house, 2 on the tower) where R12 had bare
  silhouettes. The treeline/hedge crowns are bumpy, lobed, and
  irregular where R12 had perfect circles with crescent shading
  (clear in the #0 f42 crop). The hills are still DOMES in kind:
  the skew varies their outlines (visible in the diff map as
  outline shifts) but at full-frame distance they still read as
  overlapping smooth domes. The clouds are still flat white blobs.
- Field crop rows: PRESENT in pixels, FAINT at full frame.
  Horizontal row-band structure strengthened (row-mean luminance
  std, identical patches: right field 3.03→5.63, near-left field
  5.75→8.84). At a glance the fields still read as flat planes
  with speckle; the banding is a texture-level gain, not a
  visible relief.
- #0 MCU (f57): the same richness (bumpy crowns, skyline windows,
  hill outlines) fills the outdoor background; no intrusion.
- DUSK-LIT SKYLINE WINDOWS: UNVERIFIABLE on delivered frames.
  The loop draft has NO outdoor dusk shot (village = morning,
  house = dusk interior), so the warm-lit window state is
  exercised by no delivered frame. The delivered skyline windows
  are the day/dark panes in #1/#0. The mechanism may exist; this
  scorecard makes no claim about it (R13-D2, coverage).
- Sky openness: UNCHANGED. Independent re-measurement reproduces
  R12 exactly (sky-blue fraction 0.335, band 120 px) and R13 is
  0.330 full-width / 0.296 centre (R12: 0.335/0.294), band 120 px
  on all 11 samples. R13 neither recovered nor cost open sky; the
  sky still reads across the top centre. (`probe1b_sky_read.py`,
  `s_sky_read.json`, `sky_shot1_R12_top_R13_bottom.png`)

### 2. Stronger TOD — PARTIAL (dusk strengthened + gap widened; cave separation flat; still not pink-orange at a glance)

TOD BOXES. Method: IDENTICAL boxes, R12 vs R13, same shot/frame
indices — the tester's own R12 boxes, plus ATLAS's boxes as a
second set. My R12 readings reproduce R12's published numbers
EXACTLY (dusk_wall_mid 3.026, glass 1.758, forge wall 1.477,
cave wall 2.600), so cross-round calibration holds. ATLAS's
claimed medians also reproduce exactly on delivered frames
(wall_mid 3.048→3.45, wall_left 2.579→2.917, glass unchanged
1.685) — his probe predicted the delivered render.

| Box (tester's own) | R12 R/B | R13 R/B | Δ | R12 lum | R13 lum |
|---|---|---|---|---|---|
| Dusk wall mid #11 f50 | 3.026 | 3.431 | +0.405 | 82.7 | 85.5 |
| Dusk wall left #11 f50 | 2.523 | 2.856 | +0.333 | 66.5 | 68.5 |
| Dusk floor #11 f50 | 4.232 | 4.257 | +0.025 | 42.3 | 50.3 |
| Dusk window glass #11 f50 | 1.758 | 1.759 | +0.001 | 117.4 | 117.5 |
| Cave wall A #9 f44 | 2.600 | 2.728 | +0.128 | 44.7 | 40.7 |
| Cave floor #9 f44 | 2.074 | 2.054 | −0.020 | 36.5 | 39.4 |
| Forge wall #3 f45 (midday control) | 1.477 | 1.606 | +0.129 | 51.0 | 51.2 |
| Forge floor #3 f5 (control) | 1.399 | 1.520 | +0.121 | 52.4 | 58.7 |
| Village facade #2 f40 (morning control) | 1.368 | 1.367 | −0.001 | 95.0 | 92.6 |

Cross-tod wall gaps: cave−forge 1.123 → **1.122 (FLAT)**;
dusk−forge 1.549 → **1.825 (+0.276)**. The dusk separation
widened for the first time since R10 — but NOTE: the bake change
warmed the MIDDAY control too (forge wall +0.129, forge floor
+0.121), which is exactly why the cave gap stayed flat: cave and
forge moved together. The palette strengthening is real but not
yet selective.

AT-A-GLANCE TEST: the dusk house now reads as a warm terracotta /
rose evening interior — visibly pinker than R12's warm brown
room in the side-by-side read, with a rose rug and a pale pink
window. It reads "evening" clearly. It does NOT read the
reference's "pink–orange–purple sunset with a large sun": no
saturated pink-orange wash, no sun, muted earthy tones. R2-V4:
improved (dusk + gap), STILL PARTIAL.

WINDOW POOLS (§3 of R12): HOLD, unchanged. The rug boxes are
identical to R12 (rug_right ΔR 0.0, rug_mid ΔR +0.1); the floor
boxes brightened INCLUDING the far-left control (+14.6 R) — a
global dusk-floor bake effect, not a pool change, so the pool
gradient itself is unchanged and the far control is no longer a
clean zero for the pool claim. The pools still read; the R12
"zero far control" statement does not carry to R13 because the
floor bake moved underneath it. (`probe2b_pools.py`,
`s_pools.json`)

### 3. Cast shadows — NOT VERIFIED on delivered frames (no visible quad anywhere outdoors)

Method: R13−R12 difference maps on every outdoor shot (#0, #1,
#2 — #7 is a forge interior, not outdoor), feet-region zooms,
and a ground-band darkening scan across all #1/#0 frames.
(`diff_shot1_f38.png`, `diff_shot0_f57.png`, `diff_shot2_f43.png`,
`feet_zoom_R12/R13.png`)

- The #1 f38 diff map is EMPTY below the treeline: every R13
  change sits in the upper half (FG foliage, hill outlines,
  skyline windows, bumpy crowns, field speckle). The feet region
  changed 600/84,000 px (0.7%), and the dark ellipse left of
  Linh's feet exists IDENTICALLY in R12 — it is pre-existing
  ground content, not a new shadow. Feet zooms R12 vs R13 are
  visually identical: soft contact shadows only, no extending
  quad.
- Ground-band scan (all #1 frames, 99.9th-percentile darkening):
  max 26.3 lum — no coherent quad. #0's larger darkening sits in
  the background rows (foliage/hill changes), not on the ground.
- #0/#2 diff maps likewise show no ground quads near characters
  or objects. Element shadows are equally invisible.
- Midday: the midday TOD is the enclosed forge, so "casts
  nothing" is trivially satisfied by the archetype gate; no
  midday outdoor frame exists to test the high-sun cutoff.

The mechanism may be correct in isolation (ATLAS's unit tests
and env-only renders are not this scorecard's evidence), but on
DELIVERED frames it has no visible effect — the exact failure
mode the frame-first rule exists to catch. This is filed as
R13-D1 (mild). DOSSIER NUANCE (important for R14): the reference
gives characters "only a soft flat shadow under the feet" —
character cast shadows are NOT a reference trait, so their
absence costs nothing under the strict ruler. What the reference
HAS is light/shadow/reflection living in the 3D BACKGROUND. The
R14 target should be background light play, not character
shadows.

FLAME/TORCH FLICKER: explicitly NOT done this round, per the
brief — not scored as attempted; still absent (Effects).

### 4. Gaze arcs — VERIFIED (shear in pixels; holds read; R11-D1 CLOSED)

Method: a NEW arc-specific pixel method (probe4c_arcs.py), plus
the validated centroid/dwell methods (probe4/probe4b) and the
governing visual strips. The arc method uses per-frame head
centres from face-colour blobs (no fixed centres), a ±1.0r band
(the #14 face is turned — ±0.80r clips the right arc's outer
limb, verified by crop inspection, `arc_band_check.png`), the
lower 2/3 of the band (arcs, not brows; mouth below the band),
and the two largest dark components as the two arcs. Per arc:
differential = apex_x − ends_x. A rigid translation gives a
constant differential; a shear gives one that varies with gaze.

| #14 Linh arcs | R12 | R13 |
|---|---|---|
| Differential mean / std | −0.12 / 0.38 | +1.86 / **2.47** |
| Differential range | [−1.05, 0.48] | [−0.67, **8.19**] |
| Left / right arc std | 0.48 / 0.45 | 2.89 / 2.34 |
| Centroid std (validated method) | 3.21 | 3.59 |
| Differential snaps >3 px | 0 | 9 |

- The R12 control is decisive: under IDENTICAL staging, R12's
  differential is flat (std 0.38, max 0.48) — symmetric arcs
  translating rigidly. R13's varies 6.5× more, to 8.19 px,
  matching the claimed ~8.5 px shear. The lean is gaze-varying,
  not a constant offset: the series runs ~0 (f0–26), jumps to
  8.2, holds 2.2–4.3 (f28–38), spikes 6–7, quiets, then holds
  6.5–6.8 for 5 frames (f77–81). (`arc_series_R12/R13.csv`,
  `s_arcs.json`)
- VISUAL STRIPS GOVERN: the 1× strip shows R12's five cells with
  IDENTICAL symmetric ∩ arcs, while R13's five cells show
  DISTINCT shapes — symmetric, right-leaning, low/flat, tall
  pointed, strongly right-leaning. The dense strip (f30–41)
  shows the leaned shape holding near-constant across f30–39
  with a blink at f40–41: a fixation READS. (`linh14_1x_R12/
  R13.png`, `linh14_dense_R13.png`)
- DWELL, stated honestly: the arc SHAPE series shows holds
  (6-frame flat stretch f28–33, 5-frame hold f77–81, 10-frame
  visual hold f30–39) punctuated by snaps (9 >3 px). The
  centroid TRANSLATION method still shows no hold structure
  (longest run 4, zero ≥5-frame runs, median step 0.98) — but
  that method measures translation, and the arcs' signal is now
  shape; the aligned-band method is likewise flat (low-run 5,
  as in R12). The step structure in the shape series is SOFTER
  than the ovals' (drift + snaps rather than flat holds +
  snaps) — a mild residual, noted under R4-A5, not a defect.
- Oval-track dwell HOLDS, exactly reproduced: #13 longest run
  12, 4 runs ≥5, 8 snaps; #9 pick2 identical to R12 on every
  statistic. (`s_dwell.json`)
- OBSERVATION (explained, not a defect): two non-Linh centroid
  stds moved — Ông Ba #9 5.95→3.54, Bé Nam #13 6.68→5.02 —
  while every oval track reproduced EXACTLY. The moved tracks
  are the arc-bearing ones; the cause is the new arc polyline
  rasterization + shear changing the dark-mass distribution,
  not a gaze regression. All five Linh tracks are flat-to-up
  (#14 3.21→3.59).

R11-D1: CLOSED. The arcs are no longer the unreadable case:
they lean with gaze, vary up to 8.2 px, and fixations read in
the strips. R4-A5: residual narrowed to the soft step-structure.

### 5. Subtitles — VERIFIED (data byte-identical; rendered bands pixel-identical)

`subtitles.json` BYTE-IDENTICAL to R12's (md5 match): 7 cues,
28 phrases, max **30 chars**, min window 0.294 s. Rendered
caption bands: near-white mask IoU vs R12 is 0.9999–1.0000 on
#1/#8/#13 (the 2 px difference on #1 is a background threshold
pixel). `mp4_verification`: passed, 0 failures. R2-S1: HOLDS
FIXED.

### 6. Audio — VERIFIED on sync/levels/SFX ONLY; pronunciation UNVERIFIED

Voice stems BYTE-IDENTICAL to R12's (`dialogue.wav`,
`narration.wav`, `footsteps.wav` — md5 match). Mix levels
identical: peak **−1.5 dB**, RMS **−22.3 dB**; end-card tail
−75.6 dB (R12: −69.8 — still silent). `mp4_verification`
passed, 0 failures. 3 distinct voices (Meta Shortwave stand-ins,
NOT VieNeu). NO music stem exists (script BGM: NONE, awaiting
Mai's decision). NO LISTENING was performed: pronunciation,
naturalness, and mix-by-ear are UNVERIFIED, and no voice verdict
is implied anywhere in this scorecard.

R12-D2 STILL OPEN: `mix.wav`, `foley.wav`, `ambience.wav`, and
5 of 6 synth beds differ at the sample level (mix max diff 0.53
FS) while voices, lengths, and levels are identical; only the
drip bed matched — exactly the R12 pattern. The "audio
identical" hold is PARTIAL in the byte sense and FULL in every
audible-verified axis. R2-U1: PARTIAL (beds hold; no music).

---

## R12 holds re-check

- **#9 viewpoint flip (R9-D1): HOLDS.** Visual read: angled
  viewpoint, dark side wall, stepped slabs, pedestal with stone,
  Bé Nam smaller/farther. Change fraction vs R12 only 0.021
  (TOD bake + gaze); the camera is unchanged from the flipped
  view. All 13 eligible shots keep real per-shot viewpoints.
- **Scarf fit (R9-D3): HOLDS, identical numbers.** Yellow-mask
  bbox vs head disc: 0.95r wide, gap +5 px — exactly R12's
  readings.
- **R8-D1 head clearance (#0): HOLDS, clean.** Stone-colour
  detector, all 115 frames: max **0 px**. Positive control on
  R8's own #0 frames reads **980–2,172 px**, reproducing R8-D1.
- **Insert claw (#4): HOLDS.** All 24 frames: face-colour px max
  131 (speckle, no heads; R12: 133).
- **Spark burst + aperiodicity (#3): HOLDS, identical.** Warm-bright
  mask, f0–40: ambient max 99 px, pulse peaking f23 at 1,756 px,
  41/41 distinct signatures — exactly R12's numbers.
- **Burst debris (#3): HOLDS (series within 8 px).** Warm-mask
  series over all 91 frames matches R12 to ≤8 px at f35–55
  (mask-edge pixels moved by the TOD bake) and exactly
  elsewhere (f60: 60). Lands, persists, cools, expires.
- **F9 fixed-within-shot cameras: HOLDS.** Wall MAD exactly 0.0
  across #11, #9 side wall, and #3 forge wall patches.
- **Bun headroom (#3): HOLDS.** Bun top y45–59 in all 91 frames,
  identical to R12.
- **Framing bands: HOLD, identical.** Head widths on mid-frames
  match R12 exactly on all 8 sampled shots (#1: 106/141 px, #5:
  120/154 px, #9: 193/275/323 px, #14: 192/274/322 px, …).
- **Staging variety: HOLDS.** 0/120 mid-frame pairs below MAD 20
  (min 25.32; R12: 24.98).
- **Walk travel: HOLDS.** #7 red-centroid travel +320 px f0→end
  (R12: +316 px, same mask; the +4 px is the TOD bake shifting
  the mask edge, not a staging change).
- **Acting beats: HOLD (visual).** Lift #5 f38 (stone at chest),
  shield #8/#9 (disc at Ông Ba's chest), pedestal #9/#10 (stone
  presented), hammer contact #3 + burst + debris, kneel #0 clean.
  Blink coverage was NOT fully re-audited (as in R12); a blink
  is visible in the dense gaze strip (f40–41) and life signs
  confirmed visually.
- **Floor light pool: HOLDS.** Pool rug values identical to R12
  (§2); the debris series shows the pool window (f45–60) still
  behaves.

---

## Per-category evidence (present vs absent, score from the absent list)

### Camera — 79

Reference traits (dossier): hard cuts; static shots; mostly medium +
full; face close-ups for expression; object inserts with no character;
~5–6 s shots; (from @giaothucngay30 study) fixed-camera-by-cut.

- PRESENT: hard cuts throughout ✓; camera fixed within every shot
  (wall MAD 0.0) ✓; REAL per-shot viewpoints on ALL 13 eligible
  shots, changing by cut ✓; framing at labelled scales, identical
  head widths to R12 ✓; OTS #8 reads ✓; object insert frozen with
  no character ✓; end card correct ✓; no identical staging (0/120
  pairs MAD < 20) ✓; establishing shots frame the distant world
  ✓ (§1).
- ABSENT: the ~5–6 s reference rhythm — content average 3.8 s, 0
  sub-2 s content shots but nothing over 5.15 s (deliberate, needs
  Mai's call) ✗; shot-mix balance — 5 large-scale reactions + 2 MCUs
  make the draft more close-up-heavy than the reference's
  medium+full dominance ✗ (minor).
- Score: 79. Unchanged — nothing in this category moved (cameras
  and framing are pixel-identical to R12), so the score does not
  move. The richness gain is priced under Environment, where it
  belongs.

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
- Score: 84. Unchanged — nothing in this category moved (the arc
  shear is a gaze/animation change, priced under Animation), so
  the score does not move.

### Animation — 81

Reference traits (dossier): NO walk cycles — pose holds, shifts,
slides; speed from cutting; readability over cycle complexity.
(Loop traits: contact correctness, acting beats, life signs.)

- PRESENT: walk travels (#7 +320 px red-centroid; #1 walk-across
  reads) ✓; feet plant with shadows, no visible ice-skating ✓;
  hammer contact + burst + debris ✓; lift holds (stone at chest,
  #5 f38) ✓; shield holds ✓; pedestal placement holds (#9/#10) ✓;
  kneel clean (0 intrusions) ✓; no prop-on-face anywhere ✓;
  blinks/expression changes fire ✓; gaze alive for ALL heads ✓;
  DWELL STRUCTURE DEMONSTRATED IN PIXELS on the oval tracks
  (exact R12 reproduction) ✓; THE HAPPY ARCS NOW LEAN WITH GAZE
  AND HOLD — differential std 0.38→2.47, max lean 8.2 px,
  distinct arc shapes across the 1× strip, a 10-frame visual hold
  in the dense strip ✓ (§4, new); head sway + mouth animation ✓.
- ABSENT: arc dwell STEP-structure is soft — the shape series
  drifts + snaps rather than showing the ovals' flat holds +
  snaps, and the translation centroid still shows no holds ✗
  (mild residual, narrowed); finger-grasp readability (splayed
  fingers during grasps) ✗ (light); walk-cycle micro-readability
  (knee-bend side, arm-leg phase) unmeasured in detail — planting
  reads OK, phase not audited ✗ (unknown, not scored as a gap).
- Score: 81. The +2 prices the arcs now reading: the
  protagonist's most common expression shows gaze direction and
  fixations where R12 showed only rigid symmetric arcs. The soft
  step-structure holds back more.

### Environment — 78

Reference traits (dossier): DETAILED, almost photographic 3D
backgrounds; three depth layers (blurred FG, characters, distant
city/towers/clouds/moon/sun); STRONG time-of-day palettes (deep blue
night, pink-orange sunset with a large sun); light/shadow/reflection
in the 3D background; soft flat shadow under feet.

- PRESENT: four distinct, readable locations ✓; THREE DEPTH
  LAYERS complete in kind ✓; FG foliage now branch + bumpy
  canopy on the left corner ✓ (§1, new); skyline WITH DETAIL —
  chimneys + windows on houses and tower ✓ (§1, new); bumpy,
  irregular foliage silhouettes (treeline, hedges) ✓ (§1, new);
  crop-row banding in the fields (pixels) ✓ (§1, new, faint);
  sky still reads with clouds in frame, openness unchanged ✓
  (§1); pedestal reads as a pedestal ✓; furnace flame attached
  ✓; surface richness reads at full frame ✓; tod ORDERING correct
  with the dusk gap widened (1.55→1.83) and dusk walls visibly
  pinker — a warm terracotta evening interior ✓ (§2); dusk
  window glass glows pink ✓; window light pools ✓ (§2, hold);
  soft shadows ✓; no floating artifacts, no skyline leaks ✓.
- ABSENT: photographic/detailed 3D backgrounds — walls are still
  flat painted fills with repetitive patterns ✗ (MAJOR — the
  defining reference trait); distant-layer KIND still primitive
  — hills are domes (skew subtle), clouds flat blobs, skyline
  flat grey with windows (better, still flat), right FG corner
  still blob-like ✗ (major, narrowed: detail now exists within
  the layers); STRONG tod palettes — dusk reads warm evening,
  not pink-orange sunset; no sun/moon; cave−forge separation
  flat ✗ (major, dusk improved, palette still short); fields
  still read flat at a glance ✗; trees still angular ✗ (minor).
- Score: 78. The +3 prices the visible within-layer detail
  (skyline windows/chimneys, FG branch, bumpy crowns) plus the
  genuinely stronger dusk — resemblance a viewer can see in the
  frames. Every layer is still painted and primitive in kind,
  and the reference's defining trait, rich photographic
  backgrounds with strong palettes and a sun, is still absent.

### Effects — 74

Reference traits (dossier): light/shadow/reflection living in the 3D
background; photographic light play. (Loop traits: spark burst,
gating, glow integration.)

- PRESENT: contact spark burst — pulse, decay, aperiodic field ✓
  (§holds); gating holds (pulse only at contact) ✓; insert glow
  with halo + wall spill, no leg wash ✓; pedestal glow ramp ✓;
  furnace flame with bright core ✓; floor light pool that lands
  with the glow and releases, characters unbleached ✓; BURST
  DEBRIS — embers fly, land, glow on the floor, cool, and expire
  ✓ (§holds); WINDOW LIGHT POOLS — warm light with a spatial
  gradient tied to the window source ✓ (§2, hold).
- ABSENT: cast shadows — claimed this round, INVISIBLE on all
  delivered outdoor frames (no quad near any feet or object) ✗
  (no resemblance earned; dossier nuance: character cast shadows
  are not a reference trait anyway — the missing piece is
  BACKGROUND shadow/light play); dimensional light play beyond
  one room — no reflections, no volumetric light, no sun/moon,
  no shadow play in the environment ✗ (major, unchanged);
  flame/torch flicker ✗ (deferred, still absent); no other effect
  families (smoke, dust, water) ✗ (minor — the script doesn't
  call for them).
- Score: 74. Unchanged — nothing new reaches the delivered
  frames. The strict ruler prices visible light, and the only
  visible light structures are the R12 ones, unchanged.

### Subtitles — 84

Reference traits (dossier): karaoke word-by-word, bold white + thick
black outline, centred lower, 1–2 words at a time. (Short-phrase
format is a DELIBERATE difference — the karaoke style itself is not
scored; execution of the approved format is.)

- PRESENT: all phrases ≤30 chars ✓; one font size on frames and in
  data (rendered bands pixel-identical to R12, IoU 0.9999–1.0000)
  ✓; boundaries exact (span errors −0.005 s, gaps 0.0 within cues,
  continuous) ✓; no overflow ✓; bold white + thick black outline,
  centred lower — matching the reference's text LOOK ✓; readable
  over every background sampled ✓; data byte-identical to R12 ✓.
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

- PRESENT: sync exact — verification passed, 0 failures ✓; levels
  healthy (peak −1.5 dB, RMS −22.3 dB) ✓; both SFX present ✓;
  4 ambience beds present in the mix ✓; 3 distinct voices, 0 reuse
  ✓; end card silent after the line tail (tail RMS −75.6 dB) ✓;
  foley footsteps placed (91) ✓; voice stems byte-identical to R12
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
- Score: 72. Unchanged — the verified axes are identical to R12's.
  The score stays capped by the missing music and the unmeasured
  voice axis. NO voice verdict is implied anywhere in this
  scorecard.

---

## Defect status vs the previous scorecard

| Defect | R12 | R13 | Evidence |
|---|---|---|---|
| R2-C1 identical shots | HOLDS | **HOLDS** | 0/120 pairs MAD < 20; min 25.32 |
| R2-C2 framing mismatch | HOLDS | **HOLDS** | head widths identical to R12 on all 8 sampled shots |
| R2-C3 FG splitting | HOLDS | **HOLDS** | visual: FG frames without splitting; foliage only in wide shots |
| R2-C4 insert claw | HOLDS | **HOLDS** | §holds: no hand in 24 frames |
| R2-C5 edge cuts | HOLDS | **HOLDS** | bun 45 px+; kneel head clear |
| R2-C6 pacing | UNCHANGED | **UNCHANGED** | same durations; content avg ~3.8 s vs ref ~5–6 s; needs Mai's call |
| R3-H1 beard/apron | HOLDS | **HOLDS** | visual: beard/apron read in #9/#10 |
| R2-H2 static brows | HOLDS | **HOLDS** | visual: slants + expression changes in face strips |
| R3-H5 hat dome gap | HOLDS | **HOLDS** | visual: join clean in #9/#10 |
| R2-H3 splayed fingers | UNCHANGED | **UNCHANGED** | claw hands in #0/#9/#10; open decision |
| R2-H4 ground lines | HOLDS | **HOLDS** | visual: soft shadows only, all locations |
| R2-A1 walk-in-place | HOLDS | **HOLDS** | #7 +320 px red-centroid; #1 walk reads |
| R2-A2 / R5-A2 hammer gap | HOLDS | **HOLDS** | visual: hammer at workpiece + burst + debris |
| R2-A3 lift/shield | HOLDS | **HOLDS** | lift #5 f38; shield #8/#9 |
| R2-A4 unsupported | UNCHANGED | **UNCHANGED** | not re-audited; no R13 item touched it |
| R2-V1 cave/pedestal | HOLDS | **HOLDS** | #9: stone presented; cave articulated |
| R2-V2 floating artifacts | HOLDS | **HOLDS** | visual: no sky bar / floaters / skyline leaks |
| R2-V3 dotted seam | HOLDS | **HOLDS** | visual: clean floors |
| R2-V4 no time-of-day | PARTIAL | **PARTIAL (dusk + gap improved; cave flat; still not reference-strength)** | §2: gaps 1.12/1.83; dusk reads warm evening, not pink-orange sunset |
| R2-F1 glow integration | HOLDS | **HOLDS** | halo + spill + pool + debris, no wash |
| R2-F2 SFX_002/shield | HOLDS | **HOLDS** | SFX in mix; shield intact |
| R2-U1 no ambience/music | PARTIAL | **PARTIAL** | 4 beds hold; no music stem |
| R2-S1 subtitle slack | HOLDS | **HOLDS** | §5: max 30 ch, boundaries exact, bands pixel-identical |
| R4-L1 blink synchrony | NOT RE-AUDITED | **NOT RE-AUDITED** | blink visible in dense strip; full count not repeated |
| R4-H6 weak child brow | HOLDS | **HOLDS** | visual: slanted brows in strips |
| R4-A5 gaze lock / sway | PARTIAL (residual narrowed to arcs) | **PARTIAL (residual narrowed to soft arc step-structure)** | §4: arcs lean + hold; shape series drifts + snaps, not flat holds + snaps |
| R6-D1 hammer over face | HOLDS | **HOLDS** | visual: face clear; #0 audit 0 px |
| R6-D2 insert camera pan | HOLDS | **HOLDS** | insert changes glow-only |
| R6-D3 spark/contact timing | HOLDS | **HOLDS** | §holds: pulse f20–26 only |
| R6-D4 hat-brim layering | HOLDS | **HOLDS** | visual: no overlap |
| R7-D1 props over own face | HOLDS | **HOLDS** | visual + §holds clean |
| R7-D2 kneel bottom cut | HOLDS | **HOLDS** | head bottom clear |
| R7-D3 shield scale-pop | HOLDS | **HOLDS** | shield reads stable in #8/#9 |
| R7-D4 frozen spark streaks | HOLDS | **HOLDS** | §holds: burst + aperiodic, 41/41 distinct |
| R8-D1 stone on cheek | HOLDS | **HOLDS** | §holds: 0 px, control 980–2,172 |
| R9-D1 #9 camera unmoved | HOLDS | **HOLDS** | §holds: viewpoint unchanged from R10 flip |
| R9-D2 env/tod changes invisible | CLOSED | **CLOSED** | §1–2: R13 changes show on delivered frames (except shadows, R13-D1) |
| R9-D3 floating neck bar | HOLDS | **HOLDS** | §holds: identical 0.95r readings |
| R10-D1 sky dressing out of frame | HOLDS | **HOLDS** | §1: sky reads; openness unchanged (0.330 vs 0.335) |
| R11-D1 gaze dwell unverified in pixels | OPEN, narrowed to arcs | **CLOSED** | §4: arcs lean (std 0.38→2.47, max 8.2 px) + holds read in strips |
| R11-D2 distant layer primitive | OPEN, narrowed | **OPEN, narrowed further** | §1: detail now exists within layers (windows, branch, bumpy crowns); kind still primitive (domes, blob clouds, flat skyline) |
| R12-D1 FG foliage amorphous blobs | NEW, mild | **OPEN, narrowed to right corner** | §1: left reads branch + canopy; right still substantially a dark blob |
| R12-D2 bed synthesis non-deterministic | NEW, mild (pipeline) | **OPEN** | §6: mix/bed bytes differ per render; voices/levels identical |
| R13-D1 cast shadows invisible on delivered frames | — | **NEW, mild** | §3: no quad on any outdoor delivered frame; mechanism unproven in pixels |
| R13-D2 dusk skyline state unexercised | — | **NEW, mild (coverage)** | §1: no outdoor dusk shot in the loop draft; warm-lit windows unverifiable |

**Severe:** none. **Medium:** none open.
**Mild:** R2-C6 (residual: rhythm), R2-H3, R2-A4, R2-V4 (partial,
dusk improved, palette still short, cave flat), R2-U1 (residual: no
music), R4-A5 (residual: soft arc step-structure), R11-D2 (narrowed),
R12-D1 (narrowed to right corner), R12-D2, R13-D1, R13-D2.
**Systemic (not single defects):** environment flatness (flat 2D fills
vs photographic 3D reference — still the largest remaining gap,
though detail now exists within the layers); weak tod strength
(dusk gap widened, cave flat, no sun); light that does not live in
the environment (pools in one room, no reflections/volumetrics/
background shadow play; the cast-shadow mechanism never reached a
delivered frame); gaze readability at full-frame distance (arcs now
lean and hold, step-structure soft).
**Confirmed good:** kneel contact clean (0 px); insert clean; spark
burst + aperiodicity; real per-shot viewpoints on ALL eligible shots
changing by cut; establishing shots frame a layered distant world
with detailed skyline + FG branch foliage; subtitle cap + pixel-
identical bands; bun headroom; framing bands; staging variety; walk
travel; acting beats (lift/shield/pedestal); audio sync/levels/SFX/
beds; 3 distinct voices; gaze alive for all heads with dwell
demonstrated on oval tracks AND arc lean + holds on the arcs; scarf
tucked; dusk window glass glows pink; window light pools with a real
gradient; burst debris lands, glows, cools, and expires; no skyline
leaks in any interior; sky openness unchanged.

### R13 verdict paragraph

Round 13 is the round the world gains detail and the eyes gain
direction: the skyline has windows and chimneys now, the foreground
branch reaches into the frame, the foliage has lumps instead of
circles, the dusk room blushes terracotta, and Linh's happy arcs
finally lean toward what she is looking at and hold there — the
defect that survived two rounds is closed in the pixels. What did
not land is the light: the cast shadows exist in code and in
isolated renders but leave no trace on any delivered frame, and
the dusk, though warmer, still whispers where the reference shouts
pink-orange under a large sun. Measured strictly against the
reference, the camera, the characters, and the acting are
recognizably close, the world has detail inside all three of its
layers — but every layer is still painted, the palettes are still
earthy where the reference is vivid, and light still does not live
in the environment. What remains is the richness of the paint
itself, the strength of the palettes, and light that behaves like
light in the background.

---

## Round-14 fix list (most impactful first)

1. **Dimensional light in the BACKGROUND (systemic Effects /
   Environment; R13-D1).** Per the dossier, light/shadow/
   reflection live in the 3D background while characters carry
   only soft flat shadows — do NOT chase character cast shadows.
   The target is background light play: a sun/moon in the sky,
   volumetric light, reflections, shadow play falling across the
   environment. And frame-first: the R13 shadow mechanism never
   reached a delivered frame, so verify on DELIVERED pixels
   (#1/#0/#2), not on isolated renders.
2. **Stronger time-of-day toward reference-strength palettes
   (R2-V4).** Dusk must read pink–orange–purple with a large sun,
   night deep blue, AT A GLANCE. The R13 bake warmed the midday
   control too, which kept cave−forge flat — separation must
   widen SELECTIVELY. Verify by identical boxes AND by full-frame
   reads against the dossier's palette words.
3. **Richness within layers, continued (R11-D2, R12-D1
   narrowed).** Hills beyond domes, clouds beyond flat blobs,
   the right FG corner reading as branches, fields with relief
   that reads at a glance. The skyline treatment (windows,
   chimneys) proves the approach — extend it to the other
   layers.
4. **Flame/torch flicker (deferred from R13).** Needs a per-frame
   background pass; verify on delivered frames, not on mechanism
   tests.
5. **Gaze arcs step-structure (R4-A5 residual).** Flat holds +
   snaps in the arc shape series, not drift + snaps. Verify on
   delivered #14 pixels with the arc apex-vs-ends method
   (probe4c_arcs.py).
6. **Coverage (R13-D2):** a future loop script with an outdoor
   dusk shot would exercise the skyline's warm-lit window state;
   without one it stays unverified.
7. **Decisions awaiting Mai (do not act unilaterally):** pacing
   toward 5–6 s (R2-C6); BGM/music stem (R2-U1); fingers (R2-H3);
   karaoke vs short-phrase subtitles (already ruled: short-phrase —
   no action).

---

## Method notes / limits

- Job identity verified by file size + frame-change fractions before
  scoring; the R12 job was measured only as a comparison, never as
  the scoring baseline.
- Sky band: 20 px row blocks from the top, mean B > R + 15; sky
  fraction B > R+15 & B > 120 in the top 260 px. All 11 samples
  agree (band 120 px both rounds). The R12 re-run reproduces R12's
  published numbers exactly, calibrating the method.
- TOD: identical boxes across rounds govern; cameras unchanged on
  #3/#9/#11 between R12 and R13, so no camera-change caveat applies
  this round. Two box sets were measured (the tester's own R12
  boxes and ATLAS's boxes); both reproduce their R12 values
  exactly. The pool boxes are the tester's own R12 boxes; the
  far-left floor control moved in R13 due to the floor bake, so
  the R12 "zero far control" statement does not carry forward —
  stated plainly in §2.
- Cast shadows: R13−R12 difference maps (threshold mean-abs-diff
  > 15) on all outdoor shots, feet zooms, and a ground-band
  darkening scan across all #1/#0 frames. A 0.30-alpha quad over
  ~120-lum ground would darken ~36 lum coherently; the scan's
  99.9th percentile is 26.3 lum with no coherent patch. The
  verdict is "not visible on delivered frames", not "code is
  wrong".
- Gaze: eye-row method ONLY for the centroid/dwell series (band
  ±0.80r / [−0.25r, +0.20r], dark sum<250, per-frame fill-centroid
  head centres, ring-validated). The R12 re-run reproduces R12's
  published stds exactly, calibrating the method. The NEW arc
  method (probe4c_arcs.py) uses a ±1.0r band (the turned #14 face
  clips the right arc at ±0.80r — verified by crop inspection),
  the lower 2/3 of the band, and the two largest dark components
  as the arcs; differential = apex_x − ends_x. Its R12 control
  (flat, std 0.38) under identical staging is what makes the R13
  variation (std 2.47) meaningful. 18–19 frames per round have
  <2 arc components (identical frames in both rounds — staging /
  expression, not the shear) and are excluded from the series.
  Absolute px stds are method-sensitive at the 1–3 px level;
  visual strips govern where methods disagree.
- Head intrusion: stone-colour detector (140,136,128), validated by
  positive control on R8 frames (980–2,172 px, reproducing R8-D1).
- Insert: face-px count only (131 max, speckle); the loose navy
  mask was not used (known to catch brightened background).
- Walk travel: same red-centroid mask as R12 (+320 px vs +316 px —
  the +4 px is a mask-edge effect of the TOD bake, not staging).
- Blink coverage was NOT fully re-audited (as in R12). Brow slants
  were NOT re-measured by PCA; confirmed visually in face strips.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard. Voices are
  Meta Shortwave stand-ins, not VieNeu.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
  Probe outputs live in `round2/tester/r13_probes/` (this
  scorecard's evidence: `probe1b_sky_read.py`, `probe2_tod.py`,
  `probe2b_pools.py`, `probe3_debris.py`, `probe4_gaze.py`,
  `probe4b_dwell.py`, `probe4c_arcs.py` (new: apex-vs-ends),
  `probe5_holds.py`, `probe5b_holds2.py`, `s_sky_read.json`,
  `s_tod.json`, `s_pools.json`, `s_debris.json`, `s_gaze.json`,
  `s_dwell.json`, `s_arcs.json`, `arc_series_R12/R13.csv`,
  `s_holds2.json`, TOD/pool box crops, debris crops, 1× gaze
  strips, dense gaze strips, sky side-by-side, R13−R12 diff maps,
  feet zooms, FG/skyline zooms, `arc_band_check.png`); the only
  files written are this scorecard, the probe scripts, and probe
  outputs under that directory.

Camera 79, Character 84, Animation 81, Environment 78, Effects 74, Subtitles 84, Audio 72.
