# Loop Test 01 — Round 9 Scorecard (independent tester)

- Draft: job `req_76dd3116401c`, rendered 2026-11-15 via the standard
  flow (validate → analyze → preflight → draft). MP4: 1920×1080,
  24 fps, 62.08 s. Verdict: TECHNICAL_PASS /
  CREATIVE_REVIEW_REQUIRED. Script hash `1fe762f0…` (same Loop Test 01
  script as R1–R8; Linh / Ông Ba / Bé Nam; 4 scenes). Drive draft
  `1KgZTKjJEIXQuIJvhGJEg0DT4AvKUlW7u`.
- Shot map (17 shots, from `timeline.json`, same layout/durations as
  R8): #0 medium_close_up SC01_SH02 4.8 s (**kneel_pick**); #1
  establishing SC01_SH01 3.21; #2 reaction 3.57; #3 medium_close_up
  SC02_SH02 3.8 (**strike**); #4 object_insert SC02_SH03 1.0
  (**insert**); #5 establishing SC02_SH01 3.21 (**lift**); #6 reaction
  3.55; #7 tracking 2.8; #8 over_the_shoulder SC03_SH01 3.38
  (**shield**); #9 reaction 3.74; #10 medium SC03_SH02 4.31
  (**pedestal**); #11 medium 4.2; #12 medium SC04_SH01 4.38; #13
  reaction SC04_SH02 5.15; #14 reaction 3.58; #15 medium 3.92; #16
  establishing end card 3.0.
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

## STRICT SCORING RULE (new this round, per Mai 2026-11-15 11:01)

Mai judged the R8 scores inflated: things improved, but not to the
level the numbers claimed. This scorecard therefore scores ABSOLUTE
resemblance to the reference ONLY. Progress vs a previous round earns
nothing by itself; a fixed defect earns nothing by itself; only
resemblance to the reference earns points. Each category below lists
reference traits PRESENT vs ABSENT with frame evidence, and the score
derives FROM THE ABSENT LIST. Several scores DROP vs R8: those drops
are recalibration to the strict ruler, NOT regressions in the draft
(the draft improved in every round-9 item it touched — see §1–8).
Where a score rises, the rise is earned by resemblance visible in
frames, not by the fact that a fix landed.

Scale: 90+ matches the reference; 70–89 recognizably close; 50–69
partial; 30–49 weak; <30 mostly absent/broken. Whole numbers. No
category reaches 90. Mai is the final judge.

## Scores

| Category | R8 | R9 | Δ | Reading |
|---|---|---|---|---|
| Camera | 74 | **76** | +2 | viewpoints real now; rhythm + balance hold it back |
| Character | 86 | **82** | −4 | recalibration: face near-match, body gaps (fingers, neck bar) |
| Animation | 74 | **74** | 0 | beats read; gaze unevenness is the remaining life gap |
| Environment | 69 | **60** | −9 | recalibration: photographic detail + strong TOD absent; R9 env changes barely visible on delivered frames |
| Effects | 70 | **66** | −4 | recalibration: burst is real, 3D light world absent |
| Subtitles | 78 | **84** | +6 | cap fixed; execution complete on the approved format |
| Audio | 75 | **72** | −3 | recalibration: music absent, pronunciation unverified |

Nothing reaches 90. The stop-coding gate (≥90 in every category) is
not met.

---

## Round-9 claim verification (each claim checked against DELIVERED frames)

### 1. R8-D1 kneel_pick stone-on-cheek — FIXED (0 intrusions, all 115 frames)

Method: largest coherent stone-coloured component inside Linh's head
disc, shot #0, all 115 frames (same detector family as R8 §1, validated
by positive control). R9: max largest-component **32 px** over all
frames (speckle noise only); frames f12–23 (the R8-D1 window) read
10–30 px. Positive control: the identical detector on R8's own #0
frames reads **1,967–3,385 px** at f13/15/21 — reproducing R8-D1
exactly — so the detector is valid and R9 is genuinely clean. Note:
R9 #0 now tracks 2 heads/frame (Bé Nam enters the reframed shot; R8
had 1); the measurement is on Linh's disc (kneel track cy 639→817).
R8-D1: FIXED. (`s0_head_intrusion.json`)

