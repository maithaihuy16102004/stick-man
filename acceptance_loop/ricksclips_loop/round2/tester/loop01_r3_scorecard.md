# Tester Scorecard — Loop Test 01 R3 "Viên đá lửa" (`req_b3aad2858eb6`)

**Role:** independent visual QA tester (read-only). This scorecard
re-measures the Loop Test 01 draft after round-3 System 3 (worn traits:
hair / beard / hat / scarf) landed on top of Systems 1+2 (distinct
palette + child scale; FG clearance), using the same RicksClips
reference dossier and the same method as the previous scorecards
(`loop01_scorecard.md`, job `req_1a67b15fbcda`; `loop01_rerender_
scorecard.md`, job `req_af4eb4e4edcc`), so the scores are directly
comparable. It is a measurement report for ATLAS, not a verdict —
**Mai is the final judge** of whether any draft reaches 90%
similarity. No category below is declared as passing the ≥90 gate.

**What this draft is:** re-rendered 2026-11-14 ~20:35 of the same
ATLAS-invented script `examples/loop_test_01_fire_stone.studio.md`
(Linh / Ông Ba / Bé Nam, 4 scenes / 9 script shots / 7 spoken lines, 4
location archetypes). The planner split the 9 script shots into 21
rendered shots (22 in the previous render — TTS durations differ
slightly between renders, so shot boundaries shifted); shot numbers
below are rendered-shot indices + scene + time for THIS job.

## Draft evaluated

| Draft | Job | File | Duration | Frames | Shots |
|---|---|---|---|---|---|
| Loop Test 01 R3 | `req_b3aad2858eb6` | `agent/jobs/req_b3aad2858eb6/draft.mp4` | 60.21 s | 1445 | 21 |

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

- Extracted the MIDDLE frame of every rendered shot (21 frames), one
  ffmpeg invocation per frame (`-nostdin`, `-ss` before `-i`), boundaries
  from `timeline.json` (`start_sec` + `duration`; last shot ends
  59.7 s), plus an end-card frame at 60.0 s.
