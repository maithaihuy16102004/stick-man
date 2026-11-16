# Loop 02 — R16 Coverage (independent tester)

**Jobs:** R16 `req_b0fe5da148b7` (Drive draft `17NUwjSklRjzRtV3x7G1SpCV8I0sgTDJ0`,
2118 frames, 88.25 s) vs R15 `req_80be4e5ca4dd` (2123 frames, 88.46 s).
Script: `loop_test_02_brass_key.studio.md` — "Tôi là An", 6 scenes /
27 timeline shots / 9 spoken lines / 0 narrator / 2 SFX. Script hash
identical both rounds (`88adfcc7…`, `identity.json`).

**Compare by SHOT + in-shot time, never by global frame number:** R16 shot
#21 is 5 frames shorter (29 vs 34; ECU duration 1.4 s → 1.2 s), so shots
#22–#26 start 0.2 s earlier in R16. All other shot starts are identical;
per-shot frame counts are otherwise identical except #24 (+1) and #25 (−1).

**Compiler (from `action_events.json`):** R16 has 30 events (R15: 29) with
one `INSERT_KEY` event (SC06_SH01_ACT01, 70.27–71.47 s, An, hand 'r', prop
chiếc_chìa_khóa_đồng). Unsupported 7 → 6: SC06_SH01_ACT01 is now compiled;
the remaining 6 are the four lighting/environment sentences + the door-trying
sentence + the lock-pops-open sentence (whose visual is delivered by the
insert event's lock opening). Loop 01 is unaffected (3 unsupported, identical
IDs both rounds).

**How to read this doc:** §1–§4 verify the four R16 items on delivered
frames. §5 is the per-shot table — shots marked VIEWED were looked at
directly this round; PROBED were measured by a probe; CARRIED were not
re-examined and their R15 verdict stands. §6 gives every defect verdict.
No probe, claim, or QA verdict is treated as frame evidence.

## 1. R16-1 pose persistence (L02-D8) — VERIFIED

Claim: An stays seated through shot #13 (SC04_SH01 segment 2) and #14
(SC04_SH02); stands in #11 (before) and #17 (next scene).

**Visual (viewed directly):** #13 f44 R16 — An SEATED (head ~100 px lower,
knees deeply bent, one knee jutting, feet planted, holding the key); Chú
Sáu stands at right unchanged. R15 same frame — An STANDING (straight legs,
head high). #14 f64 R16 — An STILL SEATED (knees bent, one leg folded, one
knee up, holding the key). #11 f48 R16 — An STANDS (correct, before the
sit). #17 f27 R16 — all three characters STANDING (no leak into the next
scene). #12 f40 is a closeup framing An at the torso — sit not judgeable
there; subtitle "Đêm đó, ngồi bên bờ biển,".

**Quantitative (`probe_sit.py` + `probe_followup.py`, crop-invariant:
An vs Chú Sáu in the same frame):**

| Shot / frame | An head cy R15 → R16 | Sau head cy R15 → R16 | An−Sau Δcy / Sau diam | An extent R15 → R16 |
|---|---|---|---|---|
| #11 f48 (control, stand) | 283 → 291 (+8) | 235 → 244 (+9) | 0.22 → 0.21 | 895 → 887 |
| #13 f44 (sit must hold) | 268 → 371 (**+103**) | 236 → 245 (+9) | 0.15 → **0.58** | 911 → 809 (**−102**) |
| #14 f64 (sit persists) | 253 → 373 (**+120**) | 252 → 259 (+7) | 0.01 → **0.62** | 946 → 825 (**−121**) |
| #17 f27 (control, stand) | 270 → 277 (+7) | — (3 discs) | heads level, Δ ≤ 9 px | 902 → 895 |

Note: the leftmost disc in #13 (390, 324) is a static background element,
identical in both rounds — An is the middle disc (971/948). The sit.json
disc lists are the raw record; the pairing above is the correct one.

**Residual (minor):** no seat prop is drawn — the sit reads as a
ground-sit/deep crouch. Ground-sitting needs no seat, but the pose sits at
the crouch/sit boundary in #13's angle. Seat staging is a follow-up, not a
reopen. **L02-D8 CLOSED.**

## 2. R16-2a birds-eye (L02-D1) — VERIFIED

