# Loop 01 — R21 Scorecard (STRICT rubric: absolute resemblance to RicksClips reference frames only)

**Renders scored.** R21: `req_92bfac980854` (1426 frames, 15 shots, 1920×1080 24fps,
TECHNICAL_PASS, CREATIVE_REVIEW_REQUIRED). Control: R20 `req_c15fc20a2a07`
(1426 frames, identical timeline — TTS cache-pinned, so shot/frame comparisons are exact).
Loop 02 R21: `req_7fb12d9d28be` (2118 frames, 27 shots); control R20 `req_9525d57a99ee`.
R19 controls where noted: Loop 01 `req_020fca22ae34`, Loop 02 `req_db6a67ff9ca3`.

**Method.** Same reference set and evidence format as the R20 scorecard. Every claim below
was measured on DELIVERED FRAMES (probes in `r21_probes/`); code readings are not evidence
except for the F1 architectural assessment, which is labelled as such. Audio =
sync/levels/structure only — pronunciation is UNVERIFIED (the tester cannot listen).
A claim not verifiable on delivered frames is NOT VERIFIED, with the reason stated.

**Diffmap (whole-loop, every frame, R20→R21, `diffmap_r21.json`).** Loop 01: 47 frames
differ, ALL inside shot #3 (f16–f62, the strike window); the other 14 shots are
byte-identical, including the 13 tail flat_frames (verified separately). Loop 02: 134
frames differ — shot #0 (78, f44–end: the turn + held facing), shot #16 (27, whole shot),
shot #21 (29, whole shot); the other 24 shots are byte-identical, including the 11 tail
flat_frames. Any claim requiring changes outside this footprint is false; every hold
below that rests on byte-identity cites this diffmap.

**Corrections to the R20 record (tester probe errors, not round changes).** (1) The R20
speed-line "1 frame" reading was a fixed-corridor artifact: the hammer-centred method
shows the lines fired on f16–f18 in R20 too (275/384/570). R21 strengthens them; it does
not newly gate them. (2) The R20 F1 probe looked at the wrong shot (#15, a grip insert);
the transfer lives in Loop 02 #18 and its pixels were already correct in R20 (see
Animation + Loop 02 coverage §3). Neither correction changes an R20 score retroactively;
both are recorded so R21 is not credited for pre-existing pixels.

## Scores

| Category   | R20 | R21 | Gate |
|------------|-----|-----|------|
| Camera     | 80  | 81  | 90   |
| Character  | 84  | 84  | 90   |
| Animation  | 86  | 87  | 90   |
| Environment| 82  | 82  | 90   |
| Effects    | 80  | 82  | 90   |
| Subtitles  | 84  | 84  | 90   |
| Audio      | 75  | 75  | 90   |

**No category at 90.** Camera +1: the R20-D1 regression is closed (the −1 it cost in R20
is restored). Animation +1: the turn is a genuine new delivered behaviour, correctly
executed. Effects +2: debris variety verified, ember distinctness verified (partial),
glow pulse present, speed lines strengthened — held back by the short ember persistence
and the weak dust tail. All other categories: no frame evidence moves them.

## Camera — 81 (R20: 80)

PRESENT (reference traits, with frame evidence):
- Fixed camera within shots, angle change by cut: all shots hold a frozen crop; #12
  byte-identical to R20 (rim-diff structure preserved by identity).
