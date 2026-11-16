# Loop 01 — R18 Scorecard (independent tester)

**Job:** R18 `req_013ab41d5b88` (1490 flat frames, TECHNICAL_PASS /
CREATIVE_REVIEW_REQUIRED) vs R17 control `req_9c93585753df`.
**Drive draft (R18):** `1g4HvHC5q5qVUqsFfE3BPruGXJcoVfwXy`.
**Rubric (Mai, 2026-11-15):** ABSOLUTE resemblance to RicksClips
reference frames only — never progress vs the previous round. Every
score derives from the ABSENT trait list, evidenced on delivered
frames. Reference: `~/workspace/user/media_library/image/image.png`
+ `acceptance_loop/cinematic_upgrade/RICKSCLIPS_REFERENCE_DOSSIER.md`.
Deliberate differences NOT scored: 16:9 (reference is 9:16),
first-person per-character voices (Mai's prerequisite rule),
head ratio 0.34 locked, short-phrase subtitles at one font size.
Fingers weighted lightly (open decision). Pronunciation UNVERIFIED
(tester cannot listen).

## Scores

| Category | R18 | R17 | Gate |
|----------|-----|-----|------|
| Camera | 79 | 79 | 90 |
| Character | 84 | 84 | 90 |
| Animation | 84 | 84 | 90 |
| Environment | 82 | 81 | 90 |
| Effects | 78 | 78 | 90 |
| Subtitles | 84 | 84 | 90 |
| Audio | 74 | 74 | 90 |

**No category at 90. Gate not met.** The single +1 (Environment) is
the D12 kitchen closure: the stove is now in frame and the hanging
pots read as pots in Loop 02's kitchen shots, removing two items
from the Environment absent list. It is scored on the delivered
Loop 02 kitchen frames, which share the general environment system
with Loop 01. Character is unchanged: the corrected child stature
(Bé Nam 419→559) is a real absolute gain, offset in the same
category by the new R18-D1 head-crowding in Loop 02's close
framings (see the Loop 02 coverage). Animation is unchanged: the
cue-coverage gate removes visibly wrong motion (phantom stoop /
phantom reach) but adds no new reference trait — the absent list
(speech-locked nod, front-view lean, wider gestures, squash/stretch)
is identical. All other categories are byte- or measurement-
identical to R17 on their governing probes.

## Camera — 79

Present (delivered frames): static camera within every shot (wall
patch diff 0 across the rim-diff series, `probe_rimdiff.py` R18
wall_max 0); hard cuts between all 17 shots; per-shot viewpoint
change (MCU #0/#3, establishing #1/#5/#16, reaction #2/#6/#9/#13/
#14, tracking #7, OTS #8, medium #10–#12/#15, object insert #4);
anchored framing; the sun disc and sky reach the opening
establishing shot (#1 f38 identical to R17; #0 f57 sun disc 234px,
fill 0.99, centre (1439.5, 136.3) — 1px taller bbox than R17 from
the Bé Nam framing ripple, negligible).

Absent: true 3D parallax (environments are 2.5D billboards; camera
moves are crops, not real viewpoint travel); tracking travel in the
tracking shot (#7: characters walk toward a fixed camera; the frame
does not travel with them); ~5–6s shot pacing (17 shots over 62s,
mean 3.7s, shortest 1.0s #4); rack focus / depth-of-field shifts
within a shot (FG blur is static dressing).

Evidence: `probe1_sun.py` / `probe1b_sky_read.py` identical;
`probe_rimdiff.py` wall_max 0; viewed #0 f57, #1 f38, #7 f34, #3 f40.

## Character — 84

Present: big round head with thick near-black outline; oval eyes;
brows; small mouth; costume + accessory per character (Linh's red
scarf + bun, Ông Ba's grey hair, Bé Nam's orange hat); thin stick
limbs with rounded joints; distinct heights now at the CORRECTED
ratio — Bé Nam design 559 (was 419), scale_ratio 1.0 (the implicit
child 0.75 is retired); delivered Bé Nam disc 74→100px in #1 f38
and 136→181px in #7 f34, extent 515→596 and 561→710, while Linh
and Ông Ba are pixel-identical (`child_height.json`). Head ratio
0.34 for all three characters in the design record. Bé Nam reads as
a child beside the adults, not a toddler.

Absent: beard reads as a flat grey bib (Ông Ba, #7 f34 / #14 f40 —
unchanged); fingers are mitten blobs at close range (open decision
with Mai); no resting elder stoop; expression range is brows +
mouth + closed-eye variants only (no blush, sweat, surprise lines);
gaze is subtle at full-frame distance; R18-D1: in Loop 02's close
shared framings the taller child's head disc now overlaps the
elder's face edge (#17 ~42px, #19 ~35px — faces stay readable,
filed as a minor staging defect in the Loop 02 coverage).

Evidence: `child_height.json` (design + delivered discs/extents);
`identity.json` (design record); viewed #1 f38, #7 f34, #14 f40,
#8 f24.

## Animation — 84

Present: planted-foot walk/run with forward lean (torso-centroid
method: frac_forward 1.0 in all three Loop 02 locomotion shots;
shots #8/#3 byte-identical to R17, #19 proxy 62→104 with direction
unchanged — `lean2.json`); gait step structure (gaze/nod grid:
rim-diff 27/85 frozen pairs, median 130,693, wall_max 0 —
equivalent to R17's 28/85, 131,622, under the corrected
mouth-masked criterion — R15-D1 HOLDS); pose persistence (sit
holds across shots #12–#14, identical discs — `sit.json`); the
cue-coverage gate removes the phantom stoop at the head of Loop 02
shot #0 (R17 f0: hunched forward lean, arm reaching down; R18 f0:
upright walk; 65K differing px at f0–f7 decaying to walk-bob
noise) and the phantom reach in Loop 02 shot #15 (key now in the
hand, 41/41 frames — see Loop 02 coverage).

Absent: speech-locked nod (the nod is still a free-running
quantized sine, not phrase/syllable-driven); front-view lean (lean
reads only in profile/three-quarter); wider gestures (arm swings
stay close to the body); squash/stretch (no anticipation/overshoot
in jumps, strikes, or the handover); the handover prop still sits
at the meeting point from u=0 in free-form give shots (R18-F1,
carried).

Evidence: `lean2.json`, `walklean.json`, `probe_rimdiff.py`,
`sit.json`, `shot0_gate.json` + viewed #0 f0 R17 vs R18;
`d1_key.json` + `d1_key_followup.json`.

## Environment — 82

Present: four distinct TOD reads (cave–forge wall gap 1.232,
dusk–forge wall gap 1.897, identical to R17 — `probe2_tod.py`);
sun disc + sky + clouds in the opening shot; window-light pools
(identical to R17 — `probe2b_pools.py`); forest without skyline
(corr 0.166, identical); night lit windows + warm ground pools in
Loop 02 (viewed #11 f48, #14 f64); rounder night clouds (aspects
identical to R17); **kitchen now complete in Loop 02 #17**: the
stove (brick box + firebox) is in frame beside An (brick-colour
cluster 2px→114px, brick px 21→802 — `kitchen.json`), the three
hanging pots read as pots (handle arc + rim arc + highlight; pot
light px 0→448, unmistakable in the zoomed crop), the lamp stands
beside the table, table + stools + rug + window read. D12 CLOSED.

Absent: flue pipe not discernible in #17's framing (thin dark line
against the brown wall; the pipe probe is confounded by a vertical
wall edge present in both rounds) and the kettle is subtle at shot
distance — residuals, not defects; cast shadows from trees/
structures remain unverified as a system (the R18 shadow diff-map
is confounded by Bé Nam's height change; contact shadows under feet
read in all viewed frames); cloud puff structure is still
elliptical blobs at day (aspects ~2–8); interiors lack small
clutter (utensils, textiles, wall hangings beyond the pots).

