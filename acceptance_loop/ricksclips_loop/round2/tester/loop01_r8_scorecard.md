# Loop Test 01 — Round 8 Scorecard (independent tester)

- Draft: job `req_97c74b74a13f`, rendered 2026-11-15 via the standard
  flow (validate → analyze → preflight → draft). MP4: 37,504,899 bytes,
  1920×1080, 24 fps, 62.08 s. Verdict: TECHNICAL_PASS /
  CREATIVE_REVIEW_REQUIRED. Script hash `1fe762f0…` (same Loop Test 01
  script as R1–R7; Linh / Ông Ba / Bé Nam; 4 scenes).
- Shot map (17 shots, from `timeline.json`, same layout as R7): #0
  medium_close_up SC01_SH02 4.8 s (**kneel_pick**); #1 establishing
  SC01_SH01 3.21; #2 reaction 3.57; #3 medium_close_up SC02_SH02 3.8
  (**strike**); #4 object_insert SC02_SH03 1.0 (**insert**); #5
  establishing SC02_SH01 3.21 (**lift**); #6 reaction 3.55; #7 tracking
  2.8; #8 over_the_shoulder SC03_SH01 3.38 (**shield**); #9 reaction
  3.74; #10 medium SC03_SH02 4.31 (**pedestal**); #11 medium 4.2; #12
  medium SC04_SH01 4.38; #13 reaction SC04_SH02 5.15; #14 reaction
  3.58; #15 medium 3.92; #16 establishing end card 3.0.
- Reference: `acceptance_loop/cinematic_upgrade/RICKSCLIPS_REFERENCE_DOSSIER.md`
  (browser observation 2026-11-13, two Shorts). Deliberate differences
  are NOT scored as defects: 16:9, first-person per-character voices,
  head ratio 0.34, short-phrase subtitles (not karaoke). Fingers and
  head-ratio variation are weighted lightly (open decisions with Mai).
- Scale (same as R7): 90+ matches the reference; 70–89 recognizably
  close; 50–69 partial; 30–49 weak; <30 mostly absent/broken. Whole
  numbers. No category reaches 90.

## Scores

| Category | R7 | R8 | Δ |
|---|---|---|---|
| Camera | 68 | **74** | +6 |
| Character | 84 | **86** | +2 |
| Animation | 67 | **74** | +7 |
| Environment | 64 | **69** | +5 |
| Effects | 65 | **70** | +5 |
| Subtitles | 78 | **78** | 0 |
| Audio | 75 | **75** | 0 |

Nothing reaches 90. The stop-coding gate (≥90 in every category) is
not met.

---

## Round-8 claim verification (each claim checked against DELIVERED frames)

### 1. R7-D1 wind-up props over the striker's own face — FIXED (face clear, all 91 frames)

Method: largest coherent metal component inside Linh's padded head
bbox, shot #3, all 91 frames. (Total metal-pixel counts inside a head
bbox are invalid — the mask catches ~1,400 px of anti-aliasing speckle
along the outline ring plus ~700 px of face-fill speckle. The largest
coherent component is the valid intrusion detector.) R8: **30–38 px
flat through f0–30** (speckle noise only) — no prop intrusion at any
frame of the wind-up. Positive control: the identical detector run on
R7 frames reads 0,0,0, then **686→2,908 px at f4–16**, back to 0 at
f17 — reproducing R7-D1 exactly, so the detector is valid and R8 is
genuinely clean. The R8 maximum over all 91 frames is 658 px at f65:
the grey stone held at chest level (bbox x528–559, y338–370, bottom-
right corner of the padded head zone, outside the face disc); the f65
crop (`s3_linh_f65_crop.png`) shows her face completely clear. Visual:
#3 f7 and f45 read with Linh's face clear, hammer/stone held to the
side at chest/shoulder height. R7-D1: FIXED. Regression: R6-D1 also
holds — Ông Ba's largest component flat 2,577 px f0–64 (his own grey
beard), 2,513–2,753 during the retreat walk, no prop excursion.

### 2. True rising lift — FIXED (monotonic rise, both hands flanking)

Method: grey-stone centroid track (stone color (140,136,128)), shot
#5, f18–54. The stone sits static on the anvil (cy 384) through f29,
then rises monotonically: 379 → 357 → 324 → 290 → 266 → 258 across
f30–35 (steps −5, −23, −33, −34, −25, −7 px — smooth ease-in/ease-out,
max step 34 px, no pop), then holds at chest (cy 258→240) through
f54. No anvil→face pop (R7: pop f26–30), no sink to waist (R7: sink
after the pop). The lift strip (`lift_strip.png`, f18–48) shows the
bend/reach-down grasp at f30 and the two-hand flanking hold from f34,
stone at chest, anvil empty with the orange workpiece visible. The
R2-A3 lift half: FIXED.

