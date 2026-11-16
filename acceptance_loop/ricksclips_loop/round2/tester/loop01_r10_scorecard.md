# Loop Test 01 — Round 10 Scorecard (independent tester)

- Draft: job `req_f28d511157dc`, rendered 2026-11-15 via the standard
  flow (validate → analyze → preflight → draft). MP4: 1920×1080,
  24 fps, 62.08 s, 41,608,868 bytes. Verdict: TECHNICAL_PASS /
  CREATIVE_REVIEW_REQUIRED. Script hash `1fe762f0…` (same Loop Test 01
  script as R1–R9; Linh / Ông Ba / Bé Nam; 4 scenes). Drive draft
  `1uIiwykuBsssum5MPfivCcl6NDL4TsJV0`.
- IDENTITY CHECK: the measured job's draft.mp4 is 41,608,868 bytes,
  distinct from R9 (`req_76dd3116401c`, 39,582,921) and from the
  stale-code re-render (`req_804d3a408559`, 39,584,856). Mid-frame
  change fractions vs R9 run 0.35–0.92 across all 16 content shots
  (end card 0.000) — this is fresh R10 code, not the stale render.
- Shot map (17 shots, same layout/durations as R8/R9): #0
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
derives FROM THE ABSENT LIST. Where a score rises vs R9, the rise is
earned by resemblance visible in frames, not by the fact that a fix
landed. Where nothing changed (Subtitles, Audio), the score does not
move.

Scale: 90+ matches the reference; 70–89 recognizably close; 50–69
partial; 30–49 weak; <30 mostly absent/broken. Whole numbers. No
category reaches 90. Mai is the final judge.

## Scores

| Category | R9 | R10 | Δ | Reading |
|---|---|---|---|---|
| Camera | 76 | **78** | +2 | #9 anomaly closed: every eligible shot now has a real viewpoint |
| Character | 82 | **84** | +2 | neck bar fixed; fingers are the only remaining body gap |
| Animation | 74 | **77** | +3 | gaze even: Linh's arcs visibly wander; subtle at full frame |
| Environment | 60 | **67** | +7 | detail now SHOWS at full frame; photographic depth still absent |
| Effects | 66 | **70** | +4 | first dimensional light (floor pool); debris still absent |
| Subtitles | 84 | **84** | 0 | unchanged; execution complete on the approved format |
| Audio | 72 | **72** | 0 | unchanged; music absent, pronunciation unverified |

Nothing reaches 90. The stop-coding gate (≥90 in every category) is
not met.

---

## Round-10 claim verification (each claim checked against DELIVERED frames)

### 1. TOD wall/floor tint — VERIFIED (gap doubled; cave visibly warmer)

Method: IDENTICAL boxes, R9 vs R10, same shot/frame indices, boxes
chosen independently by this tester from reading the frames (NOT
copied from the parent's numbers). Boxes, stated plainly:
forge wall #3 f45 y150:280 x1200:1600; forge floor #3 f5 (glow-free)
y1000:1060 x700:950; cave wall A #9 f44 y30:130 x600:850; cave wall B
#9 f44 y20:120 x150:400; cave floor #9 f44 y950:1050 x600:950.
Crop inspection (`tod_box_crops.png`) confirms every box is plain
wall/floor material in BOTH rounds. (`s_tod_pool_change.json`)

| Box | R9 R/B | R10 R/B | Δ |
|---|---|---|---|
| Forge wall | 1.483 | 1.541 | +0.058 |
| Forge floor (f5) | 1.379 | 1.425 | +0.046 |
| Cave wall A | 1.808 | 2.187 | +0.379 |
| Cave wall B | 1.695 | 2.249 | +0.554 |
| Cave floor | 1.367 | 1.643 | +0.276 |

Forge↔cave wall gap: 0.325 → **0.646** (box A); 0.212 → 0.708
(box B). Cave floor also dims (lum 51.2 → 37.9) as it warms.

CAVEAT (stated plainly, as briefed): #9's camera changed in R10, so
the cave boxes cover DIFFERENT physical wall patches of the same
material in each round — the identical-box discipline is weakened
there. The verdict does not rest on one box: TWO wall boxes plus the
floor all move the same direction (warmer), while the forge — same
camera both rounds — barely moves (midday bake near-neutral by
design). A camera artifact would not produce that pattern. The tint
change is real. It is also still SUBTLE in absolute terms: no
deep-blue night or pink-orange dusk read appears anywhere; the
reference's strong palettes remain absent (see Environment).
R2-V4: improved, still PARTIAL.

### 2. #9 angle fix — VERIFIED (viewpoint genuinely flipped)

R9→R10 mid-frame change: #9 changed **91.9%** of pixels with mean
diff **39.67** — by far the largest mean diff of any shot (next
largest: house dusk shots at ~18–24 from the TOD bake; #8 changed
85.2% at mean 4.92, mostly bake). The frames read as opposite-side
viewpoints: R9 #9 is frontal (flat back wall, three heads in a row);
R10 #9 is angled (dark side wall at right, stepped slabs, capped
boulder, Bé Nam smaller/farther with real depth staging). The R9-D1
anomaly (characters pixel-identical to R8) is gone: all 13 eligible
shots now have real per-shot viewpoints. R9-D1: FIXED.

