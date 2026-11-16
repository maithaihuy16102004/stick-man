# Loop Test 01 — Round 14 Scorecard (independent tester)

- Draft: job `req_b1e612da5b7c`, rendered 2026-11-15 via the standard
  flow (validate → analyze → preflight → draft). MP4: 1920×1080,
  24 fps, 62.08 s, 48,320,603 bytes. Verdict: TECHNICAL_PASS /
  CREATIVE_REVIEW_REQUIRED. Script hash `1fe762f0…` (same Loop Test 01
  script as R1–R13; Linh / Ông Ba / Bé Nam; 4 scenes). Drive draft
  `1SH9SeJuOIhV3t3ZjanPQy-SFtvJXQ34f`.
- IDENTITY CHECK: the measured job's draft.mp4 is 48,320,603 bytes,
  distinct from R13 (`req_2bf9db5b8327`, 41,953,695). Mid-frame
  change fractions vs R13: #4 0.151 (insert TOD bake), #6 0.107,
  #5 0.102, #1 0.067, #0 0.055, #3 0.046, #2 0.029, #13 0.014,
  #14 0.012, #7/#10/#11 0.010, #12 0.008, #9 0.007, #8 0.002,
  #15 0.000 (mean abs diff 4.13 — widespread sub-threshold dusk
  bake), end card 0.000 (MAD exactly 0.0 on all 72 frames).
  Frame count 1478, identical structure (17 shots, same durations,
  same per-shot frame counts). This is fresh R14 code, not a
  re-render of R13.
- Shot map (17 shots, same layout/durations as R8–R13): #0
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
  and NO outdoor midday shot in this script.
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
derives FROM THE ABSENT LIST. Where a score rises vs R13, the rise is
earned by resemblance visible in frames, not by the fact that a fix
landed. Where nothing changed (Camera, Character, Subtitles, Audio),
the score does not move. An invisible mechanism earns nothing.

Scale: 90+ matches the reference; 70–89 recognizably close; 50–69
partial; 30–49 weak; <30 mostly absent/broken. Whole numbers. No
category reaches 90. Mai is the final judge.

## Scores

| Category | R13 | R14 | Δ | Reading |
|---|---|---|---|---|
| Camera | 79 | **79** | 0 | unchanged; viewpoints/framing identical |
| Character | 84 | **84** | 0 | unchanged |
| Animation | 81 | **81** | 0 | stronger arc lean, step-structure unchanged |
| Environment | 78 | **81** | +3 | sun in open sky, peaked ridge, both FG branches, selective TOD |
| Effects | 74 | **78** | +4 | shadows visible on delivered frames; flame flickers |
| Subtitles | 84 | **84** | 0 | unchanged; byte-identical data, pixel-identical bands |
| Audio | 72 | **72** | 0 | unchanged; music absent, pronunciation unverified |

Nothing reaches 90. The stop-coding gate (≥90 in every category) is
not met.

---

## Round-14 claim verification (each claim checked against DELIVERED frames)

### 1. Selective TOD — VERIFIED (selectivity + dusk dimming confirmed in identical boxes; palette still short of pink-orange)

TOD BOXES. Method: IDENTICAL boxes, R14 vs R13 — the tester's own
R12/R13 boxes. The R13 re-run reproduces R13's published numbers
EXACTLY (dusk_wall_mid 3.431, forge wall 1.606, cave wall 2.728),
so cross-round calibration holds.