- Built 3 labeled contact sheets and viewed all of them firsthand.
- Extracted targeted detail strips/crops for verification: tracking #1
  (3 samples), hammer #5 (3 samples), lift #7 (3 samples), OTS #11
  (3 samples), reaction #12 (3 samples), pedestal #13 (3 samples),
  #19 (3 samples), full-res insert #6, head crops (Linh #4, Ông Ba #8
  and #17, Bé Nam #4, OTS back-of-head #11), scarf crop (#4),
  torso-color boxes (#5), subtitle boundary frame (52.0 s).
- Measured head diameters from bright-blob extents in full-res frames;
  torso colors by dominant quantized color in visually-verified torso
  boxes; near-identical adjacent framing by mean absolute pixel
  difference (MAD) at 160×90 grayscale.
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

| Category | Ep1 round-1 `req_ede439b89b4d` | Zeus round-1 `req_4d4db02aaef5` | Loop 01 `req_1a67b15fbcda` | Loop 01 re-render `req_af4eb4e4edcc` | Loop 01 R3 `req_b3aad2858eb6` | Gate ≥90 |
|---|---:|---:|---:|---:|---:|---|
| Camera (angles / framing / cuts) | 55 | 48 | 42 | 55 | **55** (0) | NOT MET |
| Character (design / proportions / face / expression) | 65 | 62 | 55 | 65 | **72** (+7) | NOT MET |
| Animation (locomotion / acting / readability) | 52 | 47 | 48 | 50 | **50** (0) | NOT MET |
| Environment (depth / detail / palette) | 48 | 48 | 50 | 52 | **52** (0) | NOT MET |
| Effects (SFX / VFX / glow integration) | 60 | 52 | 52 | 52 | **52** (0) | NOT MET |
| Subtitles (readability / splits / timing) | 62 | 60 | 78 | 78 | **78** (0) | NOT MET |
| Audio (voice / SFX / music — verified axes only) | 70 | 65 | 68 | 68 | **68** (0) | NOT MET |

**No category in this draft reaches 90. The loop gate is not met.**
System 3 is real and verified in pixels: four of the five scripted worn
traits now read at production scale, and Character made the only move
this round (+7) — the first category to enter the 70s on any Loop 01
render. Everything else is flat: the identical-shot triplet, the FG
wall column, the hammer that strikes air, the invisible pedestal, the
floating artifacts, the seam, the missing crack SFX, and the absent
ambience are all unchanged in substance. The binding constraints are
now animation readability, the beard's readability at distance, and
environment artifacts — not identity: the cast is finally
identifiable at a glance.

---

## System 3 claim verification (worn traits — checked in pixels)

All five scripted worn traits were checked in production frames:

1. **Linh's tied hair (bun) — VERIFIED, reads at all scales.** The
   dark bun knot reads on top of the head in every Linh frame sampled
   (#0/#1/#4/#5/#7/#11/#12/#17/#19), including the wide establishing
   shots. Head crop (#4) shows a clean ring/knot above the head
   circle.
2. **Linh's yellow scarf — VERIFIED, reads.** A gold band at the neck
   reads in all Linh frames; the #4 close crop shows a clean outlined
   band wider than the torso, in the scripted yellow. Minor: a small
   gap between the chin and the band is visible at close range — it
   reads as a scarf, not as attached cloth.
3. **Ông Ba's grey hair — VERIFIED.** The grey cap reads in front
   view (#5/#8/#13/#17) and the grey nape reads from behind (OTS #11
   back-of-head crop: the top half of the head disc is solid grey).
4. **Ông Ba's white beard — PARTIAL: reads as a beard at close range,
   grin-ambiguous at medium distance.** The #8 head crop shows a
   light-grey chin crescent distinct from the cream face — a beard.
   But at medium distance (#5/#13/#19, and the #17 seated shot) the
   beard's heavy dark top chord dominates and the shape reads as a
   wide grin: in the #19 strip Ông Ba appears to be smiling broadly
   in a neutral scene. The trait differentiates him (no other
   character has the chin shape), but its *meaning* flips with
   distance. This is the weakest of the five traits.
5. **Bé Nam's orange hat — VERIFIED, reads.** Orange dome + brim read
   in every Bé Nam frame. Minor (new, R3-H5): at close range the dome
   floats above the brim with a visible gap of background between
   them (head crop #4) — the hat still reads as a hat, but the dome
   is detached from the brim.
6. **Ông Ba's leather apron — STILL ABSENT.** The script declares it
   ("Tạp dề da màu nâu đậm", line 197); no apron shape reads on Ông
   Ba's torso in any frame. System 3 did not cover aprons; the gap
   remains.

**Prior claims re-checked:** distinct jacket colors hold — dominant
torso colors in visually-verified boxes in #5: Linh (160, 64, 48) ≈
`#a84332`, Ông Ba (96, 112, 112) ≈ `#6b7280` (quantized); Bé Nam's
green reads in every shared frame (boxed measurement missed the small
torso twice — stated as visual confirmation, not a number). Child
scale holds: head widths in #4, Linh 258 px vs Bé Nam 195 px = 0.756.
`character_design.json` STILL records `height_px: 783` for all three —
the stale-record gap from the previous scorecard is unchanged (render
correct, record wrong). Cave OTS #11 + reaction #12 show the cast in
all 6 strip samples — the clearance fix holds.

---

## Per-category evidence

### Camera — 55 (unchanged)

What matches the reference: 21/21 shots are static with hard cuts;
the OTS shot #11 reads as a genuine over-the-shoulder composition
(back-of-head foreground figure with grey nape + subject in focus +
FG rock framing the left edge); establishing shots #3 (village road)
and #7 (forge) are well-framed; reaction #8 frames the anvil + stone
+ sparks readably between two heads; the end card is correct and
centered (#20 + 60.0 s frame).

What fails — every defect from the previous scorecard reproduces:

- **R2-C1 (medium). Pixel-identical consecutive shots — UNCHANGED.**
  #14→#15 MAD 1.71 (was 1.24); #15→#16 MAD 5.24 (was 4.61). Three
  shots (37.27–41.47 s, 4.2 s) share one staging. NEW instance of the
  same class: #9→#10 MAD 7.94 (tracking + medium in the cave, same
  staging, figures in the same positions). The repeated-framing flag
  still misses both.
- **R2-C2 (medium). Shot-type / framing mismatch, 3+ shots:**
  #0 `close_up` renders a wide two-shot; #5 `close_up` renders a
  wide forge shot; #4/#8 `reaction` render giant-head framings with
  bodies cut. Same class as the previous render.
- **R2-C3 (medium). FG wall return mid-frame in #19 — UNCHANGED**
  (50.4–56.7 s): the blurred wall column lands at x≈1140–1400 in all
  3 strip samples, splitting the two-shot and partially occluding
  Ông Ba. The fit still ignores the crop at this framing.
- **R2-C4 (medium). The one insert is partial** (see Effects): object
  centered and glowing, but no anvil, a floating claw hand, glow wash,
  and only 1.0 s long.
- **R2-C5 (mild). Edge cuts:** #18 (figure cut at the left edge);
  #19 (partial occlusion, R2-C3).
- **R2-C6 (mild). Pacing:** average shot length 2.84 s (reference
  ~5–6 s); 8 of 21 shots are under 2 s. Camera angles on paper: eye
  level / high only, plus the working OTS; no low angles.

### Character — 72 (+7)

What matches: consistent design across all 21 shots; faces readable;
brows present on every face sampled; expression variation genuinely
exists — happy closed-arc eyes + open smiles read in #12/#17/#19,
"o" mouths vs flat-line mouths distinguish surprise from neutral
across shots; the seated figure in #17 reads; **color + scale +
worn traits now differentiate the cast** — Linh (red + bun + yellow
scarf), Ông Ba (grey + grey hair + beard), Bé Nam (green + orange
hat + 3/4 height) are identifiable at a glance in every shared frame,
including wide shots. The reference's "one identifying accessory per
character" is now substantially present: the hat and the scarf are
the clearest accessory reads this system has produced.

What fails:

- **R3-H1 (medium; R2-H1 downgraded). Beard ambiguity + apron
  absent.** The beard reads as a beard only at close range and as a
  grin at medium distance (see claim verification §4) — the elder's
  most distinctive trait is the least reliably read. The scripted
  leather apron renders nowhere. Wrinkles ("nếp nhăn hiền hậu") do
  not read either.
- **R2-H2 (medium). Brows carry no expression — UNCHANGED.** Every
  brow sampled (all five head crops, all expressions) is a flat
  horizontal dash; brow angle never changes. Expression variation is
  eyes + mouth only — the reference's primary expression carrier is
  still static. This is now the largest single Character gap after
  the beard.
- **R3-H5 (mild, NEW). Hat dome gap.** At close range the orange
  dome floats above the brim with background visible between them
  (#4 head crop). Reads as a hat regardless; the join is the defect.
- **R2-H3 (mild).** 3 splayed fingers read as a claw in the insert
  close-up (open decision — weighted lightly).
- **R2-H4 (mild).** The "v" artifact + thin ground lines under the
  feet persist (tracking strip, #5); a detached oval shadow sits
  offset from Bé Nam's feet in the tracking strip.

### Animation — 50 (unchanged)

What matches: poses hold cleanly with no jitter in all sampled strips;
the bend-and-pickup in #2 reads (crouch + object at the hand); the
seated pose in #17 reads; leg cycles alternate visibly in #1; the OTS
figure in #11 holds a raised-arm guard-ish pose during the SHIELD span.

What fails — the round-2 action systems still do not read at
production shot scale:

- **R2-A1 (medium). Walk-in-place — UNCHANGED.** Three samples of
  tracking #1 (2.2/2.7/3.2 s) show legs cycling while Linh's screen
  position stays essentially unchanged; Bé Nam's scripted run reads as
  a leaning leg cycle in place.
- **R2-A2 (medium). The hammer strike never connects — UNCHANGED.**
  Three samples of #5 (12.5/13.5/14.5 s) show Linh holding the hammer
  at chest/face level ~2 m from the anvil (which sits center-frame
  behind Ông Ba, with sparks) and striking air. The `contact_audit`
  passes the HAMMER_STRIKE 2/2 while the pixels show no contact — the
  record-vs-visual gap again.
- **R2-A3 (medium). Two-hand lift and shield do not fully read —
  UNCHANGED.** Three samples of #7 show Linh holding a tiny grey speck
  in ONE extended hand, other arm hanging — no two-hand grip at
  production scale. The SHIELD span in #11 reads as raised arms, but
  with no crouch/lean-back guard, no shield prop, and no protected
  figure (Bé Nam) in frame.
- **R2-A4 (mild).** `coverage_audit`: 28 action events IMPLEMENTED, 3
  unsupported. The place-on-pedestal beat is invisible because the
  pedestal itself never reads as a story object (R2-V1).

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
  PEDESTAL — the scene's story object, scripted as a landmark
  ("bệ đá giữa hang") — is still not identifiable in any of the 21
  mid-frames or the 9 cave detail samples: dark floor blocks read as
  generic boulders/crates (one dark block behind Linh in #11 could be
  the pedestal, but nothing marks it as one), Linh never approaches
  a distinct pedestal, and no stone-on-pedestal moment is visible.
- **R2-V2 (medium). Floating artifacts, all 3 families UNCHANGED:** a
  blurred dark FG bar floats in the sky at the top edge of #0/#1/#2
  (all walk-strip samples); a grey sphere floats above a crate in the
  forge (#5/#7, all hammer-strip samples); the furnace glow reads as a
  floating yellow donut ring detached from the furnace mouth
  (#5/#7/#8).
- **R2-V3 (medium). Dotted diagonal texture seam — UNCHANGED, scope
  widened:** confirmed at full res in the insert #6 (dotted line
  running down the right side), faintly in #19, and now also in the
  wide road shot #0 (dotted line across the field, visible in the
  scarf-crop frame). The seam is not confined to tight crops.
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
  `coverage_audit` FAILED, "no honest synthesis map"; only 1 of 2
  scripted SFX renders. The wooden shield prop is never visible in any
  frame (the PARTIALLY_IMPLEMENTED prop: "drawn only in resting
  state(s), never held") — and no resting shield reads on the table
  in #14–#20 either.
- SFX audibility by ear is UNVERIFIED (records only).

### Subtitles — 78 (unchanged)

What matches — the fix holds in the R3 render:

- **No compound splits.** All 25 phrases checked in `subtitles.json`:
  "thợ rèn", "viên đá", "Ông Ba", "lò rèn", "bệ đá", "hòn bi ve",
  "đánh rơi", "nhẹ tay", "thuộc về", "ánh đuốc", "đúng chỗ" all stay
  intact across phrase boundaries. No wrap splits in any burned frame
  sampled — every subtitle seen is a single line.
- **No flash fragments.** Shortest phrase window is 0.51 s (was 0.60 s;
  still no sub-half-second fragment); longest phrase 34 chars, all
  render on one line at 64 px with no overflow.
- **Placement good.** Single line, centered lower frame with clear
  breathing room below, no face obstruction in any sampled frame.
- **Timing consistent.** Sampled record-vs-burned boundaries agree:
  "thợ rèn trẻ nhất làng." (record 5.70–7.34) is the burned phrase at
  6.46 s; "nơi ánh đuốc không bao giờ tắt." (30.40–32.66) is burned
  at 31.14 s; "chỉ là một hòn bi ve bị nung nóng." (52.17–54.12) is
  burned at 53.5 s; at 52.0 s (0.17 s before the next window opens)
  the burned phrase is still the previous one — no early leak at the
  sampled boundary.

What keeps it below 90: the same 34-char phrase exceeds the 30-char
target (still one line, no overflow — minor). The karaoke word-by-word
style remains a deliberate difference and is not scored.

### Audio — 68 (unchanged; verified axes only)

Verified from records + waveform measurement (NOT listening):

- `mp4_verification.json`: PASSED, failures []; 7/7 lines found in the
  rendered MP4 audio, max onset error 0.022 s (previous render: 0.023 s
  — both far inside the 0.1 s tolerance); A/V duration diff negligible.
- `isolation_audit.json`: PASSED (scene spans clean).
- 3 distinct voices for 3 speakers, 0 reuse warnings
  (`voices_manifest.json`); first-person per-character voices are the
  required structure, not a reference deviation to penalize.
- MP4 audio levels: mean −22.5 dB, max −1.5 dB — healthy, no
  clipping. Stems present: narration, dialogue, foley, footsteps.

Drags: SFX_002 (stone crack) renders no sound (R2-F2); NO ambience
beds (0 beds in the isolation audit, no ambience stem) although all
four locations declare location-based ambience (birds, fire crackle,
water drips, quiet room); no music stem. UNVERIFIED: pronunciation,
voice naturalness, SFX audibility/quality by ear, mix balance by ear.
The score covers sync/completeness/levels/isolation only; if listening
finds pronunciation defects, this score falls.

### Defect status vs the previous scorecard (every R2 defect dispositioned)

| Defect | Previous | This render | Evidence |
|---|---|---|---|
| R2-C1 identical shots | medium | **UNCHANGED** | MAD #14→#15 1.71, #15→#16 5.24; new pair #9→#10 7.94 |
| R2-C2 framing mismatch | medium | **UNCHANGED** | #0/#5 close_up render wide; #4/#8 giant-head reactions |
| R2-C3 FG wall column | medium | **UNCHANGED** | #19 column x≈1140–1400 in all 3 samples |
| R2-C4 insert partial | medium | **UNCHANGED** | #6: no anvil, claw hand, glow wash, 1.0 s |
| R2-C5 edge cuts | mild | **UNCHANGED** | #18 left-edge cut; #19 occlusion |
| R2-C6 pacing | mild | **UNCHANGED** | avg 2.84 s; 8/21 shots under 2 s |
| R2-H1 no worn traits | medium | **IMPROVED → R3-H1** | 4/5 traits read; beard ambiguous at distance, apron absent |
| R2-H2 static brows | medium | **UNCHANGED** | flat dashes in all 5 head crops |
| R2-H3 splayed fingers | mild | **UNCHANGED** | claw in insert #6 |
| R2-H4 "v" + ground lines | mild | **UNCHANGED** | tracking strip, #5; detached shadow in tracking strip |
| R2-A1 walk-in-place | medium | **UNCHANGED** | tracking strip: position static, legs cycle |
| R2-A2 hammer no contact | medium | **UNCHANGED** | #5 strip: ~2 m gap; audit passes 2/2 |
| R2-A3 lift/shield | medium | **UNCHANGED** | #7 one-hand; #11 no crouch/prop/protected figure |
| R2-A4 unsupported | mild | **UNCHANGED** | 3 unsupported; pedestal beat invisible |
| R2-V1 cave/pedestal | medium | **UNCHANGED** | pedestal unidentifiable in 21 mids + 9 cave samples |
| R2-V2 floating artifacts | medium | **UNCHANGED** | sky bar, grey sphere, furnace donut all present |
| R2-V3 dotted seam | medium | **UNCHANGED** | #6, #19, and now also wide shot #0 |
| R2-V4 no time-of-day | mild | **UNCHANGED** | same flat light across all 4 locations |
| R2-F1 glow integration | medium | **UNCHANGED** | halo wash, no light spill in #6/#8 |
| R2-F2 SFX_002/shield | medium | **UNCHANGED** | coverage FAILED; shield never visible |
| R2-U1 no ambience/music | medium | **UNCHANGED** | 0 beds, no music stem |
| R2-S1 subtitle slack | mild | **IMPROVED** | no slack at sampled boundary; 34-char phrase remains |
| R3-H5 hat dome gap | — | **NEW, mild** | dome floats above brim at close range (#4 crop) |

**Severe:** none.
**Medium:** R2-C1, R2-C2, R2-C3, R2-C4, R3-H1 (beard ambiguity +
apron absent), R2-H2, R2-A1, R2-A2, R2-A3, R2-V1, R2-V2, R2-V3,
R2-F1, R2-F2, R2-U1.
**Mild:** R2-C5, R2-C6, R3-H5, R2-H3, R2-H4, R2-A4, R2-V4, R2-S1
(residual: one 34-char phrase).
**Confirmed good:** worn traits (bun, scarf, grey hair, hat) read at
production scale; subtitle compound protection (0 splits in 25
phrases, all single-line); distinct jacket colors re-verified;
child scale re-verified at 0.756; cave OTS + reaction show the cast
throughout; OTS composition reads; expression wiring lands visibly
(happy eyes/smiles in #12/#17/#19); insert object centering (stone
large and centered, crack line visible); forge set + FG crate blur;
audio sync (0.022 s max onset error); end card correct and centered;
no narrator; 3 distinct voices, 0 reuse.

### R3 verdict paragraph

System 3 delivered what it promised where it matters most: the three
figures that two renders ago were interchangeable slate-blue discs are
now Linh-with-the-bun-and-yellow-scarf, the grey-haired bearded elder,
and the small boy in the orange hat — identifiable at a glance in
every frame, including the wide shots. That is the first time any
render in this loop has carried the reference's "one identifying
accessory per character" in visible form, and it is why Character is
the only category to move. But the render also shows exactly where
the trait work stops short: the beard — the elder's most distinctive
feature — reads as a grin at the very distances where most of the
story plays, the apron is still missing, and the brows, the
reference's primary expression carrier, have never once changed
angle. Around the characters, nothing else moved: the hammer still
strikes air two meters from the anvil while its audit passes, the
pedestal that carries the climax still never appears as an
identifiable object, the FG wall column still splits the two-shot in
#19, the dotted seam now shows up even in a wide road shot, and the
stone crack still has no sound. The record-vs-visual gap persists in
both directions — the contact audit passes a strike the pixels
contradict, and the character record still claims the child is full
height while the pixels measure 0.756. Nothing in this pass is within
striking distance of the ≥90 gate except Subtitles, and the next
moves are animation readability (striker staging, two-hand and shield
readability), the beard's distance readability, and environment
artifacts — not more identity work.

---

## Cross-draft observations for ATLAS (round prioritization input, not code)

1. **The beard needs a distance-readable shape, not more beard.**
   The close-range read is fine; the failure is the heavy dark top
   chord dominating at medium distance. Whatever carries the beard's
   identity at 300+ px head size must survive at 150 px head size —
   the current chord does the opposite.
2. **Brows are now the largest Character gap.** With traits landed,
   the static flat dash is the only face element that never varies.
   The reference's expression system is brow-led; ours is eyes-and-
   mouth-only. A brow-angle system would move Character more than
   any further accessory work.
3. **The record-vs-visual gap is now a standing QA finding, not a
   one-off.** Three consecutive renders: contact audit passes a
   non-contact strike; the height record contradicts the pixels in
   the other direction. No record should be cited as evidence for a
   rendered behavior without a pixel check — in either direction.
4. **The identical-staging detector needs to cover pairs, not just
   triplets, and segmentation-adjacent shots.** #9→#10 (MAD 7.94)
   is a second instance in this render alone; the flag missed both
   the triplet and the pair.
5. **The seam is no longer a tight-crop-only artifact.** Its
   appearance in the wide road shot #0 means the fix must be sought
   in the texture/geometry path generally, not in crop handling.
6. **Staging, not primitives, remains the animation gap.** The
   swing, guard, and hold systems exist; the striker must be staged
   AT the anvil, the lift must read two-handed at medium distance,
   and the shield needs the protected figure in frame. Same finding
   as the last two scorecards, unchanged by this render.
7. **Subtitle and audio-sync work remains done to the current
   model.** Zero splits held across three renders; onset error
   0.022 s. Further gains need the karaoke decision from Mai, TTS
   word timestamps, listening verification, the crack SFX, and
   ambience beds — the last two are the only items code can move.

## Method notes / limits

- Mid-frame sampling: prop-absence claims for the pedestal and shield
  rest on all 21 mid-frames PLUS 9 targeted cave samples PLUS
  `coverage_audit` (shield PARTIALLY_IMPLEMENTED, "never held") — not
  sampling alone. The pedestal has no telemetry entry; its absence as
  an identifiable object is a pixel claim across 30 cave/interior
  frames.
- The differentiation conclusion rests on: dominant quantized torso
  colors in visually-verified boxes (#5: Linh and Ông Ba within a few
  RGB units of the specified hex values; Bé Nam's green confirmed
  visually in all shared frames after two boxed measurements missed
  the small torso), bright-blob head extents in #4 (ratio 0.756),
  enlarged head crops of all three characters, and the corroborating
  `character_design.json` suit colors. The same record's `height_px`
  field contradicts the pixels and was discounted. Character identity
  within a frame is inferred from the cast list and shot actor fields,
  not from a per-figure identity label in the render.
- The beard verdict rests on 5 head crops (close range) plus the
  medium-distance reads in #5/#13/#17/#19 strips and sheets; "reads
  as a grin" is a perceptual judgment at those distances, stated as
  such.
- Walk-travel assessment rests on 3 samples over 1.0 s in shot #1;
  it establishes "cycle reads, travel does not" for that shot, not a
  full-shot motion measurement. The hammer assessment rests on 3
  samples of shot #5; the strike span per `contact_audit` is
  11.8–13.07 s, so two of the three samples fall outside the span —
  the no-contact conclusion rests on the staging distance visible in
  all three, not on the swing phase.
- The #14/#15/#16 and #9/#10 identical-framing claims are backed by
  pixel MAD (1.71 / 5.24 / 7.94); the #11/#12 cast-visible claims
  rest on 3 samples each spanning the shot durations.
- Subtitle timing consistency was checked at 4 record-vs-burned
  boundaries, not all 25; the no-slack observation at 52.0 s is one
  sampled boundary.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