### 2. Gaze life — PARTIAL (Bé Nam refutation CONFIRMED; Linh weakest)

Method: the VALIDATED eye-row method ONLY — band x ±0.80r, y
[cy−0.25r, cy+0.20r] around head centres derived from delivered-frame
face-colour blobs; dark = R+G+B<250; offset = eye-centroid x minus
head-centre x per frame; std over all frames. Ring-alignment
validation at each mid-frame: 2,935–13,040 dark px in the head-ring
annulus per head (aligned; Ông Ba's counts are lower because grey
hair/beard occupies part of his annulus). The band-centroid and
largest-component gaze detectors were NOT used. (`gaze_probe.py`,
`s_gaze.json`, `gaze_faces_s*.png`)

Per-head std (px), left-to-right tracks (Linh / Ông Ba / Bé Nam
ordering confirmed against the cast):

| Shot | Linh | Ông Ba | Bé Nam |
|---|---|---|---|
| #2 | 2.48 | — | 2.96 |
| #6 | 1.82 | 2.41 | — |
| #9 | 1.91 | 3.86 | 4.62 |
| #13 | 1.52 | 4.61 | 3.24 |
| #14 | 0.95 | 2.46 | 2.94 |

- **Bé Nam "locked" (R8): REFUTED AGAIN on R9 frames.** Std 2.94–4.62
  px in all 4 shots where he appears, and the 2× face strip
  (`benam9_gaze_strip.png`, f10/30/50/70) shows his oval eyes visibly
  wandering. The R8 0.9 px reading was a detector artifact; it does
  not reproduce with the validated method on either round's frames.
- **Linh is now the weakest:** below the 2 px bar in 4 of 5 shots
  (1.82/1.91/1.52/0.95). The #14 strip (`linh14_gaze_strip.png`)
  shows her happy closed-arc eyes visually static across 60 frames
  (mouth animates, brows shift, head sways 43 px — the FACE is alive,
  the eye arcs do not wander relative to the head). The #13 strip
  shows the same weakness with open eyes (std 1.52). Mutual gaze
  still converges (Linh mean offsets +48…+63 looking right at the
  pair; the pair −30…−51 looking left at her).
- Method-sensitivity note (honesty): a telemetry-centred measurement
  on the R8 draft reported Linh #14 at 2.74 px; my fill-centroid
  method reads 0.80 px on the same R8 frames
  (`s_gaze_R8cal.json`). Absolute px stds are method-sensitive at the
  1–3 px level (telemetry centres include head-yaw wobble; fill
  centres exclude it). The VISUAL evidence — static arcs in #14 — is
  method-independent and governs the verdict: Linh's eye wander is
  the weakest, whatever the ruler. A fixed-band cross-check confirms
  the head moves a lot in #14 (43 px sway) while the eyes stay put
  relative to it.
- R4-A5: PARTIAL, not closed. The R8 order's "std ≥ 2 px for every
  head" bar is NOT met (4 of 13 tracks below it, all Linh).

### 3. Insert claw hand — FIXED (no hand in any of 24 frames)

