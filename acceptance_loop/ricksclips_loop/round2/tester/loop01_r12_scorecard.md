# Loop Test 01 — Round 12 Scorecard (independent tester)

- Draft: job `req_e07ea01471d1`, rendered 2026-11-15 via the standard
  flow (validate → analyze → preflight → draft). MP4: 1920×1080,
  24 fps, 62.08 s, 41,548,512 bytes. Verdict: TECHNICAL_PASS /
  CREATIVE_REVIEW_REQUIRED. Script hash `1fe762f0…` (same Loop Test 01
  script as R1–R11; Linh / Ông Ba / Bé Nam; 4 scenes). Drive draft
  `1R6mp75NG90dDr-Y1jtt6LQ68LBF1hXpn`.
- IDENTITY CHECK: the measured job's draft.mp4 is 41,548,512 bytes,
  distinct from R11 (`req_112d2037105e`, 41,318,201). Mid-frame
  change fractions vs R11: #1 0.126 (mean diff 31.14, distant
  layers), #11–#15 0.144–0.221 (dusk TOD + window lights + gaze),
  #0 0.099 (distant layers in the outdoor MCU background), #3 0.004,
  all other content shots 0.000–0.005 (gaze-only), end card 0.000.
  Frame count 1478, identical structure (17 shots, same durations).
  This is fresh R12 code, not a re-render of R11.
- Shot map (17 shots, same layout/durations as R8–R11): #0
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
derives FROM THE ABSENT LIST. Where a score rises vs R11, the rise is
earned by resemblance visible in frames, not by the fact that a fix
landed. Where nothing changed (Camera, Character, Subtitles, Audio),
the score does not move.

Scale: 90+ matches the reference; 70–89 recognizably close; 50–69
partial; 30–49 weak; <30 mostly absent/broken. Whole numbers. No
category reaches 90. Mai is the final judge.

## Scores

| Category | R11 | R12 | Δ | Reading |
|---|---|---|---|---|
| Camera | 79 | **79** | 0 | unchanged; framing identical |
| Character | 84 | **84** | 0 | unchanged |
| Animation | 78 | **79** | +1 | dwell demonstrates on oval tracks; arcs still unverified |
| Environment | 72 | **75** | +3 | three depth layers now complete in kind; still primitive |
| Effects | 72 | **74** | +2 | window light pools — first source-tied light structure |
| Subtitles | 84 | **84** | 0 | unchanged; byte-identical data |
| Audio | 72 | **72** | 0 | unchanged; music absent, pronunciation unverified |

Nothing reaches 90. The stop-coding gate (≥90 in every category) is
not met.

---

## Round-12 claim verification (each claim checked against DELIVERED frames)

### 1. Background richness: ridges + skyline + FG foliage — VERIFIED (present in #1/#0; no interior leaks)

Read at 100% on delivered frames (no crops, no code paths):

- #1 establishing (f38): FIVE–SIX overlapping hill domes in two
  depth rows (far ridge row behind the near row), grey
  house/tower/spire silhouettes rising above the treeline (gabled
  roofs + a pointed spire, centre and right), flat white blob
  clouds, and large dark BLURRED foliage masses in both top
  corners. The cottage, treeline, hedges, road, and fields read as
  in R11. The distant world is now layered, and the dossier's
  "distant city/towers" trait exists in basic silhouette form.
- #0 MCU (f57): the same layered hills + skyline tower/house
  silhouettes + clouds now fill the outdoor background behind the
  kneeling Linh (explains #0's 0.099 change fraction). No
  intrusion on the characters.
- #2 (f43) and #7 (f34): NO foliage intrusion — closer shots stay
  clean; the FG foliage appears only in the wide shots.
- Interiors checked for skyline leaks: #5 forge establishing
  (brick room, furnace, FG crates — no skyline), #3 forge (brick
  walls, anvil, sparks — no leak), #8 cave OTS (rock slabs, torch,
  shield — no leak), #11 house (walls occlude; window shows flat
  pink glass, no silhouette). NO LEAKS anywhere.

HONEST LIMITS: the hills are still smooth grey-green domes (now
layered, still domes); the clouds are still flat white blobs; the
skyline is flat grey silhouettes with no detail; the FG foliage
reads as AMORPHOUS DARK BLOBS, not leafy branches — large, dark,
and unrecognizable as vegetation up close (see R12-D1). The layer
structure is now complete; the richness within each layer is still
absent (see Environment, R11-D2 narrowed).

### 2. Stronger TOD + the sky-band question — PARTIAL (dusk glass/walls stronger; gaps flat; sky reads)

SKY-BAND ADJUDICATION. ATLAS reported the #1 sky-band metric
dropping 260 px → 120 px and called it a metric artifact. My
independent re-measurement reproduces both numbers exactly (all 11
samples: R11 260 px, R12 120 px). The fuller picture
(`probe1b_sky_read.py`, `s_sky_read.json`):

