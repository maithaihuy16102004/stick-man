# Tester Scorecard — Loop Test 01 RE-RENDER "Viên đá lửa" (`req_af4eb4e4edcc`)

**Role:** independent visual QA tester (read-only). This scorecard
re-measures the Loop Test 01 draft after the round-3 general systems
(distinct character palette + child scale; FG clearance) landed, using
the same RicksClips reference dossier and the same method as the
previous scorecard (`loop01_scorecard.md`, job `req_1a67b15fbcda`), so
the scores are directly comparable. It is a measurement report for
ATLAS, not a verdict — **Mai is the final judge** of whether any draft
reaches 90% similarity. No category below is declared as passing the
≥90 gate.

**What this draft is:** re-rendered 2026-11-14 ~19:58 of the same
ATLAS-invented script `examples/loop_test_01_fire_stone.studio.md`
(Linh / Ông Ba / Bé Nam, 4 scenes / 9 script shots / 7 spoken lines, 4
location archetypes). The planner split the 9 script shots into 22
rendered shots (21 in the previous render — TTS durations differ
slightly between renders, e.g. line 1 is 6.6 s here vs 5.76 s before,
so shot boundaries shifted); shot numbers below are rendered-shot
indices + scene + time for THIS job.

## Draft evaluated

| Draft | Job | File | Duration | Frames | Shots |
|---|---|---|---|---|---|
| Loop Test 01 re-render | `req_af4eb4e4edcc` | `agent/jobs/req_af4eb4e4edcc/draft.mp4` | 61.42 s | 1474 | 22 |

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

- Extracted the MIDDLE frame of every rendered shot (22 frames), one
  ffmpeg invocation per frame (`-nostdin`, `-ss` before `-i`), boundaries
  from `timeline.json` (`start_sec` + `duration`; last shot ends
  60.93 s), plus an end-card frame at 60.6 s.
- Built 3 labeled contact sheets and viewed all of them firsthand.
- Extracted targeted detail strips/crops for verification: OTS #11
  (3 samples), reaction #12 (3 samples), tracking #1 (3 samples), hammer
  #5 (4 samples), two-hand lift #7 (3 samples), pedestal #13 (3 samples),
  full-res insert #6, head crops (#0 both figures, #13 Ông Ba),
  full-res #19 (FG column).
- Measured torso colors by dominant-pixel color in full-res frames and
  head diameters from bright-blob extents; quantified near-identical
  adjacent framing by mean absolute pixel difference (MAD) at 160×90
  grayscale.
- Cross-checked records in the job dir (read-only): `subtitles.json`,
  `mp4_verification.json`, `isolation_audit.json`, `coverage_audit.json`,
  `contact_audit.json`, `character_design.json`, `timeline.json`,
  `audio_plan.json`, `voices_manifest.json`. Audio levels measured with
  ffmpeg `volumedetect` on the delivered MP4.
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

| Category | Ep1 round-1 `req_ede439b89b4d` | Zeus round-1 `req_4d4db02aaef5` | Loop 01 `req_1a67b15fbcda` | Loop 01 re-render `req_af4eb4e4edcc` | Gate ≥90 |
|---|---:|---:|---:|---:|---|
| Camera (angles / framing / cuts) | 55 | 48 | 42 | **55** (+13) | NOT MET |
| Character (design / proportions / face / expression) | 65 | 62 | 55 | **65** (+10) | NOT MET |
| Animation (locomotion / acting / readability) | 52 | 47 | 48 | **50** (+2) | NOT MET |
| Environment (depth / detail / palette) | 48 | 48 | 50 | **52** (+2) | NOT MET |
| Effects (SFX / VFX / glow integration) | 60 | 52 | 52 | **52** (0) | NOT MET |
| Subtitles (readability / splits / timing) | 62 | 60 | 78 | **78** (0) | NOT MET |
| Audio (voice / SFX / music — verified axes only) | 70 | 65 | 68 | **68** (0) | NOT MET |