| Box (tester's own) | R13 R/B | R14 R/B | Δ | R13 lum | R14 lum |
|---|---|---|---|---|---|
| Dusk wall mid #11 f50 | 3.431 | 3.374 | −0.057 | 85.5 | 80.4 |
| Dusk wall left #11 f50 | 2.856 | 2.814 | −0.042 | 68.5 | 64.5 |
| Dusk floor #11 f50 | 4.257 | 4.755 | +0.498 | 50.3 | 41.4 |
| Dusk window glass #11 f50 | 1.759 | 1.758 | −0.001 | 117.5 | 117.4 |
| Forge wall #3 f45 (midday control) | 1.606 | 1.477 | −0.129 | 51.2 | 50.7 |
| Forge floor #3 f5 (control) | 1.520 | 1.445 | −0.075 | 58.7 | 58.4 |
| Cave wall A #9 f44 | 2.728 | 2.709 | −0.019 | 40.7 | 44.3 |
| Cave floor #9 f44 | 2.054 | 2.313 | +0.259 | 39.4 | 44.7 |
| Village facade #2 f40 (morning control) | 1.367 | 1.366 | −0.001 | 92.6 | 91.1 |

- SELECTIVITY CONFIRMED: the forge midday control returns EXACTLY
  to its R12 value (1.477) — the R13 bake's +0.129 warming of the
  midday control is gone — while the cave wall holds (2.709 vs
  2.728) and the morning control is untouched (−0.001). The bake
  no longer warms every hour alike.
- THE CAVE–FORGE GAP MOVES: 1.122 → **1.232 (+0.110)**. Flat for
  two rounds, it now widens, driven by the control returning
  rather than by the cave moving. Dusk−forge gap 1.825 → 1.897
  (+0.072), also via the control.
- DUSK DIMS: dusk wall mid −5.1 lum, wall left −4.0, floor −8.9.
  The dusk interior is darker in R14. The dusk WALLS cooled very
  slightly in R/B (−0.057/−0.042) while the floor reddened
  (+0.498) — the sky-blend removal took a little pink out of the
  walls even as the room darkened.
- WINDOW POOLS (§2 of R13): HOLD. The rug boxes are identical to
  R13 (rug_right ΔR 0.0, rug_mid ΔR −0.1); the floor boxes
  darkened (far-left −14.6 R, right −19.4 R) from the dusk dim,
  which INCREASES the pool-to-floor contrast. The pool gradient
  itself is unchanged. (`probe2b_pools.py`, `s_pools.json`)
- OUTDOOR BLEND: the village facade (the only outdoor TOD box)
  is unchanged (−0.001 R/B, −1.5 lum) — the morning outdoor
  surfaces show no spurious shift. No outdoor dusk/midday frame
  exists to test the outdoor blend at other hours.
- AT-A-GLANCE TEST: the dusk house still reads as a warm
  terracotta/brown evening interior — darker than R13, with a
  rose rug and a pale pink window, and a purple-blue strip above
  the wall. It reads "evening" clearly. It does NOT read the
  reference's "pink–orange–purple sunset with a large sun": no
  saturated pink-orange wash, no sun (interior), muted earthy
  tones. R2-V4: improved (selectivity + dimming + gap), STILL
  PARTIAL on palette strength.

### 2. Sun/moon disc — VERIFIED (large disc + halo in open sky on #0/#1; none indoors; #2 has no sky)

Method: warm-bright component detection in the top-260 px sky
band (sky is blue, B>R; the disc is pale cream, R−B>20), plus
full-frame visual reads. (`probe1_sun.py`, `s_sun.json`,
`sky_#0/#1_R13/R14.png`, `sky_sbs_#0/#1.png`)

| Shot | R14 disc | Size | Centre | Fill | Halo (ring − far sky) |
|---|---|---|---|---|---|
| #0 f57 (MCU, morning) | YES | 233×211 px | (894, 99) | 0.953 | +16.9 lum |
| #1 f38 (establishing, morning) | YES | 146×145 px | (1441, 81) | 0.938 | +49.1 lum |
| #2 f43 (reaction) | none — NO SKY in frame (downward camera) | — | — | — | — |
| #3/#6 forge, #9 cave, #11 house | none (correct: enclosed) | — | — | — | — |

- The R13 "detections" on #0/#1 are flat cloud bands (fill 0.06–
  0.13, 385×50 / 351×34) — no disc existed. The R14 components
  are near-perfect discs (fill 0.94–0.95) in pale cream
  (255,240,205), sitting in OPEN SKY above the ridge, not behind
  hills or clouds. The #0 disc is LARGE (233 px, ~12% of frame
  width) — the dossier's "large sun" in kind, if not in a sunset
  palette. The halo reads as a brighter ring around the disc.
- Placement: #0 top-centre, #1 top-right — both clear of the
  ridge and the clouds, both fully readable at a glance. The
  disc does not collide with the FG foliage.
- MILD NOTE (R14-D1): the #0 disc is slightly clipped by the top
  frame edge (bbox y0=0, height 211 < width 233 — ~20 px of the
  disc's top sits out of frame). It reads naturally as a high
  sun and no viewer would flag it, but the placement rule should
  keep the full disc in frame.
- No moon is exercisable: the script has no night shot (Loop 02
  covers night separately).

### 3. Shadow plumbing + element cast visibility — VERIFIED (soft directional shadows on delivered outdoor frames; R13-D1 CLOSED)

Method: the SAME method that returned NOT VERIFIED in R13 —
R14−R13 difference maps on all outdoor shots (#0/#1/#2),
ground-band darkening scan across all #1/#0 frames, feet zooms.
(`probe6_shadows.py`, `s_shadows.json`, `diff14_shot1_f38.png`,
`feet14_zoom_R13/R14.png`)

- The #1 f38 diff map is NO LONGER EMPTY below the treeline:
  15,713 changed ground pixels (1.09% of the ground band) in
  coherent patches — largest 7,094 px + 3,189 + 982 + 924 — all
  sitting at the characters' feet and extending LEFT (sun is
  top-right). The rest of the ground is clean: the diff map
  shows exactly two shadow patches plus the sky changes. #2
  shows the same signature (35,284 ground px, patches 11,579 +
  9,920 + 7,937). #0's patches are small and scattered (largest
  203 px — the MCU's ground band is small and the feet sit near
  the frame bottom), but its ground-band darkening scan peaks at
  58.3 lum.
- Ground-band scan (99.9th-percentile darkening): #1 max 41.3
  lum (R13: 26.3 with no coherent patch); #0 max 58.3 lum. A
  coherent quad darkening is now present where R13 had none.
- FEET ZOOMS DECIDE IT: R13's zoom shows only the pre-existing
  grass ellipse + small contact shadows, clean path left of
  Linh's feet. R14's zoom shows NEW soft dark patches extending
  left from BOTH characters' feet onto the path. The patches
  are SOFT-edged and diffused — they read as soft directional
  shadows, NOT hard quads. Dossier-consistent: the reference
  gives characters "only a soft flat shadow under the feet",
  and these are soft, modest, and correctly directional.
- The shadows are MODEST — short soft patches at the feet, not
  long dramatic shadows thrown across the environment. That
  matches the reference's character-shadow trait; longer
  environmental shadow play remains absent (see Effects).

### 4. Richness continued — VERIFIED with limits (ridge, both FG branches, cloud bases, field rows; clouds still discs)

Read at 100% on delivered frames, with crops only to confirm
what the full frame shows. (`probe7_richness.py`,
`s_richness.json`, `ridge_R13/R14.png`, `clouds_R13/R14.png`,
`fg_left/right_R13/R14.png`)

