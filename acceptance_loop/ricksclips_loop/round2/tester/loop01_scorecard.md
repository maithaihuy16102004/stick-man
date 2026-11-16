# Tester Scorecard — Loop Test 01 "Viên đá lửa" (`req_1a67b15fbcda`)

**Role:** independent visual QA tester (read-only). This scorecard measures
the ATLAS-invented loop-test draft against the same RicksClips reference
dossier and the same method as the round-1 scorecards, so the scores are
directly comparable. It is a measurement report for ATLAS, not a verdict —
**Mai is the final judge** of whether any draft reaches 90% similarity. No
category below is declared as passing the ≥90 gate.

**What this draft is:** rendered 2026-11-14 after the round-2 general
systems (SHIELD, prop-on-support rest, hero prop insert grammar, two-hand
handling, light payoff + object reaction, expression wiring, scene
richness, captions, voice audition) landed in the merged tree. Script:
ATLAS-invented `examples/loop_test_01_fire_stone.studio.md` (Linh / Ông Ba
/ Bé Nam, 4 scenes / 9 script shots / 7 spoken lines, 4 location
archetypes). The planner split the 9 script shots into 21 rendered shots;
shot numbers below are rendered-shot indices + scene + time.

## Draft evaluated

| Draft | Job | File | Duration | Frames | Shots |
|---|---|---|---|---|---|
| Loop Test 01 | `req_1a67b15fbcda` | `agent/jobs/req_1a67b15fbcda/draft.mp4` | 59.54 s | 1429 | 21 |

1920×1080, 24 fps, H.264/AAC (verified by ffprobe). Technical QA:
TECHNICAL_PASS (`mp4_verification.json`: 7/7 lines, 0 failures); status
CREATIVE_REVIEW_REQUIRED; `contact_audit.json`: 2/2 interactions passed
(see Animation — the passed hammer strike never visually connects with
the anvil).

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

- Extracted the MIDDLE frame of every rendered shot (21 frames), one
  ffmpeg invocation per frame (`-nostdin`, `-ss` before `-i`), boundaries
  from `timeline.json` (`start_sec` + `duration`; last shot ends 59.03 s,
  end card to 59.54 s), plus an end-card frame at 59.3 s.
- Built 3 labeled contact sheets and viewed all of them firsthand.
- Extracted targeted detail strips/crops for verification: OTS #10
  (3 samples), reaction #11 (3 samples), tracking #1 (3 samples), hammer
  #4 (4 samples), two-hand lift #6 (3 samples), shield #9 (2 samples),
  pedestal #12 (3 samples), full-res insert #5, head crops (#0 both
  figures, #7 Ông Ba).
- Measured torso colors by pixel median in full-res frames and head
  diameters from bright-blob extents; quantified near-identical adjacent
  framing by mean absolute pixel difference (MAD) at 160×90 grayscale.
- Cross-checked records in the job dir (read-only): `subtitles.json`,
  `mp4_verification.json`, `isolation_audit.json`, `coverage_audit.json`,
  `contact_audit.json`, `character_design.json`, `timeline.json`,
  `audio_plan.json`. Audio levels measured with ffmpeg `volumedetect`
  on the delivered MP4.
- **UNVERIFIED by this pass (cannot listen):** pronunciation, voice
  naturalness, SFX audibility/quality by ear, music balance by ear. The
  audio score covers ONLY sync, completeness, levels, and isolation as
  measured from records and waveforms, and says so.

## Scoring scale

Same as previous scorecards, 0–100. 90+ = matches the reference, trivial
gaps only. 70–89 = recognizably close, visible gaps. 50–69 = partial,
major traits missing or broken in a substantial minority of shots.
30–49 = weak, systemic breakage. Under 30 = mostly absent or broken.
Scores are whole numbers; no false precision is claimed.

---

## Score table