**No category in this draft reaches 90. The loop gate is not met.**
The round-3 fixes are real and verified in pixels: the two severe
failures from the previous scorecard are gone or downgraded — no shot
in this draft is empty or blocked, and the three characters are no
longer interchangeable. Camera (+13) and Character (+10) made the
largest moves. Everything else is flat: the action systems, the cave
set, the floating artifacts, the seam, and the audio gaps are
unchanged in substance. The binding constraints are now animation
readability, environment artifacts, and worn character traits — not
camera blocking.

---

## Round-3 claim verification (all three claims checked in pixels)

1. **Distinct jacket colors — VERIFIED.** Dominant torso colors in
   full-res frames: Linh (166, 66, 50) ≈ `#a84332` brick red;
   Ông Ba (105, 112, 126) ≈ `#6b7280` ash grey; Bé Nam (44, 125, 77)
   ≈ `#2e7d4f` green. The three figures are color-distinct in every
   sampled frame, including the insert close-up (red torso reads).
   `character_design.json` agrees on the suit colors.
2. **Bé Nam at 3/4 height — VERIFIED.** Head-diameter ratios
   (bright-blob extents, full res): #0 152/202 px = 0.75; #13 168/225
   px = 0.747; #3 104/139 px = 0.748. Bé Nam reads visibly shorter in
   every shared frame. NOTE — the record disagrees with the pixels in
   the other direction this time: `character_design.json` still
   records `height_px: 783` for all three characters. The render is
   correct; the record is stale. Do not use that record as evidence
   for rendered height.
3. **Cave OTS + reaction no longer blocked — VERIFIED.** OTS #11
   (26.06–29.21 s): all 3 samples show Linh center-frame holding the
   stone plus the Ông Ba over-the-shoulder figure at right, with the
   FG rock framing the left edge. Reaction #12 (29.21–32.72 s): all 3
   samples show Linh + Ông Ba fully visible, no occlusion. The 6.5 s
   of no-cast footage from the previous render is gone.

---

## Per-category evidence

### Camera — 55 (Loop 01: 42, Ep1 r1: 55, Zeus r1: 48)

