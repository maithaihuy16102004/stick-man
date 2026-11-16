# Tester Scorecard — Loop Test 01 R6 "Viên đá lửa" (`req_ca4d2c6d1959`)

Independent tester pass, evaluation only: read-only. No code edited, no
video rendered, no file uploaded, no user contacted. Scores measure
rendered pixels against the RicksClips reference dossier, on the same
scale and method as R5 (`loop01_r5_scorecard.md`, job
`req_c8bfe2d9c5c7`), so the scores are comparable round to round.
Telemetry and record claims are never treated as evidence; every claim
below was checked in frames or in the delivered audio track.

## Draft evaluated

- Job: `req_ca4d2c6d1959`, script
  `agent/examples/loop_test_01_fire_stone.studio.md` (hash `1fe762f0…`),
  preflight PASSED. Drive draft `1y6HqoPW9xjcfL8ogPDI7e5-iqpi5iJMg`.
- Video: 1920×1080, 24 fps, H.264/AAC, 60.92 s, 33,424,940 bytes.
  TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED. 21 shots (20 content +
  end card), 4 scenes, 3 characters (Linh / Ông Ba / Bé Nam).
- Shot table (from `timeline.json`): #0 SC01_SH02 close_up 0.0–2.0;
  #1 tracking 2.0–3.4; #2 medium 3.4–4.8; #3 SC01_SH01 establishing
  4.8–7.95; #4 SC01_SH01 reaction 7.95–11.46; #5 SC02_SH02 close_up
  11.46–15.26; #6 SC02_SH03 object_insert 15.26–16.26; #7 SC02_SH01
  establishing 16.26–21.96; #8 tracking 21.96–23.56; #9 medium
  23.56–24.76; #10 SC03_SH01 OTS 24.76–28.16; #11 SC03_SH01 reaction
  28.16–31.9; #12 SC03_SH02 medium 31.9–36.38; #13 medium 36.38–37.58;
  #14 medium 37.58–38.78; #15 medium 38.78–40.58; #16 SC04_SH01 medium
  40.58–44.58; #17 SC04_SH02 reaction 44.58–49.78; #18 reaction
  49.78–53.41; #19 medium 53.41–57.4; #20 establishing/end card
  57.4–60.4. Split-shot pairs sharing a directive id: #3/#4 (SC01_SH01)
  and #10/#11 (SC03_SH01).