| Category | Ep1 round-1 `req_ede439b89b4d` | Zeus round-1 `req_4d4db02aaef5` | Loop 01 `req_1a67b15fbcda` | Gate ≥90 |
|---|---:|---:|---:|---|
| Camera (angles / framing / cuts) | 55 | 48 | **42** | NOT MET |
| Character (design / proportions / face / expression) | 65 | 62 | **55** | NOT MET |
| Animation (locomotion / acting / readability) | 52 | 47 | **48** | NOT MET |
| Environment (depth / detail / palette) | 48 | 48 | **50** | NOT MET |
| Effects (SFX / VFX / glow integration) | 60 | 52 | **52** | NOT MET |
| Subtitles (readability / splits / timing) | 62 | 60 | **78** | NOT MET |
| Audio (voice / SFX / music — verified axes only) | 70 | 65 | **68** | NOT MET |

**No category in this draft reaches 90. The loop gate is not met.**
Subtitles made the largest genuine move (+16 to +18 vs the round-1
drafts): the compound splits are gone. Everything else is flat or worse,
and Camera fell below both round-1 drafts because two consecutive shots
(6.5 s, 11% of the runtime) show no cast at all. Character fell because
a 3-character cast with explicitly specified distinct traits renders
with zero differentiation.

---

## Per-category evidence

### Camera — 42 (Ep1 r1: 55, Zeus r1: 48)

What matches the reference: 21/21 shots are static with hard cuts;
establishing shots #3 (village road) and #6 (forge) are well-framed;
reaction #7 frames the anvil + stone + sparks readably between two
heads; the end card is correct and centered (#20).

What fails:

- **L-C1 (severe). Two consecutive shots show no cast — 6.5 s, 11% of
  the runtime.** OTS #10 (25.65–28.75 s): all 3 samples show dark cave
  walls filling the frame, only a sliver of a head/arm at the right
  edge and a tiny grey stone on the floor — no over-the-shoulder
  figure, no pedestal, no Linh entering. Reaction #11 (28.75–32.19 s):
  all 3 samples show an EMPTY cave — walls, one torch, one tiny stone
  on the floor, zero characters. The camera is behind/inside geometry
  for the whole cave entrance beat. (`detail_loop01/strip_ots10.png`,
  `strip_react11.png`.)
- **L-C2 (severe). FG wall return occludes the subject in #18**
  (49.13–52.4 s): a blurred wall column lands mid-frame and hides the
  central figure's body; the second figure is cut at the right edge.
  The foreground fit ignores the crop at this framing.
- **L-C3 (medium). Pixel-identical consecutive shots.** #13→#14 MAD
  1.11 (objectively near-identical); #14→#15 MAD 4.62. Three shots
  (36.81–41.01 s, 4.2 s) share one staging. The planner flags #9 for
  repeated framing but NOT #13/#14 — the flag missed the worst case.
- **L-C4 (medium). Shot-type / framing mismatch, 3+ shots:** #0
  `close_up` renders a wide two-shot; #4 `close_up` renders a wide
  forge shot; #7 `reaction` renders a giant-head ECU with bodies cut.
- **L-C5 (medium). The one insert is partial** (see Effects): object
  centered and glowing, but no anvil, a floating claw hand, glow wash,
  and only 1.0 s long.
- **L-C6 (medium). Edge cuts in 5+ shots:** #8/#9/#12 (third figure
  cut by the dark FG rock at right), #17 (figure cut at left edge),
  #18 (figure cut at right).
- **L-C7 (mild). Pacing:** average shot length 2.81 s (reference
  ~5–6 s); 8 of 21 shots are under 2 s. Camera angles on paper: eye
  level / high only, plus the 2 broken OTS shots; no low angles.

### Character — 55 (Ep1 r1: 65, Zeus r1: 62)

What matches: consistent design across all 21 shots; faces readable;
brows present on every face sampled; expression variation genuinely
exists now — happy closed-arc eyes + open smiles read in #16/#17/#19,
"o" mouths vs flat-line mouths distinguish surprise from neutral
across shots; the seated figure in #16 reads.

What fails — the script specifies distinct traits for all 3 characters
and NONE of them render:

