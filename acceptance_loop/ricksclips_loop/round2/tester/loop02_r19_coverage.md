# Loop 02 — R19 Coverage (independent tester)

**Job:** R19 `req_db6a67ff9ca3` (2118 flat frames, 27 shots,
TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED) vs R18 control
`req_c9c37b84b269` (2118 frames). **Drive draft (R19):**
`1SrC3fohb8fkGEomUHWONnFsyiVw-g3zH`.
**Method:** delivered frames only, compared by SHOT + in-shot
time (never global frame number). The timeline is IDENTICAL
to R18 (27 shots, same starts/durations), so shot-index
comparison is valid throughout. Verdicts: VERIFIED / PARTIAL /
NOT VERIFIED, each with frame evidence + measurements. R18
defect state is in `loop02_r18_coverage.md`. Scores are in
`loop01_r19_scorecard.md` (Camera 79, Character 84, Animation
86, Environment 81, Effects 78, Subtitles 84, Audio 74 — no
category at 90).

**Diffmap first:** the per-shot R19-vs-R18 frame-diff map
(`r19_probes/diffmap.json`, every frame of all 27 shots) shows
8 shots BYTE-IDENTICAL (#0, #3, #6, #7, #15, #16, #21, #26),
#17/#19 changed throughout (staging + crop — expected), #11
changed throughout (arm swing), #8 changed in f0–37 (arm
swing), and all other shots changed ONLY in the nod-gate
footprint (attack ramp f0–f1, release ramp last 2 frames,
beat cluster at the shot end). Every differing cluster is
accounted for; no unexplained change except the benign #12
f22 edge shimmer (see §3).

## 1. R19 fix verifications

### R18-D1 head separation (#17, #19) — VERIFIED (was minor, open)

Pairwise head-disc overlap across sampled frames
(`d1_overlap.json`, every 3rd frame, face-fill mask):

- #17: R18 worst overlap **+49.4px** @f54 (10/19 sampled
  frames overlapping) → R19 worst **−156.8px** @f48 (clear
  by 157px, **0/19** overlapping).
- #19: R18 worst **+62.7px** @f60 (5/29 overlapping) → R19
  worst **−275.6px** @f66 (clear by 276px, **0/29**
  overlapping). R18 #19 had 5 frames with only 1 detected
  disc (the two discs merged = the crowding); R19 #19 has
  exactly 2 discs in all 29 sampled frames.

Viewed #17 f27: three heads clearly separated, faces fully
readable. The taller child's head no longer crowds the
elder's face in either shot. R18-D1 CLOSED.

### #19 SRS framing — VERIFIED

0 discs touching the frame edge in 43 sampled frames (every
2nd frame) in both rounds. R19 #19: Bé Tí's disc travels
cx 1585→975 (the run), fully in frame throughout (right edge
≤1718 < 1920); Bà Tư's face fully visible; An fully OUT
(exactly 2 discs in every sampled frame — An's placement
unchanged in kind from R18). Viewed f0, f55, f83 — all read
correctly. Bé Tí is FULLY in frame at every sampled frame
incl. mid-run and end-of-run; he is never half-cut.

### D12 kitchen (#17) — PARTIAL REGRESSION (was VERIFIED in R18)

R18 verified: stove in frame, structured pots, lamp beside
the table. R19 #17 (viewed f0 + f27 full-frame; backgrounds
are pixel-identical to R18 — vent, window, kettle at
identical coords, so only STAGING changed):

- **Stove: HOLD.** The dark stove box on its brick base
  (x~510–700, y~505–575) is visible and unoccluded, same
  readability as R18.
- **Pots/kettle: HOLD.** The hanging kettle top-right
  (x~1400–1470, y~130–230) is pixel-identical to R18.