| #1, top 260 px | R11 | R12 |
|---|---|---|
| Full-width row-block band | 260 px | 120 px |
| Sky-blue pixel fraction, full width | 0.736 | 0.335 |
| Sky-blue pixel fraction, centre x600–1320 | 0.553 | 0.294 |

The visible sky area genuinely HALVED — this is not purely a
metric artifact: the upper band is now occupied by taller/more hill
domes, the skyline, repositioned clouds, and the dark FG foliage
in the corners. BUT the sky still READS: the delivered #1 frame
shows clear blue sky across the top centre between the foliage
blobs and above the hills, with clouds fully in frame. The camera
framing is unchanged (head widths identical, §holds). Verdict: the
trade bought the distant layer at the cost of open-sky expanse;
the sky reads, the expanse is reduced. No framing regression.
(`sky_shot1_R11_top_R12_bottom.png`)

TOD BOXES. Method: IDENTICAL boxes, R11 vs R12, same shot/frame
indices — the same boxes as R11's probe, re-verified by crop
inspection (`probe2_tod.py`, `s_tod.json`, `tod_crops_sheet.png`).
Cameras unchanged on #3/#9/#11, so the identical-box discipline
is clean.

| Box | R11 R/B | R12 R/B | Δ | R11 lum | R12 lum |
|---|---|---|---|---|---|
| Dusk wall mid #11 f50 | 2.955 | 3.026 | +0.071 | 77.9 | 82.7 |
| Dusk wall left #11 f50 | 2.321 | 2.523 | +0.202 | 53.6 | 66.5 |
| Dusk floor #11 f50 (far-left control) | 4.232 | 4.232 | 0.000 | 42.2 | 42.3 |
| Dusk window glass #11 f50 | 2.033 | 1.758 | −0.275 | 70.1 | **117.4** |
| Cave wall A #9 f44 | 2.640 | 2.600 | −0.040 | 45.3 | 44.7 |
| Cave floor #9 f44 | 2.074 | 2.074 | 0.000 | 36.5 | 36.5 |
| Forge wall #3 f45 (midday control) | 1.510 | 1.477 | −0.033 | 51.7 | 51.0 |
| Forge floor #3 f5 (control) | 1.411 | 1.399 | −0.012 | 52.7 | 52.4 |
| Village hedge/field #2 f40 (morning control) | 1.368 | 1.368 | 0.000 | 95.0 | 95.0 |

Cross-tod wall gaps: cave−forge 1.130 → **1.123** (flat);
dusk−forge 1.445 → **1.549** (+0.104). The controls are flat, so
the dusk changes are real tod effects, not a global shift.

