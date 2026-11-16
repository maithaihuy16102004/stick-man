# Loop 02 — R17 Coverage (independent tester)

**Job:** R17 `req_7107b941a959` (2118 flat frames, TECHNICAL_PASS)
vs R16 control `req_b0fe5da148b7`. **Drive draft (R17):**
`1mJHRNLfNuH4Eul7mwEQoDijY2Aa_fVJK`.
**Method:** delivered frames only, compared by SHOT + in-shot time
(never global frame number). Scripts, subtitles, voice stems,
events/unsupported IDs are identical both rounds (`identity.json`).
Verdicts: VERIFIED / PARTIAL / OPEN / JUDGED, each with frame
evidence + measurements. R16 defect state is in
`loop02_r16_coverage.md`.

## 1. R17 fix verifications

### L02-D11 FG sweep — VERIFIED (was OPEN, major)
Shot #3 run, f0–60: R16 had NO head disc in 51/61 frames (trunk
occlusion); R17 has a disc in ALL 61 frames, head-area min/median
0.995 — rock-stable (`staging.json`, `probe_staging.py`). At f38
the trunk sits at x1766–1866, An's figure at x1302–1516, overlap 0
(`defects.json`). Walk-lean valid frames rise 10→30. Viewed #3 f38:
An fully visible mid-run, bag at hip, no occlusion.