### 3. MCU framing (#3) + kneel headroom (#0) — FIXED (both)

Method: face-component w/h medians, every 6th frame (R7-comparable).
Shot #3: R7 w_med 161 / h_med 148 → **R8 w_med 256 / h_med 231**
(Linh 279–281 px wide, Ông Ba 232 px). #3 now frames at MCU scale, up
from establishing scale. Full R8 per-shot w_med/h_med: #0 359/357, #1
122/121, #2 283/281, #3 256/231, #4 none, #5 114/107, #6 322/298, #7
225/194, #8 184/183, #9 323/318, #10 222/208, #11 225/193, #12 210/209,
#13 322/259, #14 203/189, #15 216/180, #16 none (`head_sizes.json`).
A/B vs R7 (same method): #7, #11, #14, #15 identical between rounds
(#14's 203 px reaction framing is pre-existing, not new); #10 193→222
and #12 193→210 slightly tighter in R8, still reading as mediums.
Kneel (R7-D2): all 115 frames of #0 tracked, 1 head/frame; max head
y1 = **1002** (f15–18), 78 px clear of the frame bottom; zero frames
with y1 > 1070. The kneel drop is visible in the track (y1 800→1002→
back). Visual #0 f15 confirms the head fully in frame. R7-D2: FIXED.
Observation (not defected): in #3 Linh's hair bun sits ~5 px below the
top frame edge (`s3_topstrip_f7.png`) — tight headroom, not clipped.

### 4. Shield acting — FIXED (travel entry, crouch, protection)

Method: shield strip (`shield_strip.png`, zone x1250–1750/y600–980,
f20–44) + head tracks. Scale-pop GONE: no shield at f20; the full-size
disc enters from the right at f24, travels left into guard position by
f30, stable full size (~296 px) f32–44. It travels, not materializes
(R7: 72→296 px in 6 frames, f30–36). R7-D3: FIXED. Crouch: Ông Ba's
OTS back-disc head cy 441 (f0) → 578 (f32+), a **137 px drop** while
Linh/Bé Nam heads stay static; bent knees visible in #8 f36.
Protection: Bé Nam's head stable at (1480, 460); disc centre cx ≈1460
→ **~20 px off disc centre** (R7: 82 px beside it). He peeks over the
top of the disc (head cy 459 vs disc top ~635); his body is hidden
behind the disc + Ông Ba's back. The beat reads. The R2-A3 shield
half: FIXED. Caveat: subtitle text occludes the disc's lower portion
in all strip tiles (pre-existing subtitle-on-top layering, not
defected in R7).

### 5. Pedestal — FIXED (visible, unoccluded, placement acted)

Method: placement strip (`pedestal_strip.png`, f0/8/16/24/32/40) +
R7/R8 f30 comparison (`pedestal_r7_r8.png`). f0: pedestal visible
centre (cap slab + block shaft + base platform), empty cap. f8: Linh's
arm extends toward it, stone in hand approaching the cap. f16: stone
ON the cap, her hand open below it (released). f24–40: stone glowing
gold on the cap with halo; her hand withdrawn into a presenting
gesture. The placement IS acted: hand travels to the cap, stone
transfers, hand withdraws, glow ramps. The pedestal reads as a small
pedestal/altar (rimmed cap, pale shaft, wide base), fully visible
between Linh and Ông Ba — the R7/R8 comparison shows the R7 pedestal
hiding behind Ông Ba while the R8 pedestal stands clear. R2-V1:
FIXED for staging/acting/identity. Residual: the pedestal silhouette
is still simple (slab-on-block); its detailing is part of the systemic
flatness, not a separate defect. Linh's reaching hand shows splayed
fingers (R2-H3 persists).

### 6. Animated spark burst — FIXED (streaks animate; gating holds; no flying burst)

Method: warm-mask streak ROI (x400–620, y680–810, re-located for the
R8 #3 framing — the anvil sits bottom-left, workpiece bar top y814)
plus contact-pulse ROI (x430–590, y780–860), f0–40. Streak pixel-set
changes: **143–540 on EVERY consecutive pair, never 0** (R7: frozen at
exactly 48 px); streak counts vary 35–357 across 22 distinct values.
R7-D4's frozen half: FIXED. Caveat: the streak series is exactly
periodic with period 18 (f24–35 == f6–17, f36–40 == f0–4) — a 0.75 s
loop cycling ~5× per shot, detectable on close inspection but reading
as animation, not a freeze. Contact gating HOLDS: pulse ROI dips to 37
at f18 (hammer occludes), pulses 639/661/540 at f20–22 vs the cycle
baseline at the same positions (403/380/360), back to baseline by f23.
R6-D3: HOLDS. Residual: no flying-spark burst at contact — the streak
count at f20–22 (312/214/305) sits inside the normal cycle range; the
contact reaction remains the glow flash. Hammer contact (R5-A2) also
holds: hammer bottom reaches y845/842 at f18–19, 31/28 px below the
workpiece top (overlap, gap ≤ 0), with the merger signature (component
n doubling to 12,294/10,762).

### 7. Micro-saccades — PARTIAL (real for 2/3 heads in #9; uneven elsewhere)

Method: dark eye-component centroid vs head centroid, per frame
(R7-style), blink frames excluded; cross-checked with the band-
centroid method and a 2× face strip. Shot #9: Linh std_x **3.25 px**
(excl. blink f36–37), smooth wandering 21–33 px; Ông Ba std_x **4.59
px**, smooth wandering −33…−13 px; Bé Nam std_x **0.88 px**, locked at
−31±1 px. The band method agrees for Linh/Ông Ba (4.25/4.72 px) but
reads 5.97 px for Bé Nam — contaminated: his eye zone carries 2–3×
the dark fraction of the others (0.228 vs 0.100/0.063) and his band
read 4.76 px in R7 too, when gaze was locked. The 2× face strip
(`benam_gaze_strip.png`, f10/30/50/70) shows Bé Nam's eyes
pixel-identical across 60 frames — visually locked. Cross-shot:
#2 head0 std 2.40 / head1 std 0.94; #13 stds 2.51/2.83/1.50. Amplitudes
vary by shot and character (0.9–4.6 px). Mutual gaze converges: #9
means +27/−20/−31 (Linh looks right at the pair, the pair look left
at Linh); #13 means +34/+27/−21 (Linh and Ông Ba look right at Bé
Nam, the speaker; he looks left at them). R4-A5: IMPROVED, not
closed — saccades exist but are uneven, weakest for Bé Nam.

### 8. Residuals

(a) **Ground strokes — FIXED.** Zoomed ground crops under feet in all
four locations (`ground_sheet.png`, `ground_forge2.png`): village,
forge, cave, house all show soft shadows only in R8, while the same
crops in R7 show thin horizontal ink strokes under the feet. R2-H4:
FIXED. (The small grass tufts remain — a legitimate plant detail, not
a ground stroke.)

(b) **Time-of-day hue — PARTIAL, improved.** Identical sample boxes,
R7 vs R8 mid-frames: cave wall R/B 1.46 → **1.72** (warmer), cave
floor 1.25 → 1.35; forge wall 1.62 → 1.57 (neutral, unchanged), forge
floor 1.29 → 1.28; house dusk wall 1.29 → 1.45 (warmer). Within R8 the
ordering is now correct (afternoon cave warmer than midday forge, wall
gap 0.15) where R7 had it inverted/indistinct. The separation is still
subtle vs the reference's strong shifts (deep blue night, pink-orange
sunset). R2-V4: PARTIAL, improved.