- PEAKED RIDGE: the far row is now a jagged sawtooth of peaks
  with facet lines — it reads as a stylized mountain range, not
  cardboard triangles (the peaks carry two-tone facet shading
  and varied heights). Skyline-profile peak count (prominence
  ≥8 px, identical window): 22 → **43**; profile std 12.7 →
  17.0. The mid-row domes in front of the ridge are still
  smooth domes — the ridge is peaked, the hills are not.
- CLOUDS: the flat shaded BASE EDGE is present and visible —
  each cloud now carries a straight dark-grey base trapezoid
  under the white top. But the cloud KIND is still a flat white
  disc/saucer; the base reads as a separate grey slab floating
  under the disc rather than integrated shading. Present in
  pixels, partial in resemblance.
- FG BRANCHES, BOTH CORNERS: the LEFT corner keeps its branch +
  bumpy canopy; the RIGHT corner now has a long dark branch
  limb extending left from the canopy across the frame edge.
  R12-D1 CLOSES as a "no branch" defect. Residual, stated
  honestly: the right branch is very straight and horizontal —
  at zoom it reads beam-like; at full-frame distance it reads
  as a limb. The straightness is folded into R11-D2, not a new
  defect.
- FIELD ROWS: row-mean luminance std, identical patches: right
  field 5.93 → 8.59, near-left field 6.78 → 8.96. The banding
  strengthened; at a glance the fields still read mostly flat
  with speckle, the banding a texture-level gain.
- SKY OPENNESS: centre-column band unchanged (60 px) and centre
  sky fraction ROSE (0.296 → 0.350 — more sky shows between the
  ridge peaks). The full-width band metric fell (120 → 40 px)
  and full-width sky fraction fell (0.330 → 0.283) — this is
  the SUN DISC + taller ridge peaks occupying the top rows, not
  lost sky: the sky still reads across the top centre with the
  sun in open sky. (`probe1b_sky_read.py`, `s_sky_read.json`;
  the R13 re-run reproduces R13 exactly, calibrating the
  method.)

### 5. Flame flicker — VERIFIED (the fire varies frame to frame; shape, core, halo, and floor pool all pulse)

Method: warm-pixel series in the flame box (#3, x60–240,
y680–800) over all 91 frames, R14 vs the R13 control; visual
strip at f10/30/50/70. (`probe8_flame.py`, `s_flame.json`,
`flame_strip_R14.png`, `flame_f*_R13/R14.png`)

| #3 flame box | R13 (control) | R14 |
|---|---|---|
| Warm-px range | 8,817–11,478 | 5,919–9,721 |
| Warm-px std | 414.1 | **916.0** |
| Distinct signatures / 91 | **5** (frozen) | **83** |
| Mean-R std | 4.54 | 10.41 |

- The R13 control is decisive: 5 distinct signatures in 91
  frames — the flame was a frozen blob (the 5 variants are
  occlusions). R14 has 83 distinct signatures: the flame
  genuinely varies every frame.
- VISUAL STRIP: the flame tongue leans left/right and changes
  height across f10/30/50/70; the bright core brightens and
  dims; the halo intensity varies; the warm floor pool beneath
  the furnace visibly pulses with the flame. The flame reads as
  a teardrop flame with core + halo + floor glow pool — a real
  animated fire, not a flickering blob.
- The pool box metric (strict warm mask) caught 0 px in both
  rounds — the pool is too dim for that mask — so the pool's
  pulse is established by the visual strip, not by the box
  count; stated plainly. The mean-R std in the pool box rose
  6.57 → 7.52, consistent with the visible pulse.

### 6. Arc shear 1.0 — PARTIAL (lean stronger; step-structure unchanged; R4-A5 residual OPEN)

Method: the probe4c apex-vs-ends method (band ±1.0r, lower 2/3,
two largest dark components; per-frame head centres; visual
strips govern), plus the validated centroid/dwell methods.
The R13 re-run reproduces R13's published arc numbers EXACTLY
(std 2.47, max 8.19, 9 snaps), calibrating the method.
(`probe4c_arcs.py`, `s_arcs.json`, `arc_series_R13/R14.csv`,
`linh14_1x_R13/R14.png`, `linh14_dense_R14.png`)

| #14 Linh arcs | R13 | R14 |
|---|---|---|
| Differential mean / std | +1.86 / 2.47 | +2.01 / **3.09** |
| Differential range | [−0.67, 8.19] | [−0.93, **9.41**] |
| Left / right arc std | 2.89 / 2.34 | 3.62 / 2.80 |
| Differential snaps >3 px | 9 | 12 |
| Median step | 0.31 | 0.33 |
| Longest hold run / runs ≥5 | 14 / 1 | 14 / 1 |
| Corr differential vs centroid | 0.764 | 0.623 |
| Frames with <2 arc components | 19 | 19 (same frames) |

- The lean IS stronger: std +25%, max lean 8.19 → 9.41 px,
  more snaps. The 1× strips show the same distinct arc shapes
  as R13 (symmetric, right-leaning, low/flat, tall, strongly
  right-leaning), and the dense strip (f30–41) again shows the
  leaned shape holding near-constant across f30–39 with a
  blink at f40–41: a fixation READS.
- The STEP-STRUCTURE target is NOT met: the median step is
  unchanged (0.33 vs 0.31), the hold-run structure is identical
  (longest 14, one run ≥5), and the shape series still drifts +
  snaps rather than showing flat holds + snaps. The stronger
  shear made the lean bigger, not the holds flatter. The
  differential-vs-centroid correlation FELL (0.764 → 0.623) —
  the bigger shape signal tracks the gaze translation less
  tightly. R4-A5 residual: OPEN, unchanged in kind.
