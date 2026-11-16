# Tester Scorecard — Loop Test 01 R4 "Viên đá lửa" (`req_763858905567`)

**Role:** independent visual QA tester (read-only). This scorecard
re-measures the Loop Test 01 draft after round-4 "HON" (ambient life:
blinks, conversational gaze, listener reactions, idle amplitude, brow
angles), using the same RicksClips reference dossier and the same
method as the previous scorecards (`loop01_scorecard.md`, job
`req_1a67b15fbcda`; `loop01_rerender_scorecard.md`, job
`req_af4eb4e4edcc`; `loop01_r3_scorecard.md`, job `req_b3aad2858eb6`),
so the scores are directly comparable. It is a measurement report for
ATLAS, not a verdict — **Mai is the final judge** of whether any draft
reaches 90% similarity. No category below is declared as passing the
≥90 gate.

**What this draft is:** rendered 2026-11-14 ~21:27 of the same
ATLAS-invented script `examples/loop_test_01_fire_stone.studio.md`
(Linh / Ông Ba / Bé Nam, 4 scenes / 9 script shots / 7 spoken lines, 4
location archetypes). The planner split the 9 script shots into 23
rendered shots (21 in the R3 render — TTS durations differ slightly
between renders, so shot boundaries shifted); shot numbers below are
rendered-shot indices + scene + time for THIS job.

## Draft evaluated

| Draft | Job | File | Duration | Frames | Shots |
|---|---|---|---|---|---|
| Loop Test 01 R4 | `req_763858905567` | `agent/jobs/req_763858905567/draft.mp4` | 62.46 s | 1499 | 23 |

1920×1080, 24 fps, H.264/AAC (verified by ffprobe via
`mp4_verification.json`). Technical QA: TECHNICAL_PASS
(`mp4_verification.json`: 7/7 lines, 0 failures); status
CREATIVE_REVIEW_REQUIRED; `contact_audit.json`: 2/2 interactions passed
(see Animation — the passed hammer strike still never visually
connects with the anvil).

## Reference

`acceptance_loop/cinematic_upgrade/RICKSCLIPS_REFERENCE_DOSSIER.md` — traits
observed from two full @RicksClips3000 Shorts (33M- and 28M-view videos):
big round white head with thick black outline; small dot/oval eyes; **thick
short eyebrows carrying most expression**; thin stick arms/legs, **no
fingers**, small oval feet; 1–2 flat costume colors + ONE role-identifying
accessory; no full walk cycle (poses, pose shifts, sliding; speed from
cuts); hard cuts between STATIC shots (~5–6 s average); medium/full
dominant, face close-ups for expression, clean object inserts; detailed
photographic 3D backgrounds with THREE depth layers including BLURRED
FOREGROUND; strong time-of-day palettes; word-by-word karaoke subtitles;
single narrator; light music; sparse SFX.

## Deliberate differences (Mai's locked rules — NOT scored as defects)

Same as previous scorecards: 16:9; first-person per-character voices
(narrator forbidden); head ratio locked at 0.34 (only face readability,
expression, and trait distinctiveness within the locked design are
scored); short-phrase 64 px subtitles (readability, splits, timing,
obstruction — not karaoke style). Open decisions NOT assumed resolved:
fingers (reference has none, ours has 3 splayed fingers) and head-ratio
variation are noted as gaps but weighted lightly, since Mai has not ruled
on them.

## Method

- Extracted the MIDDLE frame of every rendered shot (23 frames), one
  ffmpeg invocation per frame (`-nostdin`, `-ss` before `-i`), boundaries
  from `timeline.json` (`start_sec` + `duration`; last shot ends
  61.96 s), plus an end-card frame at 60.46 s.
- Built 3 labeled contact sheets and viewed all of them firsthand.
- **Motion verification from the per-frame PNGs in `frames/`
  (read-only, 1487 frames):** per-frame head-centroid tracking
  (cream-mask centroid), eye-band dark-pixel fraction series for
  blink detection, connected-component eye-oval centroids for gaze,
  and brow-line least-squares fits — all measured in pixels, with
  the R3 job `req_b3aad2858eb6` as the before/after baseline for
  gaze, head motion, blinks, and brows (same shots, same regions).