- Diverse shot scales: unchanged set (MCU/establishing/reaction/strike MCU/object insert/
  tracking/OTS/medium/end card); birds-eye (Loop 02 #6, byte-identical) and ECU insert
  (Loop 02 #21, fixed — see below) exist.
- **R20-D1 CLOSED — Loop 02 #21 ECU reframe restored** (`probe_ecu_r21.py`,
  `ecu_r21.json`, still `ecu21_f14_half.png`): f14 face px 13 (R20) → **48,372** (R21,
  exactly the R19 value); brass centroid cx 1670.0 → **1506.5** (R19: 1506.5); right
  margin 92px → **238px** (R19: 238px); head disc present (48,289px, cx 1086.4, bbox
  x 828–1366, y 0–140). 27/29 frames are byte-identical to R19; the 2 exceptions (f4/f5,
  ~17–21K px) show the key drawn MORE visibly clear of the bag (the R20-D2 clearance
  working in the insert — an improvement, viewed side by side). Viewed R21 f14: head at
  top of frame, arm reaching to the brass key in the padlock on the coop door, bag at
  her side — the R19 framing. The dressing-loop overshoot is gone.
- **Loop 02 #16 object_insert — NO REGRESSION from the same skip:** byte-identical to
  R19 on all 27 frames; brass 11,361px centred (cx 891.8, cy 539.1). Viewed f13: key
  gripped in the hand beside the bag, centred, readable. Face px 0 in all rounds (a
  hands-only insert by design).

ABSENT (reference traits, with frame evidence):
- Birds-eye subject too small (Loop 02 #6, unchanged, byte-identical): the figure reads
  as a small red disc from above; the reference keeps the subject readable from height.
- ECU lock size (Loop 01 #4 insert, byte-identical): the stone insert is readable but the
  reference pushes object inserts tighter.
- #21's restored framing still cuts the head at the top edge (disc bbox y 0–140; only
  the lower face + one eye visible) and leaves the left ~55% as grass/bushes — that is
  the R19 framing, preferred over R20's, but not a fully centred reference composition.
  Not defected; the defect (head fully out) is closed.
- #22-type wide reframe (Loop 02, byte-identical): faces still small (d=231) after the
  R20 pull-back; the face-size floor is still missing (R22 order).

Score reasoning: +1 restores exactly what R20-D1 cost. No other camera trait changed.

## Character — 84 (R20: 84, unchanged)

PRESENT: PREMIUM_STICKMAN read holds — round heads (ratio 0.34), thick even outlines,
oval eyes, small mouths, thin limbs with rounded joints, minimal hands, ground shadows;
costume differentiation (unchanged, byte-identical shots); child scale (design records
byte-identical; relative ratios hold by frame identity); 8 expression states visible
across shots (unchanged); **front view reads correctly** — Loop 02 #0 f48 (see Animation):
both oval eyes symmetric, round mouth centred, red cap front-on with horizontal brim,
head centred over the torso (still `turn_f48.png`).

ABSENT (unchanged unless noted): fingers remain mitten-like with no articulated digits
(Mai's decision pending — do not re-nag); gaze movement is subtle at full-frame distance
(Mai: characters still read NPC-like, "chưa có hồn"); **front-view limbs are synthetic —
now VISIBLE on a delivered frame:** at #0 f48 the arms hang in the fixed front pose and
no gesture animates in front view (latent gap, confirmed present, not newly defected —
no gesture is scripted during the turn); no per-character resting-posture difference
(elder stoop deferred to R22); beard/hat reads are flat decals at close range.

Score reasoning: no movement. The 1-frame front view confirms the face reads correctly
but also exposes the synthetic-limb gap; nothing on the absent list closes.

## Animation — 87 (R20: 86)

PRESENT (holds re-measured + new exercise):
- Speech-locked nod: Loop 01 #11 byte-identical to R20 → beat silence holds trivially
  (R20: beat range 0.6px, rim-strip 7/7 frozen).
- Walk swing: Loop 01 #6 byte-identical → envelope holds (R20: 175px left, 153px middle).
- Squash/stretch at hammer contact: **re-measured on the changed shot #3**
  (`probe_holds_r21.py`, `holds_r21.json`): head-disc cy track IDENTICAL R20=R21 on all
  41 frames (diffs all 0.0; dip to 352.4 at f21 from ~288.8 baseline); head diameter
  constant 247.0–248.5px both rounds; foot planted at y=1079. The R21 effects overlay
  does not disturb the squash. HOLDS exactly.
- Rim-diff step structure: Loop 01 #12 byte-identical → holds trivially.
- Sit persistence (Loop 02 #11/#13/#14/#17): all four shots byte-identical → holds.
- **Turn exercise — NEW, VERIFIED, THIN** (`probe_turn_f1_r21.py`, `turn_f1_run.log`,
  still `turn_f48.png`): Loop 02 #0, f44–f52. Head-disc track on delivered frames:
  cx 1025.1 (f43) → 1007.1 → 1000.0 → 988.7 → 980.3 → **969.6 (f48)** → 984.5 → 991.7
  → 1007.4 → 1014.3 (f52), settling at 1015.5 — smooth, no slide spike (max step
  14.9px); cy dips 307.7 → **317.6 at f48 (+9.9px)** → 309.7; disc area steady
  31,202–31,693px. R20 shows no turn (frozen cx ~1025, cy ~308–310). Viewed f48: An
  genuinely front-on (see Character). Viewed f46 (three-quarter, mid-rotation) and f100
  (held facing after the turn, coherent — she stands looking back, key in hand, bag at
  her side; no oddity in the remaining 70 frames). The front-view lean fix IS exercised
  and reads correctly — but for exactly ONE frame (42ms). That is thin evidence: the
  exercise is credited, the fix is not fully proven. A longer front-facing hold is R22
  work.
- **F1 transfer pixels — VERIFIED in Loop 02 #18** (see Loop 02 coverage §3): the key
  travels An's side → An's extended hand → Bà Tư's hand across f00–f60, smooth, viewed
  at f00/f36/f60. This corrects the R20 "unexercised" verdict (wrong shot probed). The
  pixels are byte-identical R20→R21, so this is a MEASUREMENT CORRECTION, not a round
  improvement, and drives no score change. The give_to dict path is verified BY
  INSTRUMENTATION (architectural claim confirmed from code; test re-run: OK) — see
  Loop 02 coverage §3. F1 CLOSED.

ABSENT / NOT VERIFIED:
- Squash exists ONLY at the hammer strike: no squash on landings, sits, or impacts
  elsewhere (unchanged).
- No secondary motion (hair/cloth/bag sway), no anticipation/overshoot beyond the strike
  cycle, walk remains a single shared gait family.
- Front-view lean: exercised for 1 frame only (see above) — thin, not full proof.

Score reasoning: +1 for the turn — a genuine new delivered behaviour (rotation + front
frame + dip), correctly executed. The F1 correction is explicitly NOT scored (pre-existing
pixels). The 1-frame thinness is why this is +1 and not more.

## Environment — 82 (R20: 82, unchanged)

PRESENT: 12 archetypes + distinct dressing per location (unchanged); time-of-day identity
(unchanged, byte-identical shots); cloud puffs (Loop 01 #5 byte-identical → scalloped
tops hold); kitchen readability (Loop 02 #17/#19 byte-identical → stove, pots, lamp hold);
**lamp visibility holds by identity** (#17 byte-identical: shade face-fill 0.127, pole
~4,344px — the R20 measurement governs unchanged frames); puddle rain-gate re-measured
on the changed shot #0: puddle px 3085/3064/3064 (R20) → 3085/3064/**2961** (R21) — f0/f30
identical; the f60 −103px (−3.4%) is An's turning legs occluding the puddle band, not a
puddle change (band diff 1,650px is character pixels). HOLDS.

ABSENT (unchanged): clouds still carry the flat grey underside bar and read as cut-outs;
**teal oval/band (CARRIED):** still present in Loop 02 #12 night frames (byte-identical),
still unidentified; backgrounds remain flat-shaded with limited texture depth vs the
reference; hanging pots are wall-trim-classified and NOT protected by the dressing loop
(`keep_visible` flag deferred to R22).

Score reasoning: no movement — no environment trait changed on any delivered frame.

## Effects — 82 (R20: 80)

PRESENT (all localized measurements, Loop 01 #3 strike MCU unless noted;
`probe_effects_r21.py`, `effects_r21.json`; `probe_speedlines_r21.py`,
`speedlines_r21.json`):
- **Impact ring + star flash (HOLDS):** anvil-neighbourhood bright px R21 f19=124,
  f20=199, f21=173, 0 at f06/f17/f18/f22/f30 (R20: 42/220/236/0). Gated correctly; the
  f19 excess over R20 is consistent with ember bright cores entering the mask, not a
  ring change (ring drawing unchanged).
- **Speed lines (VERIFIED, strengthened):** hammer-centred method (spy-render positions
  validated by ROI overlay on the delivered frame — the box sits exactly on the hammer
  and the three lines are visible trailing it; still `speedlines_f17.png`). Near-white
  non-face px in the hammer trail box: R21 f16=566, f17=542, f18=909 (R20: 275/384/570);
  0 at f14/f15/f19/f20/f30 both rounds. Lines are now long, bright, and unmistakable on
  all three descent frames. The R20 "weak, ~1 frame" verdict is corrected (see above):
  the lines fired on 3 frames in R20 too, thinner.
- **Ember secondary burst (VERIFIED as distinct, PARTIAL on persistence):** round dots
  with bright cores, distinct from streaks in shape, visible f24–f34 (viewed f28: ~8
  round dots clustered above the anvil, still `ember_f28.png`; viewed f32: 2–3 dots
  remaining after the primary streaks die). Air-window (rows 500–900) R20→R21 diff:
  f31=2205, f32=1666, f33=1232, f34=79, **f35+=0 exactly**. So the embers ARE the sole
  burst remnant for ~4 frames (f31–f34), but the claimed 24-frame persistence window
  (burst ages 13–29 → f31–f47) does NOT hold on delivered frames: the dots fall and land
  by ~f34. Distinctness closes the R20 failure; persistence is overstated. PARTIAL.
- **Debris variety (VERIFIED):** varied-size landed glows, viewed side by side at f40
  (still `debris_f40.png`): R21 shows a large ellipse (right), a medium one (left), and
  a small one (centre) with bright cores; R20 shows three small uniform blobs. Ground
  window (rows 954–1022) R20→R21 diff persists f29–f62 (5–6K px/frame) — the variety
  survives measurement where R20's overlapped. Ground-window spark components at f40:
  R20 n=4 areas [66,95,132,625] vs R21 n=2 [244,883] (fewer, larger, merged glows —
  the size spread reads in the viewed frame, not in the component count).
- **Glow pulse (VERIFIED):** below-contact tan-lift (mask R 90–200, G 70–170, B 50–130,
  R−B>15; band from the sparks projection): R21 f19=2133, f20=2213 (peak), f21=2133,
  f22=1712, f23=825, f24=806, f26=651 vs baseline 572–583 (f06/f28/f48) and R20's
  975/993/782/717 at f19–f22. Clean rise-and-fall; warm halo viewed at f21 (ring +
  burst + halo read as one impact). **Dust puff PARTIAL:** the lift decays to baseline
  by f26 — the claimed 10-frame fan tail is weak/subtle on pixels; the strong pulse
  lasts ~4 frames (f19–f22).
- **Animated smoke (HOLDS):** Loop 01 #5 byte-identical → plume variation holds (R20:
  std 0.00→1.36, frame-diff 0.000→0.613). Cloud puffs hold by the same identity.

ABSENT / NOT VERIFIED:
- Ember persistence past ~f34 (see above) — the 24-frame lifetime does not reach the
  delivered frames as airborne dots.
- Dust tail past f26 (see above); no impact shake (forbidden by the D2 fixed-camera
  rule — correctly absent, noted not defected); no weather systems; burst variety
  ACROSS strikes still untestable (one strike in #3).

Score reasoning: +2. Three R20 absent/failed items move: debris NOT VERIFIED → VERIFIED,
secondary indistinguishable → distinct (partial), glow absent → present; plus speed
lines strengthened. Held back by the short ember persistence, the weak dust tail, and
the still-absent weather/shake. The reference's effects still read bigger and longer.

## Subtitles — 84 (R20: 84, unchanged)

PRESENT: subtitle JSONs byte-identical to R20 (Loop 01: 7 cues; Loop 02: 9 cues);
short-phrase splits, one font size, max 2 lines, ≤30 chars per phrase, no overflow
(verified by frame identity + viewed: "Bà Tư ơi," / "có phải chìa khóa này của bà" in
#18 sit inside the frame, legible). Windows align to voice lines (same cache-pinned
durations → same windows; timeline shot structure identical — L01 timeline JSON differs
only in job-dir `wav` paths; L02 differs only by the added TURN event in shot #0).

ABSENT (unchanged): no karaoke/word-highlight (ruled out); no speaker-colour
differentiation; subtitles occasionally overlap lower bodies/feet though always legible;
no on-screen text integration beyond subtitles + end card.

Score reasoning: no movement — byte-identical.

## Audio — 75 (R20: 75, unchanged)

PRESENT (structure/sync/levels only):
- **Voice pinning / TTS cache — VERIFIED again.** R21 voices_manifest: Loop 01 cache
  hits 7/7, misses 0; Loop 02 hits 9/9, misses 0; all lines `cached: true`. All voice
  files byte-identical to R20. Timelines identical (shot counts/durations; see Subtitles
  for the JSON-diff accounting).
- **Mix byte-identical:** all 17 audio files byte-identical R20→R21 in Loop 02; in Loop
  01, 16/17 identical — only `footsteps.wav` differs, and only by trailing digital
  silence (R21 stem padded to the full 59.42s; R20 stem ends at 55.14s; tail max abs
  6.6e-06). Placements 80/80, footstep times identical, per-shot identical, gain −24.0
  both, `mix.wav` byte-identical. Inaudible, benign, not a sync break.
- Footstep foley: Loop 02 placements unchanged (all audio files identical). The foley
  JSONs differ only in float noise in `restraint_attempts` (3rd decimal), job-dir paths,
  and the L02 timeline checksum (script change). Benign.

ABSENT / UNVERIFIED:
- **Pronunciation UNVERIFIED** — the tester cannot listen. No claim about voice
  naturalness, tone, or correct Vietnamese pronunciation. Mai's listening verdict on the
  audition packs is still awaited.
- **No BGM** — script BGM is NONE; the BGM decision is awaiting Mai. The reference uses
  music beds; these renders have none.
- No per-character voice differentiation evidence on the tester's side; SFX remain sparse
  (2 per loop script); no foley beyond footsteps + scripted SFX.

Score reasoning: no movement — the delivered mix is byte-identical; pinning holds.

## Holds summary (all re-verified on delivered frames)

| Hold | Result |
|------|--------|
| R19-D1 lamp visibility (#17 L02) | HOLDS by byte-identity (all 55 frames) |
| R19-D2 key/bag clearance (#11 L02) | HOLDS by byte-identity (f48 brass 520px) |
| R20-D1 ECU reframe (#21 L02) | **CLOSED** (see Camera; R19 framing restored) |
| #16 insert framing | HOLDS (byte-identical to R19; no regression) |
| Speech-locked nod beat (#11 L01) | HOLDS by byte-identity |
| Walk swing envelope (#6 L01) | HOLDS by byte-identity |
| Squash dip + constant head diameter (#3 L01) | HOLDS, re-measured: cy track identical, diam 247.0–248.5 |
| Rim-diff step structure (#12 L01) | HOLDS by byte-identity |
| Sit persistence (#11/#13/#14/#17 L02) | HOLDS by byte-identity |
| Child scale (559 / 1.0) | HOLDS (design records byte-identical; frames identical) |
| D12 kitchen readability | HOLDS by byte-identity |
| Shield disc (#7 L01) | HOLDS by byte-identity |
| Birds-eye (#6 L02) | HOLDS by byte-identity |
| Night identity | HOLDS by byte-identity (teal oval carried) |
| Puddle rain-gate (#0 L02) | HOLDS (re-measured; f60 delta = turn occlusion) |
| Animated smoke + cloud puffs (#5 L01) | HOLDS by byte-identity |
| Ring + star (#3 L01) | HOLDS (re-measured, gated) |
| Speed lines (#3 L01) | HOLDS + strengthened (re-measured, hammer-centred) |
| Front-view lean | **EXERCISED, thin** (1 frame, f48 — see Animation) |
| F1 give_to tracking | **CLOSED** (transfer pixels verified in #18; dict path verified by instrumentation) |
| Subtitles / TTS cache / mix | HOLDS (byte-identical; 7/7 + 9/9 cache hits) |
| contact_audit / staging_duplication_audit | Same verdicts as R20 (job_dir/checksum + one MAD 7.78→10.01, same flagged pair 15–16); pre-existing, NOT regressions |

## New defects (R21)

- **None found.** New-defect sweep: the R20→R21 footprint is 4 shots; all four were
  measured and viewed (#3 effects frames f16–f62 incl. crops; #0 turn f44–f52 + f100;
  #16 + #21 full shots + side-by-side views). No staging move occludes background
  dressing, no character is half-cut or pushed into an odd position, no new artifact
  appears in any changed frame. The #21 f4/f5 key-position change is an improvement
  (D2 clearance), not a defect. The ember-persistence and dust-tail shortfalls are
  PARTIAL verifications of claimed traits, recorded under Effects — not new defects.

## R22 fix order

1. **Ember persistence:** airborne dots vanish by ~f34 (air-window diff exactly 0 at
   f35+); the claimed 24-frame secondary lifetime does not reach the frames. Slow the
   fall or lengthen the airborne life so dots persist through ~f44; re-measure with the
   air-window diff (must stay >0 through f44). Alternatively document the shorter window
   honestly and stop claiming 24 frames.
2. **Hanging-pot `keep_visible` flag** (builder-set; carried from R21 order #4).
3. **Elder resting stoop** (needs a sequencer-safe hook; carried).
4. **Teal oval identification** (Loop 02 #12 night sky; carried).
5. **#22-type face-size floor** for reaction shots (faces d=231 after pull-back; carried).
6. **Front-view depth:** a longer front-facing hold in the test script (a front-facing
   reaction shot) so the front-view lean gets more than 1 frame of evidence; front-view
   arm gestures (synthetic limbs now visible at #0 f48).
7. **Dust puff tail:** the 10-frame fan decays to baseline by f26 — strengthen the tail
   or shorten the claimed window to the measured ~4 strong frames.
8. **Polish (carried):** flue pipe/kettle readability, stockier read, squash beyond the
   strike, ECU lock size (lowest), weather systems, shackle-beat richness, across-strike
   burst variety (needs a second strike in the test script).
9. **Awaiting Mai (do not re-nag):** BGM decision, listening verdict (audition packs),
   fingers keep/remove.