- **L-H1 (severe). Zero differentiation, measured two ways.** Pixel
  medians of the two torsos in full-res #0 are (57,74,94) and
  (48,60,82) — the same slate-blue family; `character_design.json`
  records all three suits as `#3a4a5f` and all three heights as
  783 px. Linh's brick-red shirt + yellow scarf, Ông Ba's ash-grey
  shirt + leather apron, Bé Nam's green shirt + orange hat: none
  render. Head crops of both #0 figures show identical plain white
  discs — no tied-high black hair on Linh, no orange hat on Bé Nam;
  the #7 Ông Ba head crop shows no grey hair, no white beard, no
  wrinkles. Bé Nam (age 10) renders at adult scale: equal head
  diameters (~300 px each in #0) and equal height. The reference's
  "1–2 flat colors + one identifying accessory per character" is
  entirely absent; the three figures are interchangeable.
  (`detail_loop01/head_0_left.png`, `head_0_right.png`,
  `head_7_right.png`.)
- **L-H2 (medium). Brows carry no expression.** Every brow sampled is
  a flat horizontal dash; brow angle never changes. Expression
  variation is eyes + mouth only — better than the round-1 drafts
  (happy eyes now exist), but the reference's primary expression
  carrier is still static.
- **L-H3 (mild).** 3 splayed fingers read as a claw in the insert
  close-up (open decision — weighted lightly).
- **L-H4 (mild).** The "v" artifact + thin ground lines under the
  feet persist (#0/#1); a detached oval shadow sits offset from the
  walking figure's feet in #1.

### Animation — 48 (Ep1 r1: 52, Zeus r1: 47)

What matches: poses hold cleanly with no jitter in all sampled strips;
the bend-and-pickup in #2 reads (crouch + object at the hand); the
seated pose in #16 reads; leg cycles alternate visibly in #1.

What fails — the round-2 action systems do not read in the pixels at
production shot scale:

- **L-A1 (medium). Walk-in-place.** Three samples of tracking #1
  (2.2/2.7/3.2 s) show legs cycling while screen positions stay
  essentially unchanged; Bé Nam's scripted run reads as a standing
  leg cycle. Same family as the round-1 drafts.
- **L-A2 (medium). The hammer strike never connects.** Four samples
  of #4 (11.5/12.5/13.5/14.2 s) show Linh standing in one spot holding
  the hammer at chest level; no raise-and-strike swing is visible in
  any sample, and she stands ~2 m from the anvil (which sits behind
  Ông Ba, with sparks). The `contact_audit` passes the HAMMER_STRIKE
  2/2 while the pixels show no strike — the record-vs-visual gap
  again. (`detail_loop01/strip_hammer.png`.)
- **L-A3 (medium). Two-hand lift and shield do not read.** Three
  samples of #6 show Linh holding a tiny white speck in ONE extended
  hand, other arm hanging — no two-hand grip. Two samples of #9 show
  a one-arm wave, no crouch/lean-back guard, no shield prop, no
  protected figure behind. (`strip_lift.png`, `strip_shield.png`.)
- **L-A4 (mild).** `coverage_audit`: 28 action events IMPLEMENTED, 3
  unsupported. The place-on-pedestal beat is invisible because the
  pedestal itself never appears (L-V1).

### Environment — 50 (Ep1 r1: 48, Zeus r1: 48)

What matches: the forge is the best set (brick walls, anvil + visible
sparks, workbench, crates, furnace; the blurred FG crate in #4/#6
frames the shot coherently); the interior reads (wood plank floor,
red rug, desk + chair, wall panels, plaster grain); the village road
reads (dirt road, fences, low houses, fields); the end card is clean.

What fails vs the reference's detailed 3D backgrounds with 3 depth
layers:

- **L-V1 (medium). The cave is the weakest set and it carries the
  climax.** Brick paver floor identical to the forge floor; flat brown
  panel walls with no rock facets readable at shot scale; the torch
  reads as a yellow oval on a thin stick; and the PEDESTAL — the
  scene's story object, scripted as a landmark — never appears in any
  of the 21 mid-frames or the 8 cave detail samples. Location identity
  is weak: cave floor = forge floor.
- **L-V2 (medium). Floating artifacts, 3 families:** a blurred dark
  FG bar floats in the sky at the top edge of #0/#1 (all walk-strip
  samples); a grey sphere floats above a crate in the forge (#4/#6,
  all hammer-strip samples); the furnace glow reads as a floating
  yellow donut ring detached from the furnace mouth (#4/#6/#7).
- **L-V3 (medium). Dotted diagonal texture seam** in tight crops:
  confirmed at full res in the insert #5 (right side) and in the #7
  head crop (diagonal dashed line across the floor). Same artifact
  class as the Zeus re-score's R2Z-N1.
- **L-V4 (mild).** No time-of-day palette shifts — morning road,
  midday forge, and evening interior all read under the same flat
  light; the reference's night/sunset/day shifts are absent. The
  village road is sparse (flat fields, boxy houses, blob bushes).

### Effects — 52 (Ep1 r1: 60, Zeus r1: 52)

What matches: the fire stone reads in the insert — centered, large, a
pale hexagon with a visible crack line and a glow halo (the hero-insert
centering is a real improvement over the Zeus inserts, where objects
were usually absent or marginal); forge sparks read at the anvil; the
hammer reads in hand (grey head + handle).

What fails / limits:

- **L-F1 (medium). The insert's glow integration fails.** The halo
  washes the leg the stone rests against; the stone is held against a
  torso/leg, NOT lying on the anvil as scripted; a giant splayed-finger
  claw floats at left with no contact; the dotted seam crosses the
  frame. No environmental light spill from the EMIT is visible — the
  anvil surroundings in #5/#7 show sparks but no stone-glow lighting.
  (`detail_loop01/insert5_full.png`.)
- **L-F2 (medium). SFX_002 (stone crack) has no sound** —
  `coverage_audit` FAILED, "no honest synthesis map"; only 1 of 2
  scripted SFX renders. The wooden shield prop is never visible in any
  frame (the PARTIALLY_IMPLEMENTED prop: "drawn only in resting
  state(s), never held") — and no resting shield reads on the table
  in #13–#16 either.
- SFX audibility by ear is UNVERIFIED (records only).

### Subtitles — 78 (Ep1 r1: 62, Zeus r1: 60)

What matches — a genuine, verified fix:

- **No compound splits.** All 25 phrases checked in `subtitles.json`:
  "thợ rèn", "viên đá", "Ông Ba", "lò rèn", "bệ đá", "hòn bi ve",
  "đánh rơi", "nhẹ tay", "thuộc về" all stay intact across phrase
  boundaries. No wrap splits in any burned frame sampled — every
  subtitle seen is a single line.
- **No flash fragments.** Shortest phrase window is 0.57 s (vs 0.16–
  0.35 s lone fragments in the round-1 drafts); longest phrase 34
  chars, all render on one line at 64 px with no overflow.
- **Placement good.** Single line, centered lower frame with clear
  breathing room below, no face obstruction in any sampled frame.
- **Timing consistent.** Sampled record-vs-burned boundaries agree:
  "tôi tìm thấy một viên đá lạ" (record 7.78–9.52) is the burned
  phrase at 7.86 s; "nơi ánh đuốc không bao giờ tắt." (29.78–31.84)
  is burned at 30.5/31.5 s; "Đặt nó xuống đi, nhẹ tay thôi."
  (32.19–34.40) is burned at 33.0 s.

What keeps it below 90: one 34-char phrase exceeds the 30-char target
(still one line, no overflow — minor); one sampled boundary shows
~0.3 s of record-vs-burned slack (the #18 phrase appears ~0.3 s
before its record window). The karaoke word-by-word style remains a
deliberate difference and is not scored.

### Audio — 68 (Ep1 r1: 70, Zeus r1: 65; verified axes only)

Verified from records + waveform measurement (NOT listening):

- `mp4_verification.json`: PASSED, failures []; 7/7 lines found in the
  rendered MP4 audio, max onset error 0.015 s (best measured of the
  three drafts); A/V duration diff negligible.
- `isolation_audit.json`: PASSED (scene spans clean).
- 3 distinct voices for 3 speakers, 0 reuse warnings
  (`voices_manifest.json`); first-person per-character voices are the
  required structure, not a reference deviation to penalize.
- MP4 audio levels: mean −22.0 dB, max −1.1 dB — healthy, no
  clipping. Stems present: narration, dialogue, foley, footsteps.

Drags: SFX_002 (stone crack) renders no sound (L-F2); NO ambience
beds (0 beds in the isolation audit, no ambience stem) although all
four locations declare location-based ambience (birds, fire crackle,
water drips, quiet room); no music stem. UNVERIFIED: pronunciation,
voice naturalness, SFX audibility/quality by ear, mix balance by ear.
The score covers sync/completeness/levels/isolation only; if listening
finds pronunciation defects, this score falls.

### Loop 01 defect list

**Severe:** L-C1 (OTS #10 blocked + reaction #11 empty — 6.5 s no
cast), L-C2 (FG wall occludes subject in #18), L-H1 (zero character
differentiation: same color/height/face, no hair/beard/hat, child at
adult scale).
**Medium:** L-C3 (pixel-identical #13/#14 + near-identical #15), L-C4
(shot-type/framing mismatch #0/#4/#7), L-C5 (insert partial: no anvil,
claw hand, glow wash), L-C6 (edge cuts 5+ shots), L-A1 (walk-in-place),
L-A2 (hammer strike never connects), L-A3 (two-hand lift / shield do
not read), L-V1 (cave reads as brick room; pedestal never appears),
L-V2 (floating FG bar / grey sphere / furnace donut), L-V3 (dotted
seam in tight crops), L-F1 (insert glow wash, no light spill), L-F2
(SFX_002 missing; shield never visible), L-U1 (no ambience beds, no
music stem).
**Mild:** L-C7 (2.81 s average shot length), L-H2 (brows static; eyes
+ mouth carry expression), L-H3 (splayed fingers), L-H4 ("v" artifact,
detached shadow), L-A4 (3 unsupported actions), L-V4 (no time-of-day
palettes; sparse road), L-S1 (one 34-char phrase; ~0.3 s boundary
slack).
**Confirmed good:** subtitle compound protection (0 splits in 25
phrases, all single-line); expression wiring lands visibly (happy
eyes/smiles in #16/#17/#19); insert object centering (stone large and
centered, crack line visible); forge set + FG crate blur; audio sync
(0.015 s max onset error, best measured); end card correct and
centered; no narrator; 3 distinct voices, 0 reuse.

### Loop 01 verdict paragraph

The loop-test draft proves two things at once. The subtitle system is
genuinely fixed: zero compound splits in 25 phrases, every burned
caption a single well-placed line, timing consistent — the largest
single-category move in any scorecard so far. And the expression
wiring genuinely lands: happy eyes and smiles are visible where the
script asks for them. But the draft also exposes the sharpest failures
yet measured: six and a half seconds of cave sequence with no cast on
screen at all, a pedestal that never appears, and three characters
with explicitly specified distinct costumes, hair, beard, hat, and
ages rendering as three interchangeable slate-blue figures of
identical height. The round-2 action systems — shield, two-hand lift,
hammer strike, prop-on-support rest — all report success in the
records and none of them read in the pixels at production shot scale:
the hammer never strikes the anvil, the lift uses one hand, the shield
is an arm wave, the stone never rests on a pedestal that does not
exist. The camera is now the binding constraint (empty/blocked shots,
identical consecutive framings, FG occlusion), followed by character
distinctiveness. Nothing in this pass is within striking distance of
the ≥90 gate except Subtitles, and the gap is still systemic.

---

## Cross-draft observations for ATLAS (round prioritization input, not code)

1. **The record-vs-visual gap is now the dominant QA finding across
   all three drafts.** In this draft: `contact_audit` 2/2 PASS while
   the hammer never touches the anvil; `coverage_audit` says 28 action
   events IMPLEMENTED while shield/two-hand/rest beats are invisible;
   `character_design` records three templates (female/elderly/child)
   while the pixels show one figure. Verification must read rendered
   pixels through the production path — telemetry passing is not
   evidence.
2. **Camera geometry blocking is a new severe failure class.** The
   cave OTS/reaction pair is not a framing preference — the camera is
   inside/behind environment geometry for 6.5 s. Any staging or camera
   change needs a "cast visible in frame" check on rendered pixels,
   per shot, before delivery.
3. **FG fitting must account for the crop.** The FG wall return reads
   well in the interior wide (#13) and occludes the subject in the
   tighter #18; the FG bar floats in the sky in #0/#1. A fit computed
   against the render camera but not the crop reproduces the same
   class of silent failure the establishing-camera fit had.
4. **Character distinctiveness is now the sharpest single gap after
   camera.** The script's explicit color words, hair, beard, hat, and
   age produced zero visible differentiation. A deterministic
   distinct-palette system keyed on role+identity, plus worn traits
   (hair/beard/hat) that survive the front view, is the next trait
   frontier — the one-eye win in Zeus showed trait fixes move the
   measurement when they land visibly.
5. **Subtitle work is done to the current model.** The compound
   lexicon + glue + char-proportional timing removed every split the
   previous scorecards found. Further subtitle gains need either the
   karaoke decision from Mai or TTS word timestamps — neither is a
   code fix for this loop.
6. **Audio sync remains the strongest measured area** (0.015 s max
   onset error). What would change the audio score is listening
   verification, the missing crack SFX, and ambience beds — the last
   two are the only audio items code can still move.

## Evidence files (this directory)

- Contact sheets: `loop01_sheet_1.png` … `loop01_sheet_3.png`
  (21 mid-frames + end card).
- Mid-frames: `frames_loop01/mid_00.png` … `mid_20.png` (full
  1920×1080) + `endcard.png`.
- Shot table: `loop01_shot_table.json`.
- Detail strips: `detail_loop01/strip_ots10.png` (L-C1),
  `detail_loop01/strip_react11.png` (L-C1),
  `detail_loop01/strip_walk1.png` (L-A1/L-H4/L-V2),
  `detail_loop01/strip_hammer.png` (L-A2/L-V2),
  `detail_loop01/strip_lift.png` (L-A3),
  `detail_loop01/strip_shield.png` (L-A3),
  `detail_loop01/strip_pedestal.png` (L-V1).
- Detail crops: `detail_loop01/head_0_left.png` +
  `head_0_right.png` (L-H1, identical heads),
  `detail_loop01/head_7_right.png` (L-H1 no beard/hair + L-V3 seam),
  `detail_loop01/insert5_full.png` (L-C5/L-F1, full-res insert).
- Detail source frames: `detail_loop01/ots10_*.png`,
  `react11_*.png`, `walk1_*.png`, `hammer_*.png`, `lift_*.png`,
  `shield_*.png`, `pedestal_*.png`.

## Method notes / limits

- Mid-frame sampling: prop-absence claims for the pedestal and shield
  rest on all 21 mid-frames PLUS 8 targeted cave/interior samples PLUS
  `coverage_audit` (shield PARTIALLY_IMPLEMENTED, "never held") — not
  sampling alone. The pedestal has no telemetry entry; its absence is
  a pixel claim across 29 cave/interior frames.
- The zero-differentiation conclusion rests on: pixel-median torso
  colors in full-res #0, bright-blob head extents (~300 px each),
  enlarged head crops of all three characters, and the corroborating
  `character_design.json` record (identical suit + height). Character
  identity within a frame is inferred from the cast list and shot
  actor fields, not from a per-figure identity label in the render.
- Walk-travel assessment rests on 3 samples over 1.0 s in shot #1;
  it establishes "cycle reads, travel does not" for that shot, not a
  full-shot motion measurement. The hammer assessment rests on 4
  samples over 2.7 s of a 3.8 s shot.
- The #13/#14 identical-framing claim is backed by pixel MAD (1.11);
  the #10/#11 empty-shot claims rest on 3 samples each spanning the
  full shot durations.
- Subtitle timing consistency was checked at 4 record-vs-burned
  boundaries, not all 25; the ~0.3 s slack figure is from one sampled
  boundary (#18).
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