### L02-D7 legacy hold — VERIFIED (was OPEN)
Key-to-head geometry (`staging.json`): #11 f48 — R16 key at
(797,835), 442px below An's head bottom (on the ground); R17 key at
(748,620), 212px below head bottom, d/diam 1.60 (at the hand).
#17 f27 — R16 key at (1246,593), d/diam 4.72 (frame corner); R17
key at (374,595), d/diam 1.63 (at An's hand). Viewed both frames:
the key reads in An's hand in R17.

### L02-D3 worn bag — VERIFIED (was OPEN)
Visual evidence (the bag-colour mask matches street/building
texture and cannot count bags — 5–10 components/frame in both
rounds — so this verdict rests on sampled frames, stated as such):
bag + shoulder strap at An's hip in #0 f60, #18 f40 (handover),
#1 f8/f30/f60; exactly ONE bag in all sampled CARRY frames
(#1 f30 also shows the key on the ground — the find beat, correct).
The dark box in #0 is an environment crate: near-black (16,16,32),
distinct from the bag tan (150,130,90). Supporting: #18 hip-window
bag components present in R17, absent in R16 (`staging.json`);
`d3_d15_followup.json`.

### R16-D1 ECU bystander — VERIFIED (was OPEN, mild)
Corner face-fill, all 29 frames of #21 (`staging.json`): R16 mean
0.635, max 0.724, 29/29 frames above 2%; R17 mean 0.0000, max
0.0000, 0 frames. Bà Tư's face is cleared from EVERY frame.
`ecu.json` confirms: R16 has two faces per frame (corner face
75–97K px), R17 has one. Viewed #21 f0/f27: no bystander face.

### R16-O1 head clearance — VERIFIED (was OPEN, mild)
Brass-to-head-disc distance (`staging.json`, dist in head radii):
#4 f40 — R16 key at 0.98r (INSIDE the disc); R17 at 1.64r (clear).
#19 f55 — R16 brass fragments at 0.57–0.77r inside An's face; R17
nearest brass at 1.80r. Viewed #4 f40 (key at the temple, outside
the disc) and #19 f55 (key beside Bà Tư's face, eye clear).

### D15 puddle — VERIFIED (was OPEN)
Puddle-colour pixels in the #0 ground band: 8099 (R16) → 2921
(R17). Component analysis (`d3_d15_followup.json`): the coherent
5050px ellipse at x1019–1256, y886–915 (An's feet) is GONE in R17;
the residual 2806px component is a static background band present
in BOTH rounds. Viewed #0 f60: no blue ellipse.

### D16 hut windows — VERIFIED (was OPEN)
Window medians (`night_identity.json`, `s_loop02_r15.json`): R16
(42,69,116) dark blue, warm fraction 0.0; R17 (233–243, 181–192,
89) warm, warm fraction 0.35–0.98 across #11/#12/#14. Ground pools
brighten the ground band (median (75,53,29)→(113,75,35) in #14).
Viewed #11 f48, #12 f40, #14 f64: windows glow warm with pools.

### D5 clouds — VERIFIED (was OPEN)
Main night-cloud aspects (`night_identity.json`): #14 R16 largest
8.08 (412×51 saucer) → R17 2.25/2.37 (239×106, 292×123 puffs);
#12 R17 main cloud 1.84 (272×148). Clouds are warmer and further
from the sky colour (distance 19.3→28–29, `s_loop02_r15.json`).
Viewed #12 f40 / #14 f64: rounder dark puffs, no saucer discs.
Residual: clouds remain simple ellipses without internal puff
structure, and the mask still catches flat non-cloud elements
(ridge/FG) — polish, not a defect. Day clouds unchanged (flat
ellipses — the established day look, not part of this defect).

### D12 kitchen + forest — PARTIAL (was OPEN)
Forest VERIFIED: viewed #4 f40 — continuous treeline, no houses or
skyline behind the trees; ridge correlation −0.37→0.17
(confounded method, visual governs).
Kitchen PARTIAL: table + stools + rug read clearly in #17/#18/#19
and no writing desk is present — but the kitchen-specific cues do
not read in-frame. The stove is out of frame in #17's framing, and
the one visible hanging pot reads as a flat dark disc (zoomed crop
`kitchen_wall_R17.png` vs R16: the disc is new in R17 but has no
rim, handle, or highlight). The room reads "lived-in", not
specifically "kitchen".

### D13 heights — VERIFIED (was OPEN)
Design heights (`night_identity.json`): An 755, Bà Tư 618, Bé Tí
419, Chú Sáu 783 (R16: 783/783/587/783); head ratio 0.34
everywhere. Measured extents, #17 f27: 872 / 768 / 538 (R16:
895/927/704 — An and Bà Tư nearly identical). Disc diameters, #22
f58: 231 / 173 / 108 (R16: 240/220/151). Viewed #17 f27, #22 f58:
three clearly distinct heights. Residual: no elder stoop — the
height difference alone carries the read (noted, not ordered).

### D9 straw hat + stocky — VERIFIED (was OPEN)
Hat: brim ratio #14 0.65 (no brim, R16) → 2.58 (R17); hat-band
colour (184,158,123) tan in R17 vs (59,64,80) background in R16
(`night_identity.json`). Beard reads in #11/#14. Torso taper
(top/bottom width) 1.51→1.90 (#14), 1.53→1.92 (#11) — the expected
direction. Viewed #11 f48, #14 f64: wide-brim tan hat + beard
read. Residual: the stocky build reads subtly at full-frame
distance — the taper change is measured but the torso still reads
as a fairly uniform slab.

### R12-D2 determinism — VERIFIED (was CONFIRMED open)
All 18 anoisesrc inputs in `SYNTHESIS_MAP` carry an explicit seed.
Five specs synthesised twice via `_synth_segment` are bit-identical
(sha256 match): `stone_crack`, `street_bed`, `room_tone`,
`wind_bed`, `soft_rustle`; distinct specs stay distinct
(`determinism.json`, `probe_determinism.py`). Note: delivered
ambience/foley stems DIFFER R16→R17 — expected, since the seeded
noise changes content; determinism is this probe, not the
cross-round comparison (`identity.json`).

### R15-D1 dwell floor — CLOSED, measurement artifact (was PARTIAL)
See the Loop 01 scorecard: under the corrected rim-diff mask
(extended to fully cover the mouth), R17 #14 shows 28/85 frozen
pairs, median 131,622, textbook dwell/jump alternation, wall_max 0.
The dwell-floor diff pixels were the speaking mouth — correct
behaviour. Do NOT require the mouth to freeze. (`rimdiff.json`.)

## 2. Judgements (item 15 — not assumed fixed)

### R16-R1 birds-eye subject size — JUDGED ACCEPTABLE, closed
Shot #6: head-disc diameter ~153px (14% of frame height); the
top-down read holds (face_frac 0.0, red_frac ~0.56 both rounds,
`birdseye.json`). The shot is a 0.8s establishing beat: the street,
trees, and bench context read, and An's red hat disc is
unmistakable. The size is right for an establishing shot. No fix
ordered.

### R16-R1 ECU lock fill — JUDGED ACCEPTABLE, closed
Shot #21: lock body 116px wide (6.0% of frame width), unchanged
from R16 (`ecu.json`). The lock assembly reads CLEAR in the viewed
frames — padlock, shackle-open beat, and key are all legible, and
the ECU's real subject is "An inserting the key" (face + hand +
lock), which the composition delivers. A larger lock would be a
nice-to-have, not a defect. No fix ordered. (Lowest-priority
polish if R18 has spare capacity.)

## 3. Holds — all hold, no regression

- **L02-D4 / D6 / D10** (dusk windows, morning, shadows): dusk #7
  panes identical, warm fraction 0.3017→0.3033; morning warm
  fraction identical; moon positions identical (#11/#12).
  (`s_loop02_r15.json`.) One probe artifact: the #1 f8 shadow
  sample box changed colour because the stature shift moved An's
  feet out of the fixed box — the contact shadow reads in the
  viewed frame; not a regression (`d3_d15_followup.json`).
- **Pose persistence (#13/#14 sit):** sit geometry reproduces
  (#13 dcy/d 0.364 both rounds; #14 An sits lower in R17,
  consistent with the shorter stature; `sit.json`,
  `followup.json`). Viewed #13 f44, #14 f64: An seated.
- **Birds-eye top-down (#6):** holds — see §2.
- **ECU key-into-lock beat (#21):** holds — lock body, brass, and
  shackle-open beat present in all sampled frames (`ecu.json`);
  viewed f0/f27.
- **Walk-lean direction:** torso-centroid method (`lean2.json`,
  governing): #19 left run forward in 30/30 frames both rounds
  (proxy +109.8→+62.3 — magnitude smaller, consistent with the
  shorter Bé Tí scaling the centroid band; direction unchanged);
  #8 right walk −17.4 identical, 39/39 forward; #3 right run
  −84.3→−83.7, forward in all valid frames (n 10→30 as the FG
  fix clears the run). HOLD. (`probe_walklean.py` band-median
  numbers remain INVALID — subtitle-contaminated; only its travel
  numbers are used: #19 −610, #8 +318, both unchanged.)

## 4. Per-shot table (viewed R17 frames)

| Shot | Frame(s) | Read |
|------|----------|------|
| #0 | f60 | Bag+strap at hip; crate distinct; no puddle |
| #1 | f8/f30/f60 | One bag; key ground→hand across the shot |
| #3 | f38 | An fully visible mid-run; no trunk occlusion |
| #4 | f40 | Treeline, no houses; key clear of head disc |
| #6 | f9 | Top-down; hat disc, no face; establishing |
| #8 | f20 | Dusk walk; bag at hip; lit windows |
| #11 | f48 | Straw hat + beard; key at hand; warm windows |
| #12 | f40 | Warm windows; rounder clouds; moon clear |
| #13 | f44 | Sit holds; hat + warm windows |
| #14 | f64 | Warm windows + pools; hat; sit holds |
| #15 | f0/f20/f40 | Key at panel edge, hand never contacts — NEW R17-D1 |
| #17 | f27 | Three heights; table + stools; pot = dark disc |
| #18 | f40 | Handover reads; bag+strap at hip |
| #19 | f55 | Key clear of Bà Tư's face/eye |
| #21 | f0/f27 | Lock + shackle beat; no bystander face |
| #22 | f58 | Three heights; open padlock on panel |
| #26 | f30 | End card unchanged |

## 5. Defect table

| Defect | R16 | R17 |
|--------|-----|-----|
| L02-D1 birds-eye | CLOSED | HOLD |
| L02-D2 ECU beat | CLOSED | HOLD |
| L02-D3 worn bag | OPEN | VERIFIED |
| L02-D4/D6/D10 holds | HOLD | HOLD |
| L02-D5 clouds | OPEN | VERIFIED |
| L02-D7 legacy hold | OPEN | VERIFIED |
| L02-D8 pose persistence | CLOSED | HOLD |
| L02-D9 hat/stocky | OPEN | VERIFIED |
| L02-D11 FG sweep | OPEN (major) | VERIFIED |
| L02-D12 kitchen/forest | OPEN | PARTIAL (forest closed, kitchen partial) |
| L02-D13 heights | OPEN | VERIFIED |
| L02-D15 puddle | OPEN | VERIFIED |
| L02-D16 windows | OPEN | VERIFIED |
| R12-D2 determinism | CONFIRMED | VERIFIED |
| R15-D1 dwell floor | PARTIAL | CLOSED (measurement artifact) |
| R16-D1 ECU bystander | OPEN (mild) | VERIFIED |
| R16-O1 head clearance | OPEN (mild) | VERIFIED |
| R16-R1 size/fill | OPEN (minor) | JUDGED ACCEPTABLE |
| R17-D1 key-panel attachment | — | NEW (mild-moderate) |

## 6. New defects

- **R17-D1 (mild-moderate):** shot #15 closeup — the key sits
  static at the top-right panel edge across f0–f40 while An's open
  hand reaches toward it and never contacts it (~400px gap); the
  key reads pasted against the panel, teeth pointing past the
  panel edge, with no lock visible. Better than R16 (key floated
  mid-air between two faces), but the hand–key attachment is still
  absent. D7-family instance in a shot with a compiled event.
- Carried oddity (not new, not a defect): the teal oval in the
  night sky (#11/#12/#14) is present in both rounds, unchanged.

## 7. Regressions

None found in any viewed frame. The stature change shifted some
framings (#15 most visibly) with no adverse read beyond R17-D1.

## 8. Fix order for R18

1. **Attachment:** R17-D1 — key meets hand in #15 (hand–key
   contact through the reach, or key visibly seated in a lock).
2. **Kitchen readability (D12 remainder):** hanging pots need rims/
   handles/highlights so they read as pots, not flat discs; bring
   the stove into the #17 framing (or reposition the dressing so a
   kitchen cue is in-frame).
3. **Animation gaps** (Loop 01 scorecard absent list, general
   systems): speech-locked nod; front-view walk lean; wider
   gestures; squash/stretch + anticipation.
4. **Effects richness** (Loop 01 scorecard absent list): richer
   strike bursts, layered flame, smoke/dust.
5. **Polish:** cloud internal puff structure (D5 residual); stronger
   stocky read at frame distance (D9 residual); elder stoop
   (D13 residual, optional); ECU lock enlargement (judged
   acceptable — lowest priority).
6. **Awaiting Mai (do not code around):** BGM decision; listening
   verdict on pronunciation; fingers keep/remove.

## 9. Probe index

`r17_probes/`: `probe_staging.py` + `staging.json` (D11/D7/D3/D1/
O1/D15 — component functions optimised with bincount + bounding
boxes after the first run stalled; same methods, same masks);
`probe_night_identity.py` + `night_identity.json` (D5/D16/D13/D9/
D12); `probe_determinism.py` + `determinism.json` (R12-D2);
`probe_ecu.py` + `ecu.json`; `probe_defects.py` + `defects.json`;
`probe_followup.py` + `followup.json`; `probe_sit.py` + `sit.json`;
`probe_birdseye.py` + `birdseye.json` (fixed: both rounds use the
red hat-disc finder — the R15 cream-mask branch found nothing in
the R16 control, which already has the top-down path);
`probe_walklean.py` + `walklean.json` (travel only — band-median
lean INVALID); `probe_lean2.py` + `lean2.json` (governing lean);
`probe_lo2_r17.py` + `s_loop02_r15.json`; `probe_identity.py` +
`identity.json`; `d3_d15_followup.json`; `holds_r17.log`,
`lo2_r17.log`, `staging_r17.log`.