(c) **Pacing — DELIBERATELY UNCHANGED, confirmed.** Content-shot
average 3.66 s from `timeline.json` durations, same as R7; 0 sub-2 s
content shots excl. the 1.0 s insert. The reference rhythm is ~5–6 s.
R2-C6: residual, awaiting a decision to lengthen.

(d) **#13 gaze outlier — VERDICT: DETECTOR ARTIFACT, closed.** My
R7-style detector re-run on R7's OWN delivered #13 frames (all 123):
max |offset| for ANY head is 38.4 px (head0 f34); the middle head
(Ông Ba) maxes at 27.6 px; mid-frame f61 values 31.1/25.4/−20.6 px,
gaze converging. The +111.5 px reading does NOT reproduce on either
round's frames (R8 #13 max single value 39.2 px). It was a one-frame
detector artifact in the R7 pass, never re-verified there. ATLAS's
independent re-measurement (max 47.8 px, no spikes) agrees in
substance. No gaze defect exists in #13 in either round.

### 9. R7 verified-fixed items — regression check

- R6-D1 (hammer over face): HOLDS (§1). R6-D2 (insert pan): HOLDS —
  wall MAD exactly 0.000 across all 24 frames, pan dx=0 best. R6-D3
  (spark gating): HOLDS (§6). R6-D4 (hat-brim layering): HOLDS — no
  hat/head overlap in #12 (nearest head edges ≥60 px, same as R7).
