# Loop 02 — R21 Coverage (verification of R20-D1, turn exercise, F1 + holds)

**Renders.** R21: `req_7fb12d9d28be` (2118 frames, 27 shots, 1920×1080 24fps,
TECHNICAL_PASS, CREATIVE_REVIEW_REQUIRED). Control: R20 `req_9525d57a99ee` (2118 frames,
identical timeline — TTS cache-pinned: 9/9 cache hits, 0 misses). R19 control where
noted: `req_db6a67ff9ca3`. Probes in `r21_probes/` (`probe_diffmap_r21.py`,
`probe_ecu_r21.py`, `probe_turn_f1_r21.py`, `probe_holds_r21.py`).
**Do not score** any other job dir.

**Diffmap (every frame, all 27 shots, R20→R21).** 134 frames differ, in 3 shots only:
#0 (78 frames, f44–end: the turn + held facing), #16 (27, whole shot), #21 (29, whole
shot). The other 24 shots are byte-identical, including the 11 tail flat_frames
(verified separately). Shot counts/durations identical; the only timeline-structure
change is shot #0 gaining event SC01_SH02_ACT03 (the TURN) in `event_ids`/`action_text`
(the script change). `action_events.json`: 30 → 31 events, the only addition being
SC01_SH02_ACT03. Everything not listed here is byte-identical to R20, and holds below
that rest on identity cite this diffmap.

## 1. R20-D1 FIX (ECU dressing skip) — VERIFIED, R20-D1 CLOSED

**Claim:** Loop 02 shot #21 — the head is back in frame and the lock+key are centred
again (the R19 framing), after the dressing loop is skipped on deferred-insert shots.

**Measurement** (`probe_ecu_r21.py`, `ecu_r21.json`; face mask (247,243,232) diff-sum
< 40; brass mask (203,160,72) diff-sum < 60 in the lock region rows 300–900 × cols
900–1920):

| Metric (#21 f14) | R19 | R20 | R21 |
|------------------|-----|-----|-----|
| Face px | 48,372 | 13 | **48,372** |
| Brass px (lock region) | 7,169 | 3,619 | **7,169** |
| Brass centroid cx | 1506.5 | 1670.0 | **1506.5** |
| Brass right margin | 238px | 92px | **238px** |
| Head disc | 48,289px @ cx 1086.4 | none | **48,289px @ cx 1086.4** |

27/29 frames are byte-identical to R19. The 2 exceptions (f4/f5, ~17–21K px) show the
key drawn further clear of the bag than in R19 — the R20-D2 worn-bag clearance working
in the insert (viewed side by side: R21's key is fully drawn and readable; R19's tucks
partly behind the bag edge). An improvement, not a regression. Viewed R21 #21 f14
(still `ecu21_f14_half.png`): head at the top of frame, arm reaching to the brass key
in the padlock on the wooden coop door, worn letter bag at her side. **VERIFIED.**

Honest note: the restored head is still cut at the top edge (disc bbox y 0–140; lower
face + one eye visible) and the left ~55% of the frame is grass/bushes — that is the
R19 framing, preferred over R20's headless edge-crammed frame, but not a fully centred
reference composition. The defect (head fully out, subject at the edge) is closed.

## 2. SHOT #16 (second insert shot under the same skip) — NO REGRESSION

**Claim to check:** #16 (object_insert, cue 'take', key prop) is the second insert shot
affected by the dressing skip (whole shot differs from R20); verify key/hands framing
holds and the skip caused no regression.

**Measurement:** #16 is byte-identical to R19 on all 27 frames (R20 vs R21 f13 diff:
1,410,037px — the R20 dressing-loop crop shift is fully undone). Brass at f13: 11,361px,
centroid (891.8, 539.1), right margin 405px — identical R19=R21 (R20: 11,364px, cx 891.9,
a 3px rounding-class difference in the mask, but a 1.41M-px crop difference overall).
Face px 0 in all rounds (a hands-only insert by design). Viewed R21 #16 f13: the brass
key gripped horizontally in the hand beside the bag, centred, clearly readable against
the wooden floor; no head is expected or missing. **Framing holds; no regression.**
The R20 version also read well (R20 coverage §5); R21 restores the R19 framing, which
reads equivalently.

