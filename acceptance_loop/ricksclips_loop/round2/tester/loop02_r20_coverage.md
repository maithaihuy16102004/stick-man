# Loop 02 — R20 Coverage (verification of R19-D1 / R19-D2 / R18-F1 + holds + new defects)

**Renders.** R20: `req_9525d57a99ee` (2118 frames, 27 shots, 1920×1080 24fps,
TECHNICAL_PASS, CREATIVE_REVIEW_REQUIRED; top status FAILED = Drive-upload timeout only).
Control: R19 `req_db6a67ff9ca3` (2118 frames, identical timeline — TTS cache-pinned:
9/9 cache hits, 0 misses). Probes in `r20_probes/` (`probe_d1_r20.py`,
`probe_d2_r20.py`, `probe_f1_r20.py`, `probe_diffmap_r20.py`, holds probes).
**Do not score** any other job dir.

**Diffmap (every frame, all 27 shots).** 22 shots changed, 5 byte-identical
(#6 birds-eye, #9, #15, #20, #26 end card). Median diffs of changed shots:
#0 121,001 · #1 70,316 · #2 333,667 · #3 293,308 · #4 75,701 · #5 500 (1px foliage-edge
rounding shift, negligible) · #7 86,357 · #8 200,341 · #10 65,155 · #11 492,515 ·
#12 1,066,372 · #13 272,720 · #14 287,549 · #16 850,086 · #17 96,663 · #18 656,202 ·
#19 615,081 · #21 1,510,400 · #22 1,655,221 · #23 415,198 · #24 314,533 · #25 102,184.
All changes are whole-shot staging/crop moves from the R20 dressing loop plus the R20-D2
bag clearance; no single-frame anomaly clusters. The four biggest movers (#12, #16, #21,
#22) were viewed full-frame in both rounds (see Reframes + New defects).

## 1. R19-D1 FIX (dressing-aware staging separation) — VERIFIED

**Claim:** Loop 02 shot #17 — kitchen lamp (shade + pole) visible in all 55 frames, and
all three heads pairwise separated with readable faces.

**Measurement** (`probe_d1_r20.py`, `d1_r20.json`). Shade box rows 300–420 × cols 800–920
(calibrated on delivered frames); shade tones (140,108,60)/(154,116,70); pole (22,18,14)
discriminated from ink (23,32,51) via R<30,G<25,B<25:

| Metric (all 55 frames of #17) | R19 | R20 |
|-------------------------------|-----|-----|
| Shade-region face-fill fraction, mean (max) | 0.791 (0.812) | **0.127 (0.186)** |
| Shade-tan px, mean (min) | 0 | **3,868 (3,373)** |
| Pole px, mean (min) | ~1 | **4,344 (4,324)** |

Viewed R20 #17 f27: beige shade + dark pole clearly visible right of Bà Tư. Viewed R19
#17 f27: lamp fully hidden. The residual 0.127 is Bà Tư's disc rim grazing the shade box's
left edge — the shade itself is fully readable. **Lamp visible every frame: VERIFIED.**

**Head separation** (same probe): #17 worst pairwise overlap −182.3px @f21 (0/19
overlapping pairs; R19 −156.8px); #19 worst −378.4px @f66 (0/29; R19 −275.6px).
All three heads separated with readable faces in both shots. **VERIFIED.**

**#19 framing holds:** 0 edge-touching discs in 43 sampled frames, exactly 2 discs
(Bà Tư + Bé Tí fully in, An fully out). O1 probe: #19 f55 heads spread wider in R20
(cx 308→256 and 1203→1255) with Bé Tí fully in frame. **VERIFIED.**

## 2. R19-D2 FIX (held-prop worn-bag clearance) — VERIFIED

**Claim:** Loop 02 shot #11 — the brass key stays visible at walk-swing extremes.

**Measurement** (`probe_d2_r20.py`, `d2_r20.json`). Brass px near An's hand:

| Frame | R19 brass px | R20 brass px |
|-------|-------------|-------------|
| f48 | 0 | **520** (key centre (594.1, 628.5); bag rect [582,595,642,618] — key 10px below bag bottom) |
| f54 | 0 | **564** |
| f60 | 0 | **461** |

R19: brass fell 570→0 from f42 through f90 (key hidden the whole second half; R19's
independent f48 reading was 0px). R20: 406–570 brass px at EVERY sampled frame, and the
key centre never sits inside a drawn bag rect. Viewed R20 #11 f48: key clearly visible
below the bag. **VERIFIED.**

Caveat: R19 bag-rect detection is unreliable (key=None when hidden; one R19 rect picked
environment wood) — the governing evidence is brass visibility, consistent with R19's
independent 0px reading at f48. D7 probe corroborates: #11 f48 key area 139px (R19,
residual fragment at (1503,507)) → 520px (R20, full key at (594,629), 222px below the
nearest head bottom).

## 3. R18-F1 (give_to prop tracking) — NOT VERIFIED (unexercised)

**Claim:** the handed prop travels hand-to-hand (no parking at the meeting point from u=0).

**Evidence** (`probe_f1_r20.py`, `f1_r20.json`, + diffmap): Loop 02 #15 is BYTE-IDENTICAL
R19=R20 (41/41 frames, 0 changed px). Key cx track (871.7→912.5), cy track, and brass px
are identical every frame. Viewed #15 f0/f20: a tight insert of An's hand gripping the key
beside the bag — one hand, one holder, slow drift only; NOT a hand-to-hand transfer. The
legacy `give_to` path is not exercised in #15. The actual HAND_OVER event is in #18
(machine TRANSFERRED path, which already lerped in R19); #18's diffs (median 656,202px)
are staging/crop moves, and no prop-tracking change is separable from them on pixels.

