# Tester Scorecard — Loop Test 01 R5 "Viên đá lửa" (`req_c8bfe2d9c5c7`)

**Role:** independent visual QA tester (read-only). This scorecard
re-measures the Loop Test 01 draft after round-5 staging + beard +
apron + blink-seed work (striker-at-anvil staging, articulated hammer
head draw, beard reshape, apron, blink-seed fix), using the same
RicksClips reference dossier and the same method as the previous
scorecards (`loop01_scorecard.md`, job `req_1a67b15fbcda`;
`loop01_rerender_scorecard.md`, job `req_af4eb4e4edcc`;
`loop01_r3_scorecard.md`, job `req_b3aad2858eb6`;
`loop01_r4_scorecard.md`, job `req_763858905567`), so the scores are
directly comparable. It is a measurement report for ATLAS, not a
verdict — **Mai is the final judge** of whether any draft reaches 90%
similarity. No category below is declared as passing the ≥90 gate.

**What this draft is:** rendered 2026-11-14 ~22:09 of the same
ATLAS-invented script `examples/loop_test_01_fire_stone.studio.md`
(Linh / Ông Ba / Bé Nam, 4 scenes / 9 script shots / 7 spoken lines, 4
location archetypes). The planner split the 9 script shots into 19
content shots + end card (23 in the R4 render — TTS durations differ
slightly between renders, so shot boundaries shifted); shot numbers
below are rendered-shot indices + scene + time for THIS job. Shot 19
(`establishing`, 56.58–59.58 s) renders the end card for its whole
duration (verified at its first frame).

## Draft evaluated

| Draft | Job | File | Duration | Frames | Shots |
|---|---|---|---|---|---|
| Loop Test 01 R5 | `req_c8bfe2d9c5c7` | `agent/jobs/req_c8bfe2d9c5c7/draft.mp4` | 60.08 s | 1442 | 19 + end card |

1920×1080, 24 fps, H.264/AAC (verified by ffprobe via
`mp4_verification.json`). Technical QA: TECHNICAL_PASS
(`mp4_verification.json`: 7/7 lines, 0 failures); status
CREATIVE_REVIEW_REQUIRED; `contact_audit.json`: 2/2 interactions passed
(see Animation — the passed hammer strike now stops 14 px above the
workpiece surface, while the audit records gap 0.0: the record-vs-visual
gap persists in miniature).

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

- Extracted the MIDDLE frame of every rendered shot (19 content shots +
  end card), one ffmpeg invocation per frame (`-nostdin`, `-ss` before
  `-i`), boundaries from `timeline.json`, plus an end-card frame at
  59.8 s.
- Built 3 labeled contact sheets and viewed all of them firsthand.
- **Motion verification from the per-frame PNGs in `frames/`
  (read-only, 1442 frames):** per-frame head tracking (cream-mask
  centroid/bbox), eye-band dark-pixel fraction series for blink
  detection (same detector class as R4: dips below 40% of the shot
  median, 1–4 frames), connected-component eye-oval centroids for gaze,
  and brow-line least-squares fits — all measured in pixels. Blink
  strips for the split-shot pair were viewed frame by frame.
- Extracted targeted detail strips/crops for verification: strike
  frames (shot 4, frames 16–21, full-res + 2× crops of the
  hammer/anvil region), lift (shot 6, 3 samples), shield (shot 9, 3
  samples), walk strip (shot 3, 3 samples), beard crops (close +
  medium, with top-edge profile fits), apron torso sampling, pedestal
  hunt (shot 11 floor crops), seam crops (insert, cave floor, forge
  floor, contrast-boosted), FG-column frame (shot 17), hat crop
  (shot 0), desk crop (shot 15), subtitle boundary frames
  (17.40/17.70 s).
- Measured head diameters from bright-blob extents in full-res frames;
  torso colors by dominant quantized color in torso boxes; near-identical
  framing by mean absolute pixel difference (MAD) at 160×90 grayscale
  over ALL shot pairs (not just adjacent).
- Cross-checked records in the job dir (read-only): `subtitles.json`,
  `mp4_verification.json`, `isolation_audit.json`, `coverage_audit.json`,
  `contact_audit.json`, `character_design.json`, `timeline.json`,
  `audio_plan.json`, `voices_manifest.json`, `script.txt` (zero
  scripted blink sentences — all detected blinks are ambient),
  `action_events.json` (event spans, used ONLY to locate which shots
  contain which actions — never as evidence that an action reads).
  Audio levels measured with ffmpeg `volumedetect` on the delivered MP4.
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