- The centroid TRANSLATION method likewise shows no new hold
  structure (#14: longest run 4 → 5, one run ≥5 vs zero —
  marginal; medstep 0.98 → 0.91). Oval-track dwell HOLDS
  exactly (#13: longest run 12, 4 runs ≥5, 8 snaps; #9 pick2
  identical on every statistic). (`s_gaze.json`,
  `s_dwell.json`)
- OBSERVATION (explained, not a defect): two arc-bearing
  centroid stds moved — Ông Ba #9 3.54 → 5.50, Linh #14 3.59 →
  4.11 — while every oval track reproduced within 0.1. The
  cause is the stronger shear changing the dark-mass
  distribution, as in R13, not a gaze regression. All other
  tracks are flat-to-identical.

### 7. Subtitles — VERIFIED (data byte-identical; rendered bands pixel-identical)

`subtitles.json` BYTE-IDENTICAL to R13's (md5 match): 7 cues,
28 phrases, max **30 chars**, min window 0.294 s. Rendered
caption bands: near-white mask IoU vs R13 is **1.0000** on
#1/#8/#13 (identical pixel counts). `mp4_verification`:
passed, 0 failures. R2-S1: HOLDS FIXED.

### 8. Audio — VERIFIED on sync/levels/SFX ONLY; pronunciation UNVERIFIED

