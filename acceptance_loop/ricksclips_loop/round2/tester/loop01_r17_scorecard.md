# Loop 01 — R17 Scorecard (independent tester)

**Job:** R17 `req_9c93585753df` (1490 flat frames, TECHNICAL_PASS /
CREATIVE_REVIEW_REQUIRED) vs R16 control `req_91d34c59d0c3`.
**Drive draft (R17):** `1r0NMBe_JcLgXwQeAA-AGziaGk6EstiDh`.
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

| Category | R17 | R16 | Gate |
|----------|-----|-----|------|
| Camera | 79 | 79 | 90 |
| Character | 84 | 84 | 90 |
| Animation | 84 | 82 | 90 |
| Environment | 81 | 81 | 90 |
| Effects | 78 | 78 | 90 |
| Subtitles | 84 | 84 | 90 |
| Audio | 74 | 72 | 90 |

**No category at 90. Gate not met.** The two +2 moves are NOT new
rendering: Animation's rise is the R15-D1 measurement correction
(the dwell floor was the speaking mouth — the step structure is now
properly evidenced); Audio's rise is the closed R12-D2 determinism
defect. Both are stated as such below. Loop 02 systems do not move
Loop 01 scores until they appear in Loop 01's frames.

## Camera — 79

Present (delivered frames): static camera within every shot (wall
patch diff 0 across the rim-diff series, `rimdiff.json`); hard cuts
between all 17 shots; per-shot viewpoint change (MCU #0/#3,
establishing #1/#5/#16, reaction #2/#6/#9/#13/#14, tracking #7, OTS
#8, medium #10–#12/#15, object insert #4); anchored framing; the
sun disc and sky reach the opening establishing shot (#1 f38,
probe1/probe1b identical to R16).

Absent: true 3D parallax (environments are 2.5D billboards; camera
moves are crops, not real viewpoint travel); tracking travel in the
tracking shot (#7: characters walk toward a fixed camera; the frame
does not travel with them); ~5–6s shot pacing (17 shots over 62s,
mean 3.7s, shortest 1.0s #4); rack focus / depth-of-field shifts
within a shot (FG blur is static dressing).

Evidence: `holds_r17.log` (probe1_sun, probe1b_sky_read identical);
`rimdiff.json` wall_max 0 both rounds; viewed #1 f38, #7 f34, #3 f40.

## Character — 84

Present: big round head with thick near-black outline; oval eyes;
brows; small mouth; costume + accessory per character (Linh's red
scarf + bun, Ông Ba's grey hair, Bé Nam's orange hat); thin stick
limbs with rounded joints; small oval feet + ground shadow; three
distinct statures — Bé Nam now clearly smaller (design 419 vs Linh
755 / Ông Ba 727; visible in #1 f38, #7 f34, #14 overlay).

Absent: articulated fingers (hands are mitten/finger hints; weighted
lightly — open decision with Mai); Ông Ba's beard reads as a flat
grey bib, not hair (closeup #3 f40); costumes are flat colour slabs
with no folds, seams, or texture; no in-shot blinks (eyes hold one
state within a shot).

Evidence: viewed #1 f38, #3 f40, #7 f34; design heights from
`character_design.json` via `night_identity.json` (Loop 02 job) and
the R17 Loop 01 design record (Linh 755 / Ông Ba 727 / Bé Nam 419,
head ratio 0.34 everywhere).

## Animation — 84

Present: stepped head holds with genuine freeze — under the CORRECTED
rim-diff mask (feature box extended to fully cover the mouth,
`probe_rimdiff.py`), R17 #14: 28/85 pairs frozen, 42/85 under 100K,
median 131,622, wall_max 0, textbook dwell/jump alternation in the
series and the f30–41 strip (head clusters hold, mouth animates).
The R16 numbers reproduce exactly under the old mask (1/85 frozen,
median 280,437), so the harness is calibrated and the R15-D1 dwell
floor is confirmed to have been the speaking mouth — correct
behaviour, not a defect. Walk readability (#7 f34: alternating legs,
grounded feet); hammer-strike beat with spark pulse (#3 f40);
mouth moves while speaking.

Absent: speech-locked nod (head steps run on a fixed gaze grid, not
locked to speech beats); front-view lean (the #7 toward-camera walk
reads upright — lean only reads in profile); narrow gestures (arm
movements are small; the #3 strike is the widest gesture in the
draft); no squash/stretch or anticipation anywhere.

Evidence: `rimdiff.json` + CSVs + overlays/strips in `r17_probes/`;
viewed #7 f34, #3 f40. Score note: the animation itself is
unchanged from R16 — the +2 reflects the corrected evidence
(step structure confirmed real, dwell-floor question closed), not
new motion.

## Environment — 81

Present: three depth layers (FG blur / MG characters / BG
architecture) in every viewed shot; time-of-day palettes with the
same measured gaps as R16 (cave–forge wall gap 1.232, dusk–forge
1.897, `s_tod.json`); warm light pools (`s_pools.json`, within 0.9
of R16); sun disc identical (`s_sun.json`); enclosed archetypes
(village / forge / cave / house); ridge richness identical
(43 peaks, std 17.0, `s_richness.json`).

Absent: photographic detail density (walls are flat colour blocks
with sparse dressing; the forge brick wall in #3 is the densest
surface and still reads flat); atmospheric haze between layers
(the BG sits at full contrast behind the characters); consistent
FG blur (present at frame edges in #1/#7, absent in interiors).

Evidence: `holds_r17.log`, `s_tod.json`, `s_pools.json`,
`s_richness.json`, `s_sun.json`, `s_sky_read.json`; viewed #1 f38,
#3 f40, #7 f34. Unchanged from R16 — the R17 environment fixes
(clouds, windows, kitchen, forest) are Loop 02 shots and do not
appear in Loop 01's frames.

## Effects — 78

Present: spark pulse at the strike (#3 f40, debris counts within
34px of R16, `s_debris.json`); flame flicker identical to R16
(min 5919 / max 9721 / 83 distinct signatures, `s_flame.json`);
warm glow at the forge fire; contact shadows under all characters
(`s_shadows.json` scan sane).

Absent: rich burst counts (the strike throws a handful of sparks,
not a burst); layered flame (single flat warm shape, no inner/outer
tongues); smoke, dust, or motion smear anywhere; water/rain effects
(absent — no shot calls for them, but the reference's effect
vocabulary is wider).

Evidence: `holds_r17.log` (probe3_debris, probe8_flame,
probe6_shadows); viewed #3 f40. Unchanged from R16.

## Subtitles — 84

Present: 7 cues / 28 phrases, max 30 chars, min window 0.294s —
bit-identical to R16 (`s_holds2.json`, `identity.json`); sync with
the voice stems; readable white-on-black-outline 64px type in every
viewed frame; no overflow; no cut-off final line.

Absent: speaker distinction (no colour/name/position cue when the
speaker changes); emphasis styling (no bold/colour on key words);
size adaptation (one size for whispers and shouts alike).

Evidence: `s_holds2.json`, `identity.json`; viewed #1 f38, #7 f34,
#14 overlay. Unchanged from R16.

## Audio — 74

Present: voice stems bit-identical to R16 (`identity.json`);
dialogue/narration sync; mix levels identical (peak −1.5 dB,
RMS −22.3 dB, `s_holds2.json`); SFX present (stone crack, hammer);
**determinism CLOSED** — all 18 anoisesrc inputs carry an explicit
seed and five specs (`stone_crack`, `street_bed`, `room_tone`,
`wind_bed`, `soft_rustle`) synthesise bit-identical twice via
`_synth_segment`, distinct specs stay distinct
(`determinism.json`, `probe_determinism.py`).

Absent: BGM (script BGM is NONE; decision still with Mai);
pronunciation/naturalness UNVERIFIED — the tester cannot listen,
so no claim is made about how the Vietnamese voices sound; the
VM stand-in TTS is not VieNeu (noted in `s_holds2.json`).

Evidence: `identity.json`, `s_holds2.json`, `determinism.json`.
Score note: the heard audio is the same as R16 — the +2 is the
closed determinism defect only.

## Regressions in Loop 01

None found. All holds reproduce (sun, sky, TOD, pools, richness,
flame, debris, shadows, subtitles, mix — `holds_r17.log`). The
stature change (Bé Nam 587→419) shifted some framing slightly
(head centre (428,446)→(460,478) in #14) with no adverse read.

## Probe index

`r17_probes/`: `probe_rimdiff.py` + `rimdiff.json` (corrected mask,
R15-D1); `probe_identity.py` + `identity.json`; `probe1_sun`,
`probe1b_sky_read`, `probe2_tod`, `probe2b_pools`, `probe3_debris`,
`probe5b_holds2`, `probe6_shadows`, `probe7_richness`,
`probe8_flame`, `probe4c_arcs` → `holds_r17.log` + `s_*.json`;
`probe_determinism.py` + `determinism.json` (R12-D2).