- Action spans (from `action_events.json`): WALK 4.8–6.4 (#3);
  HAMMER_STRIKE 11.46–12.73 (#5); PICK_UP two-hand lift 17.26–18.26
  (#7, local f24–48); SHIELD 25.76–26.76 (#10, local f24–48); RELEASE
  pedestal 31.9–32.7 (#12); RELEASE shield-to-table 41.78–42.58 (#16).
  28 IMPLEMENTED, 3 unsupported — same as R5.
- Probe evidence: `r6_probes/` (21 mid-frames, 3 contact sheets, lift /
  shield / insert / hammer strips, 2× crops, blink strips, audio
  measurements). Per-shot PNGs under the job dir `frames/` carry burned
  subtitles, same as R5's method.

## Reference

The RicksClips dossier (`cinematic_upgrade/RICKSCLIPS_REFERENCE_DOSSIER.md`,
browser observation 2026-11-13 of two @RicksClips3000 Shorts, 33M/28M
views): big round white head, thick black outline; dot/oval eyes; thick
short eyebrows carry most expression; thin stick limbs, no fingers,
small oval feet; 1–2 flat costume colors + ONE accessory; no full walk
cycle (poses/slides/cuts); hard cuts between STATIC shots (~5–6 s avg);
medium/full dominant, face close-ups, clean object inserts; detailed
photographic 3D backgrounds, THREE depth layers incl. BLURRED
FOREGROUND; strong time-of-day palettes; karaoke subtitles; single
narrator; light music; sparse SFX.

## Deliberate differences (Mai's locked rules — NOT scored as defects)

16:9 (not 9:16); first-person voices, 0 narrator lines; head ratio
0.34; short-phrase subtitles (not karaoke). Open decisions NOT assumed
resolved: fingers (reference has none, ours has 3 splayed), head-ratio
variation — weighted lightly.

## Method

Same as R5, plus targeted corrections where a method proved invalid:

- Per-frame PNGs from the job dir; mid-frame per shot + dense frames
  around key actions (lift, shield, insert, hammer strike). All
  measurements numpy/PIL/scipy on the rendered frames.
- Shot similarity: all-pairs MAD over 21 mid-frames at 160×90
  grayscale, full frame AND subtitle-band-excluded (rows above y=900
  only), threshold 12 — same as R5.
- Blinks: eye-band dark-fraction series per tracked head; dips <40% of
  the shot median lasting 1–4 frames. Happy closed-arc faces (median
  <0.03) are unmeasurable by this method and are reported as such, not
  as zero. Split-shot verdicts rest on visually confirmed strips.
- Gaze/brows: single mid-frame per shot, connected components +
  least-squares fits; single-component eyes reported unmeasurable.
  Within-shot gaze variation was NOT measured in this pass.
- Hammer gap: restricted-ROI component method (workpiece orange within
  x700–1000/y450–650; hammer = largest metal component ≥400 px above
  the workpiece top within x600–1100/y200–700), visually confirmed on
  2× anvil crops. A first whole-frame attempt returned
  workpiece_top=158 (furnace/spark orange at the top of frame) and was
  DISCARDED as invalid; no number from it is cited anywhere.
- Audio: `audio_plan.json` cue list + stem/MP4 energy measurements
  (ffmpeg loudness probes). No listening was performed anywhere; no
  pronunciation, naturalness, or mix-balance claim is made.
- Contact-audit honesty is a record-level observation, not a pixel
  claim: the v2 audit now labels `gap_measures` as grip telemetry and
  `target_contact` as NOT_MEASURED (R5: audit recorded 0.0). The
  record no longer over-claims; the pixels are scored separately.

## Scoring scale

Same as previous scorecards, 0–100. 90+ = matches the reference, trivial
gaps only. 70–89 = recognizably close, visible gaps. 50–69 = partial,
major traits missing or broken in a substantial minority of shots.
30–49 = weak, systemic breakage. Under 30 = mostly absent or broken.
Scores are whole numbers; no false precision is claimed.

---

## Score table

| Category | Ep1 round-1 `req_ede439b89b4d` | Zeus round-1 `req_4d4db02aaef5` | Loop 01 `req_1a67b15fbcda` | Loop 01 re-render `req_af4eb4e4edcc` | Loop 01 R3 `req_b3aad2858eb6` | Loop 01 R4 `req_763858905567` | Loop 01 R5 `req_c8bfe2d9c5c7` | Loop 01 R6 `req_ca4d2c6d1959` | Gate ≥90 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Camera (angles / framing / cuts) | 55 | 48 | 42 | 55 | 55 | 55 | 55 | **62** (+7) | NOT MET |
| Character (design / proportions / face / expression) | 65 | 62 | 55 | 65 | 72 | 76 | 80 | **82** (+2) | NOT MET |
| Animation (locomotion / acting / readability) | 52 | 47 | 48 | 50 | 50 | 56 | 62 | **62** (0) | NOT MET |
| Environment (depth / detail / palette) | 48 | 48 | 50 | 52 | 52 | 52 | 52 | **58** (+6) | NOT MET |
| Effects (SFX / VFX / glow integration) | 60 | 52 | 52 | 52 | 52 | 52 | 52 | **60** (+8) | NOT MET |
| Subtitles (readability / splits / timing) | 62 | 60 | 78 | 78 | 78 | 78 | 78 | **78** (0) | NOT MET |
| Audio (voice / SFX / music — verified axes only) | 70 | 65 | 68 | 68 | 68 | 68 | 68 | **75** (+7) | NOT MET |

**No category in this draft reaches 90. The loop gate is not met.**
Round 6 is the first round that clears whole defect families: identical
staging (0 pairs under threshold, from 14), the FG splitting column,
the dotted seam, the furnace donut, the floating grey sphere, the
insert leg-wash, the silent crack SFX, and the missing ambience beds
are all verified fixed or present on measured axes. But the round also
adds the single most visible staging error in the loop's history — the
hammer parks over the bystander's face for 1.7 s — the two headline
acting claims (two-hand lift, shield guard) still read only partially,
the pedestal still never reads as a story object, framing still does
not match shot-type labels, and the insert camera pans inside a static
shot. The binding constraints are now the striker/bystander staging,
shot-type framing, lift/shield acting, and the pedestal.

---

## Round-6 claim verification (checked in pixels, not records)

### 1. Two-hand lift reads — NOT VERIFIED (partial)

Lift strip, shot #7 local f24/30/36/42/48 + 2× crops. At f36 the stone
is held in ONE extended hand while the other arm hangs at Linh's side.
Two-hand contact appears only at f48, the final frame of the
17.26–18.26 s span (left arm across the torso + small dark right hand
on the stone's edge). The lift reads one-handed for ~90% of its span.
R2-A3 stays open on the lift half.

### 2. Shield scene: crouch, shield prop visible, Bé Nam in frame — PARTIAL

Shot #10 strip + 2× crop: a small grey kite-shaped shield with a boss
dot IS visible, held at Ông Ba's torso — new vs R5, where no shield
rendered at all — and Bé Nam IS in frame (right). But the shield is
small (~90 px against a ~230 px head), grey rather than the scripted
round wooden shield ("khiên gỗ tròn"), no crouch or lean-back guard
reads (wide stride only), and Bé Nam stands beside Ông Ba in the open,
not behind the shield. The held shield also reads in shot #16 f40
(Linh's hand); the resting-on-table beat reads only weakly (small grey
shape at the table edge, #16 f90, occluded by Ông Ba). R2-A3 stays
open on the shield half; R2-F2's shield half is closed (the prop now
exists).

### 3. Identical staging fixed — VERIFIED

All-pairs MAD over the 21 mid-frames: **0 pairs < 12**, full frame and
subtitle-band-excluded alike. Lowest full-frame pair #5→#7 at 19.20;
lowest subtitle-excluded pair #13→#14 at 21.53. R5 had 14 pairs < 12,
worst #12→#13 at 1.60. The `staging_duplication_audit.json` record
corroborates: 0/210 pairs flagged at threshold 12.0. R2-C1: FIXED.

### 4. Environment artifacts gone — MIXED (3 fixed, 2 persist)

- Dotted seam: NOT FOUND at 2× contrast in the forge floor (#7), cave
  floor (#12), or insert right side (#6) — fixed as a class. A faint
  vertical tile edge remains on the forge floor (mild residual).
  R2-V3: FIXED (residual noted).
- Furnace donut: the furnace mouth now shows a flame with tongues and
  a bright core, attached to the mouth — the donut is gone. Flat 2D
  icon residual remains. R2-V2 furnace half: FIXED.
- Grey sphere: now a lumpy sack/puff GROUNDED on the crate with a
  contact shadow — fixed as a floater. Its identity is ambiguous at
  viewing distance (mild). R2-V2 sphere half: FIXED.
- Sky bar: PERSISTS in shots #0–#1 (dark bar, top-right, x1481–1919,
  color ~(40,38,37)). R2-V2 sky-bar half: UNCHANGED.
- Pedestal: UNCHANGED. A dark 2×2 stacked block, left-of-center
  against the back wall, reads as a generic crate; it is NOT centered,
  NOT identifiable as a pedestal, and the stone stays in/near Linh's
  hand — there is no stone-on-pedestal moment in any sampled cave
  frame. R2-V1: UNCHANGED.
- FG: no splitting column in any of the 21 mid-frames (R2-C3 gone;
  shot #18 full-res verified clean three-shot). The cave FG rock
  frames at the right edge without splitting (~15% of frame width
  visually; a naive dark-pixel area measure is confounded by the dark
  cave palette and is not cited). FG-vs-crop claim: VERIFIED.

### 5. SFX_002 audible + ambience beds present — VERIFIED (measured axes)

`audio_plan.json`: SFX_002 stone_crack 11.46–12.06, SFX_001 12.22–12.72;
6/6 cues rendered (4 AMBIENCE + 2 SFX); isolation audit beds=4
(street_bed / crackle_bed / drip_bed / room_tone spanning scenes).
Foley stem: SFX_002 window mean −24.1 dB vs −91.0 dB in neighboring
windows (10.0/14.0/20.0 s); SFX_001 window −21.0 dB. Ambience stem per
scene: −34.4 / −38.3 / −40.6 / −42.2 dB. The beds ARE in the delivered
mix: MP4 speech/SFX-free gap 14.0–15.2 s = −35.5 dB vs stem −36.1 dB
same window; end card silent (−91 dB). MP4 overall mean −21.8 dB, max
−2.5 dB. `mp4_verification`: failures [], 7/7 lines, onset errors
≤0.015 s, A/V diff 0.0033 s. 3 distinct voices, 0 reuse.
Pronunciation / naturalness / mix-by-ear: UNVERIFIED (no listening).
No music stem (script BGM: NONE for the end card; same as R5).
R2-F2 audio half: FIXED. R2-U1: PARTIAL (beds present, music absent).

### 6. Insert glow: spill without washing the leg — VERIFIED for the wash; staging halves remain

Side-by-side R5 shot #5 f12 vs R6 shot #6 f12 (`insert_r5_r6.png`):
the R5 leg bleached pale grey-brown through the halo; the R6 leg stays
dark navy through the halo, the stone is larger, the halo tighter.
Wall spill measured: radial falloff ring 120–200 px RGB (152,128,84)
→ 450–700 px (73,58,51). R2-F1: FIXED. Remaining: the stone is still
held against the leg/torso, NOT on an anvil (no anvil in any insert
frame), and the claw hand persists at the left (R2-C4 partial).
**NEW defect R6-D2:** the insert camera PANS ~375 px horizontally
within the 1.0 s shot (wall column-profile match at dx=375, MAD 3.61
vs 7.08 at dx=0) — a moving camera inside a shot the reference would
hold static. Not measured in R5, so no new/regression claim is made;
it is a current defect.

### 7. Small queue — VERIFIED (hat + heights); ground strokes mixed

- Hat: shot #0 crop of Bé Nam — dome sits directly on the brim, brim
  on the head outline, no sky gap. R3-H5: FIXED.
- Ground strokes: the "v" + thin lines are STILL visible under feet
  (lift crops, seam_forge crop, shot #18). The strokes are small and
  sit near the feet, but the "v" artifact itself persists. R2-H4:
  UNCHANGED (reported precisely: hug-feet placement holds, "v" remains).
- Heights: `character_design.json` Bé Nam `height_px: 587`,
  scale_ratio 0.75 ✓ (Linh/Ông Ba 783). Measured child scale in shot
  #3: heads Linh 139 px vs Bé Nam 104 px = 0.748. VERIFIED.

### 8. Life signs hold from R4/R5 — HOLD, with coverage caveats

- Blinks: **27 detected dips** (R5: 28, R4: 33) across 12 of 19
  content shots. 7 content shots have no detected dip (#1, #2, #5, #8,
  #9, #13, #14); most are ≤1.6 s, but #5 is 3.8 s with zero blinks.
- Blink-seed fix: VERIFIED visually. Split pair #3/#4: blink at local
  f32–33 in #3 vs f62–63 in #4 on the frame-by-frame strips — schedules
  differ. Split pair #10/#11: visible blink at local f47–48 in #10;
  #11's corresponding head is a happy closed-arc face whose detector
  dip at f54 is not a visible open→closed blink, and the detector's
  other #11 dips fall at local f45/f62 vs #10's f47–48/f68 — no repeat.
  R4-L1: FIXED, HOLDS.
- Mutual gaze: holds on mid-frames. Converging pairs: #0 +37.7/−13.2
  px, #4 +73.2/−40.7 px, #11 −57.3/+70.0 px (head0/head1). Magnitudes
  13–73 px. Within-shot gaze variation NOT re-measured (R4-A5).
- Brows: adult slants 11–15° hold (#0 +13.3/+13.5, #4 +14.1/+11.2,
  #11 +14.6/−15.1, #17 +13.4/+8.5, #19 +13.0/+8.6). Child brow: 0.0°
  in #3/#7/#12, present in #15 (−12.0/+12.7) — inconsistent. R4-H6:
  PARTIAL.
- Head motion: static-shot centroid ranges 12–47 px (x) / 0.6–14.5 px
  (y) across #12–#19; large ranges in #1/#8/#3 coincide with camera
  moves and the walk, not idle motion, and are not cited as life signs.
- Walk: shot #3 heads travel +195 px / +165 px — real locomotion,
  comparable to R5's +274 px (different shot/framing). R2-A1: HOLDS.

---

## Per-category evidence

### Camera — 62 (+7)

- **R2-C1 (medium → FIXED).** Identical staging is gone: 0/210 pairs
  MAD < 12 (lowest 19.20 full-frame, 21.53 subtitle-excluded), from 14
  pairs and a 1.60 worst pair in R5. The single largest camera fix in
  the loop so far.
- **R2-C3 (medium → FIXED).** No FG column splits any subject in any
  of the 21 mid-frames; the cave FG rock frames the right edge without
  splitting. Blurred FG crates frame several shots, matching the
  reference's foreground layer.
- **R2-C2 (medium). Framing mismatch — UNCHANGED.** Shot #0 labelled
  `close_up` renders a wide two-shot; shot #5 labelled `close_up`
  shows two full figures plus the room, and Linh's head is cut by the
  frame top for ALL of #5 (head bbox y0=0 at every sampled frame).
  Shot-type labels still do not produce matching framing.
- **R2-C4 (medium → partial).** The insert is larger and the glow is
  fixed, but the stone is held against the body with no anvil, and the
  insert camera pans ~375 px within its 1.0 s (R6-D2) — a moving
  camera inside a shot the reference holds static.
- **R2-C5 (mild). Edge cuts — UNCHANGED.** Head cut at top (#5, all
  frames); Bé Nam's hat brim overlaps Ông Ba's head edge in #16 (minor
  layering artifact, filed as R6-D4).
- **R2-C6 (mild). Pacing — UNCHANGED.** Average content-shot length
  2.87 s (57.4/20); 8 of 20 content shots under 2 s
  (#1, #2, #6, #8, #9, #13, #14, #15). Reference ~5–6 s.
- Holds: OTS shot #10 reads (back-of-head center, partner visible);
  end card correct and centered; hard cuts throughout (no transitions
  observed). No real per-shot viewpoint change: the systemic F9 gap
  (zoom/scale-only camera) is unchanged in this pass.
- Score: +7 for the two fixed medium defects (C1, C3). Framing,
  pacing, the insert pan, and the viewpoint gap keep it in "partial".

### Character — 82 (+2)

- **R3-H5 (mild → FIXED).** Hat dome/brim join: dome on brim, brim on
  head outline, no sky gap (shot #0 crop).
- **R3-H1 (medium, fixed in R5 → HOLDS).** Beard reads: top-edge
  profile max deviation 1.4 px / 223 px (shot #18) and 1.2 px / 165 px
  (shot #5), slope ~0 — the straight top edge holds at both distances.
  Apron present: 5,170 apron-color px in Ông Ba's torso box (#18).
- **R2-H2 (residual mild → HOLDS).** Brows carry expression (11–15°
  adults); happy closed-arc eyes + smiles read (#11, #17, #18).
  Residual R4-H6: child brow 0.0° in #3/#7/#12, present in #15.
- **R2-H3 (mild).** 3 splayed fingers still read as a claw in the
  insert and the anvil crops. Open decision with Mai; weighted lightly.
- **R2-H4 (mild).** "v" + thin ground lines still visible under feet.
- Holds: distinct palette (Linh torso dominant quantized (160,64,48)
  ≈ #a84332; Ông Ba grey; Bé Nam green per R3); child scale 0.748
  measured; design heights correct (Bé Nam 587 px); worn traits (bun,
  scarf, grey hair, hat) read at production scale; seated pose in #16
  reads.
- Score: +2 for the hat fix with all R5 holds intact. Remaining gaps
  are the open-decision fingers, the ground strokes, and child-brow
  inconsistency.

### Animation — 62 (unchanged)

- **R2-A3 (medium). Lift/shield — PARTIAL, not fixed.** Lift reads
  one-handed ~90% of its span (two-hand contact only at the final
  frame). Shield is visible but small (~90 px vs ~230 px head), grey
  not round-wooden, no crouch/lean-back, protected figure not behind
  the shield.
- **R6-D1 (medium). NEW: hammer parks over the bystander's face.**
  In shot #5, metal pixels inside Ông Ba's head bbox jump from a 506 px
  baseline (f0–f30) to ~4,000 px sustained f35–f75 (~1.7 s, 8×
  baseline), and the f50 full frame shows the grey hammer head drawn
  across his eye/forehead. The striker stands behind the bystander, so
  the hammer arc passes through the bystander's head and parks there
  after the strike. The most visible single defect in the draft.
- **R2-A2 / R5-A2 (residual mild). Hammer contact — UNCHANGED.**
  Restricted-ROI measurement: at the strike's lowest point over the
  anvil (f19–20) the hammer bottom sits 15–17 px above the quiescent
  workpiece-top level (490) — essentially R5's 14 px residual. The
  hammer never visually touches the workpiece in the f12/18/24/30
  anvil crops. (The 1 px numbers at f29–30 are spark-flicker artifacts
  with the hammer left of the anvil zone, and are not claimed.)
- **R6-D3 (mild). NEW: spark/contact timing.** Sparks burst at the
  anvil at f24 while the hammer head is up-left of the anvil, at
  beard height — effects fire without contact.
- **R2-A1 (medium → HOLDS).** Walk travels +195/+165 px (shot #3).
- **R2-A4 (mild).** 3 unsupported actions, same as R5; the pedestal
  beat stays invisible because the pedestal never reads (R2-V1).
- **R4-A5 (mild).** NOT RE-MEASURED: mid-frame mutual gaze holds, but
  within-shot gaze variation (saccades) and nod-vs-sway were not
  measured in this pass. Carried forward unmeasured, not assumed fixed.
- Life signs hold: 27 blink dips, split-shot schedules differ
  (visually confirmed), mutual gaze converges, brows slant, listener
  head motion present. Coverage caveat: 7 content shots with no
  detected blink, including 3.8 s shot #5.
- Score: unchanged. The shield's new visibility and the holding life
  signs are offset by the hammer-face staging defect and the still
  partial lift/shield acting.

### Environment — 58 (+6)

- **R2-V3 (medium → FIXED).** Dotted seam not found at 2× contrast in
  forge, cave, or insert floors; faint tile-edge residual on the forge
  floor.
- **R2-V2 (medium → PARTIAL).** Furnace donut fixed (flame with
  tongues + bright core, attached to the mouth; flat-icon residual).
  Grey sphere fixed as a floater (grounded sack + contact shadow;
  identity ambiguous). Sky bar PERSISTS in #0–#1.
- **R2-V1 (medium). Cave/pedestal — UNCHANGED.** The pedestal is a
  dark 2×2 block left-of-center reading as a generic crate; no
  stone-on-pedestal moment exists. The cave remains the weakest set.
- **R2-V4 (mild).** No time-of-day palette shifts — same flat light
  across all 4 locations. Reference uses strong time-of-day palettes.
- Systemic: backgrounds remain flat 2D painted fills vs the
  reference's detailed photographic 3D backgrounds (maximum-detail
  review outstanding). FG blur layer and three-depth staging read in
  several shots and are the closest environment match.
- Score: +6 for three artifact families fixed. Pedestal, sky bar,
  flat lighting, and 2D flatness keep it in "partial".

### Effects — 60 (+8)

- **R2-F1 (medium → FIXED).** Insert glow integration: leg stays dark
  navy through the halo (R5 bleached it), halo tighter, stone larger,
  wall spill measured as a radial falloff (152,128,84 → 73,58,51).
- **R2-F2 (medium → FIXED).** SFX_002 renders (−24.1 dB vs −91.0 dB
  neighbors) and the shield prop is now visible. Both halves closed.
- **R2-C4 / R6-D3 (mild residuals).** Insert staging: stone held
  against the body, no anvil in frame, claw hand. Sparks fire without
  hammer contact (f24).
- Furnace flame reads attached with a bright core; anvil sparks read
  during the strike window. No other effect families are present to
  score; the reference's photographic light play remains out of reach
  of the flat renderer.
- Score: +8 for the two fixed medium defects. Insert staging and
  spark timing keep it in "partial".

### Subtitles — 78 (unchanged)

- 25 phrases, 0 compound splits (11 compounds checked), max 34 chars
  (the same 34-char phrase as R5, exceeding the 30-char target),
  min window 0.63 s. Burned-vs-record boundary verified: 17.75 s still
  shows "Ông Ba bảo viên đá này không" (window to 17.89), 18.00 s
  shows "giống đá thường." The 34-char phrase renders single-line with
  no overflow at 53.0 s.
- R2-S1: UNCHANGED (residual: one 34-char phrase; boundaries correct).
- No new subtitle defects found; no subtitle fixes were claimed this
  round. Short-phrase format is a deliberate difference, not scored
  against the reference's karaoke style.
- Score: unchanged at 78.

### Audio — 75 (+7, verified axes only)

- **R2-U1 (medium → PARTIAL).** Ambience beds verified present: 4
  beds spanning scenes (−34.4/−38.3/−40.6/−42.2 dB per scene), present
  in the delivered mix (gap 14.0–15.2 s: MP4 −35.5 dB vs stem
  −36.1 dB). Music stem still absent (script BGM: NONE).
- **R2-F2 audio half (medium → FIXED).** SFX_002 stone crack renders
  in the foley stem and the delivered mix; SFX_001 also present
  (−21.0 dB). 6/6 cues rendered.
- Sync/levels hold: onset errors ≤0.015 s, A/V diff 0.0033 s, MP4 mean
  −21.8 dB / max −2.5 dB, end card silent, 3 distinct voices, 0 reuse.
- Limits (unchanged): pronunciation, naturalness, and mix-by-ear are
  UNVERIFIED — no listening was performed. Bed audibility by ear is
  unverified (presence + levels only). VM voices are Meta Shortwave
  stand-ins, not VieNeu.
- Score: +7 for the two measured defects fixed (SFX_002, beds). Music
  absence and the listening caveat cap it below "close".

---

## Defect status vs the previous scorecard (every R2/R3/R4/R5 defect dispositioned)

| Defect | Previous | This render | Evidence |
|---|---|---|---|
| R2-C1 identical shots | medium | **FIXED** | 0/210 pairs MAD < 12; lowest 19.20 / 21.53 excl. subtitles |
| R2-C2 framing mismatch | medium | **UNCHANGED** | #0 close_up renders wide; #5 head cut at top, all frames |
| R2-C3 FG wall column | medium | **FIXED** | no splitting column in 21 mids; #18 clean three-shot |
| R2-C4 insert partial | medium | **PARTIAL** | glow + size fixed; no anvil, claw hand, + R6-D2 pan |
| R2-C5 edge cuts | mild | **UNCHANGED** | #5 top cut; #16 hat-brim/head overlap (R6-D4) |
| R2-C6 pacing | mild | **UNCHANGED** | avg 2.87 s; 8/20 shots under 2 s |
| R3-H1 beard/apron | medium | **HOLDS** | beard edge dev ≤1.4 px; apron 5,170 px |
| R2-H2 static brows | residual mild | **HOLDS** | slants 11–15° adults; residual R4-H6 |
| R3-H5 hat dome gap | mild | **FIXED** | dome on brim, brim on head, no gap (#0 crop) |
| R2-H3 splayed fingers | mild | **UNCHANGED** | claw in insert + anvil crops (open decision) |
| R2-H4 "v" + ground lines | mild | **UNCHANGED** | "v" visible in lift/seam/#18 crops |
| R2-A1 walk-in-place | medium | **HOLDS** | walk travels +195/+165 px |
| R2-A2 hammer no contact | medium | **UNCHANGED (residual R5-A2)** | 15–17 px gap at lowest frame over anvil |
| R2-A3 lift/shield | medium | **PARTIAL** | lift one-handed ~90%; shield small/grey, no crouch |
| R2-A4 unsupported | mild | **UNCHANGED** | 3 unsupported, same as R5 |
| R2-V1 cave/pedestal | medium | **UNCHANGED** | block left-of-center, reads as crate; no placement beat |
| R2-V2 floating artifacts | medium | **PARTIAL** | donut + sphere fixed; sky bar persists (#0–#1) |
| R2-V3 dotted seam | medium | **FIXED** | not found at 2× contrast; faint tile edge residual |
| R2-V4 no time-of-day | mild | **UNCHANGED** | same flat light, all 4 locations |
| R2-F1 glow integration | medium | **FIXED** | leg dark through halo; wall spill falloff measured |
| R2-F2 SFX_002/shield | medium | **FIXED** | SFX_002 −24.1 dB; shield visible (#10/#16) |
| R2-U1 no ambience/music | medium | **PARTIAL** | 4 beds verified in mix; no music stem |
| R2-S1 subtitle slack | mild | **UNCHANGED** | boundaries correct; 34-char phrase remains |
| R4-L1 blink synchrony | mild | **HOLDS (FIXED)** | split pairs blink at differing local frames, visual strips |
| R4-H6 weak child brow | mild | **PARTIAL** | 0.0° in #3/#7/#12, present in #15 |
| R4-A5 gaze lock / sway | mild | **NOT RE-MEASURED** | mid-frame gaze holds; within-shot variation unmeasured |
| R5-A2 hammer residual gap | mild | **UNCHANGED** | 15–17 px vs 14 px in R5 (same method family) |
| R6-D1 hammer over face | — | **NEW, medium** | ~4,000 metal px in head bbox, f35–75, #5 |
| R6-D2 insert camera pan | — | **NEW, mild** | ~375 px horizontal pan within 1.0 s shot #6 |
| R6-D3 spark/contact timing | — | **NEW, mild** | sparks at anvil while hammer away (f24) |
| R6-D4 hat-brim layering | — | **NEW, mild** | brim overlaps Ông Ba head edge (#16) |

**Severe:** none.
**Medium:** R2-C2, R2-A3, R2-V1, R6-D1.
**Mild:** R2-C4 (partial), R2-C5, R2-C6, R2-H3, R2-H4, R2-A4, R2-V2
(residual: sky bar), R2-V4, R2-U1 (residual: no music), R2-S1
(residual: one 34-char phrase), R4-H6, R4-A5 (unmeasured), R5-A2,
R6-D2, R6-D3, R6-D4.
**Confirmed good:** identical staging eliminated; FG no longer splits;
dotted seam gone; furnace flame attached; grey sphere grounded; insert
glow spills without washing the leg; SFX_002 + 4 ambience beds present
in the delivered mix; hat join clean; beard reads at both distances;
apron present; blink schedules differ across split shots; ambient
blinks (27 dips); mutual gaze converges; brow slants (11–15° adults);
walk travels; worn traits read; subtitle compound protection (0 splits
in 25 phrases); distinct jacket colors + child scale 0.748; OTS reads;
end card correct and centered; no narrator; 3 distinct voices, 0 reuse;
audio sync (0.015 s max onset error); contact audit no longer
over-claims (target_contact NOT_MEASURED).

### R6 verdict paragraph

Round 6 clears more defect families than any previous round — eight
verified fixes across camera, environment, effects, and audio — and the
score table moves in four categories at once. The identical-staging
cluster that grew in R5 is gone outright, the environment artifact
families are down to two residuals, and the audio track finally has the
crack and the beds the script calls for. But the round's two acting
claims land only halfway: the lift is one-handed until its last frame
and the shield is a small grey kite with nobody behind it. And the
strike scene — the script's showcase action — now carries the worst
single visual in the loop: the hammer parks across the bystander's face
for 1.7 seconds because the striker stands behind the person watching.
Framing still does not follow shot-type labels, the pedestal still
never reads, and the insert camera drifts inside a shot the reference
would hold dead still. The next round's leverage is staging: where
people stand relative to each other, to the camera, and to the objects
they act on.

---

## Round-7 fix list (most impactful first)

1. **Striker/bystander staging + hammer-arc constraint (R6-D1,
   R5-A2).** Re-stage shot #5 so the striker is never behind the
   bystander; constrain the hammer arc to the anvil zone; add a
   head-bbox intrusion audit (prop metal must not enter another
   character's head bbox). Drive the hammer bottom to the workpiece
   top at the contact frame to close the 15 px residual.
2. **Shot-type framing (R2-C2, R2-C5).** `close_up` must frame
   head/shoulders; a framing guard must keep heads fully in frame
   (Linh cut for all of #5); edge-cut guard for partial figures.
3. **Two-hand lift + shield acting (R2-A3).** Both hands on the prop
   through the whole lift span, not only the final frame. Round wooden
   shield at head scale, crouch/lean-back guard pose, Bé Nam staged
   behind the shield.
4. **Insert discipline (R6-D2, R2-C4, R6-D3).** Static camera in the
   insert (kill the ~375 px pan); stone ON the anvil with the anvil in
   frame; gate anvil sparks to the frames where the hammer is at the
   workpiece.
5. **Pedestal (R2-V1).** Centered, identifiable pedestal in the cave +
   a visible stone-on-pedestal rest moment. Unchanged across R2–R6.
6. **Sky bar + pacing (R2-V2 residual, R2-C6).** Remove the top-right
   bar in #0–#1; lengthen the 8 sub-2 s shots toward the 5–6 s
   reference rhythm.
7. **Ground strokes + fingers (R2-H4, R2-H3).** Remove/soften the "v"
   marks under feet; fingers await Mai's open decision.
8. **Child brow + blink coverage (R4-H6, R4-L1 coverage).** Consistent
   child brow slant across shots; blink scheduling must cover long
   shots (#5: 3.8 s, zero blinks). Re-measure R4-A5 within-shot gaze
   variation.
9. **Time-of-day + music (R2-V4, R2-U1 residual).** Time-of-day
   palettes per location; music stem needs a BGM decision (script
   currently NONE).
10. **Hat-brim layering (R6-D4, minor).** Bé Nam's brim must not
    overlap Ông Ba's head edge in #16.

---

## Method notes / limits

- MAD comparability with R5 holds (same 160×90 grayscale method on
  subtitle-burned frames), plus a subtitle-band-excluded recomputation;
  both agree at 0 pairs < 12.
- The first hammer-gap attempt (whole-frame orange mask) returned an
  invalid workpiece_top=158 and was discarded; the cited 15–17 px gap
  comes from the restricted-ROI component method, visually confirmed
  on 2× anvil crops. Spark flicker moves the orange top row between
  450–490; the gap is quoted against the quiescent level (490).
- Blink counts are method-sensitive (threshold 40% of shot median,
  1–4 frames); happy-arc faces are unmeasurable and excluded, not
  counted as zero. Split-shot verdicts rest on visually confirmed
  strips, not detector output alone.
- Gaze/brow from single mid-frames; within-shot variation unmeasured
  this pass (R4-A5 carried forward).
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.

Camera 62, Character 82, Animation 62, Environment 58, Effects 60, Subtitles 78, Audio 75.