| Category | Ep1 round-1 `req_ede439b89b4d` | Zeus round-1 `req_4d4db02aaef5` | Loop 01 `req_1a67b15fbcda` | Loop 01 re-render `req_af4eb4e4edcc` | Loop 01 R3 `req_b3aad2858eb6` | Loop 01 R4 `req_763858905567` | Loop 01 R5 `req_c8bfe2d9c5c7` | Gate ≥90 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Camera (angles / framing / cuts) | 55 | 48 | 42 | 55 | 55 | 55 | **55** (0) | NOT MET |
| Character (design / proportions / face / expression) | 65 | 62 | 55 | 65 | 72 | 76 | **80** (+4) | NOT MET |
| Animation (locomotion / acting / readability) | 52 | 47 | 48 | 50 | 50 | 56 | **62** (+6) | NOT MET |
| Environment (depth / detail / palette) | 48 | 48 | 50 | 52 | 52 | 52 | **52** (0) | NOT MET |
| Effects (SFX / VFX / glow integration) | 60 | 52 | 52 | 52 | 52 | 52 | **52** (0) | NOT MET |
| Subtitles (readability / splits / timing) | 62 | 60 | 78 | 78 | 78 | 78 | **78** (0) | NOT MET |
| Audio (voice / SFX / music — verified axes only) | 70 | 65 | 68 | 68 | 68 | 68 | **68** (0) | NOT MET |

**No category in this draft reaches 90. The loop gate is not met.**
Round 5 is the first round whose headline claim — the hammer strike —
is verified as a staging fix rather than a record fix: the striker
stands at the anvil, the hammer head draws over the anvil, and the gap
fell from ~2 m to 14 px. The beard reads as a beard at both distances
and the apron is present, removing the last medium Character defect;
the blink-seed fix is verified visually. Animation also gains from a
measurement correction: the R4 "walk-in-place" sample contained no
walk event, and the actual scripted walk in this render travels
274 px. What did not move at all: the lift still reads one-handed, the
shield beat still has no crouch, no prop, and no protected figure, the
pedestal still never appears, the seam and floating artifacts persist,
the identical-staging cluster GREW (a 1.60-MAD near-duplicate pair plus
new non-adjacent repeats), and the crack SFX and ambience are still
absent. The binding constraints are now the lift/shield acting, the
environment artifacts, and the identical-staging detector.

---

## Round-5 claim verification (checked in pixels, not records)

1. **Hammer contact — IMPROVED MAJORLY, not fully fixed.** The strike
   event spans 11.10–12.37 s (audit + `action_events.json`); with the
   clipped 1.267 s span the single strike moment is 11.86 s (confirmed
   by the SFX_001 anchor at 11.86 s), i.e. local frame 18 of shot 4.
   Full-res measurement of the hammer-head metal (150,156,162) against
   the workpiece top edge (y=489): head bottom f18=465, **f19=475
   (lowest), f20=473 — a 14 px gap at the lowest frame**, with the head
   horizontally over the workpiece (x 815–902 vs workpiece 827–915)
   and sparks firing from the workpiece surface. The 2× crops show
   handle → head → anvil in one vertical line with sparks bridging the
   gap: at full-frame viewing distance the strike reads as landing;
   in the enlarged crop the head visibly stops above the workpiece.
   The `contact_audit` still records gap 0.0 for this strike — the
   record-vs-visual gap persists in miniature (audit measures the
   computed head, pixels show a 14 px shortfall). **Wide-shot
   question:** NO hammer-strike event exists in the establishing shot
   6 (metal-pixel count flat ~1110 across the shot = static set
   metal, no swing), so contact cannot be assessed there; it is
   assessed in shot 4, whose `close_up` framing itself renders as a
   wide-ish forge view (R2-C2). Residual filed as R5-A2 (mild).
2. **Beard — VERIFIED at both distances.** Close range (~300 px head,
   shot 4): the beard is a light-grey chin mass with a straight thin
   dark top edge and a separate mouth dash above it — reads
   unambiguously as a beard. Medium distance (~140 px head, shot 6):
   same read — straight edge, grey fill, separate mouth; the
   grin read from R4 is gone. Numeric: top-edge profile fits deviate
   at most 1.9 px over a 176 px span (close) and 0.9 px over 110 px
   (medium), slope ~0 — the bowed chord is gone. R3-H1 beard half:
   FIXED.