Evidence: `probe2_tod.py`, `probe2b_pools.py`, `probe7_richness.py`
(identical), `kitchen.json`, `night_identity.json`; viewed Loop 02
#17 f27 + stove/pot zooms, #18 f40, #20 f30, #11 f48, #14 f64.

## Effects — 78

Present: spark burst on the hammer strike (pulse max 1747 @ f23,
ambient max 138, 41 distinct signatures — byte-identical to R17);
debris series byte-identical to R17 (`probe3_debris.py`); flame
flicker (min/max/std/distinct identical to R17 —
`probe8_flame.py`); ECU lock shackle beat reads across f0/f14/f27
(diagonal brass 0→1010→173, above-body 0→155→1206 —
`followup.json`); birds-eye top-down path (byte-identical to R17).

Absent: burst richness (one spark shape, one debris arc — no
secondary bursts, no layered flame, no smoke/dust); no impact
frames, speed lines, or squash on the strike; no weather effects
(rain/snow) in any delivered shot; the shackle beat is a single
arc swing, not a multi-stage mechanism read.

Evidence: `probe5b_holds2.py` (SPARKS identical), `probe3_debris.py`,
`probe8_flame.py` (measurements identical; the strip-assembly step
errored on a missing R16 strip cell — measurements unaffected),
`followup.json`, `birdseye.json`.