- Extracted targeted detail strips/crops for verification: hammer #5
  (3 samples), walk #1 (3 samples), lift #7 (3 samples), OTS/shield
  #11 (3 samples), blink strip (7 consecutive frames, shot 8),
  brow comparison strip (R3 vs R4, 3 characters), hat crop (#4),
  FG-column crop (#19), seam crops (#0 ×2, #6, #13), pedestal hunt
  (#13 floor), subtitle boundary frames (55.5/56.5 s).
- Measured head diameters from bright-blob extents in full-res frames;
  torso colors by dominant quantized color in visually-verified torso
  boxes; near-identical adjacent framing by mean absolute pixel
  difference (MAD) at 160×90 grayscale.
- Cross-checked records in the job dir (read-only): `subtitles.json`,
  `mp4_verification.json`, `isolation_audit.json`, `coverage_audit.json`,
  `contact_audit.json`, `character_design.json`, `timeline.json`,
  `audio_plan.json`, `voices_manifest.json`, `script.txt` (zero
  scripted blink sentences — all detected blinks are ambient). Audio
  levels measured with ffmpeg `volumedetect` on the delivered MP4.
- **UNVERIFIED by this pass (cannot listen):** pronunciation, voice
  naturalness, SFX audibility/quality by ear, music balance by ear. The
  audio score covers ONLY sync, completeness, levels, and isolation as
  measured from records and waveforms, and says so.
- Frames were extracted to ephemeral `/tmp` scratch and viewed; no
  evidence files were persisted (this scorecard is the only file
  written by this pass).

## Scoring scale

Same as previous scorecards, 0–100. 90+ = matches the reference, trivial
gaps only. 70–89 = recognizably close, visible gaps. 50–69 = partial,
major traits missing or broken in a substantial minority of shots.
30–49 = weak, systemic breakage. Under 30 = mostly absent or broken.
Scores are whole numbers; no false precision is claimed.

---

## Score table

| Category | Ep1 round-1 `req_ede439b89b4d` | Zeus round-1 `req_4d4db02aaef5` | Loop 01 `req_1a67b15fbcda` | Loop 01 re-render `req_af4eb4e4edcc` | Loop 01 R3 `req_b3aad2858eb6` | Loop 01 R4 `req_763858905567` | Gate ≥90 |
|---|---:|---:|---:|---:|---:|---:|---|
| Camera (angles / framing / cuts) | 55 | 48 | 42 | 55 | 55 | **55** (0) | NOT MET |
| Character (design / proportions / face / expression) | 65 | 62 | 55 | 65 | 72 | **76** (+4) | NOT MET |
| Animation (locomotion / acting / readability) | 52 | 47 | 48 | 50 | 50 | **56** (+6) | NOT MET |
| Environment (depth / detail / palette) | 48 | 48 | 50 | 52 | 52 | **52** (0) | NOT MET |
| Effects (SFX / VFX / glow integration) | 60 | 52 | 52 | 52 | 52 | **52** (0) | NOT MET |
| Subtitles (readability / splits / timing) | 62 | 60 | 78 | 78 | 78 | **78** (0) | NOT MET |
| Audio (voice / SFX / music — verified axes only) | 70 | 65 | 68 | 68 | 68 | **68** (0) | NOT MET |

**No category in this draft reaches 90. The loop gate is not met.**
Round 4 is the first round whose systems are visible in MOTION rather
than in stills: the characters now blink (33 detected dips, zero in
R3), look at each other in narration shots (eye-oval shifts of
±22–23 px vs centered eyes in R3), and move their heads while
listening (listener head-centroid vertical range doubled in two
independent shots). The brow system — the largest Character gap in R3
— now slants visibly (13–14° for the adults, measured). Character and
Animation are the only categories to move. Everything else is flat:
the hammer still strikes air, the pedestal still never appears, the
FG column still splits the two-shot, the seam and floating artifacts
persist, and the crack SFX and ambience are still absent. The binding
constraints are now animation readability (staging, not life), the
beard's distance readability, and environment artifacts.

---

## Round-4 claim verification (ambient life — checked in motion + pixels)

All five claims were verified by measurement against the R3 baseline,
not by impression:

1. **Ambient blinks — VERIFIED.** Eye-band dark-fraction series over
   all 22 non-end-card shots: **33 detected dips** (Linh 16, Ông Ba
   10, Bé Nam 7), of which ~25 are clean 1–3-frame blink-shaped dips
   (fraction 0.19→0.02 at the dip floor). The script contains ZERO
   blink sentences (`script.txt` has no chớp/nháy/blink), so every
   detected blink is ambient. R3 comparison: shot 8's series is flat
   (0.28/0.22, zero dips over 82 frames) for both characters. Visual
   proof: a 7-frame strip of shot 8 shows Linh's eyes open (frames
   37–39), closed arcs (40–41), open again (42–43). A blink was also
   caught in the wild in the OTS strip (28.5 s, matching the detected
   dip at 28.46 s). Caveats: happy closed-arc faces mask blinks from
   this detector (eye fraction already ~0.03), so the true blink
   count is higher than detected; 2 long dips (6–8 frames, shots 3/9)
   are pose artifacts, not blinks. NEW artifact R4-L1 (mild): blink
   schedules REPEAT across segmentation-split shots sharing a
   directive id (shots 7/8 both blink at local frames 40–41; shots
   11/12 both at 68–69), and both characters blinked on identical
   frames in shot 8 — the seed does not distinguish rendered shots.
2. **Mutual conversational gaze — VERIFIED in narration.** Eye-oval
   centroids (connected components, outline excluded) in shot 8
   (narration, Linh speaker): Linh R3 −4.7 px (centered) → R4 +18.3 px
   (shifted right, toward Ông Ba); Ông Ba R3 median −3.2 px
   (centered) → R4 median −25.8 px (shifted left, toward Linh).
   Shifts of +23/−22 px ≈ 0.16 head radii, stable across all 85
   frames (std ≤1 px by the component method). Gaze is STATIC within
   a shot (no saccades) — the eyes lock on the partner for the whole
   shot. That is the next life frontier, not a defect in this claim.
3. **Listener nods — VERIFIED as increased listener head motion;
   reads as sway, not a crisp nod.** Head-centroid vertical range:
   Ông Ba in shot 8 (listener): R3 6.6 px → R4 13.0 px, with a full
   dip-and-return oscillation (237→230→243) vs R3's monotonic drift;
   Bé Nam in shot 13 (listener): R3 3.1 px → R4 6.6 px. Speakers are
   unchanged (Linh shot 8: 19.8/1.2 px in both renders; Ông Ba shot
   13: 13.5/1.1 → 13.6/1.2). At 0.33 Hz the motion reads as a slow
   head sway in the strips, not a distinct nod gesture.
4. **Idle amplitude — VERIFIED JOINTLY with (3), not separable from
   pixels alone.** The listener head-motion doubling in two
   independent shots is the joint product of the nod overlay and the
   larger idle amplitudes; no pure-idle window isolates breathing
   alone. Absolute amplitudes stay small (listener vertical range
   6.6–13 px on 150–290 px heads). The frozen-statue read from R3 is
   gone in the measured windows; the motion is subtle, not emphatic.
5. **Brow angles — VERIFIED, substantially.** Least-squares brow fits:
   R3 measures 0.0° on EVERY brow sampled (the F4 clamp pinned both
   ends — the defect, confirmed numerically). R4: Linh #4 surprised
   +13.6°, Ông Ba #12 happy +13.4°, Linh #20/#17 happy +14.1°,
   Bé Nam #4 surprised ±4.6° (symmetric raised-inner slant, weaker).
   Neutral brows stay 0.0° by design (Linh/Ông Ba #8). The R3-vs-R4
   comparison strip shows the difference plainly: flat dashes vs
   inner-raised slants. Residuals: Bé Nam's slant is ~1/3 the adults'
   (R4-H6, mild); the left brow could not be isolated in several
   3/4-view crops (it merges with the head outline) — the measurement
   rests on the right brow there, plus the visual strip.

**Prior claims re-checked:** distinct jacket colors hold (Linh torso
(160, 64, 32) quantized ≈ `#a84332` in #5; Ông Ba grey and Bé Nam
green confirmed visually in all shared frames — one boxed measurement
missed Ông Ba's torso and is not cited as a number). Child scale
holds: head widths in #4, Linh 293 px vs Bé Nam 220 px = 0.751.
`character_design.json` STILL records `height_px: 783` for all three —
the stale-record gap is unchanged (render correct, record wrong).
Worn traits hold: bun, scarf, grey hair, orange hat read in all sheets.
Cave OTS #11 + reaction #12 show the cast in all samples.

---

## Per-category evidence

### Camera — 55 (unchanged)

What matches the reference: 23/23 shots are static with hard cuts;
the OTS shot #11 reads as a genuine over-the-shoulder composition;
establishing shots #3 (village road) and #7 (forge) are well-framed;
reaction #8 frames the anvil + stone + sparks readably between two
heads; the end card is correct and centered (#22 + 60.46 s frame).

What fails — every defect from the previous scorecard reproduces,
plus one new instance:

- **R2-C1 (medium). Pixel-identical consecutive shots — UNCHANGED.**
  #14→#15 MAD 1.92 (was 1.71); #15→#16 MAD 5.74 (was 5.24). Three
  shots (37.44–41.64 s, 4.2 s) share one staging. Pair #9→#10 MAD
  8.24 (was 7.94). NEW instance of the same class, non-adjacent:
  **#19→#21 MAD 1.99** (two reaction-narration shots with one medium
  shot between them, same staging). The repeated-framing flag still
  misses all of them.
- **R2-C2 (medium). Shot-type / framing mismatch, 3+ shots:**
  #0 `close_up` renders a wide two-shot; #5 `close_up` renders a
  wide forge shot; #4/#8 `reaction` render giant-head framings with
  bodies cut. Same class as the previous render.
- **R2-C3 (medium). FG wall return mid-frame — UNCHANGED**, now in
  TWO shots: #19 (50.81–53.41 s) and #21 (56.01–58.96 s), the blurred
  wall column at x≈1140–1400 splitting the two-shot in both. The fit
  still ignores the crop at this framing.
- **R2-C4 (medium). The one insert is partial** (see Effects): object
  centered and glowing, but no anvil, a floating claw hand, glow wash,
  and only 1.0 s long.
- **R2-C5 (mild). Edge cuts:** #18 (Linh cut at the left edge —
  character box starts at x=−235); #19/#21 (partial occlusion, R2-C3).
- **R2-C6 (mild). Pacing:** average shot length 2.72 s (reference
  ~5–6 s); 8 of 23 shots are under 2 s. Camera angles on paper: eye
  level / high only, plus the working OTS; no low angles.

### Character — 76 (+4)

What matches: consistent design across all 23 shots; faces readable;
brows present AND NOW ANGLED on every expressive face sampled (see
claim 5); expression variation genuinely exists — happy closed-arc
eyes + open smiles read in #12/#17/#19/#20, "o" mouths vs flat-line
mouths distinguish surprise from neutral across shots, and the brow
slant now separates worried/surprised from neutral where eyes+mouth
alone could not; the seated figure in #17 reads; **color + scale +
worn traits + gaze + blinks now differentiate the cast AND make the
faces feel attended** — Linh (red + bun + yellow scarf), Ông Ba
(grey + grey hair + beard), Bé Nam (green + orange hat + 3/4 height)
are identifiable at a glance in every shared frame, and their eyes
now point at each other instead of past each other.

What fails:

- **R3-H1 (medium). Beard ambiguity + apron absent — UNCHANGED.**
  The beard still reads as a wide grin at medium distance (#5/#8/#9/
  #10/#19 strips and sheets: Ông Ba appears to smile broadly in
  neutral scenes) and as a beard only at close range. The scripted
  leather apron renders nowhere. Wrinkles do not read.
- **R2-H2 (medium → residual mild). Brows carry expression now —
  IMPROVED, substantially.** The flat-dash defect is gone for the
  adult characters (13–14° slants, measured + visual). Residual
  R4-H6 (mild): Bé Nam's slant is weak (~5°); the left brow merges
  with the outline in 3/4 views. This is no longer a top Character
  gap.
- **R3-H5 (mild). Hat dome gap — UNCHANGED.** The orange dome floats
  above the brim with background visible between them (#4 head crop,
  #0 right-side crop). Reads as a hat regardless; the join is the
  defect.
- **R2-H3 (mild).** 3 splayed fingers read as a claw in the insert
  close-up (open decision — weighted lightly).
- **R2-H4 (mild).** The "v" artifact + thin ground lines under the
  feet persist (walk strip, #0 crops); a detached oval shadow sits
  offset from Bé Nam's feet in the walk strip.

### Animation — 56 (+6)

What matches: poses hold cleanly with no jitter in all sampled strips;
the bend-and-pickup in #2 reads; the seated pose in #17 reads; leg
cycles alternate visibly in #1; the OTS figure in #11 holds a
raised-arm guard-ish pose during the SHIELD span; **and now the cast
is alive between actions** — blinks land in every long shot, eyes
track the scene partner, listener heads sway (see claim verification).
The "NPC stare" from Mai's critique is measurably reduced: no
character in this draft holds a frozen forward stare through a
narration shot.

What fails — the round-2 action systems still do not read at
production shot scale, and the life systems do not touch them:

- **R2-A1 (medium). Walk-in-place — UNCHANGED.** Three samples of
  tracking #1 (2.2/2.7/3.2 s) show legs cycling while Linh's screen
  position stays essentially unchanged; Bé Nam's scripted run reads as
  a leaning leg cycle in place.
- **R2-A2 (medium). The hammer strike never connects — UNCHANGED.**
  Three samples of #5 (12.0/12.6/13.5 s) show the raise/lower swing
  cycle, but Linh stands ~2 m from the anvil (center-frame behind
  Ông Ba, with sparks) and strikes air. The `contact_audit` passes
  the HAMMER_STRIKE 2/2 (span 11.27–12.54 s) while the pixels show no
  contact — the record-vs-visual gap again.
- **R2-A3 (medium). Two-hand lift and shield do not fully read —
  UNCHANGED.** Three samples of #7 show Linh holding a small object
  at chest level in ONE hand at small scale — no two-hand grip reads.
  The SHIELD span in #11 reads as raised arms, but with no
  crouch/lean-back guard, no shield prop, and no protected figure
  (Bé Nam) in frame.
- **R2-A4 (mild).** `coverage_audit`: 28 action events IMPLEMENTED, 3
  unsupported. The place-on-pedestal beat is invisible because the
  pedestal itself never reads as a story object (R2-V1).
- **R4-A5 (mild, NEW observation).** Gaze locks for the whole shot
  (no saccades) and the listener nod reads as slow sway; sentence-level
  expression changes mid-shot are still absent (one expression per
  shot; the face change seen in the #11 strip at 28.5 s is a blink,
  not an expression change). These are the next life frontiers, queued
  as L6/saccades — not regressions.

### Environment — 52 (unchanged)

What matches: the forge is the best set (brick walls, anvil + visible
sparks, workbench, crates, furnace; the blurred FG crates in #5/#7
frame the shots coherently); the interior reads (wood plank floor, red
rug, desk + chair, wall panels, plaster grain); the village road reads
(dirt road, fences, low houses, fields); the cave shots read as a
space (FG rocks frame the edges, torch + boulders visible) instead of
a wall; the end card is clean.

What fails vs the reference's detailed 3D backgrounds with 3 depth
layers:

- **R2-V1 (medium). The cave is still the weakest set and it carries
  the climax — UNCHANGED.** Brick paver floor identical to the forge
  floor; flat brown panel walls with no rock facets readable at shot
  scale; the torch reads as a yellow oval on a thin stick; and the
  PEDESTAL is still not identifiable in any of the 23 mid-frames, the
  9 cave strip samples, or a dedicated floor-center crop of #13:
  dark floor blocks read as generic boulders/crates, Linh never
  approaches a distinct pedestal, and no stone-on-pedestal moment is
  visible.
- **R2-V2 (medium). Floating artifacts, all 3 families UNCHANGED:** a
  blurred dark FG bar floats in the sky at the top edge of #0/#1/#2
  (all walk-strip samples); a grey sphere floats above a crate in the
  forge (#5/#7, all hammer/lift samples); the furnace glow reads as a
  floating yellow donut ring detached from the furnace mouth
  (#5/#7/#8, clearest at 12.6 s mid-air).
- **R2-V3 (medium). Dotted diagonal texture seam — UNCHANGED:**
  confirmed at full res in the insert #6 (dotted line down the right
  side) and in the cave floor of #13 (diagonal dotted line across the
  pavers, visible in the pedestal-hunt crop). The R3 wide-shot-#0
  instance did NOT reproduce in two contrast-boosted regions of this
  render's #0 mid-frame — the seam's visibility varies by shot, but
  the defect class is unchanged and is not confined to tight crops.
- **R2-V4 (mild).** No time-of-day palette shifts — morning road,
  midday forge, and evening interior all read under the same flat
  light; the reference's night/sunset/day shifts are absent. The
  village road is sparse (flat fields, boxy houses, blob bushes).

### Effects — 52 (unchanged)

What matches: the fire stone reads in the insert — centered, large, a
pale hexagon with a visible crack line and a glow halo (the hero-insert
centering holds; the red torso now reads in the insert too); forge
sparks read at the anvil; the hammer reads in hand (grey head + handle).

What fails / limits — unchanged in substance:

- **R2-F1 (medium). The insert's glow integration fails — UNCHANGED.**
  The halo washes the leg the stone rests against; the stone is held
  against a torso/leg, NOT lying on the anvil as scripted; a giant
  splayed-finger claw floats at left with no contact; the dotted seam
  crosses the frame. No environmental light spill from the EMIT is
  visible — the anvil surroundings in #6/#8 show sparks but no
  stone-glow lighting.
- **R2-F2 (medium). SFX_002 (stone crack) has no sound — UNCHANGED:**
  `coverage_audit` FAILED, "no honest synthesis map"; `audio_plan`
  contains exactly one SFX event (the hammer strike); only 1 of 2
  scripted SFX renders. The wooden shield prop is never visible in any
  frame (the PARTIALLY_IMPLEMENTED prop: "drawn only in resting
  state(s), never held") — and no resting shield reads on the table
  in #14–#20 either.
- SFX audibility by ear is UNVERIFIED (records only).

### Subtitles — 78 (unchanged)

What matches — the fix holds in the R4 render:

- **No compound splits.** All 25 phrases checked in `subtitles.json`:
  "thợ rèn", "viên đá", "Ông Ba", "lò rèn", "bệ đá", "hòn bi ve",
  "đánh rơi", "nhẹ tay", "thuộc về", "ánh đuốc", "đúng chỗ" all stay
  intact across phrase boundaries. No wrap splits in any burned frame
  sampled — every subtitle seen is a single line.
- **No flash fragments.** Shortest phrase window is 0.67 s; longest
  phrase 34 chars, all render on one line at 64 px with no overflow.
- **Placement good.** Single line, centered lower frame with clear
  breathing room below, no face obstruction in any sampled frame.
- **Timing consistent.** Sampled record-vs-burned boundary agrees:
  at 55.5 s (0.19 s before the next window opens) the burned phrase
  is still "chỉ là một hòn bi ve bị nung nóng." (record 53.13–55.69);
  at 56.5 s it is "Và đó là ngày vui nhất của tôi" (record
  55.69–57.94) — no early leak, no slack at the sampled boundary.

What keeps it below 90: the same 34-char phrase exceeds the 30-char
target (still one line, no overflow — minor). The karaoke word-by-word
style remains a deliberate difference and is not scored.

### Audio — 68 (unchanged; verified axes only)

Verified from records + waveform measurement (NOT listening):

- `mp4_verification.json`: PASSED, failures []; 7/7 lines found in the
  rendered MP4 audio, max onset error 0.023 s (R3: 0.022 s — both far
  inside the 0.1 s tolerance); A/V duration diff negligible.
- `isolation_audit.json`: PASSED (scene spans clean).
- 3 distinct voices for 3 speakers, 0 reuse warnings
  (`voices_manifest.json`); first-person per-character voices are the
  required structure, not a reference deviation to penalize.
- MP4 audio levels: mean −21.9 dB, max −1.1 dB — healthy, no
  clipping. Stems present: narration, dialogue, foley, footsteps.

Drags: SFX_002 (stone crack) renders no sound (R2-F2); NO ambience
beds (0 beds in the isolation audit, no ambience stem) although all
four locations declare location-based ambience (birds, fire crackle,
water drips, quiet room); no music stem. UNVERIFIED: pronunciation,
voice naturalness, SFX audibility/quality by ear, mix balance by ear.
The score covers sync/completeness/levels/isolation only; if listening
finds pronunciation defects, this score falls.

### Defect status vs the previous scorecard (every R2/R3 defect dispositioned)

| Defect | Previous | This render | Evidence |
|---|---|---|---|
| R2-C1 identical shots | medium | **UNCHANGED + NEW instance** | MAD #14→#15 1.92, #15→#16 5.74, #9→#10 8.24; NEW #19→#21 1.99 (non-adjacent) |
| R2-C2 framing mismatch | medium | **UNCHANGED** | #0/#5 close_up render wide; #4/#8 giant-head reactions |
| R2-C3 FG wall column | medium | **UNCHANGED** | #19 AND #21, column x≈1140–1400 |
| R2-C4 insert partial | medium | **UNCHANGED** | #6: no anvil, claw hand, glow wash, 1.0 s |
| R2-C5 edge cuts | mild | **UNCHANGED** | #18 left-edge cut (box x=−235); #19/#21 occlusion |
| R2-C6 pacing | mild | **UNCHANGED** | avg 2.72 s; 8/23 shots under 2 s |
| R3-H1 beard/apron | medium | **UNCHANGED** | beard grins at medium distance in all strips; apron absent |
| R2-H2 static brows | medium | **IMPROVED (major)** | slants 13–14° adults, ~5° child; neutral flat by design; residual R4-H6 |
| R3-H5 hat dome gap | mild | **UNCHANGED** | dome floats above brim (#4, #0 crops) |
| R2-H3 splayed fingers | mild | **UNCHANGED** | claw in insert #6 |
| R2-H4 "v" + ground lines | mild | **UNCHANGED** | walk strip, #0 crops; detached shadow |
| R2-A1 walk-in-place | medium | **UNCHANGED** | tracking strip: position static, legs cycle |
| R2-A2 hammer no contact | medium | **UNCHANGED** | #5 strip: ~2 m gap; audit passes 2/2 |
| R2-A3 lift/shield | medium | **UNCHANGED** | #7 one-hand; #11 no crouch/prop/protected figure |
| R2-A4 unsupported | mild | **UNCHANGED** | 3 unsupported; pedestal beat invisible |
| R2-V1 cave/pedestal | medium | **UNCHANGED** | pedestal unidentifiable in 23 mids + 9 cave samples + floor crop |
| R2-V2 floating artifacts | medium | **UNCHANGED** | sky bar, grey sphere, furnace donut all present |
| R2-V3 dotted seam | medium | **UNCHANGED** | #6, #13; #0 instance not reproduced in sampled regions |
| R2-V4 no time-of-day | mild | **UNCHANGED** | same flat light across all 4 locations |
| R2-F1 glow integration | medium | **UNCHANGED** | halo wash, no light spill in #6/#8 |
| R2-F2 SFX_002/shield | medium | **UNCHANGED** | coverage FAILED; shield never visible |
| R2-U1 no ambience/music | medium | **UNCHANGED** | 0 beds, no music stem |
| R2-S1 subtitle slack | mild | **UNCHANGED** | no slack at sampled boundary; 34-char phrase remains |
| R4-L1 blink synchrony | — | **NEW, mild** | schedules repeat across split shots sharing a directive id; both chars blinked on identical frames in #8 |
| R4-H6 weak child brow | — | **NEW, mild** | Bé Nam slant ~5° vs 13–14° adults |
| R4-A5 gaze lock / sway | — | **NEW, mild** | gaze static within shots (no saccades); nod reads as slow sway; no mid-shot expression change |

**Severe:** none.
**Medium:** R2-C1, R2-C2, R2-C3, R2-C4, R3-H1 (beard ambiguity +
apron absent), R2-A1, R2-A2, R2-A3, R2-V1, R2-V2, R2-V3, R2-F1,
R2-F2, R2-U1.
**Mild:** R2-C5, R2-C6, R3-H5, R2-H3, R2-H4, R2-A4, R2-V4, R2-S1
(residual: one 34-char phrase), R4-L1, R4-H6, R4-A5.
**Confirmed good:** ambient blinks (33 detected dips, 0 scripted);
mutual gaze in narration (±22–23 px, both directions); listener head
motion doubled; brow slants in happy/surprised (13–14° adults); worn
traits (bun, scarf, grey hair, hat) read at production scale; subtitle
compound protection (0 splits in 25 phrases, all single-line); distinct
jacket colors + child scale re-verified (0.751); cave OTS + reaction
show the cast throughout; OTS composition reads; insert object
centering (stone large and centered, crack line visible); forge set +
FG crate blur; audio sync (0.023 s max onset error); end card correct
and centered; no narrator; 3 distinct voices, 0 reuse.

### R4 verdict paragraph

Round 4 answers Mai's "no soul" critique with measured, visible life:
for the first time in this loop, the characters blink, look at each
other while talking, and move their heads while listening — and the
brows, the reference's primary expression carrier, finally slant with
the expression instead of drawing as flat dashes. The before/after
numbers are unambiguous: zero blinks in R3's shot 8 vs a clean blink
dip in R4, centered eyes in R3 vs ±23 px of mutual gaze in R4, 0.0°
brows in R3 vs 13–14° slants in R4. The frozen forward stare that made
the cast read as NPCs is gone from the narration shots. But the round
also shows exactly where life stops and acting begins: the hammer
still strikes air two meters from the anvil while its audit passes,
the two-hand lift still reads one-handed, the shield beat still has
no crouch, no prop, and no protected figure, and the walk still goes
nowhere. Around the characters, nothing moved at all: the pedestal
that carries the climax still never appears, the FG wall column now
splits TWO shots, the seam has shown up on the cave floor, and the
stone crack still has no sound. The beard — now the largest Character
gap since the brows landed — still grins at the distances where most
of the story plays. Nothing in this pass is within striking distance
of the ≥90 gate except Subtitles, and the next moves are animation
readability (striker staging, two-hand and shield readability), the
beard's distance readability, and environment artifacts — not more
life systems.

---

## Cross-draft observations for ATLAS (round prioritization input, not code)

1. **The life systems worked; the acting systems are now the whole
   Animation gap.** Blinks, gaze, and head motion are pervasive and
   measured. What remains is staging: the striker must be staged AT
   the anvil, the lift must read two-handed at medium distance, and
   the shield needs the protected figure in frame. Same finding as
   the last three scorecards, unchanged by this render.
2. **The beard is now the largest Character gap, unambiguously.**
   With brows landed, the grin-ambiguous beard + missing apron are
   the only Character defects above mild. The close-range read is
   fine; the failure is the heavy dark top chord dominating at
   medium distance.
3. **Blink seeding should include the rendered shot, not just the
   directive id.** Schedules repeat identically across
   segmentation-split shots (7/8, 11/12), and two characters blinked
   on the same frames in shot 8. Cheap fix, visible artifact.
4. **The identical-staging detector needs to cover non-adjacent
   repeats too.** #19→#21 (MAD 1.99) is the same staging with one
   shot between — the flag misses pairs, triplets, and now
   A-B-A repeats.
5. **The FG fit's crop problem now affects two shots.** #19 and #21
   share the framing; the fit must be computed against the final
   visible window (camera + crop), as noted in the last two
   scorecards.
6. **The seam is a general texture/geometry artifact.** Confirmed in
   the insert (#6) and on the cave floor (#13) this render; the #0
   instance did not reproduce in the sampled regions, so its
   visibility varies — but the class is not crop-confined.
7. **The record-vs-visual gap persists in both directions.**
   Contact audit passes a non-contact strike; `character_design.json`
   still records height 783 for the child while the pixels measure
   0.751. No record should be cited as evidence for a rendered
   behavior without a pixel check — in either direction.
8. **Next life frontiers, in order:** gaze saccades (attention shifts
   within a shot — eyes currently lock for the whole shot),
   sentence-level expression changes mid-shot (one expression per
   shot still), and a crisper listener nod (current motion reads as
   slow sway). These are refinements; they should not precede the
   staging/beard/environment work.

## Method notes / limits

- Blink detection rests on eye-band dark-fraction series over all
  1487 per-frame PNGs; clean 1–3-frame dips to <40% of the median are
  counted as blinks. Happy closed-arc faces (eye fraction ~0.03)
  mask blinks from this detector, so the true count exceeds the
  detected 33; 2 long dips (6–8 frames) are pose artifacts and were
  excluded from the "clean" count. The 7-frame visual strip and the
  28.5 s wild catch corroborate the detector.
- Gaze rests on connected-component eye-oval centroids (outline
  excluded) for Linh and a fixed-window component measurement for
  Ông Ba (whose grey hair/beard defeat the cream-mask box); medians
  are the robust read (std ~10 px on Ông Ba's window from
  mouth/brow components entering it). An earlier outline-inclusive
  measurement was discarded as confounded (it showed no change for
  Linh); the component method shows +23/−22 px symmetrically.
- Head-motion claims rest on cream-mask centroid series; the nod and
  idle contributions cannot be separated from pixels alone, and the
  scorecard says so. Speaker head motion is unchanged between R3 and
  R4 in both measured shots, which bounds the comparison.
- Brow angles rest on least-squares fits to brow components; the
  left brow could not be isolated in several 3/4-view crops (merges
  with the outline), so those cases rest on the right brow plus the
  visual comparison strip. R3's 0.0° readings are exact to machine
  precision (clamp-pinned), not estimates.
- Mid-frame sampling: prop-absence claims for the pedestal and shield
  rest on all 23 mid-frames PLUS 9 targeted cave samples PLUS a
  floor-center crop PLUS `coverage_audit` (shield
  PARTIALLY_IMPLEMENTED, "never held") — not sampling alone. The
  pedestal has no telemetry entry; its absence as an identifiable
  object is a pixel claim across 32 cave/interior frames.
- The differentiation conclusion rests on: dominant quantized torso
  color for Linh in #5, visual confirmation for Ông Ba/Bé Nam in all
  shared frames (one boxed measurement missed Ông Ba's torso and is
  not cited), bright-blob head extents in #4 (ratio 0.751), enlarged
  head crops of all three characters, and the corroborating
  `character_design.json` suit colors. The same record's `height_px`
  field contradicts the pixels and was discounted. Character identity
  within a frame is inferred from the cast list and shot actor fields,
  not from a per-figure identity label in the render.
- Walk-travel assessment rests on 3 samples over 1.0 s in shot #1;
  it establishes "cycle reads, travel does not" for that shot, not a
  full-shot motion measurement. The hammer assessment rests on 3
  samples of shot #5 spanning the audit's strike span (11.27–12.54 s
  for the first two samples); the no-contact conclusion rests on the
  staging distance visible in all three, not on the swing phase.
- The #14/#15/#16, #9/#10, and #19/#21 identical-framing claims are
  backed by pixel MAD (1.92 / 5.74 / 8.24 / 1.99); the #11/#12
  cast-visible claims rest on 3 samples each spanning the shot
  durations.
- Subtitle timing consistency was checked at 2 record-vs-burned
  boundaries (55.5/56.5 s); the no-slack observation is from one
  sampled boundary.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