3. **Apron — VERIFIED present in medium/wide shots.** 1,667
   apron-colored pixels (#5a3421 ± tolerance) in a tight vertical
   band (x 1176–1209, y 468–629) on Ông Ba's torso in shot 6, and the
   dark-brown panel with waist line reads visually in the strike
   crops, the shot-15 desk crop, and the shot-16 mid-frame. R3-H1
   apron half: FIXED.
4. **Blink schedules across split shots — VERIFIED FIXED.** Shots 9
   and 10 share directive id SC03_SH01 (the only split pair in this
   render). Eye-band series: Linh blinks at local frames 41–42 in
   shot 9 and 64–65 in shot 10. Frame-by-frame strips confirm both
   are clean 2-frame blinks (open ovals → closed arcs → open ovals).
   The schedules no longer repeat. R4-L1: FIXED. One observation, not
   a defect: in shot 11, Linh and Ông Ba both blink on local frame 53
   (verified visually — both show a 1-frame closed-eye catch). With
   independent per-character schedules, one same-frame coincidence in
   19 shots is consistent with chance; no systematic synchrony was
   found.
5. **Round-4 life claims — VERIFIED, no regression.**
   - Blinks: **28 detected dips** across 19 content shots (R4: 33
     across 23 shots with a slightly different band placement; the
     counts are the same order and the difference is methodological,
     not behavioral). 8 clean 2-frame dips, 19 one-frame catches, 1
     four-frame dip (shot 3, frames 16–19 — likely a pose artifact).
     Zero scripted blink sentences in `script.txt`; all detected
     blinks are ambient. Every character blinks.
   - Gaze: two-oval cases shift toward the scene partner — Ông Ba in
     shot 15: mean eye dx −31.0 px (Linh is to his left); Bé Nam in
     shot 0: −11.8 px (toward Linh); Ông Ba in shot 10 (closed arcs):
     −21.8 px. Consistent with R4's ±22–23 px. Several faces show
     happy closed arcs or single-component eyes and could not be
     measured by this method; no case contradicts the gaze rule.
   - Head motion: listener head-centroid vertical ranges 9.9 px
     (Ông Ba, shot 10) and 6.6 px (Bé Nam, shot 11); speaker 8.2 px
     (Linh, shot 10) — motion present in all windows, no frozen
     statue. Same order as R4's 6.6–13 px.
   - Brows: Ông Ba shot 10 (satisfied): ±13.4° symmetric slants;
     Linh shot 15 (happy): +14.1°; Bé Nam shot 0 (surprised):
     −9.1°/+9.8°; neutral control (Ông Ba shot 6): 0.0°/0.0° by
     design. Adults match R4's 13–14°; the child's ~9° is above R4's
     ~5° reading (different shot/method — reported, not claimed as
     an improvement). R4-H6 stays residual-mild: the child slant is
     still weaker than the adults'.

**Prior claims re-checked:** distinct jacket colors hold (Linh torso
quantized (160, 64, 32) ≈ `#a84332` in shot 6; Ông Ba grey and Bé Nam
green confirmed visually in all shared frames — one boxed measurement
missed Ông Ba's torso and is not cited as a number, same as R4).
Child scale holds: head widths in shot 3, Linh 136 px vs Bé Nam
102 px = 0.75. `character_design.json` STILL records `height_px: 783`
for all three — the stale-record gap is unchanged (render correct,
record wrong). Worn traits hold: bun, scarf, grey hair, orange hat
read in all sheets. Cave OTS #9 + reaction #10 show the cast in all
samples.

---

## Per-category evidence

### Camera — 55 (unchanged)

What matches the reference: 19/19 content shots are static with hard
cuts; the OTS shot #9 reads as a genuine over-the-shoulder
composition; establishing shots #3 (village road) and #6 (forge) are
well-framed; the end card is correct and centered (shot 19 + 59.8 s
frame).

What fails — every defect from the previous scorecard reproduces, and
the identical-staging class grew:

- **R2-C1 (medium). Pixel-identical staging — UNCHANGED + WORSE.**
  Full all-pairs MAD matrix: **#12→#13 MAD 1.60** (near-duplicate
  adjacent pair, worse than any R4 pair); #12→#14 4.38, #8→#11 6.57
  (non-adjacent), #12→#18 6.03 (non-adjacent), #13→#18 6.86, #14→#18
  7.15, #7→#8 8.11, #12→#15 9.31, #13→#15 9.22, #14→#15 10.78,
  #15→#18 10.05, #7→#11 11.11, #1→#2 11.84 — 14 pairs under 12. The
  interior cluster (#12/#13/#14/#15/#18) and the cave cluster
  (#7/#8/#11) each share one staging. The repeated-framing flag still
  misses all of them, including the non-adjacent repeats.
- **R2-C2 (medium). Shot-type / framing mismatch:** #0 `close_up`
  renders a wide two-shot; #4 `close_up` renders a wide-ish forge
  view with Linh's head cut by the frame top; #10 `reaction` renders
  a large-head two-shot. Same class as the previous render.
- **R2-C3 (medium). FG wall return mid-frame — UNCHANGED:** #17
  (48.96–52.59 s), the blurred wall column at x≈1100–1300 splitting
  the Linh/Ông Ba two-shot. The fit still ignores the crop at this
  framing. (One shot this render vs two in R4 — the class is
  unchanged; the count difference is segmentation, not a fix.)
- **R2-C4 (medium). The one insert is partial** (see Effects): object
  centered and glowing, but no anvil, a floating claw hand, glow wash,
  and only 1.0 s long.
- **R2-C5 (mild). Edge cuts:** #16 (Linh cut at the left edge — only
  a sliver of her head outline is visible at x=0 in the mid-frame);
  #17 (partial occlusion, R2-C3); #4 (head cut at top).
- **R2-C6 (mild). Pacing:** average content-shot length 3.14 s
  (reference ~5–6 s); 8 of 19 shots are under 2 s. Camera angles on
  paper: eye level / high only, plus the working OTS; no low angles.

### Character — 80 (+4)

What matches: consistent design across all 19 shots; faces readable;
brows present AND ANGLED on every expressive face sampled (see claim
5); expression variation genuinely exists — happy closed-arc eyes +
open smiles read in #10/#15/#17, "o" mouths vs flat-line mouths
distinguish surprise from neutral, brow slants separate
worried/surprised from neutral; the seated figure in #15 reads; **the
beard now reads as a beard at every distance sampled and the apron
reads on Ông Ba's torso** — the two halves of the largest R4 Character
gap are both closed; color + scale + worn traits + gaze + blinks +
beard + apron differentiate the cast — Linh (red + bun + yellow
scarf), Ông Ba (grey + grey hair + beard + brown apron), Bé Nam
(green + orange hat + 3/4 height) are identifiable at a glance in
every shared frame.

What fails — only mild defects remain:

- **R3-H1 (medium → FIXED).** Beard ambiguity gone (straight edge,
  ≤1.9 px deviation, reads as beard at 140 px and 300 px heads);
  apron present (1,667 px panel + visual in 3+ shots). Wrinkles still
  do not read (minor; not separately filed).
- **R2-H2 (residual mild).** Brows carry expression (13–14° adults);
  residual R4-H6: Bé Nam's slant ~9° is weaker than the adults'.
- **R3-H5 (mild). Hat dome gap — UNCHANGED.** The orange dome floats
  well above the brim with sky visible between them, and the brim
  floats above the head (#0 head crop). Reads as a hat regardless;
  the joins are the defect.
- **R2-H3 (mild).** 3 splayed fingers read as a claw in the insert
  close-up and in the shot-15 desk crop (open decision — weighted
  lightly).
- **R2-H4 (mild).** The "v" artifact + thin ground lines under the
  feet persist (walk strip, lift frames, pedestal crop); a detached
  oval shadow sits offset from the feet in the walk strip.

### Animation — 62 (+6)

What matches: poses hold cleanly with no jitter in all sampled strips;
the bend-and-pickup in #0/#2 reads; the seated pose in #15 reads; leg
cycles alternate visibly in #3; the OTS figure in #9 holds a
raised-arm guard-ish pose during the SHIELD span; **the cast is alive
between actions** — blinks land in most long shots, eyes track the
scene partner, heads move while listening (see claim 5); **the
scripted walk now demonstrably travels** (+274 px head travel, shot 3)
**and the hammer strike now lands within 14 px of the workpiece**
(see claim 1).

What fails:

- **R2-A1 (medium → RESOLVED, with a measurement correction).** The
  R4 scorecard's walk-in-place evidence was 3 samples of the tracking
  shot #1 (2.2/2.7/3.2 s) — but `action_events.json` in BOTH renders
  places the WALK event at 4.8–6.4 s, i.e. in the establishing shot,
  not in the tracking shot. The R4 sample contained no walk event; the
  leg motion seen there was idle/pose motion. In R5, the actual WALK
  event (shot 3) moves Linh's head +274 px across the frame with
  cycling legs (verified by centroid series + 3-sample strip), and
  Bé Nam's RUN moves +89 px. The defect as stated does not reproduce
  in either render's walk event. This correction, not a round-5 code
  change, is part of this round's Animation movement — stated here so
  the score history is honest.
- **R2-A2 (medium → residual mild R5-A2).** The strike now stages at
  the anvil with the head over the workpiece and a 14 px residual gap
  at the lowest frame (see claim 1). Reads as a landing strike at
  full-frame scale with sparks; the gap is visible only enlarged. The
  audit's gap 0.0 still overstates the pixels.
- **R2-A3 (medium). Two-hand lift and shield do not fully read —
  UNCHANGED.** Three samples of #6 show Linh holding a small object
  at chest level in ONE hand at small scale during the PICK_UP span
  (16.9–17.9 s) — no two-hand grip reads; the other arm hangs down.
  The SHIELD span in #9 reads as raised arms, but with no
  crouch/lean-back guard, no shield prop, and no protected figure
  (Bé Nam) in frame. This is now the only medium Animation defect.
- **R2-A4 (mild).** `coverage_audit`: 28 action events IMPLEMENTED, 3
  unsupported (same as R4). The place-on-pedestal beat is invisible
  because the pedestal itself never reads as a story object (R2-V1).
- **R4-A5 (mild).** Gaze locks for the whole shot (no saccades) and
  the listener nod reads as slow sway; sentence-level expression
  changes mid-shot are still absent (one expression per shot). These
  are the next life frontiers, queued as L6/saccades — not regressions.

### Environment — 52 (unchanged)

What matches: the forge is the best set (brick walls, anvil + visible
sparks, workbench, crates, furnace; the blurred FG crates in #4/#6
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
  PEDESTAL is still not identifiable in any of the 19 mid-frames, the
  6 cave strip samples, or the dedicated floor-center crops of #11
  (place moment + mid): dark floor blocks read as generic
  crates/boulders, Linh never approaches a distinct pedestal, and no
  stone-on-pedestal moment is visible.
- **R2-V2 (medium). Floating artifacts, all 3 families UNCHANGED:** a
  blurred dark FG bar floats in the sky at the top edge of #0/#1/#2
  (all walk-strip samples); a grey sphere floats above a crate in the
  forge (#4/#6, all hammer/lift samples); the furnace glow reads as a
  floating yellow donut ring detached from the furnace mouth
  (#4/#6, clearest in the lift frames).
- **R2-V3 (medium). Dotted diagonal texture seam — UNCHANGED:**
  confirmed at full res in the insert #5 (dotted line down the right
  side, contrast-boosted crop), in the cave floor of #11 (diagonal
  dotted line across the pavers, pedestal-hunt crop), and in the forge
  floor of #6 (subtitle-strip crops show the dotted line down the
  center and diagonals at the sides). The defect class is general, not
  crop-confined.
- **R2-V4 (mild).** No time-of-day palette shifts — morning road,
  midday forge, and evening interior all read under the same flat
  light; the reference's night/sunset/day shifts are absent. The
  village road is sparse (flat fields, boxy houses, blob bushes).

### Effects — 52 (unchanged)

What matches: the fire stone reads in the insert — centered, large, a
pale hexagon with a visible crack line and a glow halo (the hero-insert
centering holds; the red torso now reads in the insert too); forge
sparks read at the anvil and now bridge the hammer strike; the hammer
reads in hand (grey head + handle, articulated with the swing).

What fails / limits — unchanged in substance:

- **R2-F1 (medium). The insert's glow integration fails — UNCHANGED.**
  The halo washes the leg the stone rests against; the stone is held
  against a torso/leg, NOT lying on the anvil as scripted; a giant
  splayed-finger claw floats at left with no contact; the dotted seam
  crosses the frame. No environmental light spill from the EMIT is
  visible — the anvil surroundings in #5/#6 show sparks but no
  stone-glow lighting.
- **R2-F2 (medium). SFX_002 (stone crack) has no sound — UNCHANGED:**
  `coverage_audit` FAILED, "no honest synthesis map"; `audio_plan`
  contains exactly one SFX event (the hammer strike); only 1 of 2
  scripted SFX renders. The wooden shield prop is never visible in any
  frame (the PARTIALLY_IMPLEMENTED prop: "drawn only in resting
  state(s), never held") — and no resting shield reads on the table
  in #15 either (desk crop checked).
- SFX audibility by ear is UNVERIFIED (records only).

### Subtitles — 78 (unchanged)

What matches — the fix holds in the R5 render:

- **No compound splits.** All 25 phrases checked in `subtitles.json`:
  "thợ rèn", "viên đá", "Ông Ba", "lò rèn", "bệ đá", "hòn bi ve",
  "đánh rơi", "nhẹ tay", "thuộc về", "ánh đuốc", "đúng chỗ" all stay
  intact across phrase boundaries. No wrap splits in any burned frame
  sampled — every subtitle seen is a single line.
- **No flash fragments.** Shortest phrase window is 0.63 s; longest
  phrase 34 chars, all render on one line at 64 px with no overflow.
- **Placement good.** Single line, centered lower frame with clear
  breathing room below, no face obstruction in any sampled frame.
- **Timing consistent.** Sampled record-vs-burned boundary agrees:
  at 17.40 s (0.14 s before the next window opens) the burned phrase
  is still "Ông Ba bảo viên đá này không" (record 15.90–17.543); at
  17.70 s it is "giống đá thường." (record 17.543–18.483) — no early
  leak, no slack at the sampled boundary.

What keeps it below 90: the same 34-char phrase exceeds the 30-char
target (still one line, no overflow — minor). The karaoke word-by-word
style remains a deliberate difference and is not scored.

### Audio — 68 (unchanged; verified axes only)

Verified from records + waveform measurement (NOT listening):

- `mp4_verification.json`: PASSED, failures []; 7/7 lines found in the
  rendered MP4 audio, max onset error 0.013 s (R4: 0.023 s — both far
  inside the 0.1 s tolerance); A/V duration diff negligible.
- `isolation_audit.json`: PASSED (scene spans clean).
- 3 distinct voices for 3 speakers, 0 reuse warnings
  (`voices_manifest.json`); first-person per-character voices are the
  required structure, not a reference deviation to penalize.
- MP4 audio levels: mean −22.0 dB, max −2.3 dB — healthy, no
  clipping. Stems present: narration, dialogue, foley, footsteps.

Drags: SFX_002 (stone crack) renders no sound (R2-F2); NO ambience
beds (0 beds in the isolation audit, no ambience stem) although all
four locations declare location-based ambience (birds, fire crackle,
water drips, quiet room); no music stem. UNVERIFIED: pronunciation,
voice naturalness, SFX audibility/quality by ear, mix balance by ear.
The score covers sync/completeness/levels/isolation only; if listening
finds pronunciation defects, this score falls.

### Defect status vs the previous scorecard (every R2/R3/R4 defect dispositioned)

| Defect | Previous | This render | Evidence |
|---|---|---|---|
| R2-C1 identical shots | medium | **UNCHANGED + WORSE** | 14 pairs MAD < 12; #12→#13 1.60; non-adjacent #8→#11 6.57, #12→#18 6.03 |
| R2-C2 framing mismatch | medium | **UNCHANGED** | #0/#4 close_up render wide; #4 head cut at top |
| R2-C3 FG wall column | medium | **UNCHANGED** | #17, column x≈1100–1300 splitting the two-shot |
| R2-C4 insert partial | medium | **UNCHANGED** | #5: no anvil, claw hand, glow wash, 1.0 s |
| R2-C5 edge cuts | mild | **UNCHANGED** | #16 Linh sliver at left edge; #4 top cut |
| R2-C6 pacing | mild | **UNCHANGED** | avg 3.14 s; 8/19 shots under 2 s |
| R3-H1 beard/apron | medium | **FIXED** | beard straight edge ≤1.9 px dev, reads at 140/300 px; apron 1,667 px panel + visual |
| R2-H2 static brows | residual mild | **HOLDS** | slants 13–14° adults; residual R4-H6 |
| R3-H5 hat dome gap | mild | **UNCHANGED** | dome floats above brim (#0 crop) |
| R2-H3 splayed fingers | mild | **UNCHANGED** | claw in insert #5 + desk crop #15 |
| R2-H4 "v" + ground lines | mild | **UNCHANGED** | walk/lift/pedestal crops; detached shadow |
| R2-A1 walk-in-place | medium | **RESOLVED (correction)** | walk travels +274 px; R4 sample had no walk event |
| R2-A2 hammer no contact | medium | **IMPROVED (major)** | 14 px gap at lowest frame vs ~2 m; residual R5-A2 |
| R2-A3 lift/shield | medium | **UNCHANGED** | #6 one-hand; #9 no crouch/prop/protected figure |
| R2-A4 unsupported | mild | **UNCHANGED** | 3 unsupported; pedestal beat invisible |
| R2-V1 cave/pedestal | medium | **UNCHANGED** | pedestal unidentifiable in 19 mids + 6 cave samples + floor crops |
| R2-V2 floating artifacts | medium | **UNCHANGED** | sky bar, grey sphere, furnace donut all present |
| R2-V3 dotted seam | medium | **UNCHANGED** | #5, #11, #6 forge floor |
| R2-V4 no time-of-day | mild | **UNCHANGED** | same flat light across all 4 locations |
| R2-F1 glow integration | medium | **UNCHANGED** | halo wash, no light spill in #5/#6 |
| R2-F2 SFX_002/shield | medium | **UNCHANGED** | coverage FAILED; shield never visible incl. desk crop |
| R2-U1 no ambience/music | medium | **UNCHANGED** | 0 beds, no music stem |
| R2-S1 subtitle slack | mild | **UNCHANGED** | no slack at sampled boundary; 34-char phrase remains |
| R4-L1 blink synchrony | mild | **FIXED** | split shots blink at local 41–42 vs 64–65 (visual strips) |
| R4-H6 weak child brow | mild | **RESIDUAL** | ~9° measured (vs ~5° in R4, different shot/method); still weaker than adults |
| R4-A5 gaze lock / sway | mild | **UNCHANGED** | gaze static within shots; nod reads as sway; one expression/shot |
| R5-A2 hammer residual gap | — | **NEW, mild** | head stops 14 px above workpiece at lowest frame; audit still records 0.0 |

**Severe:** none.
**Medium:** R2-C1, R2-C2, R2-C3, R2-C4, R2-A3, R2-V1, R2-V2, R2-V3,
R2-F1, R2-F2, R2-U1.
**Mild:** R2-C5, R2-C6, R3-H5, R2-H3, R2-H4, R2-A4, R2-V4, R2-S1
(residual: one 34-char phrase), R4-H6, R4-A5, R5-A2.
**Confirmed good:** hammer staging at the anvil (14 px residual);
beard reads at both distances; apron present; blink schedules differ
across split shots; ambient blinks (28 detected dips, 0 scripted);
mutual gaze (shifts toward partner in all measurable cases); listener
head motion present (6.6–9.9 px ranges); brow slants (13–14° adults);
walk travel (+274 px); worn traits (bun, scarf, grey hair, hat) read
at production scale; subtitle compound protection (0 splits in 25
phrases, all single-line); distinct jacket colors + child scale
re-verified (0.75); cave OTS + reaction show the cast throughout; OTS
composition reads; insert object centering (stone large and centered,
crack line visible); forge set + FG crate blur; audio sync (0.013 s
max onset error); end card correct and centered; no narrator; 3
distinct voices, 0 reuse.

### R5 verdict paragraph

Round 5 closes the two gaps it aimed at and one it did not. The hammer
strike — the sharpest record-vs-visual finding in the loop's history,
an audit passing a strike that hit air two meters from the anvil — now
stages at the anvil with the head drawing over the workpiece and sparks
bridging a 14 px residual gap: at viewing distance it reads as a
landing strike, and only the enlarged crop shows the head stopping
short. The beard, the largest Character gap since the brows landed,
reads as a beard at every distance sampled, and the scripted apron
finally renders. The blink-seed fix is verified frame by frame. And the
walk, re-measured against the actual walk event rather than a tracking
shot that contained none, travels. But the round also sharpens what
remains: the two-hand lift still reads one-handed at the exact moment
the hero prop should be presented with both hands, the shield beat
still has no crouch, no prop, and no protected figure in frame, and
the identical-staging problem got measurably worse — fourteen
near-duplicate pairs, including a 1.60-MAD pair and two new
non-adjacent repeats, in a 19-shot draft. The environment did not move
at all: the pedestal that carries the climax still never appears, the
seam has now been confirmed on three different floors, and the stone
crack still has no sound. Character is now the closest category to the
gate on the strength of mild-only residuals; Animation's remaining
medium defect is the lift/shield acting; Camera's is the staging
repetition. Nothing in this pass reaches 90, and the next moves are
lift/shield readability, the environment artifacts, and the
identical-staging detector — in that order.

---

## Cross-draft observations for ATLAS (round prioritization input, not code)

1. **The lift/shield acting is now the whole medium Animation gap.**
   The strike and the walk are resolved or residual-mild. What remains
   is staging + scale readability: the lift must read two-handed at
   medium distance (both hands on the object, object large enough to
   read), and the shield needs the protected figure in frame with a
   crouch/lean-back guard and the prop drawn held.
2. **The identical-staging detector is now a Camera priority, not a
   backlog item.** Fourteen pairs under MAD 12, a 1.60 near-duplicate,
   and non-adjacent A-B-A repeats (#8→#11, #12→#18) in a 19-shot
   draft. The detector must cover pairs, triplets, AND non-adjacent
   repeats, and the planner must vary staging (or merge) when it fires.
3. **The hammer residual is 14 px — one shoulder/lean increment away
   from contact.** The audit's gap 0.0 vs the pixels' 14 px is the
   record-vs-visual gap in miniature; the contact audit should measure
   the DRAWN head (or state that it measures the computed head) so the
   next fix can be verified by the audit as well as by pixels.
4. **The environment backlog is unchanged and is now the largest
   category gap by defect count.** Seam (3 floors confirmed), floating
   artifacts (3 families), pedestal placement + cave identity,
   FG-vs-crop fit, time-of-day palettes. The seam's appearance on the
   forge floor (a wide, static framing) rules out crop-only
   explanations — it is a texture/geometry artifact.
5. **SFX_002 + ambience beds remain the Audio/Effects drag.** One
   scripted SFX of two renders; zero beds across four ambience-declaring
   locations; no music stem. The audio score cannot move on verified
   axes until these exist.
6. **The R4 walk-in-place finding is corrected, not carried forward.**
   Future scorecards should locate action evidence by event span
   (via `action_events.json` spans matched to shot boundaries), not by
   shot-type labels — a tracking shot with no walk event is not walk
   evidence. The same discipline applies to the strike (only shot 4
   contains one in this render).
7. **Next life frontiers, in order (unchanged):** gaze saccades,
   sentence-level expression changes mid-shot, crisper listener nod.
   Refinements; they should not precede the staging/beard/environment
   work — and the beard work is now done.

## Method notes / limits

- Blink detection rests on eye-band dark-fraction series over all
  1442 per-frame PNGs; dips below 40% of the shot median lasting 1–4
  frames are counted. The band placement differs slightly from R4's
  (per-frame cream bbox vs fixed windows), so the 28-vs-33 count
  difference is methodological, not behavioral; the R4-L1 verdict
  rests on the visually confirmed strips (41–42 vs 64–65), not on the
  counts. Happy closed-arc faces (eye fraction ~0.03) mask blinks from
  this detector, so the true count exceeds the detected 28; the
  4-frame dip in shot 3 is likely a pose artifact. One-frame dips are
  reported as catches, not as certain full blinks.
- The hammer-gap measurement rests on exact-color masks (hammer metal
  (150,156,162); workpiece top edge = topmost row with ≥10
  workpiece-orange pixels) in full-res frames 18–20 of shot 4; the
  lowest frame (f19) sets the 14 px figure. The outline extends ~3 px
  below the metal fill, so the drawn-head gap is ~11 px including the
  outline. The strike moment (11.86 s) is derived from the clipped
  span + `hammer_cycles` and corroborated by the SFX_001 anchor.
- Gaze rests on connected-component eye-oval/arc centroids in
  single mid-frames (not the R4 multi-frame median series); two cases
  were single-component and are reported as unmeasurable, not as
  zero. The shot-10 Ông Ba case uses closed-arc centroids. The claim
  is "no regression, shifts toward partner in measurable cases" —
  weaker than R4's full verification, and stated as such.
- Brow angles rest on least-squares fits to brow components in
  single mid-frames; the child-brow ~9° vs R4's ~5° uses a different
  shot and band, so no improvement is claimed from the number alone.
- Head-motion claims rest on cream-mask centroid series; nod and idle
  contributions cannot be separated from pixels alone. The R5 claim is
  presence of motion (no frozen statue), not a before/after doubling.
- Walk-travel assessment rests on a head-centroid series over the
  full WALK span (4.8–6.4 s) plus a 3-sample visual strip; Bé Nam's
  run travel (+89 px) is measured in a region that confounds as the
  two heads converge, so it is reported as approximate.
- Mid-frame sampling: prop-absence claims for the pedestal and shield
  rest on all 19 mid-frames PLUS targeted cave samples PLUS
  floor-center crops PLUS a desk crop PLUS `coverage_audit` (shield
  PARTIALLY_IMPLEMENTED, "never held") — not sampling alone. The
  pedestal has no telemetry entry; its absence as an identifiable
  object is a pixel claim across 25+ cave/interior frames.
- The differentiation conclusion rests on: dominant quantized torso
  color for Linh in shot 6, visual confirmation for Ông Ba/Bé Nam in
  all shared frames (one boxed measurement missed Ông Ba's torso and
  is not cited), bright-blob head extents in shot 3 (ratio 0.75),
  enlarged head crops, beard edge-profile fits, apron pixel counts,
  and the corroborating `character_design.json` suit colors. The same
  record's `height_px` field contradicts the pixels and was
  discounted. Character identity within a frame is inferred from the
  cast list and shot actor fields, not from a per-figure identity
  label in the render.
- The identical-framing claims are backed by pixel MAD over all 190
  shot pairs at 160×90 grayscale; subtitle timing consistency was
  checked at 1 record-vs-burned boundary (17.40/17.70 s) plus the
  record-level phrase windows.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