### 3. Linh gaze — VERIFIED IMPROVED (arcs visibly wander; strips govern)

Method: the VALIDATED eye-row method ONLY — band x ±0.80r, y
[cy−0.25r, cy+0.20r] around head centres derived from delivered-frame
face-colour blobs; dark = R+G+B<250; offset = eye-centroid x minus
head-centre x per frame; std over all frames. Ring-alignment
validation at each mid-frame: 2,926–13,043 dark px in the head-ring
annulus per head (aligned; Ông Ba's counts lower, beard/hair as
before). The R8 band/component detectors, the background gaze script,
tight single-eye boxes, and whole-face diffs were NOT used.
(`gaze_probe.py`, `s_gaze.json`, strips below.)

Per-head std (px), left-to-right tracks (Linh / Ông Ba / Bé Nam
ordering confirmed against the cast):

| Shot | Linh R9 | Linh R10 | Ông Ba R10 | Bé Nam R10 |
|---|---|---|---|---|
| #2 | 2.48 | 3.88 | — | 4.35 |
| #6 | 1.82 | 2.37 | 3.74 | — |
| #9 | 1.91 | 2.28 | 2.99 | 3.79 |
| #13 | 1.52 | 1.83 | 5.71 | 5.00 |
| #14 | 0.95 | 2.81 | 3.99 | 3.96 |

12 of 13 tracks clear the 2 px bar (R9: 9 of 13). Linh #13 reads
1.83 — below the bar — BUT the head-relative strip
(`linh13_gaze_strip.png`) shows her open oval eyes clearly wandering
across the 5 cells, so the numeric underread (fill-centroid method
sensitivity, established in R9 §2) does not overturn the visual
evidence. The #14 strip (`linh14_gaze_strip.png`) is decisive
against R9's: R9's arcs sat at nearly identical positions across 60
frames; R10's arcs visibly rise, fall, and drift left/right relative
to brows and head-ring across the 5 cells. Bé Nam's strip
(`benam9_gaze_strip.png`) shows his ovals wandering; mutual gaze
still converges (Linh mean offsets positive, the pair negative).

HONEST LIMIT: the motion is a few px on a ~300 px head — clearly
visible in the 2× strips, SUBTLE at full-frame viewing distance.
The R9 failure was *static* eyes; that failure is gone. R4-A5:
FIXED in substance, with full-frame subtlety as a stated residual,
not a defect.

### 4. Environment detail at full-frame distance — VERIFIED VISIBLE

Read at 100% on delivered frames (no crops, no code paths):

- #1 village: hedges now read as LOBED FOLIAGE MASSES (3 rounded
  lobes on a low base) vs R9's flat green boxes with disc lids —
  the clearest single-frame improvement in the round. The road is
  speckled packed earth vs R9's flat tan strip. The bare tree
  branches with twigs (still angular/rectangular limbs, but no
  longer a 2-limb signpost). Fields carry grass speckle + flowers
  as in R9. Linh's scarf reads tucked even at this distance.
- #5 forge establishing: reads dimensional — three brick walls,
  furnace + flame, anvil + sparks, workbench, crates, blurred FG
  cubes. Walls are repetitive brick pattern, but the room stages.
- #11 house: interior dressing reads immediately — dado rail with
  dotted trim band, wainscot band, pilaster strip, 4-pane window
  mullions, speckled plaster, wood-grain floor, rug, blurred FG
  post. Dusk warmth visible.