- Hammer contact (R5-A2): HOLDS (§6). Child brow (R4-H6): HOLDS —
  Bé Nam brow slant 12.7–17.1° (PCA on isolated brow components) in
  8/8 measurable face shots, matching R7's 11.6–17.4°; Linh's brows
  read slanted ~15° or neutral-flat by shot, as in R7.
- Blink coverage: HOLDS — 37 measurable dips (same count as R7);
  every content shot covered (per-shot: #0:2, #1:2, #2:2, #3:1, #5:2,
  #6:2, #7:3, #8:3, #9:2, #10:4, #11:4, #12:3, #13:3, #14:1, #15:3);
  2 visually confirmed (`blink_confirm.png`: #0 f38 open→closed-lines→
  open, #2 f45–46 closed arcs). Unmeasurable tracks excluded, not
  counted as zero (happy-arc faces in #14, OTS disc in #8, Ông Ba's
  eye zone in #9/#13).
- Sky bar: HOLDS — #0 top-row means smooth 181→185 (R7: 178→183), no
  dip; #1 rows identical to R7 (171.7/112.9/…).
- Identical staging (R2-C1): HOLDS — 0/15 mid-frame pairs MAD < 20
  (min 21.0; R7 bar was <12, 0/136). FG splitting (R2-C3): HOLDS —
  no column splits any subject in any mid-frame. Dotted seam (R2-V3):
  HOLDS — no outlier row in forge/cave floor row-std profiles.
- Walk travel (R2-A1): HOLDS — #1 +342 px, #7 +355 px (R7: +323/+358).
- Insert claw (R2-C4): PERSISTS — see §10.

### 10. Insert claw hand — PERSISTS (pre-existing, still reads as a defect)

The dark hand enters the bottom-right of insert #4 from f7, reaching
full extent by f10 (77,122 changed px vs f0, then identical f10–23 —
frozen for the remaining 14 frames). The strip
(`insert_claw_strip.png`, f6/12/18) shows a disembodied 3-finger claw
with no visible arm, intruding into an object insert and holding
perfectly still for 0.6 s. R2-C4: PARTIAL, unchanged.

### 11. NEW defects found in R8

- **R8-D1 (mild): stone pressed against Linh's cheek during the
  kneel_pick.** In shot #0 f12–23 (~0.5 s), the grey stone overlaps
  Linh's head disc: 1,600–3,400 stone-coloured px inside the disc
  circle (peaks f13, f21), and the f15 crop (`s0_kneel_f15_head.png`)
  shows the stone pressed into the left cheek outline ring. Her eyes,
  brows and mouth stay clear — the contact is at the ring edge, not
  over the face — but the stone-on-cheek hold reads wrong, and it is
  the same prop-on-face family as R6-D1/R7-D1, now via the kneel
  grasp path rather than the wind-up arc. The R7-D2 headroom fix
  (head now stays in frame) exposed this contact. Fix: extend the
  self-head clearance constraint to the kneel_pick grasp/hold.
- No other new defects. The mid-frame sweep of all 17 shots
  (`midframes_all.png`) shows nothing else anomalous: the #1 dark
  diagonal object is a log lying on the grass (simple prop, reads
  fine); #3's bun clears the top edge (~5 px); the #0/#3 head-top
  margins are intact.

---

## Per-category evidence

### Camera — 74 (+6)

- **R2-C2 (PARTIAL → FIXED).** #3 now frames MCU (256 px, was 148);
  #0 holds MCU (359 px). All shot-type framings now read at their
  labelled scale (establishing 107–122 px, mediums 180–231 px,
  reactions 189–323 px, MCUs 231–359 px).
- **R7-D2 (mild → FIXED).** Kneel headroom: max head y1 1002, 78 px
  clear; zero bottom-cut frames.
- **R6-D2 (HOLDS).** Insert frozen, wall MAD 0.000.
- **R6-D4 (HOLDS).** No hat-brim/head overlap in #12.
- **R2-C1 (HOLDS).** 0 pairs MAD < 20 (min 21.0) — identical staging
  stays gone.
- **R2-C3 (HOLDS).** No FG splitting; blurred FG crates/columns frame
  several shots.
- **R2-C6 (residual).** Pacing deliberately unchanged at 3.66 s vs
  the ~5–6 s reference rhythm.
- Holds: OTS #8 reads (back-of-head + partner visible); hard cuts
  throughout; end card correct. No real per-shot viewpoint change: the
  systemic F9 gap (zoom/scale-only camera) is unchanged. #3 bun
  headroom is tight (~5 px) but unclipped.
- Score: +6 for the two framing fixes with all holds intact. The
  viewpoint gap and the pacing residual keep it in "partial".

### Character — 86 (+2)

- **R2-H4 (mild → FIXED).** Ground strokes gone in all four
  locations; soft shadows only.
- **R4-H6 (HOLDS).** Child brow slants 12.7–17.1° in 8/8 measurable
  face shots.
- **R3-H1 (HOLDS).** Beard/apron read on Ông Ba (beard edge verified
  in R7; no change claimed or observed).
- **R3-H5 (HOLDS).** Hat dome/brim/head join clean in #2 and #12.
- **R2-H2 (HOLDS).** Brows carry expression (Linh ~15° or neutral-
  flat by shot); happy closed-arc eyes + smiles read (#9, #12–#15).
- **R2-H3 (mild).** 3 splayed fingers still read as a claw (insert
  hand, Linh's reaching hand in #10, Bé Nam's hands). Open decision
  with Mai; weighted lightly.
- Holds: distinct palettes (Linh red, Ông Ba grey/brown, Bé Nam
  green); child scale 0.748 (R7 measurement, cast unchanged); worn
  traits (bun, scarf, grey hair, hat) read; seated pose reads.
- Score: +2 for the ground-stroke fix with all holds intact. Fingers
  remain.

### Animation — 74 (+7)

- **R7-D1 (medium → FIXED).** No prop over the striker's own face in
  any of 91 frames (see §1).
- **R2-A3 lift half (PARTIAL → FIXED).** True rising lift, monotonic,
  two-hand hold (see §2).
- **R2-A3 shield half (PARTIAL → FIXED).** Travel entry, 137 px
  crouch, Bé Nam behind the disc (see §4).
- **R5-A2 (HOLDS).** Hammer reaches the workpiece at f18–19 (overlap).
- **R2-A1 (HOLDS).** Walk travels +342 px (#1), +355 px (#7).
- **R4-A5 (mild → PARTIAL, improved).** Saccades real for Linh/Ông Ba
  in #9 (std 3.3/4.6 px) but Bé Nam locked (0.9 px) and amplitudes
  uneven across shots (0.9–4.6 px). Mutual gaze converges.
- **Blink coverage (HOLDS).** 37 measurable dips, every content shot
  covered, 2 visually confirmed.
- **R8-D1 (mild). NEW: stone on cheek during the kneel** (see §11).
- **R2-A4 (mild).** 3 unsupported KIND fields, same as R7 (prop KIND:
  stone/hammer/shield); all 28 action events compiled.
- Life signs hold: idle head motion in static shots; blink schedules
  differ across shots; brows slant.
- Score: +7 net — three acting beats fixed plus gaze progress, minus
  the new R8-D1 and the uneven gaze. The acting beats now read; gaze
  evenness and the kneel contact remain.

### Environment — 69 (+5)

- **R2-V1 (PARTIAL → FIXED).** Pedestal reads as a pedestal/altar,
  unoccluded, placement acted (see §5).
- **R2-V4 (PARTIAL, improved).** Cave afternoon now measurably warmer
  than forge midday with correct ordering (wall R/B 1.72 vs 1.57);
  house dusk warmer (1.45). Separation still subtle.
- **R2-H4 (environment-facing half → FIXED).** Ground strokes gone;
  soft shadows only under feet.
- **R2-V2 (HOLDS).** Sky bar gone; furnace flame attached; grey sphere
  grounded.
- **R2-V3 (HOLDS).** No dotted seam.
- **Tuft (HOLDS).** Village grass fans present; cave clean.
- Systemic: backgrounds remain flat 2D painted fills vs the
  reference's detailed photographic 3D backgrounds (maximum-detail
  review outstanding). The village bush reads as a flat green box; the
  road is a flat tan strip; house walls are flat beige with a few dark
  rectangles. FG blur layer and three-depth staging read in several
  shots and remain the closest environment match.
- Score: +5 for the pedestal, tod ordering, and ground-stroke fixes.
  Flatness and weak tod separation keep it in "partial".

### Effects — 70 (+5)

- **R7-D4 (mild → FIXED, with residual).** Streaks animate every
  frame (set changes 143–540, never 0); the pattern loops with period
  18. No flying burst at contact — the reaction remains the glow
  flash.
- **R6-D3 (HOLDS).** Spark pulse gated to contact (f20–22 only).
- **R2-F1 (HOLDS).** Insert glow: halo around the stone on the anvil,
  wall spill, no leg wash.
- Furnace flame reads attached with a bright core. No other effect
  families are present to score; the reference's photographic light
  play remains out of reach of the flat renderer.
- Score: +5 for the streak animation with gating intact. The
  glow-only contact reaction and the 18-frame loop keep it in
  "partial".

### Subtitles — 78 (unchanged)

- 25 phrases, 0 compound splits (5 compounds checked), max 34 chars,
  min window 0.619 s, one 64 px font. **Three** phrases exceed the
  30-char target: 31 ch "nơi ánh đuốc không bao giờ tắt.", 31 ch "Hóa
  ra viên đá lửa huyền thoại…", 34 ch "chỉ là một hòn bi ve bị nung
  nóng." (R7 cited only the 34-char one; the other two were present
  but uncounted — a measurement refinement, not a change.)
  Burned-vs-record boundary verified: 18.20 s shows "Ông Ba bảo viên
  đá này không", 18.50 s shows "giống đá thường." The 34-char phrase
  renders single-line with no overflow.
- R2-S1: UNCHANGED (residual: three >30-char phrases; boundaries
  correct).
- No subtitle fixes were claimed this round. Short-phrase format is a
  deliberate difference, not scored against the reference's karaoke
  style.
- Score: unchanged at 78.

### Audio — 75 (unchanged, verified axes only)

- **R2-U1 (PARTIAL, holds).** 4 ambience beds verified present on
  disk: street/crackle/drip/room_tone; present in the delivered mix
  (gap 14.0–15.2 s: −36.2 dB). No music stem on disk (script BGM:
  NONE).
- **R2-F2 audio half (HOLDS).** SFX_001 metal_strike present (peak
  −14.9 dB, onset err −0.005); SFX_002 stone_crack present (peak
  −18.6 dB). 2 SFX cues + 4 beds rendered.
- Sync/levels hold: `mp4_verification` failures [], 7/7 lines, max
  onset error 0.0233 s (tolerance 0.1 s); MP4 mean −22.3 dB / max
  −1.5 dB; end card silent (−91.0 dB); 3 distinct voices, 0 reuse
  (Meta Shortwave stand-ins, not VieNeu). Audition pack on Drive for
  Mai (01_Linh / 02_Ông_Ba / 03_Bé_Nam + AUDITION.md).
- Limits (unchanged): pronunciation, naturalness, and mix-by-ear are
  UNVERIFIED — no listening was performed.
- Score: unchanged at 75. No audio fixes were claimed this round.

---

## Defect status vs the previous scorecard (every R2/R3/R4/R5/R6/R7 defect dispositioned)

| Defect | Previous | This render | Evidence |
|---|---|---|---|
| R2-C1 identical shots | HOLDS | **HOLDS** | 0 pairs MAD < 20; min 21.0 |
| R2-C2 framing mismatch | PARTIAL | **FIXED** | #3 MCU 256 px (was 148); #0 holds 359 px |
| R2-C3 FG wall column | HOLDS | **HOLDS** | no splitting column in 17 mids |
| R2-C4 insert partial | PARTIAL | **PARTIAL** | anvil + static + glow fixed; claw hand enters f7, frozen f10–23 |
| R2-C5 edge cuts | PARTIAL | **FIXED** | top cut fixed, D4 fixed, kneel bottom cut fixed (max y1 1002); #3 bun ~5 px clearance |
| R2-C6 pacing | IMPROVED | **UNCHANGED** | avg 3.66 s, deliberately unchanged; ref ~5–6 s |
| R3-H1 beard/apron | HOLDS | **HOLDS** | beard/apron read; no change observed |
| R2-H2 static brows | HOLDS | **HOLDS** | slants ~15°; neutral-flat verified genuine |
| R3-H5 hat dome gap | HOLDS | **HOLDS** | join clean in #2 and #12 |
| R2-H3 splayed fingers | UNCHANGED | **UNCHANGED** | claw in insert + #10 reach (open decision) |
| R2-H4 "v" + ground lines | UNCHANGED | **FIXED** | strokes gone in all 4 locations; soft shadows only |
| R2-A1 walk-in-place | HOLDS | **HOLDS** | +342 px (#1), +355 px (#7) |
| R2-A2 / R5-A2 hammer gap | FIXED | **HOLDS** | overlap at f18–19, gap ≤ 0 |
| R2-A3 lift/shield | PARTIAL | **FIXED** | rising lift + travel-entry shield + crouch + protection |
| R2-A4 unsupported | UNCHANGED | **UNCHANGED** | 3 KIND fields, same as R7 |
| R2-V1 cave/pedestal | PARTIAL | **FIXED** | pedestal identity + unoccluded + acted placement |
| R2-V2 floating artifacts | FIXED | **HOLDS** | sky bar gone; donut + sphere hold fixed |
| R2-V3 dotted seam | HOLDS | **HOLDS** | no outlier row in floor profiles |
| R2-V4 no time-of-day | PARTIAL | **PARTIAL** | cave warmer than forge, correct order; separation subtle |
| R2-F1 glow integration | HOLDS | **HOLDS** | halo on anvil stone, no wash |
| R2-F2 SFX_002/shield | HOLDS | **HOLDS** | SFX_002 present; shield 296 px disc |
| R2-U1 no ambience/music | PARTIAL | **PARTIAL** | 4 beds hold; no music stem |
| R2-S1 subtitle slack | UNCHANGED | **UNCHANGED** | boundaries correct; 3 phrases >30 ch (was cited as 1) |
| R4-L1 blink synchrony | HOLDS | **HOLDS** | schedules differ; coverage holds (see §9) |
| R4-H6 weak child brow | FIXED | **HOLDS** | 8/8 slanted, 12.7–17.1° |
| R4-A5 gaze lock / sway | MEASURED, mild | **PARTIAL** | saccades 3.3/4.6 px (Linh/Ông Ba #9), Bé Nam 0.9 px locked; uneven |
| R6-D1 hammer over face | FIXED | **HOLDS** | beard-flat baseline, no excursion |
| R6-D2 insert camera pan | FIXED | **HOLDS** | wall MAD 0.000; dx=0 best |
| R6-D3 spark/contact timing | FIXED | **HOLDS** | pulse f20–22 only |
| R6-D4 hat-brim layering | FIXED | **HOLDS** | no overlap in #12 |
| R7-D1 props over own face | NEW medium | **FIXED** | 30–38 px flat, all 91 frames; positive control reproduces R7 |
| R7-D2 kneel bottom cut | NEW mild | **FIXED** | max head y1 1002, 78 px clear |
| R7-D3 shield scale-pop | NEW mild | **FIXED** | disc travels in at full size from f24 |
| R7-D4 frozen spark streaks | NEW mild | **FIXED** | set changes 143–540 every frame; period-18 loop; no burst |
| R8-D1 stone on cheek | — | **NEW, mild** | stone presses cheek outline, #0 f12–23 (~0.5 s) |

**Severe:** none.
**Medium:** none open (R7-D1 closed; no medium defect remains).
**Mild:** R2-C4 (partial), R2-C6 (residual: rhythm), R2-H3, R2-A4,
R2-V4 (partial), R2-U1 (residual: no music), R2-S1 (residual: three
>30-char phrases), R4-A5 (partial), R8-D1.
**Systemic (not single defects):** F9 viewpoint gap (zoom/scale-only
camera); environment flatness (flat 2D fills vs photographic 3D
reference); glow-only contact reaction (no flying burst).
**Confirmed good:** identical staging eliminated; FG no longer splits;
dotted seam gone; sky bar gone; furnace flame attached; grey sphere
grounded; insert frozen with stone on anvil + glow; hammer contact
overlap; sparks gated to contact; SFX_001/SFX_002 + 4 ambience beds in
the delivered mix; hat join clean; beard reads; apron present; child
brow consistent; blink coverage holds; mutual gaze converges; #13
outlier confirmed artifact; walk travels; subtitle compound protection
(0 splits in 25 phrases); child scale 0.748; OTS reads; end card
correct; no narrator; 3 distinct voices, 0 reuse; audio sync (max onset
error 0.0233 s); lift arc monotonic; shield travel + crouch +
protection; pedestal acted; ground strokes gone; self-head wind-up
clean; kneel headroom; MCU framing follows shot-type labels.

### R8 verdict paragraph

Round 8 is the acting round: every beat the loop has chased since R2
now reads on delivered frames. The stone rises from the anvil with
both hands on it; the shield travels into guard while its bearer
crouches and the child hides behind it; the pedestal stands clear
while Linh's hand places the stone and the glow answers; the wind-up
no longer crosses anyone's face, including the striker's own; the
strike shot finally frames as the medium close-up its label promises;
the kneel stays in frame; the ground strokes are gone; the cave
afternoon is measurably warmer than the forge midday; the sparks move.
No medium defect remains open. What is left is the layer the loop has
not yet touched: the camera still only zooms, the environments are
still flat painted fills, the contact reaction is still a glow flash
rather than a burst, and the gaze that came alive for two characters
has not yet reached the third evenly. One new blemish — the stone
pressed to Linh's cheek in the kneel — shows the self-head audit still
has one grasp path to cover. The next round's leverage is finishing
the life layer (even gaze, burst, insert hand) and starting the depth
layer (viewpoint, environment detail).

---

## Round-9 fix list (most impactful first)

1. **Kneel_pick self-head clearance (R8-D1).** Extend the self-head
   clearance constraint to the kneel_pick grasp/hold path: the stone
   must not enter the actor's head disc during the kneel. Verify on
   shot #0 f8–25, every frame, with the largest-component detector.
2. **Gaze life completion (R4-A5).** Even saccade amplitudes across
   characters and shots: Bé Nam's gaze is locked in #9 (std 0.9 px)
   while Linh/Ông Ba wander (3.3/4.6 px), and amplitudes range
   0.9–4.6 px across shots. Verify std ≥ 2 px for every head in every
   reaction shot, mutual gaze still converging.
3. **Insert hand (R2-C4).** The claw hand enters insert #4 at f7 and
   freezes for 14 frames. Either a complete reach-and-grasp beat or
   no hand — a frozen disembodied claw is the worst option.
4. **Contact spark burst (R7-D4 residual).** A flying spark burst at
   contact (f20–22), not glow-only; and break the streak pattern's
   exact period-18 loop so the same configuration does not repeat 5×
   per shot.
5. **Time-of-day strengthening (R2-V4).** Widen the forge-midday /
   cave-afternoon separation beyond the current 0.15 R/B wall gap;
   push toward the reference's strong time-of-day palettes.
6. **Environment detail (systemic).** The maximum-detail review is
   still outstanding: village bushes read as flat green boxes, the
   road as a flat tan strip, house walls as flat beige. Detail must
   become visible in frames, per Mai's frame-first rule.
7. **Real per-shot viewpoint change (F9, systemic).** The camera
   still only zooms/scales; shot types differ by crop, not viewpoint.
   This is the largest remaining Camera gap.
8. **Residuals:** fingers (R2-H3, awaits Mai); pacing toward 5–6 s
   (R2-C6, deliberate — needs Mai's call); music needs a BGM decision
   (R2-U1); three subtitle phrases over 30 chars (R2-S1); #3 bun
   headroom ~5 px (tighten the MCU top margin).

---

## Method notes / limits

- Largest-coherent-component is the valid head-intrusion detector:
  total metal counts inside a head bbox are invalid (outline-ring
  anti-aliasing speckle ~1,400 px + face-fill speckle ~700 px). The
  detector was validated by positive control on R7 frames, which
  reproduce R7-D1 exactly (686→2,908 px, f4–16).
- Head tracking: face-color (247,243,232) connected components,
  ≥800 px, near-square; counts stable per shot (1/2/2/2/0/2/2/3/3/3/
  3/3/3/3/3/3/0). The OTS back-of-head disc tracks as a head (no face);
  a 43–58 px face sliver of Bé Nam peeking behind the disc appears in
  #8 from f33.
- Workpiece bar top (y814) comes from wide orange runs (≥15 px/row)
  in the R8 #3 framing; the R7 ROI does not apply (framing changed).
  The hammer is the moving-metal component against the static f0
  mask; the f18–19 merger signature (component n doubling) confirms
  contact.
- The wood mask fragments on plank seams and subtitle occlusion
  splits components; disc width was judged from the visual strip, not
  from component bboxes.
- Gaze: dark eye-component centroid vs head centroid per frame,
  blink frames excluded; band-centroid cross-check; Bé Nam's band
  reading is contaminated (2–3× dark fraction, R7 also noisy) and the
  component + visual evidence governs. Character identity by
  left-to-right order within each shot, checked against the cast.
- Blink counts are method-sensitive (threshold 40% of track median,
  1–4 frames); happy-arc faces and the OTS back view are unmeasurable
  and excluded, not counted as zero. Two dips in shot #3 in R7 were
  excluded as stone-occlusion artifacts; in R8 the stone stays clear
  of the face, so #3's single dip (f35) is counted as a genuine blink.
- Brows: PCA on isolated interior dark components in the brow band
  above the eye-top (border-touching components excluded as outline
  ring); angles reported modulo 180° (165° ≡ 15° slant). One brow in
  #2 merges with the ring and is unmeasurable.
- TOD boxes are identical across R7/R8 mid-frames (forge wall
  x60–260/y60–180, forge floor x700–1100/y980–1060, cave wall
  x60–260/y60–200, cave floor x60–400/y980–1060, house wall
  x100–400/y80–220); an early sky box caught terrain and was
  discarded.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only. One
  blink-measurement job was killed for a wasteful double loop and
  re-run with incremental per-shot saves; no measurement was taken
  from the killed run.

Camera 74, Character 86, Animation 74, Environment 69, Effects 70, Subtitles 78, Audio 75.