What matches the reference: 22/22 shots are static with hard cuts;
the OTS shot #11 now reads as a genuine over-the-shoulder composition
(back-of-head foreground figure + subject in focus + FG rock framing);
establishing shots #3 (village road) and #7 (forge) are well-framed;
reaction #8 frames the anvil + stone + sparks readably between two
heads; the end card is correct and centered (#21).

What fails:

- **R2-C1 (medium). Pixel-identical consecutive shots — UNCHANGED.**
  #14→#15 MAD 1.24 (was 1.11); #15→#16 MAD 4.61 (was 4.62). Three
  shots (37.2–41.4 s, 4.2 s) share one staging. The repeated-framing
  flag still misses this triplet.
- **R2-C2 (medium). Shot-type / framing mismatch, 3+ shots:** #0
  `close_up` renders a wide two-shot; #5 `close_up` renders a wide
  forge shot; #4/#8 `reaction` render giant-head framings with bodies
  cut. Same class as the previous render.
- **R2-C3 (medium, downgraded from severe L-C2). FG wall return
  mid-frame in #19** (50.62–54.1 s): the blurred wall column lands at
  x≈1140–1400, splitting the two-shot and partially occluding Ông Ba.
  The central figure (Linh) stays clear this time, so this is no
  longer a subject-hiding failure — but the fit still ignores the
  crop at this framing.
- **R2-C4 (medium). The one insert is partial** (see Effects): object
  centered and glowing, but no anvil, a floating claw hand, glow wash,
  and only 1.0 s long.
- **R2-C5 (mild). Edge cuts:** #18 (figure cut at the left edge);
  #19 (partial occlusion, R2-C3). The cave FG-rock edge cuts from the
  previous render are gone.
- **R2-C6 (mild). Pacing:** average shot length 2.77 s (reference
  ~5–6 s); 8 of 22 shots are under 2 s. Camera angles on paper: eye
  level / high only, plus the now-working OTS; no low angles.

### Character — 65 (Loop 01: 55, Ep1 r1: 65, Zeus r1: 62)

What matches: consistent design across all 22 shots; faces readable;
brows present on every face sampled; expression variation genuinely
exists — happy closed-arc eyes + open smiles read in #12/#17/#19/#20,
"o" mouths vs flat-line mouths distinguish surprise from neutral
across shots; the seated figure in #17 reads; **color + scale now
differentiate the cast** (see claim verification above) — the three
figures are identifiable at a glance in every shared frame.

What fails — the script's worn traits still render for NONE of the
three characters:

- **R2-H1 (medium, downgraded from severe L-H1). No worn traits.**
  Head crops of all three characters show identical plain white discs:
  no tied-high black hair on Linh (script: "Black hair tied high"), no
  short grey hair / white beard / wrinkles on Ông Ba (script: "Râu
  bạc, nếp nhăn hiền hậu"), no short black hair or orange hat on Bé
  Nam (script: "Mũ màu cam"). No yellow scarf on Linh, no leather
  apron on Ông Ba. The reference's "one identifying accessory per
  character" is still entirely absent; differentiation now rests on
  shirt color + child scale alone.
- **R2-H2 (medium). Brows carry no expression.** Every brow sampled is
  a flat horizontal dash; brow angle never changes. Expression
  variation is eyes + mouth only — the reference's primary expression
  carrier is still static.
- **R2-H3 (mild).** 3 splayed fingers read as a claw in the insert
  close-up (open decision — weighted lightly).
- **R2-H4 (mild).** The "v" artifact + thin ground lines under the
  feet persist (#1/#19); a detached oval shadow sits offset from the
  walking figure's feet in #1.

### Animation — 50 (Loop 01: 48, Ep1 r1: 52, Zeus r1: 47)

What matches: poses hold cleanly with no jitter in all sampled strips;
the bend-and-pickup in #2 reads (crouch + object at the hand); the
seated pose in #17 reads; leg cycles alternate visibly in #1; the
hammer now visibly raises and lowers across the #5 samples (a swing
cycle exists, where the previous render showed a static chest-level
hold); the OTS figure in #11 holds a raised-arm guard-ish pose during
the SHIELD span.

What fails — the round-2 action systems still do not read at
production shot scale:

- **R2-A1 (medium). Walk-in-place — UNCHANGED.** Three samples of
  tracking #1 (2.2/2.7/3.2 s) show legs cycling while Linh's screen
  position stays essentially unchanged; Bé Nam's scripted run reads as
  a leaning leg cycle in place.
- **R2-A2 (medium). The hammer strike never connects.** Four samples
  of #5 (12.0/12.5/13.0/14.0 s) show the raise/lower cycle, but Linh
  stands ~2 m from the anvil (which sits center-frame behind Ông Ba,
  with sparks) and strikes air. The `contact_audit` passes the
  HAMMER_STRIKE 2/2 while the pixels show no contact — the
  record-vs-visual gap again.
- **R2-A3 (medium). Two-hand lift and shield do not fully read.**
  Three samples of #7 show Linh holding a tiny grey speck in ONE
  extended hand, other arm hanging — no two-hand grip at production
  scale. The SHIELD span in #11 reads as raised arms, but with no
  crouch/lean-back guard, no shield prop, and no protected figure
  (Bé Nam) in frame.
- **R2-A4 (mild).** `coverage_audit`: 28 action events IMPLEMENTED, 3
  unsupported. The place-on-pedestal beat is invisible because the
  pedestal itself never reads as a story object (R2-V1).

### Environment — 52 (Loop 01: 50, Ep1 r1: 48, Zeus r1: 48)

What matches: the forge is the best set (brick walls, anvil + visible
sparks, workbench, crates, furnace; the blurred FG crates in #5/#7
frame the shots coherently); the interior reads (wood plank floor, red
rug, desk + chair, wall panels, plaster grain); the village road reads
(dirt road, fences, low houses, fields); the cave shots now read as a
space (FG rocks frame the edges, torch + boulders visible) instead of
a wall; the end card is clean.

What fails vs the reference's detailed 3D backgrounds with 3 depth
layers:

- **R2-V1 (medium). The cave is still the weakest set and it carries
  the climax.** Brick paver floor identical to the forge floor; flat
  brown panel walls with no rock facets readable at shot scale; the
  torch reads as a yellow oval on a thin stick; and the PEDESTAL — the
  scene's story object, scripted as a landmark ("bệ đá giữa hang") —
  is still not identifiable in any of the 22 mid-frames or the 9 cave
  detail samples: dark floor blocks read as generic boulders/crates,
  Linh never approaches a distinct pedestal, and no stone-on-pedestal
  moment is visible. Location identity is weak: cave floor = forge
  floor.
- **R2-V2 (medium). Floating artifacts, all 3 families UNCHANGED:** a
  blurred dark FG bar floats in the sky at the top edge of #0/#1/#2
  (all walk-strip samples); a grey sphere floats above a crate in the
  forge (#5/#7, all hammer-strip samples); the furnace glow reads as a
  floating yellow donut ring detached from the furnace mouth
  (#5/#7/#8).
- **R2-V3 (medium). Dotted diagonal texture seam** in tight crops:
  confirmed at full res in the insert #6 (dotted line running down the
  right side) and faintly in #19. Same artifact class as the Zeus
  re-score's R2Z-N1.
- **R2-V4 (mild).** No time-of-day palette shifts — morning road,
  midday forge, and evening interior all read under the same flat
  light; the reference's night/sunset/day shifts are absent. The
  village road is sparse (flat fields, boxy houses, blob bushes).

### Effects — 52 (Loop 01: 52, Ep1 r1: 60, Zeus r1: 52)

What matches: the fire stone reads in the insert — centered, large, a
pale hexagon with a visible crack line and a glow halo (the hero-insert
centering holds; the red torso now reads in the insert too); forge
sparks read at the anvil; the hammer reads in hand (grey head + handle).

What fails / limits — unchanged in substance:

- **R2-F1 (medium). The insert's glow integration fails.** The halo
  washes the leg the stone rests against; the stone is held against a
  torso/leg, NOT lying on the anvil as scripted; a giant splayed-finger
  claw floats at left with no contact; the dotted seam crosses the
  frame. No environmental light spill from the EMIT is visible — the
  anvil surroundings in #6/#8 show sparks but no stone-glow lighting.
- **R2-F2 (medium). SFX_002 (stone crack) has no sound** —
  `coverage_audit` FAILED, "no honest synthesis map"; only 1 of 2
  scripted SFX renders. The wooden shield prop is never visible in any
  frame (the PARTIALLY_IMPLEMENTED prop: "drawn only in resting
  state(s), never held") — and no resting shield reads on the table
  in #14–#20 either.
- SFX audibility by ear is UNVERIFIED (records only).

### Subtitles — 78 (Loop 01: 78, Ep1 r1: 62, Zeus r1: 60)

What matches — the fix holds in the re-render:

- **No compound splits.** All 25 phrases checked in `subtitles.json`:
  "thợ rèn", "viên đá", "Ông Ba", "lò rèn", "bệ đá", "hòn bi ve",
  "đánh rơi", "nhẹ tay", "thuộc về" all stay intact across phrase
  boundaries. No wrap splits in any burned frame sampled — every
  subtitle seen is a single line.
- **No flash fragments.** Shortest phrase window is 0.60 s (vs 0.16–
  0.35 s lone fragments in the round-1 drafts); longest phrase 34
  chars, all render on one line at 64 px with no overflow.
- **Placement good.** Single line, centered lower frame with clear
  breathing room below, no face obstruction in any sampled frame.
- **Timing consistent.** Sampled record-vs-burned boundaries agree:
  "thợ rèn trẻ nhất làng." (record 5.69–7.32) is the burned phrase at
  6.45 s; "tôi tìm thấy một viên đá lạ" (8.21–10.21) is burned at
  9.93 s; "nơi ánh đuốc không bao giờ tắt." (30.27–32.37) is burned
  at 31.0/32.3 s.

What keeps it below 90: the same 34-char phrase exceeds the 30-char
target (still one line, no overflow — minor); one sampled boundary
shows ~0.34 s of record-vs-burned slack (the #19 phrase is burned at
52.36 s, ~0.34 s before its record window opens at 52.70 s — the same
slack class as the previous render's ~0.3 s). The karaoke word-by-word
style remains a deliberate difference and is not scored.

### Audio — 68 (Loop 01: 68, Ep1 r1: 70, Zeus r1: 65; verified axes only)

Verified from records + waveform measurement (NOT listening):

- `mp4_verification.json`: PASSED, failures []; 7/7 lines found in the
  rendered MP4 audio, max onset error 0.023 s (previous render: 0.015 s
  — both far inside the 0.1 s tolerance); A/V duration diff negligible.
- `isolation_audit.json`: PASSED (scene spans clean).
- 3 distinct voices for 3 speakers, 0 reuse warnings
  (`voices_manifest.json`); first-person per-character voices are the
  required structure, not a reference deviation to penalize.
- MP4 audio levels: mean −22.0 dB, max −1.1 dB — healthy, no
  clipping. Stems present: narration, dialogue, foley, footsteps.

Drags: SFX_002 (stone crack) renders no sound (R2-F2); NO ambience
beds (0 beds in the isolation audit, no ambience stem) although all
four locations declare location-based ambience (birds, fire crackle,
water drips, quiet room); no music stem. UNVERIFIED: pronunciation,
voice naturalness, SFX audibility/quality by ear, mix balance by ear.
The score covers sync/completeness/levels/isolation only; if listening
finds pronunciation defects, this score falls.

### Re-render defect list

**Severe:** none. Both previous severe defects are resolved or
downgraded: L-C1 (empty/blocked cave shots) is FIXED; L-H1 (zero
differentiation) is downgraded to medium R2-H1 (color + scale now
differentiate; worn traits still absent); L-C2 (FG occlusion) is
downgraded to medium R2-C3.
**Medium:** R2-C1 (pixel-identical #14/#15 + near-identical #16),
R2-C2 (shot-type/framing mismatch #0/#5/#4/#8), R2-C3 (FG wall column
mid-frame in #19), R2-C4 (insert partial: no anvil, claw hand, glow
wash), R2-H1 (no worn traits: hair/beard/hat/scarf/apron), R2-A1
(walk-in-place), R2-A2 (hammer strike never connects; audit passes
2/2), R2-A3 (two-hand lift reads one-hand; shield partial), R2-V1
(cave reads as brick room; pedestal never identifiable), R2-V2
(floating FG bar / grey sphere / furnace donut), R2-V3 (dotted seam in
tight crops), R2-F1 (insert glow wash, no light spill), R2-F2
(SFX_002 missing; shield never visible), R2-U1 (no ambience beds, no
music stem).
**Mild:** R2-C5 (edge cuts #18/#19), R2-C6 (2.77 s average shot
length), R2-H2 (brows static; eyes + mouth carry expression), R2-H3
(splayed fingers), R2-H4 ("v" artifact, detached shadow), R2-A4 (3
unsupported actions), R2-V4 (no time-of-day palettes; sparse road),
R2-S1 (one 34-char phrase; ~0.34 s boundary slack).
**Confirmed good:** subtitle compound protection (0 splits in 25
phrases, all single-line); distinct jacket colors verified pixel-exact;
child scale verified at 0.75 in three shots; cave OTS + reaction show
the cast throughout; OTS composition reads; expression wiring lands
visibly (happy eyes/smiles in #12/#17/#19/#20); insert object centering
(stone large and centered, crack line visible); forge set + FG crate
blur; audio sync (0.023 s max onset error); end card correct and
centered; no narrator; 3 distinct voices, 0 reuse.

### Re-render verdict paragraph

The re-render proves the round-3 fixes landed where they were aimed.
The cave sequence that previously showed six and a half seconds of
empty walls now shows the cast throughout, with a readable
over-the-shoulder composition; the three characters that previously
rendered as interchangeable slate-blue figures now wear three distinct
script-specified colors, and the ten-year-old reads visibly shorter at
exactly the specified 0.75 scale. Camera and Character moved the most
of any round so far. But the draft also confirms the remaining gap is
no longer about blocking or palette: the hammer still strikes air two
meters from the anvil while its audit passes, the two-hand lift still
reads one-handed, the pedestal that carries the climax still never
appears as an identifiable object, the furnace glow is still a
floating donut, the dotted seam still crosses the insert, and no
character wears a single identifying accessory — no hair, no beard, no
hat, no scarf, no apron. The record-vs-visual gap persists as the
sharpest QA finding: audits pass actions the pixels contradict, and
`character_design.json` now records the wrong height for the child
while the render is correct. Nothing in this pass is within striking
distance of the ≥90 gate except Subtitles, and the next moves are
animation readability, environment artifacts, and worn traits — not
more camera or palette work.

---

## Cross-draft observations for ATLAS (round prioritization input, not code)

1. **The record-vs-visual gap now cuts both ways.** `contact_audit`
   2/2 PASS while the hammer never touches the anvil (records
   optimistic); `character_design.json` records height 783 px for Bé
   Nam while the pixels measure 0.75 scale (record stale). Neither
   direction is usable as evidence without a pixel check.
2. **The FG fit's next frontier is the crop, confirmed again.** The
   clearance pass fixed the azimuth-blocking class completely (cave
   shots clean), but #19 shows the same failure family one level down:
   a fit computed against the full frame lands mid-frame after the
   crop. The fix must be computed against the final visible window
   (camera + crop).
3. **Action readability is now the binding animation constraint.**
   The systems exist (swing cycles, guard poses, holds) but read
   weakly at production shot scale: the striker must be staged AT the
   anvil, the lift must read two-handed at medium distance, the shield
   needs the protected figure in frame. Staging, not primitives, is
   the gap.
4. **Worn traits are the next character frontier.** Color + scale
   moved Character +10; the remaining gap is entirely hair/beard/hat/
   accessory art in the front view. The one-eye win in Zeus showed
   trait fixes move the measurement when they land visibly — the same
   is now true for hair, beard, and hat.
5. **The pedestal needs action-aware placement.** It exists in the
   world spec at a fixed far-left position and never reads. A support
   landmark named by a scene's events should stage within the action
   area, or the place-on-pedestal beat stays invisible no matter how
   well the cast is framed.
6. **Subtitle work remains done to the current model.** Zero splits
   held across the re-render. Further gains need the karaoke decision
   from Mai or TTS word timestamps — neither is a code fix for this
   loop.
7. **Audio sync remains the strongest measured area** (0.023 s max
   onset error). What would change the audio score is listening
   verification, the missing crack SFX, and ambience beds — the last
   two are the only audio items code can still move.

## Method notes / limits

- Mid-frame sampling: prop-absence claims for the pedestal and shield
  rest on all 22 mid-frames PLUS 9 targeted cave samples PLUS
  `coverage_audit` (shield PARTIALLY_IMPLEMENTED, "never held") — not
  sampling alone. The pedestal has no telemetry entry; its absence as
  an identifiable object is a pixel claim across 31 cave/interior
  frames.
- The differentiation conclusion rests on: dominant-pixel torso
  colors in full-res frames (all three within a few RGB units of the
  specified hex values), bright-blob head extents in three shots
  (ratios 0.747–0.75), enlarged head crops of all three characters,
  and the corroborating `character_design.json` suit colors. The
  same record's `height_px` field contradicts the pixels and was
  discounted (see claim verification §2). Character identity within a
  frame is inferred from the cast list and shot actor fields, not
  from a per-figure identity label in the render.
- Walk-travel assessment rests on 3 samples over 1.0 s in shot #1;
  it establishes "cycle reads, travel does not" for that shot, not a
  full-shot motion measurement. The hammer assessment rests on 4
  samples over 2.0 s of a 3.8 s shot.
- The #14/#15 identical-framing claim is backed by pixel MAD (1.24);
  the #11/#12 cast-visible claims rest on 3 samples each spanning the
  full shot durations.
- Subtitle timing consistency was checked at 4 record-vs-burned
  boundaries, not all 25; the ~0.34 s slack figure is from one sampled
  boundary (#19).
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