- #10 cave: stepped slab articulation on the back wall, stalagmite
  spike, dark side wall, boulder masses. Still blocky/low-poly, but
  no longer flat panels.
- #12 vs #11: opposite angles of one room hold (rug recedes right,
  window + lamp left, corner right).

LIMIT (R10-D1, mild finding): the sky dressing (clouds/hills) is
mostly OUT of #1's framing — the horizon still reads as a flat wall
with a thin sky sliver; no clouds, hills, city, towers, moon, or sun
are visible in the delivered establishing frame. The R9 lesson
applies to this one mechanism: it does not reach the delivered
frame. R9-D2 (R9's changes invisible) is otherwise CLOSED — R10's
hedge/road/tree/cave/dressing changes all show, and #8 (0 px changed
R8→R9) now changes 85.2%.

### 5. Dimensional light — VERIFIED (floor pool lands and releases)

Method: floor band x450–750, y880–1000 under the anvil, shot #3,
R9 vs R10, same frames. (`s_tod_pool_change.json`)

| Frame | R9 R/B / lum | R10 R/B / lum |
|---|---|---|
| f5–f40 | ~1.15 / ~45 (flat) | ~1.19 / ~46 (flat) |
| f45 | 1.150 / 44.5 | **1.676 / 68.5** |
| f50 | 1.156 / 45.3 | 1.280 / 49.7 |
| f55 | 1.154 / 44.9 | **1.863 / 80.5** |
| f60 | 1.148 / 44.4 | **1.778 / 74.6** |
| f65–f80 | ~1.15 / ~45 (flat) | ~1.18 / ~45 (flat) |

R9's floor band is flat at every frame (control). R10 spikes ONLY
inside the glow window (f45–f60) and releases by f65. Frame #3 f55
read: a warm pool ellipse visibly lands on the floor around the
anvil, spreading under the table; the wall glows; the characters
stand IN the lit floor without being bleached. First dimensional
light in the loop. What is NOT there: burst debris (sparks still
vanish after the streak), reflections, volumetrics, shadow play —
the pool is a soft painted ellipse. Effects rises on the pool alone.

### 6. Neck bar / scarf — VERIFIED FIXED (tucked under the chin)

Method: yellow-mask (scarf colour) bbox vs the face-blob head disc,
R9 vs R10, same frames; plus visual reads. (`s_holds.json`)

| Frame | Width R9 | Width R10 | Yellow top vs head-bottom R9 | R10 |
|---|---|---|---|---|
| #3 f45 | 1.45r | 0.95r | −23 px (floating) | −2 px |
| #9 f44 | 1.46r | 0.95r | −33 px (floating) | −14 px |
| #11 f50 | 1.45r | 0.95r | −19 px (floating) | −5 px |

