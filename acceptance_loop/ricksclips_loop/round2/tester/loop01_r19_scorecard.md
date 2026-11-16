# Loop 01 — R19 Scorecard (independent tester)

**Job:** R19 `req_020fca22ae34` (1426 flat frames, 15 shots,
TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED) vs R18 control
`req_013ab41d5b88` (1490 frames, 17 shots). **Drive draft
(R19):** `1CnxhXsonQ62AZoSHg7QWyg1Xq-KFidt7`.
**Method:** delivered frames only, strict ABSOLUTE resemblance
to the RicksClips reference (never progress vs the previous
round). Every category lists reference traits PRESENT vs
ABSENT; the score derives from the ABSENT list.

**Timeline re-flow (do not penalise):** R19 Loop 01 re-split
into 15 shots (R18: 17) because TTS voice durations vary
run-to-run and the audio-driven timeline re-split the shots
(scripts identical, script_hash `1fe762f0…`, same 7 subtitle
lines). Holds below are compared by SCENE + SHOT TYPE +
content, never by shot index alone. No defect introduced by
the re-flow itself was found: every post-voice beat is
present, subtitles align to voice spans, and no shot lost
content. Voice-duration pinning/caching is an R20 candidate
(see Fix order).

## Scores

| Category   | R18 | R19 | Gate |
|------------|-----|-----|------|
| Camera     | 79  | 79  | ≥90  |
| Character  | 84  | 84  | ≥90  |
| Animation  | 84  | 86  | ≥90  |
| Environment| 82  | 81  | ≥90  |
| Effects    | 78  | 78  | ≥90  |
| Subtitles  | 84  | 84  | ≥90  |
| Audio      | 74  | 74  | ≥90  |

**NO category at 90.** Animation +2 (speech-locked nod,
wider walk swing, strike squash all verified on delivered
frames). Environment −1 (R19-D1: the kitchen lamp is occluded
in Loop 02 #17 by the new staging — see the Loop 02 coverage
doc; the lamp element that earned D12's +1 in R18 is lost in
that shot). All other scores unchanged: the R19 changes do
not touch camera, character design, effects, subtitles, or
audio systems.

## Camera — 79

Present: fixed camera within every shot (wall MAD/diff 0.0 in
the rim-diff control, `rimdiff_r19.json` wall_max 0 both
rounds); angle change BY CUT across 15 shots (MCU, establishing,
reaction, tracking, OTS, medium, object insert, end card);
varied shot scales incl. the #7 OTS foreground shield and the
#4 object insert; FG framing elements (cave pillar in #7, tree
branches in #1); the #6 tracking shot follows the walker with
all three figures held in frame.

Absent: no true 3D parallax (backgrounds are flat planes; the
tracking shot pans a flat backdrop); no tracking travel with
foreground/background differential; pacing still ~3–6s per
shot vs the reference's tighter ~5–6s rhythm in places (the
6.06s OTS #7 is the longest); no rack focus or depth-of-field
shift within a shot. No camera regression this round; the #19
Loop 02 crop re-centring is staging, not camera.

Evidence: viewed all 15 shots (contact sheet
`r19_probes/contact_L01_R19.png`); wall-static control in the
rim-diff probe; diffmap (`r19_probes/diffmap.json`) shows Loop
01 #0 byte-identical to R18 and #4 identical except f0–f1
(benign debris-phase difference from the re-flow's changed
start time).

## Character — 84