## 3. F1 (give_to prop tracking) — CLOSED (transfer pixels verified + instrumentation)

**Correction to the R20 record.** The R20 probe examined shot #15 (a one-hand grip
insert, byte-identical) and concluded F1 was unexercised. That was the tester's error:
the HAND_OVER event (58.94–60.44s) lives in timeline shot **#18** (SC05_SH01), not #15.
This round probes #18.

**Transfer pixels — VERIFIED** (`probe_turn_f1_r21.py`, `turn_f1_run.log`). Brass-key
track on delivered R21 frames (static environment brass at ~(1700,845) excluded; the
moving key component):

| Frame | Key centroid | Reading |
|-------|-------------|---------|
| f00 | (254, 960) | Key at An's side, in her hand beside the bag |
| f06–f18 | (283,946) → (540,799) | Key rises and travels right, smooth |
| f24–f36 | (572,727) → (584,684) | Key arrives at An's extended hand |
| f36–f48 | (584, 684) held | Key held out while Bà Tư reaches (~12-frame beat) |
| f60–f80 | (1053,754) / (1130,756) | Key in Bà Tư's extended hand |

Viewed f00 (key at An's side), f36 (An's arm extended with the key, Bà Tư's arm reaching
out open-handed), f60 (Bà Tư gripping the key in her extended hand, An's hand empty and
open). The key travels hand-to-hand across the HAND_OVER + RECEIVE windows (f00–f60),
smoothly, with no parking at a meeting point and no jump. The machine TRANSFERRED lerp
reads correctly on pixels. **Transfer pixels VERIFIED.** These pixels are byte-identical
R20→R21 (#18 unchanged in the diffmap) — the transfer was already correct in R20; the
R20 "NOT VERIFIED" verdict is corrected as a probe error, not credited as an R21
improvement.

**give_to dict path — VERIFIED BY INSTRUMENTATION (architectural claim confirmed).**
ATLAS claims the legacy `give_to` prop tracking has no pixel path in standard-flow
renders. Assessed from the code (read-only):
- `_build_shot_prop_machine` (product_renderer.py:5151): `pids` are collected from
  `shot["props"]` AND every `shot_events` entry's `prop_id` (lines 5176–5182); it
  returns `None` only when `not pids or not shot_events`. Any shot with a HAND_OVER
  event (which carries a prop_id) therefore always has a machine.
- The legacy prop draw path runs only `if _prop_machine is None` (line 8792); when the
  machine exists, the machine's TRANSFERRED lerp draws the prop and the prop dict's
  `x`/`y` (which `give_to` writes) is never read for drawing.
- The R18 gate (line 8448): `_give_covered = (not _compiled_all) or
  ("HAND_OVER" in _shot_types)` — the legacy `give_fn` is built only when HAND_OVER
  covers the span (where the sequence/event fn owns the pose anyway) or when the
  package has zero compiled events (free-form degenerate path; no real loop script).
- `hand_over` (primitives.py:2464) wraps `give_to` (line 2474), so `give_to` executes
  on every HAND_OVER frame and its prop-dict writes happen — but they are shadowed by
  the machine on pixels.
- The one precision: a zero-compiled-events free-form render COULD show `give_to`'s
  dict tracking on pixels (no machine, legacy path live). That path is outside the
  standard flow for real scripts and no loop draft uses it. The claim holds for all
  standard-flow renders of compiled scripts.

The instrumentation evidence (ATLAS's spy render of #18: prop rides the hand-to-hand
segment at a constant 12.3px below-hand offset, progress 0→1 monotonic over 35
in-window calls) is embodied in `test_give_prop_round21.py`, which the tester re-ran
independently: **OK**. The instrumentation is sound, the architectural claim is
confirmed, and the transfer pixels are verified. **F1 CLOSED.** Do not fake a pixel
verification for the dict path — none is needed and none exists by architecture.

## 4. TURN EXERCISE (shot #0) — VERIFIED, THIN

See the Loop 01 scorecard (Animation) for the full measurement. Summary: head-disc
track smooth through the turn (cx 1025.1 → 969.6 at f48 → 1015.5; cy dip +9.9px at
f48); exactly one frame (f48) reads front-on, correctly (both eyes, cap front, head
centred over hips; still `turn_f48.png`); the held facing (−1) persists coherently to
the shot end (viewed f100: An stands looking back, key in hand, no oddity). The R19-3
front-view lean fix is exercised for the first time on a delivered frame — for one
frame. Thin evidence, credited as such; a longer front-facing hold is R22 work.
No defect in the turn or its aftermath.

## 5. Holds (all re-verified on delivered frames)

| Hold | Probe / evidence | Result |
|------|------------------|--------|
| R19-D1 lamp visibility (#17) | Byte-identical (55/55 frames) → R20 measurement governs (shade face-fill 0.127, pole ~4,344px) | HOLDS |
| R19-D2 key/bag clearance (#11) | Byte-identical → R20 f48 brass 520px governs | HOLDS |
| R18-D1 head separation (#17/#19) | Byte-identical → R20 worst −182.3px / −378.4px governs | HOLDS |
| #19 SRS framing | Byte-identical → 0 edge-touching discs, exactly 2 discs | HOLDS |
| Sit persistence (#11/#13/#14/#17) | Byte-identical → ext_ratios preserved | HOLDS |
| Child scale (Bé Tí 559 / 1.0) | Design records byte-identical; frames identical | HOLDS |
| D11 / D7 / D3 / O1 staging probes | All probe shots byte-identical (#3, #11, #0*, #4, #19) | HOLDS |
| D15 puddle rain-gate (#0) | Re-measured: 3085/3064/3064 → 3085/3064/2961; f60 −103px = turn occlusion of the band | HOLDS |
| D12 kitchen readability | Byte-identical (#17/#19) | HOLDS |
| Birds-eye (#6) | Byte-identical (19/19 frames) | HOLDS |
| Night identity (#12) | Byte-identical; teal oval carried, pre-existing | HOLDS |
| contact_audit | Identical except job_dir + timeline checksum (script change); same failures/passed | Unchanged (pre-existing, NOT a regression) |
| staging_duplication_audit | Same flagged pair (15,16), MAD 7.78 → 10.01 (the #16 reframe), still 1 pair under 12.0 | Unchanged verdict (NOT a regression) |
| Subtitles | subtitles.json byte-identical (9 cues) | HOLDS |
| Audio | All 17 audio files byte-identical; 9/9 TTS cache hits; voices byte-identical | HOLDS |

\* #0 changed (turn) — D3/D15 re-measured where the turn touches them (puddle above;
bag presentation unchanged: the bag is visible at An's side in the viewed turn frames
f46/f48/f100).

## 6. New defects (R21)

- **None found.** The changed-shot sweep covers all three changed shots (#0 turn +
  aftermath viewed; #16 + #21 full shots measured and viewed). No staging move occludes
  background dressing, no character is half-cut or pushed into an odd position, no new
  artifact appears. The #21 f4/f5 key-position change is an improvement (D2 clearance).
  The #16 reframe restores the R19 framing with no loss. No new defect is defected.

## 7. R22 fix order (Loop 02 items; full order in the Loop 01 scorecard)

1. Hanging-pot `keep_visible` flag (builder-set).
2. Elder resting stoop (sequencer-safe hook).
3. Teal oval identification (#12 night sky).
4. #22-type face-size floor for reaction shots.
5. Front-view depth: a longer front-facing hold in the test script (the turn proves the
   mechanism; one frame does not prove the fix).
6. Carried polish: flue pipe/kettle readability, stockier read, squash beyond the
   strike, ECU lock size (lowest), weather systems, shackle-beat richness.