The head-bottom here is the cream fill; the outline ring extends
~12 px below it, so R10's −2/−14/−5 px readings mean the band sits
against/touching the ring, while R9's −19…−33 px readings left a
real floating gap. Visuals confirm in all three shots: the narrow
band tucks under the chin and tilts with a lean (#0 kneel strip);
the wide hovering plank is gone. R9-D3: FIXED. Fingers were NOT
touched (open decision, untouched as briefed).

### 7. Subtitles — VERIFIED (cap, lines, font hold)

`subtitles.json`: 28 phrases, max **30 chars**, min window 0.294 s,
max gap 0.0 s, font_px **64** on all 7 cues. `mp4_verification`:
span errors −0.005 s, phrase gaps 0.0, continuous. Frames: single
line, centred lower, bold white + thick black outline; text-band
tops consistent at y830–835 across #6/#8/#9/#12/#13 (one font size;
#1's loose-mask bottom includes background pixels — method note).
No overflow; the 30-char phrases render within the frame. R2-S1:
HOLDS FIXED.

### 8. Audio — VERIFIED on sync/levels/SFX ONLY; pronunciation UNVERIFIED

`mp4_verification.json`: passed, 0 failures; 7/7 lines measured,
max onset error **0.0233 s**, AV diff 0.0033 s; both SFX present,
onset error 0.0 s; 7 subtitle spans continuous. Levels measured on
`audio/mix.wav`: peak **−1.5 dB**, mean **−22.3 dB** (identical to
R9 — same mix). 4 ambience beds on disk (crackle/drip/room-tone/
street); 91 foley placements (`foley_sync.json`); 3 distinct voices
(Meta Shortwave stand-ins, NOT VieNeu — `voices_manifest.json`);
end card silent from 58.60 s (silence detect, −50 dB). NO music stem
exists (script BGM: NONE, awaiting Mai's decision). NO LISTENING was
performed: pronunciation, naturalness, and mix-by-ear are
UNVERIFIED, and no voice verdict is implied anywhere in this
scorecard. R2-U1: PARTIAL (beds hold; no music).

---

## R9 holds re-check

- **R8-D1 head clearance (#0): HOLDS.** Largest coherent
  stone-coloured component inside any head disc, all 115 frames:
  max **31 px** (speckle); R8-D1 window f12–23 max 29 px. Stone
  colour measured from the insert frame: (140,136,128). Positive
  control on R8's own #0 frames with the identical detector reads
  **999–2,192 px** at f13/15/21 — reproducing R8-D1 — so the
  detector is valid and R10 is genuinely clean. Visual kneel strip
  (`s0_kneel_strip.png`, f12/15/18/21/23): stone stays clear of the
  cheek in every cell. (First detector attempt used a grey mask
  that missed the warm stone colour and failed its control; it was
  discarded, not reported — see method notes.)
- **Insert claw (#4): HOLDS.** All 24 frames: face-colour px max 119
  (speckle, no heads); visual strip (`insert_strip.png`, f0/6/11/
  17/23): glowing stone on the anvil, animating sparks, ramping
  halo; the right-edge sliver is a wooden crate, not a hand. (A
  loose navy mask read high counts here — it catches dark
  background the glow brightens; the strip governs.)
- **Spark burst + aperiodicity (#3): HOLDS, identical series.**
  Warm-bright mask, R9 ROI/method, f0–40: ambient max 99 px, pulse
  390/609/1,242/1,325/1,006/598/498 peaking f23, 41/41 distinct
  pixel signatures (zero period-18 repeats). (`s_holds.json`)
- **F9 fixed-within-shot cameras: HOLDS.** Wall MAD exactly 0.0
  across #11 (17 samples), #9 side wall (15 samples), #3 forge wall
  (16 samples); #12 primary patch 0.0 with one 0.18 blip. (A second
  #12 patch showed a one-time step — identified as Ông Ba's head
  top leaving the patch in the first 6 frames, i.e. character
  motion, not camera motion; see `s12_region_f0_f12.png`.)
- **Bun headroom (#3): HOLDS.** Bun top y45–59 in all 91 frames
  (identical to R9), 45 px+ clear of the top edge.
- **Staging variety: HOLDS.** 0/136 mid-frame pairs below MAD 20
  (min 21.64). Framing bands hold per shot type: establishing
  91–139 px, mediums 139–262 px, reactions 192–326 px, MCUs 239–
  325 px (head widths, `s_tod_pool_change.json`).
- **Walk travel: HOLDS.** #7 red-centroid travel +126 px f0→end;
  #1 walk-across reads visually. (Different mask from R9's +261 px;
  the two numbers are not directly comparable — travel, not the
  exact figure, is the claim.)
- **Acting beats: HOLD (visual).** Lift #5 f38 (stone at chest),
  shield #12 (disc at Ông Ba's chest), pedestal #10 (stone
  presented toward the cap), hammer contact #3 f21 + burst.
  Blink coverage was NOT fully re-audited (as in R9); life signs
  confirmed visually in the face strips.

---

## Per-category evidence (present vs absent, score from the absent list)

### Camera — 78

Reference traits (dossier): hard cuts; static shots; mostly medium +
full; face close-ups for expression; object inserts with no character;
~5–6 s shots; (from @giaothucngay30 study) fixed-camera-by-cut.

- PRESENT: hard cuts throughout ✓; camera fixed within every shot
  (wall MAD 0.0) ✓; REAL per-shot viewpoints on ALL 13 eligible
  shots, changing by cut ✓ (§2 — the #9 gap is closed); framing at
  labelled scales ✓; OTS #8 reads ✓; object insert frozen with no
  character ✓; end card correct ✓; no identical staging (0/136
  pairs MAD < 20) ✓; no FG splitting (visual) ✓.
- ABSENT: the ~5–6 s reference rhythm — content average 3.8 s, 0
  sub-2 s content shots but nothing over 5.15 s (deliberate, needs
  Mai's call) ✗; shot-mix balance — 5 large-scale reactions + 2 MCUs
  make the draft more close-up-heavy than the reference's
  medium+full dominance ✗ (minor).
- Score: 78. Viewpoint coverage is now complete; the rhythm gap is
  the remaining major absence. The +2 prices only the closed #9
  anomaly — nothing else in this category changed.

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
  scarf now wraps the neck instead of hovering ✓ (§6).
- ABSENT: fingerless stick hands — 3 splayed fingers read claw-like
  in closeups (#10 presenting hand, #9/#12 hands, walk hands) ✗
  (light weight — open decision; static ref has minimal fingers,
  dossier has none); outline is navy, fill warm cream, vs the ref's
  near-black + pure white ✗ (trivial); head-ratio variation by
  character ✗ (deliberate lock, not scored).
- Score: 84. The face is a near-match and the neck bar is fixed;
  fingers are the only remaining visible body gap. The +2 prices
  the scarf fix only.

### Animation — 77

Reference traits (dossier): NO walk cycles — pose holds, shifts,
slides; speed from cutting; readability over cycle complexity.
(Loop traits: contact correctness, acting beats, life signs.)

- PRESENT: walk travels (#7 +126 px red-centroid; #1 walk-across
  reads) ✓; feet plant with shadows, no visible ice-skating ✓;
  hammer contact (f21: hammer head at the workpiece, burst firing)
  ✓; lift holds (stone at chest, #5 f38) ✓; shield holds ✓;
  pedestal placement holds (#10) ✓; kneel clean (0 intrusions,
  §holds) ✓; no prop-on-face anywhere ✓; blinks/expression changes
  fire ✓; gaze alive for ALL heads including Linh's arcs, with
  mutual convergence ✓ (§3); head sway + mouth animation ✓.
- ABSENT: gaze READABILITY at full-frame distance — the wander is
  a few px on a large head, subtle unless zoomed ✗ (mild residual);
  finger-grasp readability (splayed fingers during grasps) ✗
  (light); walk-cycle micro-readability (knee-bend side, arm-leg
  phase) unmeasured in detail — planting reads OK, phase not
  audited ✗ (unknown, not scored as a gap).
- Score: 77. Every acting beat reads and the life layer is now even
  across the cast; the remaining gap is readability at viewing
  distance, not absence of life. The +3 prices the gaze fix; the
  strict ruler holds back more because the motion is subtle
  un-zoomed.

### Environment — 67

Reference traits (dossier): DETAILED, almost photographic 3D
backgrounds; three depth layers (blurred FG, characters, distant
city/towers/clouds/moon/sun); STRONG time-of-day palettes (deep blue
night, pink-orange sunset); light/shadow/reflection in the 3D
background; soft flat shadow under feet.

- PRESENT: four distinct, readable locations ✓; three depth layers
  in several shots (blurred FG post #1, blurred FG crates #5, FG
  columns framing shots, FG post #11/#12) ✓; pedestal reads as a
  pedestal ✓; furnace flame attached ✓; hedges read as foliage,
  road textured, trees branch, cave articulated, interior dressing
  reads — ALL at full-frame distance ✓ (§4); tod ORDERING correct
  with a DOUBLED wall gap (0.33→0.65) ✓ (§1); soft shadows ✓; no
  floating artifacts / dotted seam (visual) ✓.
- ABSENT: photographic/detailed 3D backgrounds — walls are still
  flat painted fills with repetitive patterns (brick panels, beige
  speckle, flat fields) ✗ (MAJOR — the defining reference trait);
  distant background — no city/towers/clouds/moon/sun visible in
  the delivered establishing frame; the horizon is still a flat
  wall, and the sky dressing sits above the frame line ✗ (major,
  R10-D1); STRONG tod palettes — separation doubled but still
  subtle, no deep-blue/pink-orange reads ✗ (major, improved);
  fields still read as flat planes with speckle ✗; trees still
  angular ✗ (minor).
- Score: 67. The largest rise in the round, earned because the
  detail now SHOWS where R9's did not — but the reference's
  defining trait, rich photographic backgrounds with a distant
  layer, is still absent in kind. The strict ruler prices the
  missing kind, not the improved degree.

### Effects — 70

Reference traits (dossier): light/shadow/reflection living in the 3D
background; photographic light play. (Loop traits: spark burst,
gating, glow integration.)

- PRESENT: contact spark burst — 13× pulse, decay, aperiodic field
  ✓ (§holds); gating holds (pulse only at contact) ✓; insert glow
  with halo + wall spill, no leg wash ✓; pedestal glow ramp ✓;
  furnace flame with bright core ✓; floor light pool that lands
  with the glow and releases, characters unbleached ✓ (§5).
- ABSENT: dimensional light play — no reflections, no volumetric
  light, no shadow play; the burst is still flat 2D streaks that
  vanish without debris ✗ (major — the reference's light lives in
  the environment; ours is now painted on the floor as well as on
  top, but still painted); no other effect families (smoke, dust,
  water) ✗ (minor — the script doesn't call for them).
- Score: 70. The pool is the first light that lands IN the world
  rather than on top of it; the burst is still flat and debris-less.
  The +4 prices the pool; the missing dimension still caps the
  category.

### Subtitles — 84

Reference traits (dossier): karaoke word-by-word, bold white + thick
black outline, centred lower, 1–2 words at a time. (Short-phrase
format is a DELIBERATE difference — the karaoke style itself is not
scored; execution of the approved format is.)

- PRESENT: all phrases ≤30 chars ✓; one font size on frames and in
  data (64 px) ✓; boundaries exact (span errors −0.005 s, gaps 0.0,
  continuous) ✓; no overflow ✓; bold white + thick black outline,
  centred lower — matching the reference's text LOOK ✓; readable
  over every background sampled ✓.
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
  AV diff 0.0033 s, 0 verification failures ✓; levels healthy (peak
  −1.5 dB, RMS −22.3 dB) ✓; both SFX present, onset error 0.0 s ✓;
  4 ambience beds present in the mix ✓; 3 distinct voices, 0 reuse
  ✓; end card silent after the line tail (silence from 58.60 s) ✓;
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
- Score: 72. Unchanged — the mix is identical to R9's on every
  measured axis. The score stays capped by the missing music and
  the unmeasured voice axis. NO voice verdict is implied anywhere
  in this scorecard.

---

## Defect status vs the previous scorecard

| Defect | R9 | R10 | Evidence |
|---|---|---|---|
| R2-C1 identical shots | HOLDS | **HOLDS** | 0/136 pairs MAD < 20; min 21.64 |
| R2-C2 framing mismatch | HOLDS | **HOLDS** | head bands hold per shot type |
| R2-C3 FG splitting | HOLDS | **HOLDS** | visual: FG frames without splitting in #1/#5/#11 |
| R2-C4 insert claw | FIXED | **HOLDS** | §holds: no hand in 24 frames |
| R2-C5 edge cuts | HOLDS | **HOLDS** | bun 45 px+; kneel head clear |
| R2-C6 pacing | UNCHANGED | **UNCHANGED** | same durations; content avg ~3.8 s vs ref ~5–6 s; needs Mai's call |
| R3-H1 beard/apron | HOLDS | **HOLDS** | visual: beard/apron read in #9/#10/#12 |
| R2-H2 static brows | HOLDS | **HOLDS** | visual: slants + expression changes in face strips |
| R3-H5 hat dome gap | HOLDS | **HOLDS** | visual: join clean in #9/#12 |
| R2-H3 splayed fingers | UNCHANGED | **UNCHANGED** | claw hands in #9/#10/#12; open decision |
| R2-H4 ground lines | HOLDS | **HOLDS** | visual: soft shadows only, all locations |
| R2-A1 walk-in-place | HOLDS | **HOLDS** | #7 +126 px red-centroid; #1 walk reads |
| R2-A2 / R5-A2 hammer gap | HOLDS | **HOLDS** | visual: hammer at workpiece f21 + burst |
| R2-A3 lift/shield | HOLDS | **HOLDS** | lift #5 f38; shield #12 |
| R2-A4 unsupported | UNCHANGED | **UNCHANGED** | not re-audited; no R10 item touched it |
| R2-V1 cave/pedestal | HOLDS | **HOLDS** | #10: stone presented toward cap; cave articulated |
| R2-V2 floating artifacts | HOLDS | **HOLDS** | visual: no sky bar / floaters |
| R2-V3 dotted seam | HOLDS | **HOLDS** | visual: clean floors |
| R2-V4 no time-of-day | PARTIAL | **PARTIAL (improved)** | §1: gap doubled 0.33→0.65; still subtle vs reference |
| R2-F1 glow integration | HOLDS | **HOLDS** | halo + spill + pool, no wash |
| R2-F2 SFX_002/shield | HOLDS | **HOLDS** | SFX in mix; shield intact |
| R2-U1 no ambience/music | PARTIAL | **PARTIAL** | 4 beds hold; no music stem |
| R2-S1 subtitle slack | FIXED | **HOLDS** | §7: max 30 ch, boundaries exact |
| R4-L1 blink synchrony | NOT RE-AUDITED | **NOT RE-AUDITED** | visual life signs present; full count not repeated |
| R4-H6 weak child brow | HOLDS | **HOLDS** | visual: slanted brows in strips |
| R4-A5 gaze lock / sway | PARTIAL | **FIXED (residual: full-frame subtlety)** | §3: arcs wander; 12/13 tracks ≥2 px |
| R6-D1 hammer over face | HOLDS | **HOLDS** | visual: face clear f21; #0 audit clean |
| R6-D2 insert camera pan | HOLDS | **HOLDS** | insert changes glow-only |
| R6-D3 spark/contact timing | HOLDS | **HOLDS** | §holds: pulse f20–26 only |
| R6-D4 hat-brim layering | HOLDS | **HOLDS** | visual: no overlap; #12 tops clear |
| R7-D1 props over own face | HOLDS | **HOLDS** | visual + §holds clean |
| R7-D2 kneel bottom cut | HOLDS | **HOLDS** | head bottom clear |
| R7-D3 shield scale-pop | HOLDS | **HOLDS** | shield reads stable in #12 |
| R7-D4 frozen spark streaks | FIXED | **HOLDS** | §holds: burst + aperiodic, identical series |
| R8-D1 stone on cheek | FIXED | **HOLDS** | §holds: 31 px max, control 999–2,192 |
| R9-D1 #9 camera unmoved | NEW mild | **FIXED** | §2: 91.9% changed, opposite-side viewpoint |
| R9-D2 env/tod changes invisible | NEW finding | **CLOSED** | §4–5: R10 changes show on delivered frames |
| R9-D3 floating neck bar | NEW mild | **FIXED** | §6: band tucked, 0.95r wide |
| R10-D1 sky dressing out of frame | — | **NEW, mild finding** | §4: clouds/hills not visible in delivered #1 framing |

**Severe:** none. **Medium:** none open.
**Mild:** R2-C6 (residual: rhythm), R2-H3, R2-A4, R2-V4 (partial,
improved), R2-U1 (residual: no music), R10-D1.
**Systemic (not single defects):** environment flatness (flat 2D fills
vs photographic 3D reference — still the largest remaining gap,
though narrowed); weak tod strength (improved, still subtle);
glow-only/flat effects (pool added, debris/volumetrics absent);
gaze readability at full-frame distance (life present, subtle).
**Confirmed good:** kneel contact clean; insert clean; spark burst +
aperiodicity; real per-shot viewpoints on ALL eligible shots changing
by cut; subtitle cap; bun headroom; framing bands; staging variety;
walk travel; acting beats (lift/shield/pedestal); audio sync/levels/
SFX/beds; 3 distinct voices; gaze alive for all heads; scarf tucked;
TOD gap doubled; floor light pool lands and releases.

### R10 verdict paragraph

Round 10 is the first round in which every fix it attempted actually
reaches the delivered frames: the cave is warmer by a doubled
wall-gap, the ninth shot finally looks from the other side of the
room, the protagonist's happy arcs wander instead of sitting still,
the hedges are bushes and the road is earth and the house walls carry
real dressing, the glow lands on the floor the characters stand on,
and the yellow plank under Linh's chin is a scarf again. Measured
strictly against the reference, what remains is now concentrated in
the world itself: the backgrounds are still flat painted fills where
the reference is detailed and photographic, the horizon is still a
blank wall where the reference shows a distant world, the daylight
shifts are still whispers where the reference shouts, and the light
is still painted on — on the floor now, but still painted. The
camera, the characters, and the acting are recognizably close; the
world they stand in is not yet.

---

## Round-11 fix list (most impactful first)

1. **Distant background that REACHES the frame (R10-D1, systemic
   Environment).** Clouds/hills — and, toward the reference, a
   distant layer (treeline masses with variation, towers, sun/moon)
   — must be VISIBLE in the delivered establishing framing (#1 at
   100%), not sitting above the frame line. Reframe or reposition
   the dressing into the delivered camera's view. Verify on #1, not
   on an env-only render.
2. **Background richness toward photographic (systemic
   Environment).** Wall/floor material variation beyond repetitive
   flat patterns (brick panels, beige speckle, flat fields) — the
   largest remaining resemblance gap. The R10 dressing proved
   geometry reads; the next step is surface richness.
3. **Stronger time-of-day (R2-V4).** Push the wall/floor tint
   further toward reference-strength palettes: the dusk house and
   afternoon cave must read differently from midday forge AT A
   GLANCE, toward deep-blue/pink-orange. Verify by identical boxes
   on delivered frames.
4. **Burst debris + light play (systemic Effects).** Debris with a
   brief landing/persist after the strike; shadow play and
   reflection so light lives in the world rather than being painted
   on it. The pool proved the floor can carry light — extend the
   same thinking to the burst.
5. **Gaze readability at full-frame distance (R4-A5 residual).**
   Larger or more readable eye travel for the protagonist, or
   expression-change emphasis that reads un-zoomed. Verify at 100%
   viewing distance, not on 2× strips.
6. **Decisions awaiting Mai (do not act unilaterally):** pacing
   toward 5–6 s (R2-C6); BGM/music stem (R2-U1); fingers (R2-H3);
   karaoke vs short-phrase subtitles (already ruled: short-phrase —
   no action).

---

## Method notes / limits

- Job identity verified by file size + frame-change fractions before
  scoring; the stale-code job `req_804d3a408559` was never measured.
- TOD: identical boxes across rounds govern; the cave boxes carry
  the stated camera-change caveat, mitigated by two boxes + floor
  agreeing and the same-camera forge barely moving. My forge-wall
  R9 reading (1.483) differs from R9's own R9 reading (1.374) —
  different box; the WITHIN-PASS R9→R10 comparison (identical boxes,
  identical method) is what supports the §1 verdict.
- Gaze: eye-row method ONLY (band ±0.80r / [−0.25r, +0.20r], dark
  sum<250, fill-centroid head centres, ring-validated). Absolute px
  stds are method-sensitive at the 1–3 px level (see R9 §2 note);
  visual strips govern where methods disagree — applied here to
  Linh #13 (1.83 px, strip shows clear wander). Character identity
  by left-to-right order, checked against the cast.
- Head intrusion: largest-coherent-component with the MEASURED stone
  colour (140,136,128), validated by positive control on R8 frames
  (999–2,192 px). An earlier grey-mask attempt failed its control
  (33–38 px on R8) and was discarded; the reported numbers come
  only from the validated detector.
- Insert: the loose navy mask read high counts (dark background
  brightened by the halo ramp); the face-px count (119 max) and the
  visual strip govern the clean verdict.
- Wall MAD: one #12 patch showed a one-time step, identified as
  Ông Ba's head top leaving the patch (character motion, not camera
  motion); the primary patches read exactly 0.0.
- Walk travel: red-centroid mask differs from R9's; the +126 px
  figure is not directly comparable to R9's +261 px. Travel, not
  the exact figure, is the claim.
- Subtitle band heights use a loose white mask; #1's bottom row
  includes background pixels. The one-font-size claim rests on
  `subtitles.json` (64 px, all cues) + consistent band tops.
- Blink coverage was NOT fully re-audited (as in R9). Brow slants
  were NOT re-measured by PCA; confirmed visually in face strips.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard. Voices are
  Meta Shortwave stand-ins, not VieNeu.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
  Probe outputs live in `round2/tester/r10_probes/` (this
  scorecard's evidence: `probe1_tod_pool.py`, `probe2_holds.py`,
  `gaze_probe.py`, `s_tod_pool_change.json`, `s_gaze.json`,
  `s_holds.json`, `s_intrusion_misc.json`, TOD box crops,
  gaze strips, insert strip, kneel strip); the only files written
  are this scorecard, the probe scripts, and probe outputs under
  that directory.

Camera 78, Character 84, Animation 77, Environment 67, Effects 70, Subtitles 84, Audio 72.