**Verdict: UNEXERCISED** — mechanism correct in unit tests only, like the R19 front-view
lean. Do not upgrade without delivered-frame evidence. The loop's invented test script
needs a real hand-to-hand transfer shot for F1 to ever be verifiable (R21 fix order #3
in the Loop 01 scorecard).

## 4. Holds (all re-verified on delivered frames)

| Hold | Probe / evidence | Result |
|------|------------------|--------|
| R18-D1 head separation (#17/#19) | probe_d1: worst −182.3px / −378.4px, 0 overlapping | HOLDS, improved |
| #19 SRS framing | 0 edge-touching discs, exactly 2 discs | HOLDS |
| Sit persistence (#11/#13/#14/#17) | probe_sit: ext_ratio 0.924→0.907, 0.87→0.876, 0.887→0.887, 1.294→1.294 | HOLDS |
| Child scale (Bé Tí 559 / 1.0) | probe_child_height: design records identical both rounds; L02 #17 f27 discs (399,182,872), (867→745, 172→166, 767→765), (1387,190,674) — middle disc moved by dressing loop, extents preserved; #22 child/adult ratio 0.59 (R20) vs 0.62 (R19) | HOLDS |
| D11 (disc fully visible, #3) | probe_staging: median_area 31,141→35,495 (crop tightened 14%), min/med 0.995 both, below_half=0, nodisc=0 | HOLDS |
| D7 (key below head) | #11 f48 + #17 f27 (see §2); #17 key measurements byte-identical both rounds | HOLDS |
| D3 (bag near hip) | #0 f60 areas 3,038→3,272; #18 f40 components shifted ~80px left, similar areas; #1: 87/87 frames with 2+ discs both rounds | HOLDS |
| R16-D1 ECU corner (#21) | probe_staging: max=0.0000, mean=0.0000, 0 frames >2% both rounds | HOLDS (but see R20-D1: the corner is empty because the head left the frame entirely) |
| R16-O1 (#4/#19) | #4 f40: dist_over_r 1.64 identical, key_area 520→516; #19 f55: heads spread wider, same component classes | HOLDS |
| D15 puddle rain-gate (#0) | puddle px 2,781/2,803/2,803 → 3,085/3,064/3,064, stable f0/f30/f60 | HOLDS |
| D12 kitchen readability | Viewed #17/#19: stove, structured pots, lamp all visible | HOLDS |
| Birds-eye (#6) | Byte-identical (19/19 frames) | HOLDS trivially |
| Night identity (#12) | Viewed both rounds: warm windows, moon, dark sky, dark clouds; teal oval present in BOTH rounds (carried, pre-existing) | HOLDS |
| contact_audit | 4 interactions, 2 passed, 2 failed, 1,740 telemetry frames — IDENTICAL to R19 | Unchanged (pre-existing, NOT a regression) |
| staging_duplication_audit | 27 shots, 1 pair under MAD 12.0 — IDENTICAL to R19 | Unchanged (pre-existing, NOT a regression) |
| Subtitles | subtitles.json byte-identical (9 cues) | HOLDS |
| Audio | 15/17 files byte-identical; footsteps 113→112 placed (staging), same unresolved shots (#0, #6); mix same size/duration | HOLDS (see Loop 01 scorecard Audio) |

## 5. Reframes noted (staging/crop moves, viewed full-frame both rounds)

- **#12 (51% changed):** night close-up re-centred — An moves from centre-right (cx~1190)
  in R19 to centre (cx~950) in R20; tree at the left edge cropped out. Both read well;
  R20 is more balanced. Not a defect. Dark clouds now scalloped (cloud fix applies at
  night too); teal oval present in both rounds.
- **#16 (41% changed):** key-hold insert re-anchored; key fully visible gripped in the
  hand beside the bag, centred, reads clearly. Not a defect.
- **#22 (80% changed):** tight face-grouping (An disc d=368, bodies cut at bottom edge)
  became a full-body wide (An d=231, all three head-to-toe, village + sun + scalloped
  clouds visible). Neutral-to-positive: full bodies and environment now read; faces are
  smaller. The intended shot scale did not survive the pull-back — R21 should add a
  face-size floor for reaction shots (see Loop 01 scorecard fix order #7).
- **#2/#3/#8/#13/#14/#18/#19 (200K–656K medians):** staging/crop shifts; contact-sheet
  viewing shows all characters present, separated, and readable in every mid-frame; no
  occlusions. No defect.
- **#5 (500px constant):** 1px rounding shift of a foliage edge (rows 468–483). Negligible.

## 6. New defects (R20)

- **R20-D1 (moderate) — #21 ECU reframe regression.** The dressing loop's staging/crop
  move pushed An's head fully out of frame (face px 48,372 → 13 @f14; R19 head bbox
  x 395–1368, y 0–460) and the lock+key +113px toward the right edge (lock-region brass
  centroid cx 1531 → 1644; right margin 82px), leaving the left 60% of the frame dead
  grass. The shot still reads as a lock insert (lock, key, hand, bag all visible), but
  the composition is edge-crammed and the character presence is gone; R19's head-at-top
  + centred lock read better. Fix: ECU anchor must centre the lock subject; add a
  subject-margin guard so dressing moves cannot push the subject to the frame edge.
- **No other new defect found.** Full-diffmap sweep + contact-sheet + full-frame viewing
  of the biggest movers found no staging move occluding other background dressing (the
  R19-D1 failure mode) and no character pushed into an odd position in any shot.

## 7. Front-view lean — UNEXERCISED (carried)

Shot list identical to R19; no delivered frame exercises the turn-anticipation front view;
diffmap shows no unexplained single-frame clusters. Not a defect, not verified. Needs a
turn shot in the test script (R21 fix order #3 in the Loop 01 scorecard).