- **Lamp: REGRESSED (R19-D1).** The standing lamp (beige
  shade + dark stand at x~810–905, verified present in R18
  f27) is now FULLY occluded behind Bà Tư, who moved left
  (disc cx 1041→867) onto the lamp's position. Her disc
  (y~270–490) covers the shade; her body covers the stand.
  She stands still for the whole shot (Bé Tí is the walker
  in #17), so the lamp is hidden in ALL 55 frames. The lamp
  survives elsewhere in the scene — it is visible at the
  lamp stand in #19 (see O1 below) — but D12's "#17 lamp
  beside the table" verification is lost. The R19 staging
  separation caused this; the fix belongs in R20 (see the
  scorecard's fix order).

## 2. Holds — re-verified (2 partial, rest hold, no other regressions)

- **L02-D11 FG sweep (#3): HOLD.** Byte-identical shot;
  head-blob stability identical (median area 31141,
  min/median 0.995, `staging.json`).
- **L02-D7 legacy hold (#11/#17): PARTIAL.** The key travels
  with An's hand and sits at the correct hand-relative
  position when visible (#17 f27: key (374,595), d/diam 1.63,
  IDENTICAL to R18). But in #11 the wider walk swing occludes
  the key behind the bag at swing extremes — see R19-D2 in
  §3. The legacy walk itself persists: Bé Tí walks leftward
  in #17 (disc cx ~1670→1387 over f0–f27) and An walks in
  #11 (head travel unchanged).
- **L02-D3 worn bag: HOLD.** Bag-at-hip components identical
  in #0 f60 and #18 f40; #1 bag counts identical (87/87
  frames 2+ components), `staging.json`.
- **R16-D1 ECU bystander exclusion (#21): HOLD.**
  Byte-identical shot; corner face-fill 0.0000 all 29 frames
  both rounds.
- **R16-O1 head clearance (#4/#19): HOLD (improved).** #4
  identical (1.64r). #19: the key at the lamp stand moved
  with the new crop to (76,626); clearance from Bà Tư's head
  improved from 1.75r (R18) to **1.93r** (R19). Two tiny
  brass flecks (lamp-stand fittings, areas 58/47) sit at
  1.24r/1.34r — outside the disc by ~29px, no contact.
- **D15 puddle (#0): HOLD.** Byte-identical shot; puddle px
  identical (2781/2803/2803 at f0/f30/f60).
- **D16 hut windows: HOLD.** Night shots #12–#14 differ only
  in nod-gate frames; lit hut windows + moon viewed in #11
  f48 and the contact sheet, identical backgrounds.
- **D5 clouds: HOLD.** Day clouds (elliptical blobs, the
  known style item) unchanged; night clouds + the teal oval
  in #11 f48 unchanged (carried observation).
- **D9 straw hat / stocky (Chú Sáu): HOLD.** Hat, beard bib,
  and wide torso viewed in #11 f48, unchanged; #13/#14 differ
  only in nod-gate frames.
- **R12-D2 determinism: HOLD.** 8 Loop 02 shots byte-identical
  across rounds, Loop 02 audio byte-identical (all 17 files),
  noise specs untouched by R19. The Loop 01 re-flow is TTS
  nondeterminism (voice durations), not renderer
  nondeterminism.
- **L02-D8 sit persistence (#12–#14): HOLD.** Sit-probe
  measurements IDENTICAL R18=R19 on #11 f48, #13 f44, #14
  f64 (discs + extents, `sit.json`); the arm swing changes
  arms only, not the seated head height or figure extent.
  #12's 2 differing frames are the f22 edge shimmer + the
  release ramp — the sit itself is untouched.
- **L02-D1 birds-eye (#6): HOLD.** Byte-identical shot.
- **L02-D2 ECU lock + shackle beat (#21): HOLD.**
  Byte-identical shot.
- **Walk-lean direction: HOLD.** Loop 02 #3 byte-identical;
  no lean code changed in R19 except the front-view
  recentring, which has no delivered-frame footprint.
- **R17-D1 key-in-hand (#15/#16): HOLD.** Both shots
  byte-identical.
- **R17-D2 child stature (559 design): HOLD.** Design records
  identical (Bé Tí 559/scale 1.0, An 755, Bà Tư 618, Chú Sáu
  783); delivered #22 f58 identical; #17 f27 Bé Tí extent
  678→674 (stride-phase difference, 4px), disc 182→190 (the
  R18 disc was clipped by the crowding overlap — the clean
  R19 disc confirms the separation). The child remains
  clearly shorter than the adults in shared frames
  (`child_height.json`).
- **R15-D1 step structure:** Loop 01 hold — see the
  scorecard (burst/dwell shape preserved, wall 0).

## 3. New defects

### R19-D1 (regression, moderate): kitchen lamp occluded in #17

See §1 D12 above. The R19 swept head separation moved Bà Tư
onto the lamp's position; the lamp is hidden for all 55
frames of #17. Stove + kettle unchanged; lamp visible in #19.
General fix required (staging must not occlude verified
background elements), not a per-shot patch.

### R19-D2 (minor): key hidden behind the bag at swing extremes in #11

Brass near An's hand: f48 **0px** (R18: 343px), f60 131px
(R18: 371px); visible at other swing phases (f10 247px, f20
570px, f30 447px, f70 455px, f80/f90 570px). Viewed R19 #11
f48 vs R18 #11 f48: in R18 the key peeks out beside the bag
at An's hand; in R19 the wider swing puts the hand/key behind
the bag at that phase. A worsening of a pre-existing partial
occlusion (R18's key area already varied 343–570px by phase),
not a brand-new phenomenon. The key still travels with the
hand (D7 holds when visible).

### Observation (NOT a defect)

Loop 02 #12 f22: a single-frame 1288px shimmer at the far
right edge (x1844–1919, y313–345), outside all face discs.
Unexplained, benign, no content effect. Not the front-view
lean fix (wrong location, wrong shape).

## 4. Carried observations (NOT new defects — unchanged from R18)

- The key sits at the lamp stand beside Bà Tư in #19 (R19
  coords ~(76,626) at f55 due to the new crop; clearance
  improved to 1.93r — see O1 above).
- Teal oval in night shots (unchanged).
- R18-F1 carried: in free-form give shots the prop sits at
  the meeting point from u=0 instead of following the giver's
  hand until transfer.
- ECU lock size / birds-eye subject size judged acceptable
  in R17, unchanged.

## 5. Fix order for R20 (tester recommendation)

Same order as the Loop 01 scorecard: (1) R19-D1 lamp
occlusion; (2) R19-D2 key/bag occlusion; (3) effects
richness; (4) polish (clouds, stoop, flue pipe/kettle,
R18-F1, squash beyond the strike, a delivered turn shot so
the front-view lean can be verified); (5) voice-duration
pinning/caching; (6) awaiting Mai (BGM, listening, fingers).

## Probes

All under `acceptance_loop/ricksclips_loop/round2/tester/r19_probes/`:
`probe_diffmap.py` + `diffmap.json`; `probe_d1_overlap.py` +
`d1_overlap.json` (claims 1–2); `probe_staging_r19.py` +
`staging.json` (D11/D7/D3/D1/O1/D15); `probe_sit_r19.py` +
`sit.json`; `probe_child_height_r19.py` +
`child_height.json`; contact sheet `contact_L02_R19.png`.
Probe faults are documented in the Loop 01 scorecard's
Probes section (the v1 swing probe and the blink-confounded
rim-diff do not govern).