Claim: shot #6 (SC03_SH02, 62°) shows a genuine top-down character read —
no face, hat reads as a hat — instead of the R15 frontal billboard.

**Visual (viewed directly):** #6 f9 R15 — An as a full frontal billboard
(cream face, eyes/brows/mouth, red cap dome, vertical body) on a top-down
cobble ground. R16 — genuine top-down read: NO face; head is a red
concentric-disc target (hat brim ellipse + darker dome, circular); body
foreshortened (tiny blue torso stub, short legs, feet planted, shadow).

**Quantitative (`probe_birdseye.py`, annulus 0.35r–0.8r, frames f4/f9/f14):**

| | Face-fill frac | Hat-red frac | Ink frac | Centre RGB | Brim @1.05r RGB | Extent / head diam |
|---|---|---|---|---|---|---|
| R15 | 0.865–0.867 | 0.000 | 0.133–0.135 | ink (23,32,51) | face-fill | 6.18–6.22 |
| R16 | **0.000** | **0.557–0.569** | 0.183–0.186 | (137,45,35) darkened hat | (176,58,46) hat red | **3.99–4.00** |

Head centre moves down ~200 px in R16 (cy 315 → 517) as the body compresses
toward the ground line; head radius 67 → 80 px (brim extends beyond the
head). **Residual (minor):** the subject reads SMALL in frame — the
establishing crop is not elevation-aware (R16-R1). The hat's concentric-disc
look is slightly target-like but reads as a hat from above. **L02-D1 CLOSED.**

## 3. R16-2b ECU key-into-lock (L02-D2) — VERIFIED in kind

Claim: shot #21 (SC06_SH01) shows the key going into the padlock on the
wooden panel, the lock opening, An's hand gripping, ECU framing tight on
the action.

**Visual (viewed directly):** R15 f16 — An's FACE fills the frame (no
key/lock/coop). R16 f0 — padlock (brass body, keyhole, closed shackle arc)
centred on the wooden panel, An's arm at her side (gold key bow half-cut at
the bottom edge), her face leaning in top-left, Bà Tư's face top-right.
R16 f14 — hand reaches the lock, brass key inserted, gripping. R16 f27 —
shackle ROTATED OPEN (arc swung up-left around the left hinge), key still
in the lock, hand gripping. The full beat reads: lock closed → key in →
lock opens.

**Quantitative (`probe_ecu.py` + `probe_followup.py`):**

| | Brass px | Wood px | Face px | Lock body (w×h px) | Shackle: diag / above-body brass |
|---|---|---|---|---|---|
| R15 f0/f16/f33 | 0 | 7–19 | ~409K | none | — |
| R16 f0 | 8003 | 353779 | 284993 | 116×79 | 0 / 0 (closed, inside body) |
| R16 f14 | 6441 | 339248 | 277316 | 116×61 | 967 / 142 (turning) |
| R16 f27 | 6798 | 334689 | 265767 | 116×61 | 130 / **986** (open, above body) |

The shackle proxy (brass in the upper-left diagonal, then above the body)
tracks the open beat; the f0→f14 brass drop is the hand occluding the lock
(the dark hand blob over the lock body during the turn, visible in f14/f27).

**Residuals:**
- **R16-D1 (NEW, mild):** Bà Tư's face intrudes at the top-right corner in
  ALL ECU frames (face component 75–97K px, bbox x 1588–1919, y 0–405).
  Staging proximity — the ECU should exclude non-subject faces.
- An's face is very large at the top-left (reads as leaning in —
  acceptable, not a defect).
- The lock body is 116 px wide (6% of frame width) — the beat reads, but a
  tighter ECU would fill more of the frame with the lock. Minor framing
  note, not a reopen.
- The shot is 5 frames shorter (34 → 29) but the beat completes.

**L02-D2 core (wrong subject, no beat visual) is CLOSED.** The intrusion
is filed separately as R16-D1.

## 4. R16-4 walk lean ("đi bị ngửa") — VERIFIED

Claim: leftward locomotion leans FORWARD (head ahead of hips in the travel
direction); rightward locomotion keeps its correct forward lean.