The window glass is the dramatic change, and R/B alone misleads
here: the panes got MUCH brighter (+47.3 lum) and read PINK at a
glance in the frame read (R11's were warm brown), because the
unshaded glass now shows the bright dusk-sky blend. The dusk walls
are warmer AND brighter (left wall +12.9 lum).

AT-A-GLANCE TEST: the dusk house now has a glowing pink window and
a warmer room, and it reads "evening" more clearly than R11 — but
the absolute look is still "warm brown room", not the reference's
pink-orange sunset, and the cross-tod palette separation did NOT
widen this round (gaps flat). The dusk strengthening came from the
glass and the pools (§3), not from the palette. R2-V4: improved in
the dusk interior, STALLED on palette separation, still PARTIAL.

### 3. Window light pools — VERIFIED (spatially-varying warm light, zero far control)

Method: the TESTER'S OWN boxes, chosen from reading the delivered
R12 #11 f50 frame (window at x~1530–1660), identical boxes both
rounds, every box verified by crop inspection to hold identical
content in both rounds (`probe2b_pools.py`, `s_pools.json`,
`pool_crops_sheet.png`). These boxes differ from ATLAS's; the
result agrees with his in substance.

| Box (own) | R11 R | R12 R | ΔR | R11 lum | R12 lum |
|---|---|---|---|---|---|
| Rug, window side | 93.2 | 108.1 | **+14.9** | 53.8 | 61.6 |
| Rug, centre-left | 114.7 | 135.6 | **+20.9** | 64.8 | 75.8 |
| Wood floor, window side | 67.2 | 85.1 | **+17.9** | 39.5 | 48.5 |
| Wall by window | 118.8 | 127.8 | +9.0 | 78.1 | 83.0 |
| Dark floor, far-left (control) | 74.1 | 74.1 | **0.0** | 43.2 | 43.2 |

The pool is real and spatial: the window half of the room
brightens and warms substantially (+15–21 R on rug/floor, R/B
+0.36 on the window-side floor) while the far-left floor is
EXACTLY unchanged (0.0 on every channel). This is not a global
shift. NUANCE (stated plainly): the centre-left rug brightened
more (+20.9) than the window-side rug (+14.9) — the lamp also
contributes to the room's light, so the gradient is window-half
vs far-side, not a clean monotonic falloff from the window alone.
At full frame, the rug glows warm rose and the floor gradient
reads. The first source-tied light structure in the draft.

### 4. Gaze dwell — PARTIAL (demonstrates on ovals; NOT on arcs — R11-D1 stays open, narrowed)

Method: TWO pixel methods, both using PER-FRAME head centres from
face-colour blobs (sway-compensated by construction). Fixed head
centres, tight single-eye boxes, and whole-face diffs were NOT
used. Method A: the validated centroid step analysis (band
x ±0.80r, y [−0.25r, +0.20r], dark sum<250; a 0.25 s dwell with
1-frame snaps should show ~5-frame runs of <0.5 px steps
punctuated by single large jumps). Method B (new, independent):
head-aligned eye-band diffs — the eye band resampled to a fixed
grid in head-centred/r-normalised coordinates; low diffs = the
aligned eyes are near-identical (a fixation), spikes = snaps or
blinks. (`probe4_gaze.py`, `probe4b_dwell.py`, `s_gaze.json`,
`s_dwell.json`)

Wander size (validated method; my R11 re-run reproduces R11's
published stds exactly, so the method is calibrated):

| Shot | Linh R11 | Linh R12 | Ông Ba R12 | Bé Nam R12 |
|---|---|---|---|---|
| #2 | 4.26 | 5.30 | — | 5.43 |
| #6 | 2.40 | 2.47 | 5.51 | — |
| #9 | 2.44 | **2.16** | 5.95 | 4.84 |
| #13 | 1.96 | 2.03 | 6.73 | 6.68 |
| #14 | 3.23 | **3.21** | 5.42 | 4.98 |

11 of 13 tracks rise, but Linh's own two key tracks do NOT: #9
falls (−0.28) and #14 is flat (−0.02). The amplitude increase is
not cleanly verified for the protagonist's tracks.

Dwell structure:

| Track (eyes) | Method A: longest <0.5px run, R11 → R12 | runs ≥5, R11 → R12 | snaps >3px, R11 → R12 | Method B: longest low-diff run, R11 → R12 |
|---|---|---|---|---|
| Linh #14 (arcs) | 3 → **3** | 0 → **0** | 16 → 14 | 9 → 5 |
| Linh #13 (ovals) | 7 → **12** | 1 → **4** | 5 → 8 | 3 → 4 |
| Bé Nam #9 (ovals) | 8 → 8 | 2 → 2 | 6 → **11** | 6 → 5 |

On the OVAL tracks, the dwell+snaps pattern now demonstrates in
pixels: #13's longest hold-run nearly doubled (7→12 frames) with
four ≥5-frame runs, and #9's snap count nearly doubled (6→11).
On the ARC track (#14, Linh's happy arcs — the case R11-D1 was
filed on), there is NO hold signature by either method: longest
run 3 frames in both rounds, zero ≥5-frame runs, median step
barely moved (1.24→1.12 px), and the aligned-band low-run
SHRANK (9→5). The dense 1× strip (f30–41) shows the arcs drifting
in small steps with a blink at f40–41 — no visible hold-then-jump
structure. The 1× strips confirm the split: the ovals translate
clearly across cells (distinct looks), the arcs shift only
subtly. R11-D1: NARROWED to the arcs, still OPEN. The mechanism
works where the eyes are ovals; the happy arcs remain the
unreadable case. R4-A5: residual narrowed, not closed.

### 5. R11-D2 distant layer primitive — NARROWED, still OPEN

The distant layer is now layered (two hill rows + skyline + FG
fringe, §1) where R11 had one dome row — but the KIND is still
primitive: smooth dome hills with soft shading, flat-blob clouds,
flat grey skyline silhouettes, amorphous FG blobs. No city detail,
no sun/moon, no photographic richness. The finding narrows from
"primitive single layer" to "layered but primitive"; it does not
close.

### 6. Subtitles — VERIFIED (cap, lines, font hold; data byte-identical)

`subtitles.json` is BYTE-IDENTICAL to R11's (md5 match): 7 cues,
28 phrases, max **30 chars**, min window 0.294 s. Rendered
subtitle bands measured on frames are pixel-identical to R11's
(#1 f38: y834–902; #8 f40: y830–902; #13 f60: y834–902 — one size,
same placement). `mp4_verification`: passed, 0 failures. Frames:
single line, centred lower, bold white + thick black outline; no
overflow. R2-S1: HOLDS FIXED. (Method note: the adapted probe5
subtitle walk found nothing because `subtitles.json` carries
`phrases` lists, not `text`/`font_px` keys; subtitles were
measured by `probe5b_holds2.py` from the real structure. The
numbers match R11's published values exactly.)

### 7. Audio — VERIFIED on sync/levels/SFX ONLY; pronunciation UNVERIFIED

Voice stems are BYTE-IDENTICAL to R11's (`dialogue.wav`,
`narration.wav`, `footsteps.wav` — md5 match). Mix levels
identical: peak **−1.5 dB**, RMS **−22.3 dB**; end-card tail RMS
−69.8 dB (R11: −65.3 — still silent). `mp4_verification` passed,
0 failures. 3 distinct voices (Meta Shortwave stand-ins, NOT
VieNeu). NO music stem exists (script BGM: NONE, awaiting Mai's
decision). NO LISTENING was performed: pronunciation,
naturalness, and mix-by-ear are UNVERIFIED, and no voice verdict
is implied anywhere in this scorecard.

HOLD NUANCE (stated plainly): the MIX is not byte-identical —
`mix.wav`, `foley.wav`, `ambience.wav`, and the synth beds differ
at the sample level (max diff ~50% FS on the mix) while peak/RMS,
lengths, and voice stems are identical. The noise-based beds
(crackle, metal strike, room tone, stone crack, street bed) are
re-synthesized per render; only the drip bed matched. Same bed
kinds, same levels, different noise — a pipeline
non-determinism note (R12-D2), not a resemblance change. The
"audio identical" hold is therefore PARTIAL in the byte sense and
FULL in every audible-verified axis (voices, sync, levels). R2-U1:
PARTIAL (beds hold; no music).

---

## R11 holds re-check

- **#9 viewpoint flip (R9-D1): HOLDS.** Change fraction vs R11
  only 0.002 — the camera is unchanged from the flipped view.
  Visual read: angled viewpoint, dark side wall, stepped slabs,
  pedestal with stone, Bé Nam smaller/farther. All 13 eligible
  shots keep real per-shot viewpoints.
- **Scarf fit (R9-D3): HOLDS, identical numbers.** Yellow-mask
  bbox vs head disc: 0.95r wide, gap +5 px — exactly R11's
  readings. Visuals confirm the band tucks under the chin.
- **R8-D1 head clearance (#0): HOLDS, clean.** Stone-colour
  detector (140,136,128), largest coherent component inside any
  head disc, all 115 frames: max **0 px**. Positive control on
  R8's own #0 frames reads **980–2,172 px**, reproducing R8-D1 —
  the detector is valid and R12 is genuinely clean.
- **Insert claw (#4): HOLDS.** All 24 frames: face-colour px max
  133 (speckle, no heads; R11: 121).
- **Spark burst + aperiodicity (#3): HOLDS, identical.** Warm-bright
  mask, R9 ROI/method, f0–40: ambient max 99 px, pulse peaking f23
  at 1,756 px, 41/41 distinct signatures — exactly R11's numbers.
- **Burst debris (#3): HOLDS, frame-identical.** Warm-mask series
  over all 91 frames is IDENTICAL to R11's, value for value
  (f35/40/45: 1,046/979/1,043; f60: 60). Lands, persists, cools,
  expires — unchanged.
- **F9 fixed-within-shot cameras: HOLDS.** Wall MAD exactly 0.0
  across #11, #9 side wall, and #3 forge wall patches.
- **Bun headroom (#3): HOLDS.** Bun top y45–59 in all 91 frames,
  identical to R11.
- **Framing bands: HOLD, identical.** Head widths on mid-frames
  match R11 exactly on all 8 sampled shots (#1: 106/141 px, #5:
  120/154 px, #9: 193/275/323 px, #14: 192/275/324 px, …).
- **Staging variety: HOLDS.** 0/120 mid-frame pairs below MAD 20
  (min 24.98; R11: 24.76).
- **Walk travel: HOLDS.** #7 red-centroid travel +316 px f0→end
  (R11: +315 px, same mask).
- **Acting beats: HOLD (visual).** Lift #5 f38 (stone at chest),
  shield #8/#9 (disc at Ông Ba's chest), pedestal #9/#10 (stone
  presented), hammer contact #3 + burst + debris, kneel #0 clean.
  Blink coverage was NOT fully re-audited (as in R11); a blink is
  visible in the dense gaze strip (f40–41) and life signs
  confirmed visually.
- **Floor light pool: HOLDS.** The pool mechanism is unchanged;
  the debris series shows the pool window (f45–60) still behaves
  (R11 control values identical at f60+).

---

## Per-category evidence (present vs absent, score from the absent list)

### Camera — 79

Reference traits (dossier): hard cuts; static shots; mostly medium +
full; face close-ups for expression; object inserts with no character;
~5–6 s shots; (from @giaothucngay30 study) fixed-camera-by-cut.

- PRESENT: hard cuts throughout ✓; camera fixed within every shot
  (wall MAD 0.0) ✓; REAL per-shot viewpoints on ALL 13 eligible
  shots, changing by cut ✓; framing at labelled scales, identical
  head widths to R11 ✓; OTS #8 reads ✓; object insert frozen with
  no character ✓; end card correct ✓; no identical staging (0/120
  pairs MAD < 20) ✓; establishing shots frame the distant world
  ✓ (§1).
- ABSENT: the ~5–6 s reference rhythm — content average 3.8 s, 0
  sub-2 s content shots but nothing over 5.15 s (deliberate, needs
  Mai's call) ✗; shot-mix balance — 5 large-scale reactions + 2 MCUs
  make the draft more close-up-heavy than the reference's
  medium+full dominance ✗ (minor).
- Score: 79. Unchanged — nothing in this category moved (cameras
  and framing are pixel-identical to R11), so the score does not
  move. The distant-layer gain is priced under Environment, where
  it belongs.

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

### Animation — 79

Reference traits (dossier): NO walk cycles — pose holds, shifts,
slides; speed from cutting; readability over cycle complexity.
(Loop traits: contact correctness, acting beats, life signs.)

- PRESENT: walk travels (#7 +316 px red-centroid; #1 walk-across
  reads) ✓; feet plant with shadows, no visible ice-skating ✓;
  hammer contact + burst + debris ✓; lift holds (stone at chest,
  #5 f38) ✓; shield holds ✓; pedestal placement holds (#9/#10) ✓;
  kneel clean (0 intrusions) ✓; no prop-on-face anywhere ✓;
  blinks/expression changes fire ✓; gaze alive for ALL heads,
  larger on 11/13 tracks ✓ (§4); DWELL STRUCTURE NOW
  DEMONSTRATED IN PIXELS on the oval tracks (#13 hold-runs,
  #9 snap counts) — fixations read as distinct looks there ✓ (§4);
  head sway + mouth animation ✓.
- ABSENT: gaze dwell on the HAPPY ARCS — no hold signature on
  Linh #14 by either method, and her #9/#14 wander stds are flat
  to down; the arcs remain subtle at full-frame distance ✗ (mild
  residual, narrowed to the arcs); finger-grasp readability
  (splayed fingers during grasps) ✗ (light); walk-cycle
  micro-readability (knee-bend side, arm-leg phase) unmeasured in
  detail — planting reads OK, phase not audited ✗ (unknown, not
  scored as a gap).
- Score: 79. The +1 prices only the dwell structure now
  demonstrated in delivered pixels on the oval tracks — the
  reference's hold-and-shift eye behaviour reads there. The arcs
  residual holds back more: the protagonist's most common
  expression still shows no fixations.

### Environment — 75

Reference traits (dossier): DETAILED, almost photographic 3D
backgrounds; three depth layers (blurred FG, characters, distant
city/towers/clouds/moon/sun); STRONG time-of-day palettes (deep blue
night, pink-orange sunset); light/shadow/reflection in the 3D
background; soft flat shadow under feet.

- PRESENT: four distinct, readable locations ✓; THREE DEPTH
  LAYERS NOW COMPLETE IN KIND in the establishing shots — blurred
  FG foliage (#1/#0 corners), characters midground, distant
  ridges + skyline + clouds background ✓ (§1, new); skyline
  silhouettes (houses/tower/spire) above the treeline ✓ (§1, new);
  far ridge row layered behind the near hills ✓ (§1, new); sky
  still reads with clouds in frame ✓ (§2); pedestal reads as a
  pedestal ✓; furnace flame attached ✓; hedges read as foliage,
  road textured, trees branch, cave articulated, interior dressing
  reads — ALL at full-frame distance ✓; surface richness reads at
  full frame (brick/stone variation, plaster falloff, shaded hills)
  ✓; tod ORDERING correct (gaps 1.12/1.55) with the dusk window
  glass now GLOWING PINK and the dusk walls warmer/brighter ✓ (§2);
  window light pools warming the floor/rug with a spatial gradient
  ✓ (§3); soft shadows ✓; no floating artifacts, no skyline leaks
  ✓ (§1).
- ABSENT: photographic/detailed 3D backgrounds — walls are still
  flat painted fills with repetitive patterns (brick panels, beige
  speckle, flat fields) ✗ (MAJOR — the defining reference trait);
  distant-layer RICHNESS — hills are smooth domes, clouds flat
  blobs, skyline flat grey silhouettes, FG foliage amorphous dark
  blobs ✗ (major, improved from primitive-single to layered-
  primitive, R11-D2 narrowed, R12-D1); STRONG tod palettes —
  palette separation flat this round; still no deep-blue/pink-orange
  read at a glance ✗ (major, dusk interior improved, palette
  stalled); fields still read as flat planes with speckle ✗; trees
  still angular ✗ (minor); no sun/moon ✗.
- Score: 75. The +3 prices the depth-layer structure now being
  complete in kind (FG + distant city/towers now exist where the
  reference has them) plus the glowing dusk glass — but every layer
  is still primitive in execution, and the reference's defining
  trait, rich photographic backgrounds, is still absent in kind.
  The strict ruler prices the missing kind, not the improved
  degree.

### Effects — 74

Reference traits (dossier): light/shadow/reflection living in the 3D
background; photographic light play. (Loop traits: spark burst,
gating, glow integration.)

- PRESENT: contact spark burst — pulse, decay, aperiodic field ✓
  (§holds); gating holds (pulse only at contact) ✓; insert glow
  with halo + wall spill, no leg wash ✓; pedestal glow ramp ✓;
  furnace flame with bright core ✓; floor light pool that lands
  with the glow and releases, characters unbleached ✓; BURST
  DEBRIS — embers fly, land, glow on the floor, cool, and expire,
  frame-identical to R11 ✓ (§holds); WINDOW LIGHT POOLS — warm
  light with a spatial gradient tied to the window source, far
  control exactly zero ✓ (§3, new).
- ABSENT: dimensional light play beyond one room — no reflections,
  no volumetric light, no shadow play; the pools are still painted
  brightness gradients (spatially coherent, but painted) rather
  than light living in the environment ✗ (major, narrowed: one
  source-tied structure now exists); no other effect families
  (smoke, dust, water) ✗ (minor — the script doesn't call for
  them).
- Score: 74. The +2 prices the window pools — the first light in
  the draft that behaves like light from a source, with a real
  gradient and a zero control. One room, one source; the missing
  dimension still caps the category.

### Subtitles — 84

Reference traits (dossier): karaoke word-by-word, bold white + thick
black outline, centred lower, 1–2 words at a time. (Short-phrase
format is a DELIBERATE difference — the karaoke style itself is not
scored; execution of the approved format is.)

- PRESENT: all phrases ≤30 chars ✓; one font size on frames and in
  data (rendered bands pixel-identical to R11) ✓; boundaries exact
  (span errors −0.005 s, gaps 0.0 within cues, continuous) ✓; no
  overflow ✓; bold white + thick black outline, centred lower —
  matching the reference's text LOOK ✓; readable over every
  background sampled ✓; data byte-identical to R11 ✓.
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
  ✓; end card silent after the line tail (tail RMS −69.8 dB) ✓;
  foley footsteps placed (91) ✓; voice stems byte-identical to R11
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
- Score: 72. Unchanged — the verified axes are identical to R11's.
  The score stays capped by the missing music and the unmeasured
  voice axis. NO voice verdict is implied anywhere in this
  scorecard.

---

## Defect status vs the previous scorecard

| Defect | R11 | R12 | Evidence |
|---|---|---|---|
| R2-C1 identical shots | HOLDS | **HOLDS** | 0/120 pairs MAD < 20; min 24.98 |
| R2-C2 framing mismatch | HOLDS | **HOLDS** | head widths identical to R11 on all 8 sampled shots |
| R2-C3 FG splitting | HOLDS | **HOLDS** | visual: FG frames without splitting in #1/#5/#11; foliage only in wide shots |
| R2-C4 insert claw | HOLDS | **HOLDS** | §holds: no hand in 24 frames |
| R2-C5 edge cuts | HOLDS | **HOLDS** | bun 45 px+; kneel head clear |
| R2-C6 pacing | UNCHANGED | **UNCHANGED** | same durations; content avg ~3.8 s vs ref ~5–6 s; needs Mai's call |
| R3-H1 beard/apron | HOLDS | **HOLDS** | visual: beard/apron read in #9/#10 |
| R2-H2 static brows | HOLDS | **HOLDS** | visual: slants + expression changes in face strips |
| R3-H5 hat dome gap | HOLDS | **HOLDS** | visual: join clean in #9/#10 |
| R2-H3 splayed fingers | UNCHANGED | **UNCHANGED** | claw hands in #0/#9/#10; open decision |
| R2-H4 ground lines | HOLDS | **HOLDS** | visual: soft shadows only, all locations |
| R2-A1 walk-in-place | HOLDS | **HOLDS** | #7 +316 px red-centroid; #1 walk reads |
| R2-A2 / R5-A2 hammer gap | HOLDS | **HOLDS** | visual: hammer at workpiece + burst + debris |
| R2-A3 lift/shield | HOLDS | **HOLDS** | lift #5 f38; shield #8/#9 |
| R2-A4 unsupported | UNCHANGED | **UNCHANGED** | not re-audited; no R12 item touched it |
| R2-V1 cave/pedestal | HOLDS | **HOLDS** | #9: stone presented; cave articulated |
| R2-V2 floating artifacts | HOLDS | **HOLDS** | visual: no sky bar / floaters / skyline leaks |
| R2-V3 dotted seam | HOLDS | **HOLDS** | visual: clean floors |
| R2-V4 no time-of-day | PARTIAL | **PARTIAL (dusk interior improved; palette stalled)** | §2: gaps 1.12/1.55 (flat); glass glows pink; still no strong palette read |
| R2-F1 glow integration | HOLDS | **HOLDS** | halo + spill + pool + debris, no wash |
| R2-F2 SFX_002/shield | HOLDS | **HOLDS** | SFX in mix; shield intact |
| R2-U1 no ambience/music | PARTIAL | **PARTIAL** | 4 beds hold; no music stem |
| R2-S1 subtitle slack | HOLDS | **HOLDS** | §6: max 30 ch, boundaries exact, data byte-identical |
| R4-L1 blink synchrony | NOT RE-AUDITED | **NOT RE-AUDITED** | blink visible in dense strip; full count not repeated |
| R4-H6 weak child brow | HOLDS | **HOLDS** | visual: slanted brows in strips |
| R4-A5 gaze lock / sway | PARTIAL (residual narrowed) | **PARTIAL (residual narrowed to arcs)** | §4: dwell demonstrates on ovals; arcs unverified |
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
| R9-D2 env/tod changes invisible | CLOSED | **CLOSED** | §1–3: R12 changes show on delivered frames |
| R9-D3 floating neck bar | HOLDS | **HOLDS** | §holds: identical 0.95r readings |
| R10-D1 sky dressing out of frame | FIXED | **HOLDS (sky reads; expanse reduced)** | §2: sky reads in #1; sky-blue fraction halved by new upper-band content |
| R11-D1 gaze dwell unverified in pixels | NEW, mild | **OPEN, narrowed to arcs** | §4: dwell demonstrates on ovals; no hold signature on #14 arcs |
| R11-D2 distant layer primitive | NEW, mild | **OPEN, narrowed** | §1/§5: layered + skyline, still primitive in kind |
| R12-D1 FG foliage amorphous blobs | — | **NEW, mild** | §1: corner foliage reads as dark blobs, not leafy branches |
| R12-D2 bed synthesis non-deterministic | — | **NEW, mild (pipeline)** | §7: mix/bed bytes differ per render; voices/levels identical |

**Severe:** none. **Medium:** none open.
**Mild:** R2-C6 (residual: rhythm), R2-H3, R2-A4, R2-V4 (partial,
dusk improved, palette stalled), R2-U1 (residual: no music),
R11-D1 (narrowed to arcs), R11-D2 (narrowed), R12-D1, R12-D2.
**Systemic (not single defects):** environment flatness (flat 2D fills
vs photographic 3D reference — still the largest remaining gap,
though the layer structure is now complete); weak tod strength
(palette separation stalled this round); glow-only/flat effects
(pools added in one room, reflections/volumetrics/shadow play
absent); gaze readability at full-frame distance (ovals now show
fixations, arcs still subtle).
**Confirmed good:** kneel contact clean (0 px); insert clean; spark
burst + aperiodicity; real per-shot viewpoints on ALL eligible shots
changing by cut; establishing shots frame a layered distant world
with skyline + FG foliage; subtitle cap; bun headroom; framing
bands; staging variety; walk travel; acting beats (lift/shield/
pedestal); audio sync/levels/SFX/beds; 3 distinct voices; gaze alive
for all heads with dwell demonstrated on oval tracks; scarf tucked;
dusk window glass glows pink; window light pools with a real
gradient and zero far control; burst debris lands, glows, cools,
and expires; no skyline leaks in any interior.

### R12 verdict paragraph

Round 12 is the round the world gains depth and the dusk gains
light: the establishing shot now looks through blurred foreground
foliage across layered hills to a distant skyline, the dusk window
glows pink instead of sitting brown, and warm light pools across
the rug from that window while the far corner stays dark. The eyes
now hold and jump the way the reference's do — where the eyes are
ovals. Measured strictly against the reference, the camera, the
characters, and the acting are recognizably close, and the world
now has all three of its layers — but every layer is still painted
and primitive: dome hills, blob clouds, grey silhouettes, dark
blobs for foliage, and daylight that still whispers where the
reference shouts pink-orange. And the protagonist's happy arcs
still show no fixations at all. What remains is now concentrated
in the richness inside each layer, the strength of the palettes,
and the soul in the arcs.

---

## Round-13 fix list (most impactful first)

1. **Background richness toward photographic (systemic
   Environment; R11-D2, R12-D1).** The layer structure is complete;
   the next step is richness WITHIN layers: hill/treeline variation
   and detail, skyline with readable detail (not flat grey),
   foliage that reads as leafy branches (not amorphous blobs),
   fields with relief/vegetation structure, angular trees reworked.
   Verify at 100% on #1/#0/#5/#11.
2. **Stronger time-of-day toward reference-strength palettes
   (R2-V4).** Palette separation STALLED this round (gaps flat).
   The dusk house must read pink-orange and the night deep blue AT
   A GLANCE, not merely warmer by the numbers. Verify by identical
   boxes AND by full-frame reads against the dossier's palette
   words.
3. **Dimensional light play beyond one room (systemic Effects).**
   The window pools proved source-tied light works; extend it:
   shadows that fall from characters/props, reflections, volumetric
   light — light that lives in the environment rather than being
   painted on it.
4. **Gaze: the arcs case (R11-D1 narrowed, R4-A5 residual).**
   Fixations now demonstrate on ovals; make them read for the
   happy arcs — larger arc excursion, asymmetric arc shapes, or
   arc-specific dwell handling — and verify on delivered #14
   pixels at 100% viewing distance, not on 2× strips.
5. **Decisions awaiting Mai (do not act unilaterally):** pacing
   toward 5–6 s (R2-C6); BGM/music stem (R2-U1); fingers (R2-H3);
   karaoke vs short-phrase subtitles (already ruled: short-phrase —
   no action).

---

## Method notes / limits

- Job identity verified by file size + frame-change fractions before
  scoring; the R11 job was measured only as a comparison, never as
  the scoring baseline.
- Sky band: 20 px row blocks from the top, mean B > R + 15. All 11
  samples agree (120 px R12, 260 px R11). The sky-fraction
  measurement (B > R+15 & B > 120 in the top 260 px) shows the
  visible-sky reduction is real, not only a metric artifact; the
  frame read governs the "sky reads" verdict.
- TOD: identical boxes across rounds govern; cameras unchanged on
  #3/#9/#11 between R11 and R12, so no camera-change caveat applies
  this round. Every box verified by crop inspection. The pool boxes
  are this tester's own, chosen from the delivered R12 frame, and
  differ from the parent's; the dusk-floor box carries an identical
  small intrusion in both rounds (valid comparison). My R11
  readings reproduce R11's published R11 numbers exactly
  (dusk_wall_mid 2.955, glass 2.033, forge wall 1.510) — same boxes,
  same method, cross-round calibration holds.
- Gaze: eye-row method ONLY (band ±0.80r / [−0.25r, +0.20r], dark
  sum<250, per-frame fill-centroid head centres, ring-validated).
  My R11 re-run reproduces R11's published stds exactly,
  calibrating the method. The dwell step analysis uses the SAME
  validated centroid series (not a banned method); the aligned-band
  diff method is new this round and independent (head-centred,
  r-normalised resampling). Absolute px stds are method-sensitive
  at the 1–3 px level (see R9 §2 note); visual strips govern where
  methods disagree. The dwell finding is "not demonstrated in
  pixels on the arc track", not "code is wrong" — the oval tracks
  demonstrate it.
- Head intrusion: stone-colour detector (140,136,128), validated by
  positive control on R8 frames (980–2,172 px, reproducing R8-D1).
- Insert: face-px count only (133 max, speckle); the loose navy
  mask was not used (known to catch brightened background).
- Walk travel: same red-centroid mask as R11 (+316 px vs +315 px —
  directly comparable this round).
- Blink coverage was NOT fully re-audited (as in R11). Brow slants
  were NOT re-measured by PCA; confirmed visually in face strips.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard. Voices are
  Meta Shortwave stand-ins, not VieNeu.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
  Probe outputs live in `round2/tester/r12_probes/` (this
  scorecard's evidence: `probe1_sky_change.py`, `probe1b_sky_read.py`,
  `probe2_tod.py`, `probe2b_pools.py`, `probe3_debris.py`,
  `probe4_gaze.py`, `probe4b_dwell.py`, `probe5_holds.py`,
  `probe5b_holds2.py`, `s_sky_change.json`, `s_sky_read.json`,
  `s_tod.json`, `s_pools.json`, `s_debris.json`, `s_gaze.json`,
  `s_dwell.json`, `s_holds2.json`, TOD/pool box crops, debris crops,
  1× gaze strips, dense gaze strips, sky side-by-side); the only
  files written are this scorecard, the probe scripts, and probe
  outputs under that directory.

Camera 79, Character 84, Animation 79, Environment 75, Effects 74, Subtitles 84, Audio 72.