Voice stems BYTE-IDENTICAL to R13's (`dialogue.wav`,
`narration.wav`, `footsteps.wav`, all 14 voice files — md5
match). Mix levels identical: peak **−1.5 dB**, RMS **−22.3
dB**; end-card tail −61.3 dB (R13: −75.6 — still silent; the
tail is ambience-bed residue). `mp4_verification` passed, 0
failures. 3 distinct voices (Meta Shortwave stand-ins, NOT
VieNeu). NO music stem exists (script BGM: NONE, awaiting
Mai's decision). NO LISTENING was performed: pronunciation,
naturalness, and mix-by-ear are UNVERIFIED, and no voice
verdict is implied anywhere in this scorecard.

R12-D2 STILL OPEN: `mix.wav`, `foley.wav`, `ambience.wav`, and
both pre-foley mixes differ at the sample level (mix max diff
0.477 FS) while voices, lengths, and levels are identical —
exactly the R12/R13 pattern. The "audio identical" hold is
PARTIAL in the byte sense and FULL in every audible-verified
axis. R2-U1: PARTIAL (beds hold; no music).

---

## R13 holds re-check

- **#9 viewpoint flip (R9-D1): HOLDS.** Change fraction vs R13
  only 0.007 (TOD bake); the camera is unchanged from the
  flipped view. All 13 eligible shots keep real per-shot
  viewpoints.
- **Scarf fit (R9-D3): HOLDS, identical numbers.** Yellow-mask
  bbox vs head disc: 0.95r wide, gap +5 px — exactly R13's
  readings on all 3 sampled shots.
- **R8-D1 head clearance (#0): HOLDS, clean.** Stone-colour
  detector, all 115 frames: max **0 px**. Positive control on
  R8's own #0 frames reads **980–2,172 px**, reproducing R8-D1.
- **Insert claw (#4): HOLDS.** All 24 frames: face-colour px max
  128 (speckle, no heads; R13: 131).
- **Spark burst + aperiodicity (#3): HOLDS, identical.** Warm-bright
  mask, f0–40: ambient max 99 px, pulse peaking f23 at 1,756 px,
  41/41 distinct signatures — exactly R13's numbers.
- **Burst debris (#3): HOLDS (series within 7 px).** Warm-mask
  series over all 91 frames matches R13 to ≤7 px at f35–55
  (mask-edge pixels moved by the TOD bake) and exactly
  elsewhere (f60: 60). Lands, persists, cools, expires.
- **F9 fixed-within-shot cameras: HOLDS.** Wall MAD exactly 0.0
  across #11, #9 side wall, and #3 forge wall patches.
- **Bun headroom (#3): HOLDS.** Bun top y45–59 in all 91 frames,
  identical to R13.
- **Framing bands: HOLD, identical.** Head ring sizes on sampled
  shots match R13 within 5 px on all tracks (#14: 13059→13061,
  2931→2931, 6755→6760; #13: 9304→9305, 3487→3487, 9793→9787 —
  the small deltas are arc rasterization, not framing).
- **Staging variety: HOLDS.** 0/120 mid-frame pairs below MAD 20
  (min 24.80; R13: 25.32).
- **Walk travel: HOLDS.** #7 red-centroid travel +313 px f0→end
  (R13: +320 px, same mask; the −7 px is the shadow/TOD bake
  shifting the mask edge, not a staging change).
- **Acting beats: HOLD (visual).** Lift #5 f38 (stone at chest),
  shield #8/#9 (disc at Ông Ba's chest), pedestal #9/#10 (stone
  presented), hammer contact #3 + burst + debris, kneel #0 clean.
  Blink coverage was NOT fully re-audited (as in R13); a blink
  is visible in the dense gaze strip (f40–41) and life signs
  confirmed visually.
- **Floor light pool: HOLDS.** Pool rug values identical to R13
  (§1); the debris series shows the pool window (f45–60) still
  behaves.

---

## Per-category evidence (present vs absent, score from the absent list)

### Camera — 79

Reference traits (dossier): hard cuts; static shots; mostly medium +
full; face close-ups for expression; object inserts with no character;
~5–6 s shots; (from @giaothucngay30 study) fixed-camera-by-cut.

- PRESENT: hard cuts throughout ✓; camera fixed within every shot
  (wall MAD 0.0) ✓; REAL per-shot viewpoints on ALL 13 eligible
  shots, changing by cut ✓; framing at labelled scales, head sizes
  identical to R13 ✓; OTS #8 reads ✓; object insert frozen with
  no character ✓; end card correct ✓; no identical staging (0/120
  pairs MAD < 20) ✓; establishing shots frame the distant world
  ✓ (§4).
- ABSENT: the ~5–6 s reference rhythm — content average 3.8 s, 0
  sub-2 s content shots but nothing over 5.15 s (deliberate, needs
  Mai's call) ✗; shot-mix balance — 5 large-scale reactions + 2 MCUs
  make the draft more close-up-heavy than the reference's
  medium+full dominance ✗ (minor).
- Score: 79. Unchanged — nothing in this category moved (cameras
  and framing are pixel-identical to R13 in every measured axis),
  so the score does not move. The sun and shadows are priced
  under Environment and Effects, where they belong.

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

- PRESENT: walk travels (#7 +313 px red-centroid; #1 walk-across
  reads) ✓; feet plant with shadows, no visible ice-skating ✓;
  hammer contact + burst + debris ✓; lift holds (stone at chest,
  #5 f38) ✓; shield holds ✓; pedestal placement holds (#9/#10) ✓;
  kneel clean (0 intrusions) ✓; no prop-on-face anywhere ✓;
  blinks/expression changes fire ✓; gaze alive for ALL heads ✓;
  DWELL STRUCTURE DEMONSTRATED IN PIXELS on the oval tracks
  (exact R13 reproduction) ✓; THE HAPPY ARCS LEAN WITH GAZE AND
  HOLD — differential std 3.09, max lean 9.4 px, distinct arc
  shapes across the 1× strip, a 10-frame visual hold in the
  dense strip ✓ (§6); head sway + mouth animation ✓.
- ABSENT: arc dwell STEP-structure is soft — the shape series
  still drifts + snaps rather than showing the ovals' flat holds
  + snaps (median step unchanged, hold runs identical), and the
  differential tracks gaze less tightly than in R13 ✗ (mild
  residual, unchanged in kind); finger-grasp readability (splayed
  fingers during grasps) ✗ (light); walk-cycle micro-readability
  (knee-bend side, arm-leg phase) unmeasured in detail — planting
  reads OK, phase not audited ✗ (unknown, not scored as a gap).
- Score: 81. Unchanged — the stronger shear is measurable in the
  metric (std 2.47→3.09, max 8.2→9.4 px) but barely visible at
  full-frame distance (the 1× strips read the same), and the
  step-structure residual it was meant to fix is unchanged. No
  item left the absent list, so no point is earned. The flame
  flicker is priced under Effects, where it belongs.

### Environment — 81

Reference traits (dossier): DETAILED, almost photographic 3D
backgrounds; three depth layers (blurred FG, characters, distant
city/towers/clouds/moon/sun); STRONG time-of-day palettes (deep blue
night, pink-orange sunset with a large sun); light/shadow/reflection
in the 3D background; soft flat shadow under feet.

- PRESENT: four distinct, readable locations ✓; THREE DEPTH
  LAYERS complete in kind ✓; A LARGE SUN IN OPEN SKY with a halo
  on #0 (233 px) and #1 (146 px) — the dossier's large sun, in
  kind ✓ (§2, new); A PEAKED RIDGE — a sawtooth mountain range
  with facet shading, 43 profile peaks ✓ (§4, new); FG branches
  in BOTH corners ✓ (§4, new — right corner fixed); skyline WITH
  DETAIL — chimneys + windows ✓; bumpy, irregular foliage
  silhouettes ✓; clouds with a flat shaded base edge ✓ (§4, new,
  partial); crop-row banding strengthened ✓ (§4); sky reads with
  clouds and sun in frame, centre openness improved ✓ (§4);
  pedestal reads as a pedestal ✓; furnace flame attached ✓;
  SELECTIVE TOD — cave−forge gap now moves (1.12→1.23), midday
  control un-warmed, dusk dims ✓ (§1, new); dusk window glass
  glows pink ✓; window light pools ✓ (§1, hold); soft shadows ✓;
  no floating artifacts, no skyline leaks, no disc indoors ✓.
- ABSENT: photographic/detailed 3D backgrounds — walls are still
  flat painted fills with repetitive patterns ✗ (MAJOR — the
  defining reference trait); distant-layer KIND still partly
  primitive — mid-row hills are smooth domes, clouds are flat
  discs, skyline flat grey with windows, right FG branch
  beam-straight at zoom ✗ (major, narrowed: the ridge and both
  branches are now real); STRONG tod palettes — dusk reads warm
  evening, not pink-orange sunset; no sunset shot, no moon shot
  in this script ✗ (major, selectivity fixed, palette still
  short); fields still read flat at a glance ✗; trees still
  angular ✗ (minor).
- Score: 81. The +3 prices the visible, dossier-named gains: a
  large sun in open sky, a real ridgeline, branches in both
  foreground corners, and TOD that finally separates
  selectively. Every layer is still painted and the palettes
  are still earthy where the reference is vivid, which holds
  back more.

### Effects — 78

Reference traits (dossier): light/shadow/reflection living in the 3D
background; photographic light play. (Loop traits: spark burst,
gating, glow integration.)

- PRESENT: contact spark burst — pulse, decay, aperiodic field ✓
  (§holds); gating holds (pulse only at contact) ✓; insert glow
  with halo + wall spill, no leg wash ✓; pedestal glow ramp ✓;
  SOFT DIRECTIONAL SHADOWS ON DELIVERED OUTDOOR FRAMES —
  coherent soft patches at the characters' feet, correctly
  directional, dossier-consistent softness ✓ (§3, new — R13-D1
  closed); FLAME FLICKER — the forge fire varies every frame
  (83/91 distinct signatures), tongue/core/halo/floor pool all
  pulse ✓ (§5, new); furnace flame with bright core ✓; floor
  light pool that lands with the glow and releases, characters
  unbleached ✓; BURST DEBRIS — embers fly, land, glow on the
  floor, cool, and expire ✓ (§holds); WINDOW LIGHT POOLS — warm
  light with a spatial gradient tied to the window source ✓
  (§1, hold); sun halo ✓ (§2).
- ABSENT: dimensional light play beyond one room — no
  reflections, no volumetric light, no moon; environmental
  shadow play is modest (short soft patches at feet, no long
  shadows thrown across the environment) ✗ (major, narrowed:
  shadows and flicker now exist); no other effect families
  (smoke, dust, water) ✗ (minor — the script doesn't call for
  them).
- Score: 78. The +4 prices two 0→present flips on delivered
  frames: shadows that were invisible in R13 now read at the
  feet, and a frozen flame now lives. The reference's
  photographic background light play is still far off, which
  holds back more.

### Subtitles — 84

Reference traits (dossier): karaoke word-by-word, bold white + thick
black outline, centred lower, 1–2 words at a time. (Short-phrase
format is a DELIBERATE difference — the karaoke style itself is not
scored; execution of the approved format is.)

- PRESENT: all phrases ≤30 chars ✓; one font size on frames and in
  data (rendered bands pixel-identical to R13, IoU 1.0000 on all
  three sampled shots) ✓; boundaries exact (span errors −0.005 s,
  gaps 0.0 within cues, continuous) ✓; no overflow ✓; bold white +
  thick black outline, centred lower — matching the reference's
  text LOOK ✓; readable over every background sampled ✓; data
  byte-identical to R13 ✓.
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
  ✓; end card silent after the line tail (tail RMS −61.3 dB) ✓;
  foley footsteps placed (91) ✓; voice stems byte-identical to R13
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
- Score: 72. Unchanged — the verified axes are identical to R13's.
  The score stays capped by the missing music and the unmeasured
  voice axis. NO voice verdict is implied anywhere in this
  scorecard.

---

## Defect status vs the previous scorecard

| Defect | R13 | R14 | Evidence |
|---|---|---|---|
| R2-C1 identical shots | HOLDS | **HOLDS** | 0/120 pairs MAD < 20; min 24.80 |
| R2-C2 framing mismatch | HOLDS | **HOLDS** | head sizes identical within 5 px on all tracks |
| R2-C3 FG splitting | HOLDS | **HOLDS** | visual: FG frames without splitting; foliage only in wide shots |
| R2-C4 insert claw | HOLDS | **HOLDS** | §holds: no hand in 24 frames |
| R2-C5 edge cuts | HOLDS | **HOLDS** | bun 45 px+; kneel head clear |
| R2-C6 pacing | UNCHANGED | **UNCHANGED** | same durations; content avg ~3.8 s vs ref ~5–6 s; needs Mai's call |
| R3-H1 beard/apron | HOLDS | **HOLDS** | visual: beard/apron read in #9/#10 |
| R2-H2 static brows | HOLDS | **HOLDS** | visual: slants + expression changes in face strips |
| R3-H5 hat dome gap | HOLDS | **HOLDS** | visual: join clean in #9/#10 |
| R2-H3 splayed fingers | UNCHANGED | **UNCHANGED** | claw hands in #0/#9/#10; open decision |
| R2-H4 ground lines | HOLDS | **HOLDS** | visual: soft shadows only, all locations |
| R2-A1 walk-in-place | HOLDS | **HOLDS** | #7 +313 px red-centroid; #1 walk reads |
| R2-A2 / R5-A2 hammer gap | HOLDS | **HOLDS** | visual: hammer at workpiece + burst + debris |
| R2-A3 lift/shield | HOLDS | **HOLDS** | lift #5 f38; shield #8/#9 |
| R2-A4 unsupported | UNCHANGED | **UNCHANGED** | not re-audited; no R14 item touched it |
| R2-V1 cave/pedestal | HOLDS | **HOLDS** | #9: stone presented; cave articulated |
| R2-V2 floating artifacts | HOLDS | **HOLDS** | visual: no sky bar / floaters / skyline leaks |
| R2-V3 dotted seam | HOLDS | **HOLDS** | visual: clean floors |
| R2-V4 no time-of-day | PARTIAL | **PARTIAL (selectivity + dimming + gap fixed; palette still short, no sunset read)** | §1: gaps 1.23/1.90; dusk reads warm evening, not pink-orange sunset |
| R2-F1 glow integration | HOLDS | **HOLDS** | halo + spill + pool + debris, no wash |
| R2-F2 SFX_002/shield | HOLDS | **HOLDS** | SFX in mix; shield intact |
| R2-U1 no ambience/music | PARTIAL | **PARTIAL** | 4 beds hold; no music stem |
| R2-S1 subtitle slack | HOLDS | **HOLDS** | §7: max 30 ch, boundaries exact, bands pixel-identical |
| R4-L1 blink synchrony | NOT RE-AUDITED | **NOT RE-AUDITED** | blink visible in dense strip; full count not repeated |
| R4-H6 weak child brow | HOLDS | **HOLDS** | visual: slanted brows in strips |
| R4-A5 gaze lock / sway | PARTIAL (residual: soft arc step-structure) | **PARTIAL (residual UNCHANGED: drift + snaps, not flat holds + snaps)** | §6: lean stronger (max 9.4 px) but median step + hold runs identical |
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
| R9-D2 env/tod changes invisible | CLOSED | **CLOSED** | §1–5: all R14 changes show on delivered frames |
| R9-D3 floating neck bar | HOLDS | **HOLDS** | §holds: identical 0.95r readings |
| R10-D1 sky dressing out of frame | HOLDS | **HOLDS** | §4: sky reads; centre openness improved (0.350 vs 0.296) |
| R11-D1 gaze dwell unverified in pixels | CLOSED | **CLOSED** | §6: arcs lean (std 3.09, max 9.4 px) + holds read in strips |
| R11-D2 distant layer primitive | OPEN, narrowed | **OPEN, narrowed further** | §4: ridge peaked, both FG branches real; mid-row domes + disc clouds remain |
| R12-D1 FG foliage amorphous blobs | OPEN, narrowed to right corner | **CLOSED** | §4: right corner now shows a branch limb; beam-straightness folded into R11-D2 |
| R12-D2 bed synthesis non-deterministic | OPEN | **OPEN** | §8: mix/bed bytes differ per render; voices/levels identical |
| R13-D1 cast shadows invisible on delivered frames | NEW, mild | **CLOSED** | §3: soft directional shadows on delivered #0/#1/#2 frames |
| R13-D2 dusk skyline state unexercised | NEW, mild (coverage) | **OPEN** | no outdoor dusk shot in Loop 01; Loop 02 covers it separately |
| R14-D1 #0 sun disc clipped at top edge | — | **NEW, mild** | §2: bbox y0=0, h<w; reads naturally, placement margin should keep the full disc in frame |

**Severe:** none. **Medium:** none open.
**Mild:** R2-C6 (residual: rhythm), R2-H3, R2-A4, R2-V4 (partial,
selectivity fixed, palette still short), R2-U1 (residual: no
music), R4-A5 (residual: soft arc step-structure, unchanged),
R11-D2 (narrowed), R12-D2, R13-D2, R14-D1.
**Systemic (not single defects):** environment flatness (flat 2D fills
vs photographic 3D reference — still the largest remaining gap,
though the sky now has a sun, the ridge has peaks, and both FG
corners have branches); weak tod strength (selectivity fixed, gaps
move, dusk dims — but no pink-orange sunset read); light that does
not yet live in the environment at reference depth (shadows and
flicker now exist, but no reflections/volumetrics/long environmental
shadows); gaze readability at full-frame distance (arcs lean
stronger, step-structure soft).
**Confirmed good:** kneel contact clean (0 px); insert clean; spark
burst + aperiodicity; real per-shot viewpoints on ALL eligible shots
changing by cut; establishing shots frame a layered distant world
with a large sun, a peaked ridge, a detailed skyline, and FG
branches in both corners; soft directional shadows at the feet;
a flickering flame with core, halo, and pulsing floor pool;
subtitle cap + pixel-identical bands; bun headroom; framing bands;
staging variety; walk travel; acting beats (lift/shield/pedestal);
audio sync/levels/SFX/beds; 3 distinct voices; gaze alive for all
heads with dwell demonstrated on oval tracks AND arc lean + holds
on the arcs; scarf tucked; dusk window glass glows pink; window
light pools with a real gradient; burst debris lands, glows, cools,
and expires; no skyline leaks in any interior; sky openness
preserved; selective TOD with a moving cave−forge gap.

### R14 verdict paragraph

Round 14 is the round the light arrives: a large sun hangs in the
morning sky with a halo, soft shadows fall from the characters'
feet onto the path, the forge fire finally flickers instead of
sitting frozen, the far ridge stands up as a mountain range, and
the foreground has branches in both corners. The time-of-day
system now separates selectively — the midday control is
un-warmed, the cave gap moves, the dusk room dims — even though
no shot yet reads the reference's pink-orange sunset. What did
not land is the gaze step-structure: the arcs lean harder but
still drift between fixations instead of holding flat, and the
world is still painted where the reference is photographic.
Measured strictly against the reference, the camera, the
characters, and the acting are recognizably close, the sky and
the light have arrived in the environment — but the palettes are
still earthy where the reference is vivid, and light still does
not live in the background at reference depth. What remains is
the strength of the palettes, the richness of the paint itself,
and light that behaves like light across the whole environment.

---

## Round-15 fix list (most impactful first)

1. **Stronger time-of-day toward reference-strength palettes
   (R2-V4).** Selectivity is fixed; strength is not. Dusk must
   read pink–orange–purple with a large sun, night deep blue,
   AT A GLANCE. The Loop 02 outdoor-dusk evidence (separate
   assessment) should inform the palette targets. Verify by
   identical boxes AND by full-frame reads against the dossier's
   palette words.
2. **Dimensional light in the BACKGROUND, continued (systemic
   Effects / Environment).** Shadows and flicker now exist; the
   next step is background light play at reference depth:
   reflections, volumetric light, longer shadows thrown across
   the environment (not just at feet). Frame-first: verify on
   DELIVERED pixels.
3. **Richness within layers, continued (R11-D2).** Clouds beyond
   flat discs (the base edge is a start, the disc kind remains),
   mid-row hills beyond smooth domes, the right FG branch less
   beam-straight, fields with relief that reads at a glance.
4. **Gaze arcs step-structure (R4-A5 residual, unchanged).**
   Flat holds + snaps in the arc shape series, not drift +
   snaps. The shear increase did not fix it — the fix must be
   in the hold structure, not the lean amplitude. Verify on
   delivered #14 pixels with the arc apex-vs-ends method
   (probe4c_arcs.py).
5. **Sun placement margin (R14-D1, mild).** Keep the full disc
   in frame (#0's disc is slightly clipped at the top edge).
6. **Coverage (R13-D2):** Loop 02's outdoor dusk shots exercise
   the skyline's warm-lit window state — see the separate Loop
   02 coverage assessment.
7. **Decisions awaiting Mai (do not act unilaterally):** pacing
   toward 5–6 s (R2-C6); BGM/music stem (R2-U1); fingers (R2-H3);
   karaoke vs short-phrase subtitles (already ruled: short-phrase —
   no action).

---

## Method notes / limits

- Job identity verified by file size + frame-change fractions before
  scoring; the R13 job was measured only as a comparison, never as
  the scoring baseline.
- Sky band: 20 px row blocks from the top, mean B > R + 15; sky
  fraction B > R+15 & B > 120 in the top 260 px. The R13 re-run
  reproduces R13's published numbers exactly (band 120, 0.330/
  0.296), calibrating the method. The R14 full-width band drop
  (120 → 40) is a sun-disc + ridge-peak artifact, stated plainly
  in §4; the centre-column metrics govern the openness read.
- TOD: identical boxes across rounds govern; cameras unchanged on
  #3/#9/#11 between R13 and R14, so no camera-change caveat applies
  this round. The R13 re-run reproduces R13's published box values
  exactly. The pool boxes are the tester's own R12 boxes; the
  far-left floor control moved again in R14 due to the dusk dim,
  so it is not a clean zero for the pool claim — the rug boxes
  (identical) carry the pool hold.
- Sun disc: warm-bright connected component in the top-260 px
  band (R>220, G>200, R−B>20); a disc requires fill ≥0.9 and
  w≈h. The R13 "detections" are cloud bands (fill ≤0.13) and are
  reported as such. Halo = ring (disc radius +10 to +60 px) mean
  luminance minus far-sky mean. #2's no-disc result is explained
  by the frame content (no sky in frame), verified by visual read.
- Cast shadows: R14−R13 difference maps (threshold mean-abs-diff
  > 15) on all outdoor shots, feet zooms, and a ground-band
  darkening scan across all #1/#0 frames (99.9th percentile).
  The R13 method returned empty diff maps; the same method now
  returns coherent patches at the feet. The verdict is "visible
  on delivered frames", with softness judged visually.
- Flame: warm mask (R>180, R−B>60) in the #3 flame box over all
  91 frames; distinct-signature count is the frozen-vs-alive
  discriminator (R13 control: 5/91). The floor-pool pulse is a
  visual-strip verdict (the strict warm mask catches 0 px in the
  dim pool in both rounds) — stated plainly in §5.
- Gaze: eye-row method ONLY for the centroid/dwell series (band
  ±0.80r / [−0.25r, +0.20r], dark sum<250, per-frame fill-centroid
  head centres, ring-validated). The R13 re-run reproduces R13's
  published stds exactly, calibrating the method. The arc method
  (probe4c_arcs.py) uses a ±1.0r band, the lower 2/3 of the band,
  and the two largest dark components as the arcs; differential =
  apex_x − ends_x. Its R13 re-run reproduces R13's published arc
  numbers exactly (std 2.47, max 8.19, 9 snaps). 19 frames per
  round have <2 arc components (identical frames in both rounds)
  and are excluded from the series. Absolute px stds are
  method-sensitive at the 1–3 px level; visual strips govern
  where methods disagree.
- Head intrusion: stone-colour detector (140,136,128), validated by
  positive control on R8 frames (980–2,172 px, reproducing R8-D1).
- Insert: face-px count only (128 max, speckle); the loose navy
  mask was not used (known to catch brightened background).
- Walk travel: same red-centroid mask as R13 (+313 px vs +320 px —
  the −7 px is a mask-edge effect of the shadow/TOD bake, not
  staging).
- Blink coverage was NOT fully re-audited (as in R13). Brow slants
  were NOT re-measured by PCA; confirmed visually in face strips.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard. Voices are
  Meta Shortwave stand-ins, not VieNeu.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
  Probe outputs live in `round2/tester/r14_probes/` (this
  scorecard's evidence: `probe0_identity.py`, `probe1_sun.py`,
  `probe1b_sky_read.py`, `probe2_tod.py`, `probe2b_pools.py`,
  `probe3_debris.py`, `probe4_gaze.py`, `probe4b_dwell.py`,
  `probe4c_arcs.py`, `probe5_holds.py`, `probe5b_holds2.py`,
  `probe6_shadows.py`, `probe7_richness.py`, `probe8_flame.py`,
  `probe9_audio.py`, `s_identity.json`, `s_sun.json`,
  `s_sky_read.json`, `s_tod.json`, `s_pools.json`, `s_debris.json`,
  `s_gaze.json`, `s_dwell.json`, `s_arcs.json`,
  `arc_series_R13/R14.csv`, `s_holds2.json`, `s_shadows.json`,
  `s_richness.json`, `s_flame.json`, `s_audio.json`, TOD/pool box
  crops, sky crops + side-by-sides, R14−R13 diff maps, feet zooms,
  FG/ridge/cloud crops, flame crops + strip, 1× gaze strips,
  dense gaze strips); the only files written are this scorecard,
  the probe scripts, and probe outputs under that directory.

Camera 79, Character 84, Animation 81, Environment 81, Effects 78, Subtitles 84, Audio 72.