**Method note:** `probe_walklean.py`'s band-median lean was INVALID
(subtitle text + frame-bottom cropping + background dark elements
contaminated the bands; its travel numbers are valid). The governing
measurement is `probe_lean2.py`: torso-colour centroid x minus head-disc
centre x per frame (Bé Tí's yellow top; An's blue top) — subtitle-free and
background-free. Leftward + forward ⇒ proxy > 0 (torso hangs down-right);
rightward + forward ⇒ proxy < 0.

**Quantitative (`lean2.json`, mid-window medians):**

| Shot / motion | R15 median proxy | R16 median proxy | R15 frac forward | R16 frac forward |
|---|---|---|---|---|
| #19 Bé Tí RUN left (f43–f72, n=30) | **−108.1** (backward) | **+109.8** (forward) | 0.00 | **1.00** |
| #8 An WALK right (f0–f38, n=39) | −17.0 (forward) | −17.4 (forward) | 1.00 | 1.00 |
| #3 An RUN right (f0–f29, n=10) | −84.2 (forward) | −84.3 (forward) | 1.00 | 1.00 |

Travel is unchanged between rounds (#19: −607 → −610 px; #8: +316 → +318;
#3: +176 → +176) — the paths are identical; only the lean sign flipped.
#3's n=10 reflects the FG-trunk occlusion (L02-D11) hiding An's disc in
most of the window; its medians match to 0.1 px.

**Visual (viewed directly):** #19 f55 pair — R16 Bé Tí's torso slants
down-right from his head (head forward/left of torso); R15's slants
down-left (head behind). Head-stabilised strip `lean_strip_19.png` (8
frames/row) shows the torso slant consistently on opposite sides between
rounds. Loop 01 shot #7 (tracking walk, front view) shows no lean change,
as expected — the fix is side-view; no regression visible.

**R16-4 VERIFIED.** (The bend/kneel facing fix in the same pass has no
Loop 02 shot that isolates it; it is not independently verified here.)

## 5. Per-shot table

Shot starts/durations/kinds/angles from `timeline.json` (identical R15/R16
except #21 1.4 s → 1.2 s and the resulting 0.2 s shift of #22–#26).
Directive IDs are named ONLY where confirmed by the task brief or the
compiled events; otherwise "—".

| # | Directive / kind / angle | R16 evidence | Note |
|---|---|---|---|
| 0 | —, action, eye_level | VIEWED f60 | Street reads; An walks, no worn bag (D3); blue ellipse at feet (D15); bag floats as dark box behind her (D7). |
| 1 | —, narration, high_angle | PROBED (D3) | Tan probe confounded by background; not visually re-examined. R15 verdict carries. |
| 2 | —, narration, high_angle | CARRIED | Not re-examined. R15 verdict carries. |
| 3 | —, action, eye_level | VIEWED f38 | FG trunk occludes ~70% of An (D11, OPEN, major); face sliver only. Forest bg shows village houses (D12). |
| 4 | —, narration, low_angle | VIEWED f40 | Low angle reads; forest = sparse trees + village skyline (D12 OPEN); key overlaps An's cheek (R16-O1). |
| 5 | —, narration, low_angle | CARRIED | Not re-examined. R15 verdict carries. |
| 6 | SC03_SH02, action, birds_eye 62° | VIEWED f9 + PROBED | Top-down read VERIFIED (§2). Subject small in frame (residual). |
| 7 | —, action | CARRIED | Not re-examined. R15 verdict carries. |
| 8 | —, narration, high_angle | PROBED (lean) | Rightward walk, forward lean, unchanged (§4). |
| 9 | —, narration, high_angle | CARRIED | Not re-examined. R15 verdict carries. |
| 10 | —, narration, high_angle | CARRIED | Not re-examined. R15 verdict carries. |
| 11 | —, action | VIEWED f48 + PROBED | An stands (control ✓); moon clear of heads (D6 holds); no straw hat on Chú Sáu (D9); dark disc cloud overlaps moon halo (D5); key on ground by An's foot (D7). |
| 12 | SC04_SH01 seg1, narration, eye_level | VIEWED f40 + PROBED | Closeup; sit not judgeable; hut windows dark (D16); saucer cloud by An's cap (D5); moon clear (D6). |
| 13 | SC04_SH01 seg2, narration, eye_level | VIEWED f44 + PROBED | Sit HOLDS (§1). Hut windows dark (D16); saucer clouds (D5). |
| 14 | SC04_SH02, dialogue, eye_level | VIEWED f64 + PROBED | Sit PERSISTS (§1). No straw hat (D9); far-bg lit windows present, near hut windows dark (D16). |
| 15 | —, action (scene 5, object_insert per shot map) | CARRIED | Not independently viewed; no-leak verified at #17. |
| 16 | —, action | CARRIED | Not re-examined. R15 verdict carries. |
| 17 | —, action | VIEWED f27 + PROBED | All standing (no-leak control ✓). Interior has no kitchen cues (D12 OPEN); NEW floating key at bottom-right corner (D7). |
| 18 | —, dialogue, eye_level | PROBED (D3) | Torso tan ≈ 0.0007 — no worn bag (D3). Not visually re-examined. |
| 19 | SC05_SH02, dialogue, SRS, eye_level | VIEWED f55 + PROBED | Bé Tí run lean VERIFIED (§4). Key across Bà Tư's eye (R16-O1). |
| 20 | —, dialogue, eye_level | CARRIED | Not re-examined. R15 verdict carries. |
| 21 | SC06_SH01, action, ECU | VIEWED f0/f14/f27 + PROBED | Key-into-lock beat VERIFIED in kind (§3). Bà Tư intrusion (R16-D1). |
| 22 | —, dialogue, eye_level | PROBED (D13) | Adult discs 238 vs 220 px (8%); extents 818 vs 753; design heights identical 783 px (D13 OPEN). Not visually re-examined. |
| 23 | —, narration | CARRIED | Not re-examined (0.2 s shift only). R15 verdict carries. |
| 24 | —, narration | CARRIED | Not re-examined (0.2 s shift, +1 frame). R15 verdict carries. |
| 25 | —, narration | CARRIED | Not re-examined (0.2 s shift, −1 frame). R15 verdict carries. |
| 26 | —, end_card | CARRIED | Not re-examined. R15 verdict carries. |

## 6. Defect verdicts

| Defect | R15 | **R16** | Evidence |
|---|---|---|---|
| L02-D1 birds-eye billboard | OPEN (major) | **CLOSED** | §2: face 0.87→0.00, hat 0→0.57, extent 6.2→4.0. Residual: small subject. |
| L02-D2 ECU wrong subject | OPEN (major) | **CLOSED** | §3: lock/panel/key/open beat. Residuals: R16-D1 intrusion, small lock, hand blob. |
| L02-D3 worn bag attachment | PARTIAL | **OPEN** | #0 f60: bag floats as a dark box behind An, no strap, not worn. #18 torso tan 0.0007. Bag kind still correct (tanfrac 0.378, probe_lo2). |
| L02-D5 cloud saucer shape | PARTIAL | **OPEN** | Cloud colour/dist identical (31,29,29 / 19.3, probe_lo2); saucer discs visible in #11/#12/#13/#14. Haze unchanged. |
| L02-D7 floating props | OPEN | **OPEN** | Key on ground by An's foot (#11, unchanged); NEW: key floats at bottom-right corner (#17 f27); bag floats (#0 f60). |
| L02-D8 sit does not persist | OPEN | **CLOSED** | §1: head +102 px vs +9 px; persists #13→#14; controls correct. Residual: no seat prop. |
| L02-D9 straw hat / stocky Chú Sáu | OPEN | **OPEN** | No brim: clean ratios 0.65–0.72 (#14 both rounds, #11 R15); #11 R16 ratio 2.38 is moon contamination in the band (documented in followup.json). Visual: head-top bare. Beard reads; stocky build not distinct. |
| L02-D11 FG trunk occludes subject | OPEN | **OPEN (major)** | #3 f38 viewed: trunk (~240 px wide, full height) hides ~70% of An; only a face sliver + arm/key/leg show. Unchanged in kind. |
| L02-D12 kitchen / forest | OPEN | **OPEN** | Kitchen: #17 interior (warm, rug, crates, pink window, lamp) has no stove/pots/table cues; colour inventory all browns/ambers. Forest: #4 shows village houses + hills behind sparse trees; ridge-profile test does NOT show literal reuse (corr −0.37) but is confounded by angle/TOD — verdict rests on the visual distinctness gap. |
| L02-D13 Bà Tư height | OPEN | **OPEN** | Design heights identical 783 px (An = Bà Tư = Chú Sáu; Bé Tí 587) in both jobs; #22 discs within 8%. No distinct short/stooped elder read. |
| L02-D15 blue ellipse | OPEN (new R15) | **OPEN** | Sample identical (52,74,110), B−R 58 (probe_lo2); visible at An's feet in #0 f60, detached from the contact shadow. Unchanged. |
| L02-D16 night hut windows dark | OPEN (new R15) | **OPEN** | Window samples identical (42,69,116) both rounds; hut windows dark in #12/#13/#14; far-background lit windows present (rule covers some facades, not near huts). |
| L02-D4 key smudge | CLOSED (R15) | HOLDS | Key fill holds: brass 12487 px, median (203,160,72), navy 5485 px, identical (probe_lo2). |
| L02-D6 moon/head avoidance | CLOSED (R15) | HOLDS | Moon clear of heads in #11/#12/#13/#14 (viewed). Moon screen positions shift (pass-2 anchor changes with the sit) but sizes/px match. |
| L02-D10 brass key fill | CLOSED (R15) | HOLDS | See L02-D4 row. |
| R12-D2 ambience-bed determinism | OPEN | **OPEN (confirmed)** | Loop 01 identical inputs (same script/voices/timeline) → `ambience.wav` + `foley.wav` md5 DIFFER between R15/R16 runs; dialogue/narration/footsteps/voices bit-identical; SFX peak −14.4 vs −14.9 dB at identical onsets (`identity.json`). Bed + foley synthesis are non-deterministic. |
| R15-D1 idle/gaze step structure | OPEN | **PARTIAL** | Loop 01 #14: step structure visible + measured (dwell/jump alternation, median 280K vs R15 1.84M, 20/85 pairs < 100K), but the exact-frozen claim (20/85 at 0, median ~118K) does NOT reproduce on delivered frames (1/85 at 0; dwell floor ~50–130K/pair). See scorecard Animation. |

**Dusk/night holds (probe_lo2, `s_loop02_r15.json`):** dusk warmfrac
0.301 → 0.3017, panes identical (253,194,90); morning warmfrac 0.0219
identical; night sky (22,28,46) identical. No regressions in the
measured environment values.

## 7. New defects / observations

- **R16-D1 (mild):** Bà Tư's face intrudes into the ECU frame (shot #21,
  top-right, 75–97K px in all sampled frames). Cause class: staging
  proximity — the ECU anchor does not exclude non-subject faces. Fix with
  the R17 staging work (subject-box exclusion).
- **R16-O1 (observation, mild):** held props overlap faces when held high —
  key across An's cheek (#4 f40), key across Bà Tư's left eye (#19 f55, both
  rounds). Reads as a key, not a smudge; head-clearance rule needed for
  held props near faces. Fold into R17 staging/attachment.
- **R16-R1 (residual, minor):** birds-eye subject reads small in frame
  (establishing crop not elevation-aware). Fold into R17 framing work.
- No new major defects. No regressions observed in any viewed frame.

## 8. R17 fix order

1. **Staging / attachment:** L02-D11, L02-D7, L02-D3, R16-D1, R16-O1.
2. **Night residuals + identity:** L02-D5, L02-D16, L02-D15, L02-D12,
   L02-D13, L02-D9.
3. **R12-D2** determinism (seed bed + foley synth).
4. **R15-D1** dwell-floor isolation (only if pixel-frozen dwells required).
5. **Framing refinements:** ECU lock fill, birds-eye subject size.

## 9. Probe index (`r16_probes/`)

`probe_sit.py`/`sit.json` · `probe_birdseye.py`/`birdseye.json` ·
`probe_ecu.py`/`ecu.json` · `probe_walklean.py`/`walklean.json` (travel
valid; band-median lean INVALID, subtitle-contaminated) ·
`probe_lean2.py`/`lean2.json`/`lean_strip_19.png` (governs) ·
`probe_defects.py`/`defects.json` (D3/D9 probes confounded as documented;
visuals govern) · `probe_followup.py`/`followup.json` (shackle diagonal,
brim fix, sit pairing) · `probe_identity.py`/`identity.json` ·
`probe_lo2_r16.py`/`s_loop02_r15.json` · `probe_rimdiff.py` (Loop 01 #14).
