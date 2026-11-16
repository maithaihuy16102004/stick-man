# Loop 01 — R20 Scorecard (STRICT rubric: absolute resemblance to RicksClips reference frames only)

**Renders scored.** R20: `req_c15fc20a2a07` (1426 frames, 15 shots, 1920×1080 24fps,
TECHNICAL_PASS, CREATIVE_REVIEW_REQUIRED). Control: R19 `req_020fca22ae34`
(1426 frames, identical timeline — TTS cache-pinned, so shot/frame comparisons are exact).
Job top status FAILED is the Drive-upload timeout only (infrastructure); technical_qa passed
with `failed=[]` in both jobs. **Do not score** `req_594eeca9fbbb` (quota-killed partial).

**Method.** Same reference set and evidence format as the R19 scorecard. Every claim below
was measured on DELIVERED FRAMES (probes in `r20_probes/`); code readings are not evidence.
Audio = sync/levels/structure only — pronunciation is UNVERIFIED (the tester cannot listen).
A claim not verifiable on delivered frames is NOT VERIFIED, with the reason stated.

**Diffmap (whole-loop, every frame).** 8/15 shots changed, 7 byte-identical
(#4, #7, #9, #10, #12, #13, #14). Changed-shot median diffs: #0 4,992px (small nudge),
#1 148,758, #2 109,248, #3 135,758, #5 48,042, #6 132,099, #8 63,239, #11 107,994.
All changes are whole-shot staging/crop moves from the R20 dressing loop plus the claimed
effects; no single-frame anomaly clusters (no shot shows max≫median). Every changed shot
was viewed at contact-sheet scale; no character is half-cut or occluding major dressing
in any mid-frame. See `r20_probes/diffmap.json` / `diffmap_run.log`.

## Scores

| Category   | R19 | R20 | Gate |
|------------|-----|-----|------|
| Camera     | 79  | 80  | 90   |
| Character  | 84  | 84  | 90   |
| Animation  | 86  | 86  | 90   |
| Environment| 81  | 82  | 90   |
| Effects    | 78  | 80  | 90   |
| Subtitles  | 84  | 84  | 90   |
| Audio      | 74  | 75  | 90   |

**No category at 90.** Scores move only where delivered-frame evidence closes or opens a
trait on the absent list; see per-category reasoning. The Camera +1 is nearly cancelled
by a new framing regression (R20-D1, in Loop 02); the Effects +2 reflects three newly
present traits against two failed claims; the Audio +1 reflects deterministic pinned audio.

## Camera — 80 (R19: 79)

PRESENT (reference traits, with frame evidence):
- Fixed camera within shots, angle change by cut: all 15 shots hold a frozen crop;
  #12 byte-identical to R19, rim-diff step structure identical (see Holds).
- Diverse shot scales: MCU (#0), establishing (#1, #5), reaction (#2, #11, #12),
  strike MCU (#3), object insert (#4, byte-identical), tracking (#6), OTS (#7,
  byte-identical), medium (#8, #9, #10, #13), end card (#14).
- Dressing-aware staging (NEW in R20, Loop 02 #17 — scored here as a camera/staging
  trait, verified in `loop02_r20_coverage.md`): kitchen lamp visible all 55 frames,
  all three heads pairwise separated (worst overlap −182.3px @f21, 0/19 overlapping).
- Birds-eye viewpoint exists (Loop 02 #6, byte-identical); ECU insert exists (Loop 02 #21).

ABSENT (reference traits, with frame evidence):
- **R20-D1 (NEW REGRESSION, Loop 02 #21 ECU):** the dressing loop's reframe pushed the
  head fully out of frame (face px 48,372 → 13 @f14) and the lock+key +113px toward the
  right edge (brass centroid cx 1531 → 1644; right margin 82px), leaving the left 60% of
  the frame dead grass. R19's head-at-top + centred lock read better. Moderate severity.
  The D1-corner probe still passes (0.0000 both rounds) — trivially, since no face remains.
- Birds-eye subject too small (Loop 02 #6, unchanged, byte-identical): the figure reads
  as a small red disc from above; the reference keeps the subject readable from height.
- ECU lock size (Loop 01 #4 insert, unchanged): the stone insert is readable but the
  reference pushes object inserts tighter.
- #22 reframe (Loop 02, noted not defected): tight face-grouping (An disc d=368) became a
  full-body wide (d=231). Full bodies + environment now read; faces are smaller and less
  expressive. Neutral-to-positive; the intended shot scale did not survive the pull-back.

Score reasoning: the #17 dressing fix closes a major absent trait (+2), the #21 regression
opens a new one (−1). Net +1. The camera still does not match the reference's consistent
subject-centred framing with breathing room in every shot.

## Character — 84 (R19: 84, unchanged)

PRESENT: PREMIUM_STICKMAN read holds — round heads (ratio 0.34), thick even outlines,
oval eyes, small mouths, thin limbs with rounded joints, minimal hands, ground shadows;
costume differentiation (Linh's scarf + yellow collar, Ông Ba's grey cap + shield,
Bé Nam's straw hat); child scale (Bé Nam/Bé Tí design 559, scale 1.0, unchanged; delivered
relative ratios hold — Loop 02 #22 child/adult disc ratio 0.59 in R20 vs 0.62 in R19;
Loop 01 #1 child extent 601→596px, #6 710→710px); 8 expression states visible across shots
(viewed: surprise, closed-eye smile, concern, neutral in #0/#3/#11/#12 contact frames);
gaze moves (R19-verified mechanism, unchanged code, same frames in #12).

ABSENT (unchanged from R19 — no character-system change in R20, and no delivered frame
closes any of these): fingers remain mitten-like with no articulated digits (Mai's decision
pending — do not re-nag); gaze movement is subtle at full-frame distance (Mai: characters
still read NPC-like, "chưa có hồn"); front-view limbs are synthetic — arm gestures do not
animate in front view (latent gap, no delivered frame exercises it); no per-character
resting-posture difference (elder stoop deferred to R21); beard/hat reads are flat decals
at close range.

Score reasoning: no movement without evidence. Nothing in R20 touches the character system.

## Animation — 86 (R19: 86, unchanged)

PRESENT (all holds re-measured on delivered frames, identical or better):
- Speech-locked nod: Loop 01 #11 beat frames 121–129, cx track BYTE-IDENTICAL to R19
  (beat range 0.6px, 3 distinct values, max step 0.5; voice range 13.7px); rim-strip probe:
  7/7 beat frames frozen (0 changed px), voice window alive (median 290,115). Gate holds.
- Walk swing: Loop 01 #6 left walker hand travel 163px (R19) → 175px (R20); middle walker
  now shows 153px band motion (was still in R19 — staging move put the arm in the band,
  viewed walking in the contact frame); right walker 4px (standing), unchanged.
- Squash/stretch at hammer contact: Loop 01 #3 head-disc cy track IDENTICAL R19=R20
  (f0–f36, dip to 352.4 at f21 from ~288.8 baseline); head diameter constant 247.0–248.5px
  both rounds; foot planted at y=1079 both rounds. Dip preserved exactly.
- Rim-diff step structure: Loop 01 #12 byte-identical → identical step structure
  (old median 157,802, ext median 38,570, 28/75 frozen pairs). Holds trivially.
- Sit persistence (Loop 02 #11/#13/#14/#17): seated geometry preserved (ext_ratio
  0.924→0.907, 0.87→0.876, 0.887→0.887, 1.294→1.294); only x positions shifted by staging.

ABSENT / NOT VERIFIED:
- **R18-F1 give_to prop tracking — NOT VERIFIED (unexercised).** Loop 02 #15 is
  BYTE-IDENTICAL R19=R20 (41/41 frames); the key track and brass px are identical every
  frame. Viewed: a tight insert of one hand gripping the key beside the bag — slow drift
  only, NOT a hand-to-hand transfer. The legacy `give_to` path is not exercised by any
  delivered shot; the real HAND_OVER is in #18 (machine TRANSFERRED path, already lerping
  in R19). Mechanism correct in unit tests only. See Loop 02 coverage.
- **Front-view lean — UNEXERCISED (carried).** Shot list identical to R19; no delivered
  frame exercises the turn-anticipation front view; diffmap shows no unexplained
  single-frame clusters. Not a defect, not verified.
- Squash exists ONLY at the hammer strike (R19 limitation, unchanged): no squash on
  landings, sits, or impacts elsewhere. Deferred to R21.
- No secondary motion (hair/cloth/bag sway), no anticipation/overshoot beyond the strike
  cycle, walk remains a single shared gait family (GAIT_DEFAULT/GAIT_RUN).

Score reasoning: no movement. All animation holds preserved exactly; no new animation
trait is exercised on delivered frames.

## Environment — 82 (R19: 81)

PRESENT:
- 12 archetypes + distinct dressing per location (forge brick + tool rack + anvil + chimney,
  village road + houses + fences, cave, dusk interior, night village + moon + warm windows).
- Time-of-day identity preserved by inspection: day sky + sun disc (#1, viewed), dusk
  warmth (#9), night + moon + warm windows (#12, viewed both rounds). No lighting-code
  change in R20; palettes unchanged.
- **Cloud puffs (NEW, VERIFIED):** scalloped/broken top edges on wide clouds. Measured on
  Loop 01 #5 top-band clouds (mask (135,124,116)±18): smoothed top-edge range 18.1px (R19)
  → 40.0px (R20); raw range 21 → 40. Viewed: R19 #1 sky clouds are smooth flat ellipses
  with a grey bar; R20 #1 clouds have clearly bumpy multi-puff tops (same fix visible in
  #5 top band and Loop 02 #22). Honest note: R19 already had 18px of edge variation from
  the two-blob gap; R20 roughly doubles it.
- Kitchen readability (Loop 02 #17/#19, D12): stove, structured pots, lamp all visible;
  lamp fix verified (see Loop 02 coverage). Puddle rain-gate: Loop 02 #0 puddle px
  2,781/2,803/2,803 (R19) → 3,085/3,064/3,064 (R20), stable across f0/f30/f60 — present
  and stable, slightly larger from the crop shift.
- Shield disc (Loop 01 #7, byte-identical); object-insert face exclusion (Loop 01 #4,
  byte-identical).

ABSENT (unchanged unless noted):
- Clouds still carry the flat grey underside bar and read as cut-outs at a glance; the
  scalloping helps the silhouette but not the volume.
- **Teal oval/band (CARRIED, pre-existing):** an unexplained teal ellipse with a lighter
  centre floats above the roofline in Loop 02 #12 night frames in BOTH rounds (viewed
  R19 + R20 f40). Still unidentified; not a regression.
- Night clouds present in #12 in both rounds (dark, correctly coloured — not a defect;
  the "no night clouds" shorthand in the hold list is not supported by the R19 frames).
- Backgrounds remain flat-shaded with limited texture depth vs the reference's richer
  mid-ground detail; distant-backdrop elements (mountains, hills) are simple silhouettes.
- Hanging pots in the kitchen are wall-trim-classified and were NOT protected by the
  dressing loop (known follow-up: builder-set `keep_visible` flag, deferred to R21).

Score reasoning: +1 for the cloud-silhouette improvement, measured and viewed. The
remaining absent list (flatness, teal oval, texture depth) keeps the score well below 90.

## Effects — 80 (R19: 78)

PRESENT (all localized measurements, Loop 01 #3 strike MCU unless noted):
- **Impact ring + star flash (NEW, VERIFIED):** bright-mask px in the anvil neighbourhood
  (rows 650–950, cols 450–750): R20 f19=42, f20=220, f21=236, f22=0 vs R19 ≤4px at every
  sampled frame. Viewed R20 #3 f19: white ellipse ring + cross/star at the contact point
  (~(585,815)) on the hammer head; f18 shows no ring. Correctly gated (0 before contact).
  NOTE: the first probe attempt used the f24 burst centroid as anchor (~107px above the
  contact) and returned 0 for both rounds — that probe was wrong, not the effect. The
  corrected anvil-neighbourhood measurement above governs.
- **Speed lines (NEW, VERIFIED, weak):** 3 thin white lines above the hammer head at f18
  (viewed). Corridor count (centroid x±80, y centroid−170..−60, near-white non-face):
  R20 f18=73px, 0 at f06/f17/f19/f20/f21/f30; R19=0 at all sampled frames. Present for
  ~1 frame only — widening is R21 work.
- **Animated smoke (NEW, VERIFIED decisively):** Loop 01 #5 plume ROI (rows 0–90,
  cols 500–760): brightness std 0.00 (R19, perfectly static) → 1.36 (R20, range 56.6–62.1);
  frame-diff mean 0.000 → 0.613 (max 3.205). #3 smoke-blob ROI: std 0.09 → 1.80,
  frame-diff mean 0.032 → 0.845 (max 4.704). Plume viewed above the chimney in #5 f40
  and #3 (top-left blob). Only `rises: True` elements animate (forge smoke); distant
  artillery smoke + quench steam stay static by design.
- **Burst variety (PARTIAL):** within-burst streak shape/length variation increased.
  At #3 f24, spark-mask components in the anvil neighbourhood: R19 n=44, diag mean 17.9 /
  std 17.4 / max 90.3; R20 n=20, diag mean 32.0 / std 40.3 / max 172.2 (fewer, longer,
  more variable — streaks merge into longer streaks); spark px 1,260 → 1,852. Viewed:
  R20 f24 shows longer streaks with bright round tips vs R19's more uniform thin fan.
  BUT "variety ACROSS strikes" is untestable: #3 has one strike. And the head-dot counter
  returned 0 isolated dots in R20 (dots merge with streaks — detector confounded; bright
  tips are visible in the viewed frame but not separately quantified). Verdict: partial.

ABSENT / NOT VERIFIED:
- **Secondary burst — NOT VERIFIED as a distinct visible spray.** The slower/lower/wider
  ricochet signature is not isolable on delivered pixels: spark x-spread is nearly
  identical both rounds at every frame (f26: x_std 35.1 vs 37.8, x-range 133 vs 134,
  side-band px 132 vs 144); spark y-mean is HIGHER in R20, not lower (f26: 656.7 vs 678.7;
  f24: 705.7 vs 734.1). There IS a density excess (spark px +47% at f24, +28% at f26)
  consistent with additional sparks, but it is denser, not wider/lower/persisting, and is
  equally explained by the restyled primary streaks. Do not claim a visible secondary.
- **Debris variety — NOT VERIFIED.** Near-ground spark components f28/f32: R19 f28 n=12
  areas [6..138], R20 n=13 [6..132]; f32: R19 n=18, R20 n=13, similar spreads (max 192
  both). Distributions overlap; no measurable size/cooling difference in the ground window.
- Speed lines last ~1 frame (see above); the ring/star lasts ~3 frames; no impact
  shake, dust puff, or workpiece glow-pulse accompanies the strike; no weather systems
  (deferred to R21).

Score reasoning: +2 for three newly present traits (ring/star, speed lines, animated
smoke), held back by the two failed claims (secondary, debris), the 1-frame speed lines,
and the absence of impact shake/dust/weather. The reference's effects read bigger and
longer; ours are present but brief and subtle.

## Subtitles — 84 (R19: 84, unchanged)

PRESENT: subtitle JSONs byte-identical to R19 (Loop 01: 7 cues; Loop 02: 9 cues);
short-phrase splits, one font size, max 2 lines, ≤30 chars per phrase, no overflow
(viewed in contact sheets and full frames: all phrases sit inside the frame with margin,
readable against both bright and dark sets). Windows align to voice lines (same
cache-pinned durations → same windows).

ABSENT (unchanged): no karaoke/word-highlight (ruled out — short-phrase format stands);
no speaker-colour differentiation; subtitles occasionally overlap lower bodies/feet
(e.g. Loop 02 #22 f58) though always legible; no on-screen text integration beyond
subtitles + end card.

Score reasoning: no movement — byte-identical to R19.

## Audio — 75 (R19: 74)

PRESENT (structure/sync/levels only):
- **Voice pinning / TTS cache — VERIFIED.** R20 voices_manifest: Loop 01 cache hits 7/7,
  misses 0; Loop 02 hits 9/9, misses 0. All 15/17 audio files byte-identical to R19
  (voices, SFX stems, ambience); timelines identical. The R19 TTS-nondeterminism defect
  (Loop 01 re-flowed 17→15 shots between runs) is closed: re-renders now reproduce the
  same voice audio and the same timeline.
- Mix structure unchanged: 17 audio files, same names, same durations (mix.wav same byte
  size both rounds); technical_qa passed with 0 failures in both jobs.
- Footstep foley: Loop 01 78→80 placed, Loop 02 113→112 placed, same 2 unresolved
  locomotion shots (#0, #6) in Loop 02. The ±1–2 count changes follow the staging moves
  and explain the footsteps.wav/mix.wav byte differences (same sizes/durations). Benign,
  not a sync break. Mix durations match the videos.

ABSENT / UNVERIFIED:
- **Pronunciation UNVERIFIED** — the tester cannot listen. No claim is made about voice
  naturalness, tone, or correct Vietnamese pronunciation. Mai's listening verdict on the
  audition packs is still awaited.
- **No BGM** — script BGM is NONE; the BGM decision is awaiting Mai. The reference uses
  music beds; these renders have none.
- No per-character voice differentiation evidence on the tester's side (voice files are
  pinned, but character-voice mapping is judged by listening, not by waveform).
- SFX remain sparse (2 SFX per loop script); no foley beyond footsteps + scripted SFX.

Score reasoning: +1 for deterministic, reproducible pinned audio (a real defect closed).
Pronunciation unverified and BGM absent keep the score low; no further movement is
justified on structure alone.

## Holds summary (all re-verified on delivered frames)

| Hold | Result |
|------|--------|
| R18-D1 head separation (#17/#19) | HOLDS, improved (#17 worst −182.3px, #19 −378.4px, 0 overlapping) |
| Speech-locked nod beat silence (#11) | HOLDS, byte-identical track |
| Walk swing envelope (#6) | HOLDS (163→175px left; middle now 153px) |
| Squash dip + constant head diameter (#3) | HOLDS, byte-identical track, diam 247.0–248.5 |
| Rim-diff step structure (#12) | HOLDS, byte-identical frames |
| Sit persistence (#11/#13/#14/#17) | HOLDS (ext_ratios preserved) |
| Child scale (559 / 1.0) | HOLDS (design unchanged; relative ratios hold) |
| D12 kitchen readability | HOLDS (stove, pots, lamp visible) |
| Shield disc (#7) | HOLDS (byte-identical) |
| ECU insert / lock (#4, #21) | #4 HOLDS (byte-identical); #21 REGRESSED (R20-D1) |
| Birds-eye (#6 L02) | HOLDS (byte-identical) |
| Night identity | HOLDS (warm windows, moon, dark sky; teal oval carried) |
| Puddle rain-gate (#0 L02) | HOLDS (stable, +10% px from crop shift) |
| D11 / D7 / D3 / O1 / D15 staging probes | ALL HOLD (see Loop 02 coverage) |
| Front-view lean | UNEXERCISED (carried; no delivered frame exercises it) |
| F1 give_to tracking | NOT VERIFIED (unexercised; #15 byte-identical) |
| contact_audit / staging_duplication_audit | IDENTICAL to R19 (pre-existing, not regressions) |

## New defects (R20)

- **R20-D1 (moderate):** Loop 02 #21 ECU reframe — head fully out of frame, lock+key
  pushed to the right edge, left 60% dead grass. Cause: dressing-loop staging/crop move.
  Fix: ECU anchor must centre the lock subject; the dressing move overshot. Evidence:
  face px 48,372→13 @f14; brass centroid cx 1531→1644; right margin 82px.
- **No other new defect found.** New-defect sweep: full diffmap (all 42 shots, every frame)
  reviewed; all changes are whole-shot staging/crop moves or the claimed effects; no
  staging move occludes other background dressing (the R19-D1 failure mode) in any shot;
  contact sheets + full-frame views of the 8 biggest movers (#12, #16, #21, #22 L02;
  #1, #2, #3, #6, #11 L01) show no half-cut characters or dressing occlusions. Loop 02 #5
  shows a constant 500px diff — a 1px rounding shift of a foliage edge, negligible.
  Loop 02 #22's wide reframe is noted under Camera, not defected.

## R21 fix order

1. **R20-D1:** #21 ECU reframe — centre the lock subject, restore character presence or
   a clean tight insert; add an ECU subject-margin guard so dressing moves cannot push the
   subject to the frame edge.
2. **Effects completion:** (a) make the secondary burst separately visible (slower, lower,
   wider — currently indistinguishable from the primary on pixels); (b) debris size/cooling
   variety that survives measurement in the ground window; (c) widen the speed-line window
   beyond ~1 frame; (d) add impact shake / dust puff at the strike.
3. **F1 + front-lean exercise:** the loop's invented test script must include a real
   hand-to-hand transfer shot and a turn-anticipation front-view shot, or F1 and the
   front-view lean stay unverifiable forever. (Script change, not a code change.)
4. **Hanging-pot `keep_visible` flag** (builder-set; the dressing loop's wall-trim rule
   currently leaves hanging pots unprotected).
5. **Elder resting stoop** (needs a sequencer-safe hook; deferred from R20).
6. **Teal oval identification** (Loop 02 #12 night sky — what is it, and should it be there?).
7. **#22-type reframes:** confirm the intended shot scale survives dressing-loop pull-backs
   (faces shrank d=368→231 in #22); add a face-size floor for reaction shots.
8. **Polish (carried):** flue pipe/kettle readability, stockier read, squash beyond the
   strike, ECU lock size (lowest), weather systems, shackle-beat richness.
9. **Awaiting Mai (do not re-nag):** BGM decision, listening verdict (audition packs),
   fingers keep/remove. Voice pinning/caching is DONE (verified above).