Present: round heads at the locked 0.34 ratio, thick even
outline, simple oval eyes, small mouth, clean thin limbs with
rounded joints, ground shadows under feet; distinct identities
hold across shots (Linh's bun + scarf + red top, Ông Ba's grey
hair + beard bib, Bé Nam's orange hat + green top); child
stature holds (Bé Nam design 559/scale 1.0, delivered extent
710px in the tracking shot both rounds, `child_height.json`);
faces fully readable in all shared framings; 8 expression
states via brows + mouth + closed-eye; gaze moves (subtle at
full-frame distance).

Absent: Ông Ba's beard still reads as a flat grey bib, not
modelled facial hair; mitten-blob fingers (open decision with
Mai — weighted lightly); no resting elder stoop (Ông Ba stands
as upright as Linh); expression range is brows + mouth +
closed-eye only (no cheek/squint/nose articulation); gaze
still subtle at full-frame distance; no per-character walk
identity beyond the shared gait (the wider swing applies to
all walkers equally). R18-D1 (head crowding) is CLOSED — see
the Loop 02 coverage doc — but it was a staging defect, not a
character-design trait, so it does not move this score.

Evidence: viewed #0/#1/#2/#3/#6/#7/#9/#11/#12 at full res;
child-height probe; D1 overlap probe (Loop 02).

## Animation — 86

Present (R19 closures, all verified on delivered frames):

- **Speech-locked nod — VERIFIED** (claim 3). Loop 01 #11
  (Bé Nam speaks; beat = frames 121–129, voice ends 5.04s of
  5.39s). Two independent instruments agree. Disc centre-X
  track (`nod.json`): R19 voice-span range 13.7px (55 distinct
  values, max step 3.3px) → beat range 0.6px (3 distinct
  values, max step 0.5px). R18 control: voice 13.8px → beat
  3.8px with a 3.5px mid-beat step (exceeds the sway-only
  maximum 1.9px — the nod). Rim-strip diffs (`nod_rimstrip.json`,
  immune to blinks/gaze/mouth): R19 beat all 7 pairs EXACTLY 0;
  R18 beat 6/7 frozen + one 491,848 pair (a full nod step).
  Breathing bob continues in the beat (cy range 0.6px both
  rounds — the figure stays alive). The nod now stops when the
  voice stops.
- **Wider walk swing — VERIFIED** (claim 5). Loop 01 tracking
  (#6 R19 vs #7 R18), background-subtracted shoulder-annulus
  hand reach (`swing2.json`): the walker's hand envelope
  widened from 45px (0.08H, one-sided, never crossing the
  shoulder axis) to 163px (0.30H, hands reaching −114px behind
  and +56px ahead of the shoulder, crossing the axis both
  ways). The series oscillate smoothly (no pops). Viewed
  strips (`swing_Linh_R18.png` / `swing_Linh_R19.png`) and
  f33 both rounds: the swing reads as a natural alternating
  walk swing, not flailing; no arm rises above shoulder
  height. Bystanders stay still (middle figure: zero changed
  ink; right figure: 2–4px bob shimmer). ATLAS's render-path
  measurement (0.11H→0.20H single-hand) is consistent in
  direction and magnitude; the instruments differ (single-hand
  J travel vs two-hand delivered envelope), so the numbers are
  not directly comparable.
- **Strike squash — VERIFIED** (claim 6). Loop 01 #3, Linh's
  head-disc cy series f0–f40, R19 minus R18 on the identical
  crop (`squash.json`): baseline +2.5px staging offset;
  anticipation stretch −16 to −20px (f14–17); squash dip
  peaking +50.6px deviation at f21 (3 frames after contact at
  f18); overshoot stretch −21 to −23px (f26–30); settle after
  f30. Head diameter constant 247–248.5px both rounds (rigid
  circle preserved). No pops (max step 26px on the dive ramp).
  Viewed R19 f21 vs R18 f21 (impact compression reads
  clearly) and R19 f28 (overshoot natural, not grotesque).
  Feet planted (viewed frames; the probe's `foot_y` column is
  INVALID — floor clutter pins it at 1079 — and does not
  govern).
- Step-structure head motion holds (R15-D1): rim-diff
  (`rimdiff_r19.json`) shows the same burst/dwell shape as
  R18 (29/75 pairs >500K, 41/75 <100K; R18: 36/85, 42/85),
  wall 0. The median fell (130,693 → 38,570) because the
  re-flow gave #12 a different, calmer narration line than
  R18 #14 — a content effect, not a mechanism change.
- Sit persistence, walk-lean direction, and the legacy walk
  all hold (see Holds; Loop 02 doc for the sit numbers).

Absent: **front-view lean — NOT VERIFIED on delivered frames**
(claim 4). The fix corrects a 1–2-frame turn-anticipation
window, and no delivered frame in either loop exercises it:
the per-shot diffmap shows every differing Loop 02 frame
cluster is explained by the nod gate (attack/release/beat),
the arm swing (#8, #11), or staging (#17, #19); the only
isolated single-frame diff (#12 f22, 1288px) is a right-edge
shimmer (x1844–1919), not a torso recentring; Loop 02 #3
(run) is byte-identical between rounds. The mechanism is
correct in isolation (unit tests), but the delivered content
never turns, so the tester cannot verify it. It stays on the
absent list as UNEXERCISED, not as a visible defect. The
latent front-view synthetic-limbs gap (arm gestures do not
animate in front view) is likewise unexercised by the
delivered content.
Squash/stretch exists ONLY for the strike (one consumer) —
no squash on landings, turns, or emotes. R18-F1 carried: in
free-form give shots the prop sits at the meeting point from
u=0 instead of following the giver's hand until transfer.
Wider gestures beyond walks are unchanged (waves, reaches,
and the handover use the same amplitudes as R18). No
secondary motion (scarf/hair follow-through beyond the
existing scarf sway), no anticipation/overshoot outside the
strike envelope.

## Environment — 81

Present: TOD palette separation persists and is large
(measured R19: village sky R/B 0.752/lum 184.5, dusk wall
3.374/80.4, cave wall 2.525/47.7, forge wall 1.477/50.7 —
forge boxes byte-identical to R18); village/mountains/houses/
trees/fields in #0–#2; forge interior with brick walls, tool
rack, anvil, crates in #3/#5; cave with torch and stone
platform in #6/#7; dusk room with rug, window, stools in
#9–#13; light pools and window glass hold; the kitchen
(stove, hanging kettle, window, bench, rug, stools) still
reads in Loop 02 #17.

Absent: flue pipe still indiscernible as a pipe (plain dark
column, #3 f30); kettle subtle; day clouds still elliptical
blobs with a grey bar (#1 f40); interiors lack small clutter
(no utensils, food, textiles beyond the rug/stools); cast
shadows unverified as a system (ground shadows present under
feet, but no cast shadows from furniture/props); **R19-D1:
the kitchen lamp is occluded in Loop 02 #17** (see New
defects) — the lamp element verified in R18 is hidden behind
Bà Tư for all 55 frames of that shot, which reverses part of
D12's R18 closure and costs this category 1 point.

Evidence: TOD boxes (forge identical R18=R19; within-R19
gaps above); viewed #1 f40, #3 f30, #7 f70, #9 f50, Loop 02
#17 f0/f27.

## Effects — 78

Present: flame on the forge (layered orange/yellow, #3 f30);
spark streaks rising from the anvil at the strike; debris dots
around the anvil; glow on the workpiece in the #4 insert;
torch flame in the cave (#7); the ECU shackle beat in Loop 02
#21 (byte-identical to R18); light pools hold.

Absent (unchanged — effects richness was deferred to R20):
one spark shape and one debris arc (no variety across
strikes); no secondary bursts, no layered flame/smoke/dust
systems; no impact frames, speed lines, or squash-on-strike
effect language (the squash is animation, not an effect);
no weather (rain/wind/leaves); the shackle beat is a
single-arc event. The strike reads better this round because
of the figure squash, but the EFFECTS vocabulary is identical
to R18.

Evidence: viewed #3 f13/f21/f28/f30, #4 f12, Loop 02 #21
(byte-identical), #15/#16 (byte-identical).

## Subtitles — 84

Present: Vietnamese short-phrase subtitles at one font size
(64px), phrase windows aligned to voice spans (7 lines Loop
01, 9 lines Loop 02, same counts as R18); no overflow in any
viewed frame; subtitles disappear during post-voice beats
(#11 beat frames have no subtitle — consistent with the
stopped nod); clean single-line rendering with outline in all
viewed frames (#1, #2, #5, #7, #8, #10–#13 Loop 01; all
voiced Loop 02 shots).

Absent: subtitle covers hands in tight inserts (minor,
carried — the tightest framings with subtitles still place
text over the lower figure zone); no speaker-colour or
position cue distinguishing narration from dialogue (the
format is deliberately uniform per the ruled short-phrase
style — not scored as a defect, noted only).

Evidence: `subtitles.json` both jobs (phrase windows,
font_px 64); viewed subtitle frames across both loops.

## Audio — 74

Present: separate stems (ambience, dialogue, foley,
footsteps, narration, mix + pre-foley mixes) with identical
structure both rounds (17 files each job); deterministic
synth SFX (metal_strike, stone_crack, footstep variants
byte-identical sizes R18=R19); SFX placement follows the
action events (4 audio_plan events each job); Loop 02 audio
is BYTE-IDENTICAL to R18 (all 17 files, same sizes — the
timeline was identical); Loop 01 audio re-timed with the
re-flow (expected — shorter total, 59.42s vs 62.08s); MP4s
verified 1920×1080/24fps/h264+AAC, audio duration matches
video (59.42s / 88.25s).

Absent: **no BGM stem** (script BGM NONE; decision awaited
from Mai); **pronunciation UNVERIFIED** — the tester cannot
listen; sync/levels/SFX placement only. No other audio
change this round.

## Holds summary (Loop 01 systems)

| Hold | Verdict |
|---|---|
| Sun disc + sky (#1) | HOLD — sun + blue sky + clouds present, viewed f40 |
| TOD separation | HOLD — forge boxes identical R18=R19; within-R19 gaps large |
| Light pools / window glass | HOLD — viewed #9/#7; no background code changed |
| Flame / debris / sparks (#3) | HOLD — viewed f30; all present |
| Shield OTS (#7) | HOLD — shield does not cover Linh, viewed f70 |
| Object insert face exclusion (#4) | HOLD — no faces; f0–f1 diff is a benign debris-phase effect of the re-flow |
| R15-D1 step structure (#12) | HOLD — burst/dwell shape preserved, wall 0 |
| Walk lean / legacy walk | HOLD — Loop 02 #3 byte-identical; Loop 01 tracking lean unchanged |
| Child stature (Bé Nam 559) | HOLD — design + delivered extents identical |
| Subtitle format / audio stems | HOLD — same counts, same structure; Loop 02 audio byte-identical |
| R12-D2 determinism | HOLD — unchanged code paths render byte-identically across rounds (Loop 01 #0, Loop 02 8 shots, Loop 02 audio); the Loop 01 re-flow is TTS nondeterminism, not renderer nondeterminism |

## New defects (this round)

- **R19-D1 (regression, moderate):** kitchen lamp occluded in
  Loop 02 #17. The R19 swept head separation moved Bà Tư
  left (cx 1041→867), onto the lamp's position; the standing
  lamp (shade + stand, verified present in R18) is hidden
  behind her disc/body for all 55 frames. The lamp survives
  in #19 (visible at the lamp stand), and the stove + hanging
  kettle in #17 are unchanged — but D12's "#17 lamp beside the
  table" verification is lost. Full evidence in the Loop 02
  coverage doc.
- **R19-D2 (minor):** key fully hidden behind the bag at the
  walk-swing extreme in Loop 02 #11. Brass near An's hand:
  f48 0px (R18: 343px), f60 131px (R18: 371px); visible at
  other swing phases (f10–f30, f70–f90). The wider swing
  moves the hand/key behind the bag at some phases — a
  worsening of a pre-existing partial occlusion (R18's key
  area already varied 343–570px by phase).
- Observation (NOT a defect): Loop 02 #12 f22 shows a
  single-frame 1288px shimmer at the far right edge
  (x1844–1919, y313–345). Unexplained, benign, no content
  effect.

## Fix order for R20 (tester recommendation)

1. **R19-D1 lamp occlusion** — the staging separation must
   not occlude verified background elements. General fix
   (staging/background-awareness), not a per-shot patch.
2. **R19-D2 key/bag occlusion** — held props must stay
   visible at swing extremes (draw order or outward offset).
3. **Effects richness** (deferred from R19): secondary
   bursts, layered flame/smoke/dust, impact frames/speed
   lines on the strike, weather, shackle-beat richness.
4. **Polish:** cloud puffs, stockier read, elder stoop, ECU
   lock size, flue pipe/kettle readability, R18-F1 (give_to
   prop follow), squash consumers beyond the strike
   (landings/turns/emotes), and a delivered shot that
   exercises a turn so the front-view lean can actually be
   verified (plus the latent front-view synthetic-limbs gap).
5. **Voice-duration pinning/caching** — TTS durations vary
   run-to-run and re-flow the timeline (Loop 01: 17→15
   shots). Pin or cache voice durations so timelines are
   stable across rounds.
6. **Awaiting Mai:** BGM decision, listening verdict on
   pronunciation, fingers keep/remove.

## Probes

All under `acceptance_loop/ricksclips_loop/round2/tester/r19_probes/`:
`probe_diffmap.py` + `diffmap.json` (per-shot R19-vs-R18 frame
diffs, all shots); `probe_nod.py` + `nod.json`,
`probe_nod_rimstrip.py` + `nod_rimstrip.json` (claim 3 —
govern); `probe_swing2.py` + `swing2.json` (claim 5 —
governs); `probe_squash.py` + `squash.json` (claim 6);
`probe_rimdiff_r19.py` + `rimdiff_r19.json` (R15-D1);
`probe_sit_r19.py` + `sit.json`; `probe_child_height_r19.py` +
`child_height.json`; `probe_staging_r19.py` + `staging.json`;
`probe_d1_overlap.py` + `d1_overlap.json` (Loop 02 claims
1–2); strips `swing_Linh_R18/R19.png`,
`frontlean_L01track_R18/R19.png`,
`frontlean_L02s3_R18/R19.png`; contact sheets
`contact_L01_R19.png`, `contact_L02_R19.png`.

**Probe faults, named plainly:** `probe_swing.py` /
`swing.json` (v1) is BROKEN and does NOT govern — its arm
band sat on the upper arms near the shoulder pivot and its
ink threshold caught environment outlines (read ~0.003H in
both rounds). `probe_swing2.py` v1 let the annulus reach into
the head disc (head-outline pollution); the fixed
below-shoulder version governs. `probe_nod_rimdiff.py` /
`nod_rimdiff.json` is blink-confounded in the beat window
(a blink pair reads ~1.41M) and does NOT govern; the cx track
+ rim strips govern. `probe_squash.py`'s `foot_y` column is
INVALID (floor clutter pins it at 1079); feet-planted rests
on the viewed frames.