## Subtitles — 84

Present: 7 cues / 28 phrases, max 30 chars, min window 0.294s —
identical to R17 (`probe5b_holds2.py`, `identity.json`); one font
size; short-phrase splits; no overflow in any viewed frame; Loop 02
9 cues / 38 phrases, max 30 chars, identical.

Absent: karaoke/word-highlight timing (ruled out — short-phrase is
the standing rule, not scored); subtitle sits over the lower
third in tight inserts (#15/#16) where it can cover the subject's
hands (minor, unchanged); no speaker-colour distinction (deliberate
— one style, not scored).

Evidence: `identity.json`, `probe5b_holds2.py` SUBS line; viewed
frames across both loops.

## Audio — 74

Present: mix peak −1.5 dB / RMS −22.3 dB, tail −69.8 dB —
identical to R17 (`probe5b_holds2.py`); narration/dialogue/
ambience stems byte-identical to R17 in both loops; all 18 noise
specs seeded; 5/5 re-synthesized specs bit-identical twice,
distinct specs differ — R12-D2 HOLDS (`determinism.json`); voice
stems byte-identical; SFX placements unchanged (events/unsupported
IDs identical — `identity.json`).

Absent/notes: pronunciation UNVERIFIED (tester cannot listen —
listening verdict still awaited from Mai); no BGM stem (script BGM
NONE — decision awaited); footsteps stems differ from R17 in both
loops (L01 RMS −44.9→−44.1, first diff t=6.8s; L02 −45.3→−44.8) —
expected: footfall frames follow the corrected child heights and
the gated poses, peak unchanged; Loop 02 foley stem is now padded
to the full 88.25s (R17: 70.67s) with the prefix byte-identical and
the tail digital silence — benign, no audible change.

Evidence: `identity.json`, `determinism.json`, `probe5b_holds2.py`
MIX/VOICES lines; foley prefix check (byte-identical + zero tail).

## Holds summary (Loop 01 systems)

All R17-verified Loop 01 holds re-verified on R18 delivered frames:
sun disc, sky read, TOD separation, light pools, debris, flame,
sparks, richness, gaze steps (corrected criterion), shield read,
insert face exclusion (INTRUSION max 0), MP4 validity. No Loop 01
regression. The only Loop 01 frame changes are the Bé Nam height
ripple (framing shifts of a few px) and the gate's pose corrections.

## New defects (this round)

- **R18-D1 (minor):** taller child crowds the elder's head disc in
  Loop 02 close shared framings (#17, #19). See Loop 02 coverage.
  No other new defect found in either loop.

## Fix order for R19 (tester recommendation)

1. R18-D1 staging separation (#17/#19).
2. Animation gaps: speech-locked nod, front-view lean, wider
   gestures, squash/stretch.
3. Effects richness: bursts, layered flame, smoke/dust.
4. Polish: cloud puff structure, stockier read, optional elder
   stoop, ECU lock size, flue pipe/kettle readability in #17;
   R18-F1 give_to hand-tracking (carried follow-up).
5. Awaiting Mai: BGM, listening verdict, fingers.

## Probes

All under `round2/tester/r18_probes/`: `probe_identity.py`,
`probe_determinism.py`, `probe_child_height.py`, `probe_kitchen.py`,
`probe_d1_key.py`, `probe_shot0_gate.py`, `probe_staging.py`,
`probe_night_identity.py`, `probe_walklean.py`, `probe_lean2.py`,
`probe_ecu.py`, `probe_birdseye.py`, `probe_sit.py`,
`probe_defects.py`, `probe_followup.py`, `probe_lo2_r17.py`,
`probe1_sun.py`, `probe1b_sky_read.py`, `probe2_tod.py`,
`probe2b_pools.py`, `probe3_debris.py`, `probe4c_arcs.py`,
`probe5b_holds2.py`, `probe6_shadows.py`, `probe7_richness.py`,
`probe8_flame.py`, `probe_rimdiff.py`. JSON outputs beside them.
Known probe faults this round (measurements unaffected unless
noted): `probe_shot0_gate.py` first ran with a hardcoded 125-frame
count (shot #0 has 122) — fixed to glob the frame list and re-run;
`probe8_flame.py` strip assembly errored on a missing R16 strip
cell after the measurements printed; `probe_rimdiff.py` crashed on
the R17 control's wall patch (zero-size array) after the R18
measurement completed — the R17 control numbers are taken from the
R17 scorecard (28/85, median 131,622).