Method: all 24 frames of #4 — face-colour px (13–115, speckle only,
no heads), dark-navy limb px (DECREASES 1,430 → ~110 as the glow
brightens; an entering hand would add thousands), frame-diff vs f0
(growth is glow-only; bottom-right quadrant change freezes at 2,804
px = steady glow spill, vs R8's claw at 77,122 px). Visual strip
(`insert_strip.png`, f0/6/11/17/23) + full frame f11: glowing stone
on the anvil, animating sparks, ramping halo; the right-edge sliver
is a wooden crate, not a hand. R2-C4: FIXED. (`s4_insert.json`)

### 4. Contact spark burst + period-18 break — FIXED (13× pulse; no repeats)

Method: warm-bright mask (R>240, G>170, B<200) in the streak ROI
(x450–700, y650–820, above the anvil top), shot #3, f0–40. Ambient
f0–19 max **99 px**; strike pulse f20–26: **389/609/1,242/1,323/
1,004/597/498** — a 13× spike over ambient, peaking f22–23, decaying
to ambient (~40) by f28. Period-18: ZERO identical pixel-set pairs
across f0–40; all 41 signatures distinct (R8: exact period-18 loop).
Frame f21 read: bright streaks arc off the anvil at contact. The
burst is 2D streaks (see Effects — no flying debris that lands).
R7-D4 residual: FIXED. (`s3_sparks.json`)

### 5. Time-of-day separation — NOT VERIFIED on delivered frames (unchanged from R8)

Method: IDENTICAL sample boxes, R8 vs R9, same shot/frame indices
(R8's boxes). Forge wall (#3 f45): R/B 1.385 → **1.374** (unchanged).
Cave wall (#9 f44): 1.661 → **1.661 (pixel-identical means)**.
Forge floor: 1.209 → 1.317; cave floor: identical. Identical-box
forge↔cave wall gap: **0.29 in R9 vs 0.28 in R8 — unchanged.**
Stronger evidence: shot #8 (OTS cave) is **0 px changed** between R8
and R9 — the interior-sky response moves no delivered pixel where
the camera didn't move. The parent's claimed 0.329 gap uses
non-identical, favourably-picked boxes (forge back-wall 1.478 vs
cave upper-wall 1.81 — different wall materials/positions); the
identical-box result governs. The sky-gradient mechanism may be
correct in isolation, but the sky is barely visible in these
interior framings, so delivered-frame TOD separation is what it was
in R8: correct ordering, subtle separation, far from the reference's
strong shifts (deep blue night, pink-orange sunset). R2-V4: PARTIAL,
unchanged. The R10 fix must move WALL/FLOOR tint visibly, not just
the hidden sky gradient.

### 6. Environment detail — PARTIAL (trees branch; grass subtle; bushes still boxes)

- Grass: fields carry visible speckle/tufts/flowers ON INSPECTION
  (`#1 f38` read; 2× tree crop shows dots R8 lacks), field std up
  ~10% (left [9.5,11.6,7.7] → [10.5,12.2,8.7]). BUT the delivered
  establishing frame is **98.3% pixel-identical to R8 in the fields**
  (1.7–1.8% changed px, mean diff ~3): at full-frame distance the
  texture nearly vanishes and the fields still read as flat colour
  planes with speckle.
- Trees: the bare crown DOES branch visibly — R8's 2-limb signpost
  vs R9's 5 staggered limbs with depth (`tree_r8_r9.png`). Still
  sparse/angular (rectangular limbs, no twigs), and from some angles
  (#2) it still reads as a signpost. Bare is script-faithful ("cây
  trụi lá").
- Unchanged weaknesses: bushes are flat green boxes with disc lids
  (clearly box-like at the #2 3/4 angle); the treeline is a flat
  grey-green horizon wall; the road is a flat tan strip; cave walls
  are flat panels; house walls flat beige speckle. The maximum-detail
  review remains outstanding in VISIBLE terms.

### 7. F9 real viewpoint — VERIFIED (12/13 eligible shots moved; pairs differ; fixed within shots)

- R8→R9 mid-frame change fractions: 12 of 13 eligible shots changed
  31–85% (camera moved); exempt shots unchanged as expected (#1
  establishing 1.6% env-only, #4 insert 4.1%, #8 OTS 0.0%, #16 end
  card 0.0%). (`r8_r9_change.json`)
- Same-location pairs (R9 frames): house #11 vs #12 show OPPOSITE
  angles — #11's rug recedes left with the back wall + right doorway,
  #12's recedes right with the left corner + standing lamp
  (`loc_house.png`); #13/#14/#15 each differ again. Cave #9 (frontal)
  vs #10 (angled, pedestal + dark side wall) differ (`loc_cave.png`).
  Forge #3/#5/#6 show three different angles of one room
  (`loc_forge.png`). Village #2's diagonal road/fence reads with real
  depth. Walls, rug perspective, and furniture faces change BY CUT.
- Fixed within shots: wall MAD exactly 0.0 across #11/#12 (every
  12th frame); #3 shows only EMIT-glow pulses (peak 22.5 at f56,
  returning to 0.0) — light, not camera motion.
- ANOMALY (R9-D1, mild): shot #9's characters are pixel-identical to
  R8 (2.1% whole-frame change, all env/glow) — its camera did NOT
  move while every other eligible shot did. #9 shares directive id
  SC03_SH01 with exempt OTS #8; the alternation appears not to cover
  it. Location-level variety still holds (#9 frontal vs #10 angled),
  but "variety across ALL eligible shots" is not literally met.
- F9 systemic gap: CLOSED for viewpoint variety (with the #9
  anomaly noted). The camera_accounting planned poses still report
  azimuth 0 — known reporting gap, not a frame defect.

### 8. Residuals — subtitles FIXED; bun headroom FIXED

- Subtitles: 28 phrases, max **30 chars**, 0 over cap (R8: 3 over);
  min window 0.294 s; windows continuous (mp4_verification: span
  errors −0.005 s, phrase gaps 0.0). One font size confirmed on
  frames: text band y854–888 (35 px) identical in #1/#6/#8/#13. The
  30-char phrase renders single-line, 1,087 px wide, x417–1503, no
  overflow. R2-S1: FIXED.
- Bun: Linh's bun top sits at y45–59 in ALL 91 frames of #3 (navy
  mask discriminated from the brown ceiling) — 45 px+ clear of the
  top edge (R8: ~5 px). Frame f21 read: bun fully visible with real
  headroom, shot still reads MCU (head w_med 250). #12 head tops
  clear at 157 px+. R9-8 bun residual: FIXED. (`s3_bun.json`)

---

## Per-category evidence (present vs absent, score from the absent list)

### Camera — 76

Reference traits (dossier): hard cuts; static shots; mostly medium +
full; face close-ups for expression; object inserts with no character;
~5–6 s shots; (from @giaothucngay30 study) fixed-camera-by-cut.

- PRESENT: hard cuts throughout ✓; camera fixed within every shot
  (wall MAD 0.0) ✓; REAL per-shot viewpoints, changing by cut ✓ (§7);
  framing at labelled scales — establishing 103–122 px, mediums
  173–221 px, reactions 221–323 px, MCUs 229–309 px (head-size
  medians, `head_sizes.json`) ✓; OTS #8 reads ✓; object insert frozen
  with no character ✓; end card correct ✓; no identical staging
  (0/105 mid-frame pairs MAD < 20, min 21.9) ✓; no FG splitting
  (visual) ✓.
- ABSENT: the ~5–6 s reference rhythm — content average 3.8 s, 0
  sub-2 s content shots but nothing over 5.15 s (deliberate, needs
  Mai's call) ✗; shot-mix balance — 5 large-scale reactions + 2 MCUs
  make the draft more close-up-heavy than the reference's
  medium+full dominance ✗ (minor); #9's unchanged frontal camera ✗
  (minor, R9-D1).
- Score: 76. The viewpoint fix closed the largest gap with visible
  resemblance; the rhythm gap is the remaining major absence.

### Character — 82

Reference traits (dossier + static image): big round white head, thick
outline; dot/closed-curve/oval eyes; brows carry expression; small
mouth; thin stick limbs; NO fingers (dossier) / minimal clear fingers
(static image — conflicting anchors); small oval feet; soft shadow;
1–2 flat colours + ONE accessory; flat fills.

- PRESENT: round white head + thick outline — near-match to the
  static reference (`face_side_by_side.png`) ✓; oval eyes + small
  mouth ✓; brows carry expression (slants visible in every face
  strip; expression changes fire, e.g. #13 f40 happy arcs) ✓; thin
  stick limbs ✓; oval feet + soft shadows ✓; distinct palettes +
  one accessory each (bun/scarf, beard/apron, hat) ✓; child scale ✓;
  beard/apron/hat reads ✓; ground strokes gone (visual, all 4
  locations) ✓.
- ABSENT: fingerless stick hands — 3 splayed fingers read claw-like
  in closeups (#10 presenting hand, #9 Ông Ba's hands, walk hands in
  the feet strip) ✗ (light weight — open decision; static ref has
  minimal fingers, dossier has none); costume integration — Linh's
  yellow neck bar floats detached from the body, reading as a
  hovering plank in closeups (R9-D3, pre-existing, surfaced) ✗
  (minor); outline is navy, fill warm cream, vs the ref's near-black
  + pure white ✗ (trivial); head-ratio variation by character ✗
  (deliberate lock, not scored).
- Score: 82. The face is a near-match; the body gaps (fingers, neck
  bar) keep it from the 90s. The R8 86 rewarded the ground-stroke
  fix; the strict ruler prices the remaining visible gaps.

### Animation — 74

Reference traits (dossier): NO walk cycles — pose holds, shifts,
slides; speed from cutting; readability over cycle complexity.
(Loop traits: contact correctness, acting beats, life signs.)

- PRESENT: walk travels (#1 +320 px head track; #7 +261 px
  red-centroid, visually a walk-across + stone pickup) ✓; feet plant
  with shadows, no visible ice-skating (feet strip f30–48) ✓;
  hammer contact (f21: hammer head at the workpiece, burst firing)
  ✓; lift holds (stone at chest, both hands flanking, #5 f34) ✓;
  shield holds (0 px change — travel/crouch/protection intact) ✓;
  pedestal placement holds (stone glowing on the cap, #10 f24) ✓;
  kneel clean (no head contact, §1) ✓; no prop-on-face anywhere
  (visual + audits) ✓; blinks/expression changes fire (#13 f40) ✓;
  gaze alive for Ông Ba/Bé Nam with mutual convergence ✓; head sway
  + mouth animation ✓.
- ABSENT: EVEN gaze — Linh weakest in all 5 reaction shots, visually
  static arcs in #14 ✗ (moderate — the protagonist's face is the
  most prominent); finger-grasp readability (splayed fingers during
  grasps) ✗ (light); walk-cycle micro-readability (knee-bend side,
  arm-leg phase) unmeasured in detail — planting reads OK, phase not
  audited ✗ (unknown, not scored as a gap).
- Score: 74. Every acting beat reads; the life layer is uneven in
  exactly one place (Linh's eyes). The number equals R8's, but the
  meaning tightened: R8's 74 carried an open cheek contact and a
  "locked" third character; R9's 74 carries only the gaze-evenness
  gap.

### Environment — 60

Reference traits (dossier): DETAILED, almost photographic 3D
backgrounds; three depth layers (blurred FG, characters, distant
city/towers/clouds/moon/sun); STRONG time-of-day palettes (deep blue
night, pink-orange sunset); light/shadow/reflection in the 3D
background; soft flat shadow under feet.

- PRESENT: four distinct, readable locations ✓; three depth layers
  in several shots (blurred FG post #1, blurred FG crates #5, FG
  columns framing shots) ✓; pedestal reads as a pedestal ✓; furnace
  flame attached ✓; grass texture + branching bare trees on
  inspection ✓ (§6); tod ORDERING correct (cave warmer than forge)
  ✓; soft shadows ✓; no floating artifacts / dotted seam (visual)
  ✓.
- ABSENT: photographic/detailed 3D backgrounds — walls are flat
  painted fills with repetitive patterns (brick panels, beige
  speckle, flat fields) ✗ (MAJOR — the defining reference trait);
  distant background — no city/towers/clouds/moon/sun, just a flat
  horizon wall ✗ (major); STRONG tod palettes — separation 0.29 R/B,
  unchanged from R8, no deep-blue/pink-orange reads ✗ (major);
  bushes read as flat boxes ✗; cave walls read as flat panels, not
  rock ✗; road reads as a flat strip ✗.
- Score: 60. The locations stage the story and the depth layers
  partly read, but the reference's defining trait — rich, detailed,
  photographic backgrounds — is absent in kind, and the R9 detail
  changes barely reach the delivered frames (§5–6). The R8 69 priced
  the pedestal/tod-ordering fixes; the strict ruler prices the
  missing detail itself.

### Effects — 66

Reference traits (dossier): light/shadow/reflection living in the 3D
background; photographic light play. (Loop traits: spark burst,
gating, glow integration.)

- PRESENT: contact spark burst — 13× pulse, decay, aperiodic field
  ✓ (§4); gating holds (pulse only at contact) ✓; insert glow with
  halo + wall spill, no leg wash ✓; pedestal glow ramp ✓; furnace
  flame with bright core ✓.
- ABSENT: dimensional light play — no reflections, no volumetric
  light, no shadow play in a 3D world; the burst is flat 2D streaks
  that vanish without debris ✗ (major — the reference's light lives
  in the environment, ours is painted on top); no other effect
  families (smoke, dust, water) ✗ (minor — the script doesn't call
  for them).
- Score: 66. The 2D effects are well executed and well gated; the
  reference's dimensional light is absent. The R8 70 priced the
  streak animation; the strict ruler prices the missing dimension.

### Subtitles — 84

Reference traits (dossier): karaoke word-by-word, bold white + thick
black outline, centred lower, 1–2 words at a time. (Short-phrase
format is a DELIBERATE difference — the karaoke style itself is not
scored; execution of the approved format is.)

- PRESENT: all phrases ≤30 chars ✓; one font size on frames (35 px
  text band, identical across shots) ✓; boundaries exact (span
  errors −0.005 s, gaps 0.0, continuous) ✓; no overflow (longest
  phrase 1,087 px, centred) ✓; bold white + thick black outline,
  centred lower — matching the reference's text LOOK ✓; readable
  over every background sampled ✓.
- ABSENT: karaoke word-by-word emphasis ✗ (exempt by Mai's rule —
  noted, not scored); text density — 30-char phrases fill more of
  the lower frame than the reference's 1–2 words, so the image
  breathes less ✗ (minor, a consequence of the approved format).
- Score: 84. Execution of the approved format is complete; the
  remaining distance is the format's own density vs the reference's
  sparse karaoke.

### Audio — 72 (verified axes only; pronunciation UNVERIFIED)

Reference traits (dossier): single narrator (FORBIDDEN by Mai's
first-person rule — not scored); light background music; sparse SFX.

- PRESENT: sync exact — 7/7 lines, max onset error 0.0233 s,
  AV diff 0.003 s, 0 verification failures ✓; levels healthy (peak
  −1.5 dB, RMS −22.3 dB) ✓; both SFX present, onset error −0.005 s
  ✓; 4 ambience beds present in the mix (gap RMS −36.3 dB) ✓;
  3 distinct voices, 0 reuse ✓; end card silent after the line tail
  (digital silence from 59.1 s) ✓; foley footsteps placed (92) ✓.
- ABSENT: MUSIC — no music stem on disk (script BGM: NONE, awaiting
  Mai's BGM decision); the reference has light background music
  throughout ✗ (moderate); PRONUNCIATION, naturalness, and
  mix-by-ear: UNVERIFIED — no listening was performed, and the
  voices are Meta Shortwave stand-ins, not VieNeu ✗ (a whole axis
  unmeasured — this caps the score regardless of the verified axes);
  SFX density — 92 foley placements + 4 beds is busier than the
  reference's sparse implied sounds ✗ (light — a style difference,
  unruled).
- Score: 72. Every verifiable axis holds; the score is capped by the
  missing music and the unmeasured voice axis. NO voice verdict is
  implied anywhere in this scorecard.

---

## Defect status vs the previous scorecard

| Defect | R8 | R9 | Evidence |
|---|---|---|---|
| R2-C1 identical shots | HOLDS | **HOLDS** | 0/105 pairs MAD < 20; min 21.9 |
| R2-C2 framing mismatch | FIXED | **HOLDS** | head bands hold per shot type; #0 310 (fit pullback, still MCU) |
| R2-C3 FG splitting | HOLDS | **HOLDS** | visual: FG frames without splitting in #1/#5/#10 |
| R2-C4 insert claw | PARTIAL | **FIXED** | §3: no hand in 24 frames |
| R2-C5 edge cuts | FIXED | **HOLDS** | bun 45 px+; kneel head bottom ~979, clear |
| R2-C6 pacing | UNCHANGED | **UNCHANGED** | same durations; content avg ~3.8 s vs ref ~5–6 s; needs Mai's call |
| R3-H1 beard/apron | HOLDS | **HOLDS** | visual: beard/apron read in #9/#10 |
| R2-H2 static brows | HOLDS | **HOLDS** | visual: slants + expression changes in face strips |
| R3-H5 hat dome gap | HOLDS | **HOLDS** | visual: join clean in #2/#9 |
| R2-H3 splayed fingers | UNCHANGED | **UNCHANGED** | claw hands in #9/#10/walk; open decision |
| R2-H4 ground lines | FIXED | **HOLDS** | visual: soft shadows only, all locations |
| R2-A1 walk-in-place | HOLDS | **HOLDS** | #1 +320 px, #7 +261 px |
| R2-A2 / R5-A2 hammer gap | HOLDS | **HOLDS** | visual: hammer at workpiece f21 + burst |
| R2-A3 lift/shield | FIXED | **HOLDS** | lift #5 f34; shield 0 px change |
| R2-A4 unsupported | UNCHANGED | **UNCHANGED** | not re-audited; no R9 item touched it |
| R2-V1 cave/pedestal | FIXED | **HOLDS** | #10 f24: stone glowing on cap |
| R2-V2 floating artifacts | HOLDS | **HOLDS** | visual: no sky bar / floaters |
| R2-V3 dotted seam | HOLDS | **HOLDS** | visual: clean floors |
| R2-V4 no time-of-day | PARTIAL | **PARTIAL** | §5: gap 0.29, unchanged; ordering correct |
| R2-F1 glow integration | HOLDS | **HOLDS** | §3 strip: halo + spill, no wash |
| R2-F2 SFX_002/shield | HOLDS | **HOLDS** | SFX in mix; shield intact |
| R2-U1 no ambience/music | PARTIAL | **PARTIAL** | 4 beds hold; no music stem |
| R2-S1 subtitle slack | UNCHANGED | **FIXED** | §8: max 30 ch, boundaries exact |
| R4-L1 blink synchrony | HOLDS | **NOT RE-AUDITED** | visual life signs present (#13 f40); full count not repeated |
| R4-H6 weak child brow | HOLDS | **HOLDS** | visual: slanted brows in strips |
| R4-A5 gaze lock / sway | PARTIAL | **PARTIAL** | §2: Bé Nam alive; Linh weakest |
| R6-D1 hammer over face | HOLDS | **HOLDS** | visual: face clear f21; #0 audit clean |
| R6-D2 insert camera pan | HOLDS | **HOLDS** | insert changes glow-only |
| R6-D3 spark/contact timing | HOLDS | **HOLDS** | §4: pulse f20–26 only |
| R6-D4 hat-brim layering | HOLDS | **HOLDS** | visual: no overlap; #12 tops clear |
| R7-D1 props over own face | FIXED | **HOLDS** | visual + §1 family clean |
| R7-D2 kneel bottom cut | FIXED | **HOLDS** | head bottom ~979 |
| R7-D3 shield scale-pop | FIXED | **HOLDS** | 0 px change |
| R7-D4 frozen spark streaks | FIXED | **FIXED** | §4: burst + aperiodic |
| R8-D1 stone on cheek | NEW mild | **FIXED** | §1: 0 intrusions, positive-controlled |
| R9-D1 #9 camera unmoved | — | **NEW, mild** | §7 anomaly: frontal camera kept |
| R9-D2 env/tod changes invisible | — | **NEW, finding** | §5–6: fields 1.7% px, #8 0 px |
| R9-D3 floating neck bar | — | **NEW, mild** | pre-existing, surfaced: scarf bar hovers |

**Severe:** none. **Medium:** none open.
**Mild:** R2-C6 (residual: rhythm), R2-H3, R2-A4, R2-V4 (partial),
R2-U1 (residual: no music), R4-A5 (partial), R9-D1, R9-D3.
**Systemic (not single defects):** environment flatness (flat 2D fills
vs photographic 3D reference — the largest remaining gap); weak tod
strength; glow-only/flat effects (no dimensional light); gaze
unevenness for the protagonist.
**Confirmed good:** kneel contact clean; insert clean; spark burst +
aperiodicity; real per-shot viewpoints changing by cut; subtitle cap;
bun headroom; framing bands; staging variety; walk travel; acting
beats (lift/shield/pedestal); audio sync/levels/SFX/beds; 3 distinct
voices; Bé Nam gaze alive (R8 artifact verdict overturned twice).

### R9 verdict paragraph

Round 9 delivers the camera the loop has chased since R2: the same
room now reads from genuinely different angles shot by shot — the
house from the left and the right, the forge from three sides, the
village road running diagonally — with the camera fixed inside each
shot and the angle changing by cut, exactly as the reference cuts.
The insert is clean, the strike bursts, the kneel is clear of the
face, the subtitles fit their cap, and the bun clears the frame.
Measured strictly against the reference, what remains is now
concentrated: the environments are still flat painted fills where
the reference is detailed and photographic, the time-of-day shifts
are still whispers where the reference shouts, the light is still
painted on rather than living in the world, and the protagonist's
eyes are the stillest in the cast. Two round-9 mechanisms — the
interior sky response and the grass texture — barely reach the
delivered frames at all, a frame-first warning against counting code
changes as visible progress. The next round's leverage is all in the
visible layer: detail you can see at full-frame distance, daylight
you can feel, and eyes that wander on the face the viewer watches
most.

---

## Round-10 fix list (most impactful first)

1. **Environment detail that SHOWS at full-frame distance
   (systemic).** Bushes that read as bushes (not boxes), a distant
   background (treeline masses with variation, sky interest), rock
   articulation on cave walls, visible detail on house walls. Verify
   on delivered establishing frames at 100% — not on crops, not on
   code paths. The R9 detail changes moved 1.7% of field pixels;
   R10 must move the read.
2. **VISIBLE time-of-day (R2-V4).** Wall/floor tint strength, not
   just the sky gradient (which delivered 0 px in #8): the cave
   afternoon and forge midday must read differently at a glance.
   Verify by identical boxes on delivered frames; target a gap the
   eye notices, toward the reference's strong palettes.
3. **Gaze evenness for Linh (R4-A5).** Visible eye wander for the
   protagonist, including happy-arc faces (arcs must translate
   visibly, or happy faces must keep open eyes longer). Verify std
   ≥ 2 px for every head with the eye-row method + visual strips.
4. **#9 camera anomaly (R9-D1).** The reaction shot sharing a
   directive id with exempt OTS #8 kept its frontal camera. Verify
   the alternation covers it (or document why it is exempt).
5. **Fingers + neck bar (R2-H3 / R9-D3).** Needs Mai's call on
   fingers (dossier: none; static ref: minimal). The neck bar
   should wrap the neck instead of hovering. Present the
   side-by-side (`char_side_by_side.png`) with the decision ask.
6. **Dimensional light (systemic, Effects).** Glow spill that reads
   as 3D light on walls/characters; burst debris with a brief
   landing/persist; light direction consistent between background
   and characters.
7. **Decisions awaiting Mai (do not act unilaterally):** pacing
   toward 5–6 s (R2-C6); BGM/music stem (R2-U1); fingers (R2-H3);
   karaoke vs short-phrase subtitles (already ruled: short-phrase —
   no action).

---

## Method notes / limits

- Largest-coherent-component is the valid head-intrusion detector;
  validated this round by positive control on R8 frames (1,967–3,385
  px reproducing R8-D1) vs 32 px max on R9.
- Gaze: eye-row method ONLY (band ±0.80r / [−0.25r, +0.20r], dark
  sum<250, fill-centroid head centres, ring-validated). Absolute px
  stds are method-sensitive at the 1–3 px level (see §2 note);
  visual strips govern where methods disagree. Character identity by
  left-to-right order, checked against the cast (Linh left with bun,
  Ông Ba middle with beard, Bé Nam right with hat).
- TOD: identical boxes across rounds govern; favourably-picked
  boxes were computed and rejected as non-comparable. The R8
  scorecard's TOD numbers (forge 1.57 / cave 1.72) do not reproduce
  exactly with the stated boxes on the stated frames (this pass:
  1.385/1.661) — likely a frame or aggregation difference in the R8
  pass; the WITHIN-PASS R8→R9 comparison (identical boxes, identical
  method) is what supports the §5 verdict.
- The R8→R9 change fractions mix camera moves, fit pullbacks, and
  content fixes; they evidence THAT shots changed, not WHY. The F9
  verdict rests on the within-R9 location-pair comparisons, not on
  the change fractions.
- Walk travel: the largest-head tracker misreads #7 (Ông Ba stands
  still); the red-centroid + visual evidence governs (+261 px).
- Blink coverage was NOT fully re-audited this round (R8: 37 dips);
  life signs were confirmed visually. Brow slants were NOT
  re-measured by PCA; slants were confirmed visually in face strips.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard. Voices are
  Meta Shortwave stand-ins, not VieNeu.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
  Probe outputs live in `round2/tester/r9_probes/` (this scorecard's
  evidence); the only files written are this scorecard, the probe
  script, and probe outputs under that directory.

Camera 76, Character 82, Animation 74, Environment 60, Effects 66, Subtitles 84, Audio 72.
