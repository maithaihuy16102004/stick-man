# Loop 01 — R25 Scorecard (STRICT rubric: absolute resemblance to RicksClips reference frames only)

**Renders scored.** R25: Loop 01 `req_9022781f3e99` (1426 frames, 15 shots,
1920×1080 24fps, 59.43s); Loop 02 `req_e6108a8a5c70` (2312 frames, 29 shots,
96.34s). Controls: R24 Loop 01 `req_81a9776af221` (1426 frames, identical
timeline — shot/frame comparisons exact); R24 Loop 02 `req_7a5ef702f385`
(2312 frames, 29 shots, identical shot map and frame counts — global
frame numbers align exactly). Drive drafts: Loop 01 file
`1CBOYAJ5skyZoDNCHSE8PeQ6Yfa5yGxKD`, Loop 02 file
`1tqABzUVz8xyuU2nN5oZ_wN1fjZrqiG_0` (folder
`1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu`).

**Method.** Same reference set and evidence format as the R21–R24
scorecards. Every claim below was measured on DELIVERED FRAMES (probes in
`r25_probes/`, raw measurements in `r25_probe_results.json` /
`diffmap_r25.json` / `disc_scans_r25.json` / `wave_r25.json` /
`audio_r25.json` / `brim_sweep_r25.json`, stills in `r25_probes/stills/`);
code readings are not evidence. Audio = sync/levels/structure only —
pronunciation is UNVERIFIED (the tester cannot listen). A claim not
verifiable on delivered frames is NOT VERIFIED, with the reason stated.
Reference traits are those named in the R21 scorecard and the FB reference
study; there are no literal RicksClips frame grabs in the workspace.

**Diffmaps (whole-loop, every frame, R24→R25).** Loop 01: **1426/1426 flat
frames byte-identical, all 15 shot dirs 0 differing** — the R25 Loop 01
video is pixel-identical to R24; every Loop 01 visual hold below rests on
this identity, and the Loop 01 audio is sample-identical too (see Audio).
Loop 02: 2067/2312 flat frames identical; the 245 differing frames are
EXACTLY #19 (41, f0044–f0084) + #23 (117, all) + #27 (87, f0054–f0140) —
the two R25 fixes and nothing else (see Loop 02 coverage). All other 26
shot dirs 0 differing. The footprint is fully accounted for.

**Standard gates:** both MP4s 1920×1080, 24/1 fps, video+audio streams
(ffprobe-verified). No black bars. No cut-off final line (end cards present;
Loop 02 #28 byte-identical to R24). Subtitles: Loop 01 7 cues / 28 phrases,
Loop 02 10 cues / 42 phrases, max phrase 30 chars, font 64px
(subtitles.json byte-identical R24→R25 in both loops). Audio present in
both mixes (sample-identical to R24).

## Scores

| Category   | R24 | R25 | Gate |
|------------|-----|-----|------|
| Camera     | 82  | 82  | 90   |
| Character  | 87  | 87  | 90   |
| Animation  | 88  | 89  | 90   |
| Environment| 83  | 83  | 90   |
| Effects    | 85  | 85  | 90   |
| Subtitles  | 84  | 84  | 90   |
| Audio      | 76  | 76  | 90   |

**No category at 90.** Animation +1: the wave recovery is verified in
delivered frames in TWO shots (SC06_SH03 and SC05_SH02) — the arm lowers
smoothly after the window and settles at rest, closing the R24-D2 named
absent item. Camera unchanged: the #23 solo is fixed (partner preserved)
but the delivered reaction face is now 148px — the smallest of the three
rounds and further than ever from the 320px floor — and a new minor
hand-clip appears at the #23 frame edge. Everything else: no frame
evidence moves it (Loop 01 byte-identical; Loop 02 changes are framing
and gesture-release only).

## Camera — 82 (R24: 82, unchanged)

PRESENT (reference traits, with frame evidence):
- Fixed camera within shots, angle change by cut: all shots hold a frozen
  crop (Loop 01 byte-identical; Loop 02 changed shots show no within-shot
  camera drift — #19/#27 diffs are arm motion only, #23 is a static
  reframe).
- Diverse shot scales: unchanged set; ECU #21 byte-identical (tightness
  holds, face ~63.4K px); CHARACTER_VIEW front shot #27 unchanged in
  framing (only the arm motion differs).
- **R24-D1 FIXED — partner preserved in #23 — VERIFIED** (all-frame disc
  scan, `disc_scans_r25.json`, stills `l02_s23_r25_f0000/f0058/f0116.png`):
  **3 discs on ALL 117 frames, ZERO edge-touching discs** — An (~150px,
  leftmost x0 min 78), Bà Tư (~134px), Bé Tí (~148px). The R24 solo is
  gone; the shot is a coherent group reaction (chest + padlock visible,
  subtitle clears all heads by 315px). The R22-D1 guard shot #26 HOLDS
  (3 discs, all 73 frames, 0 edge touches).
- **Brim-clip fix HOLDS** (edge sweep, every 12th frame, both loops,
  `brim_sweep_r25.json`): hit sets and counts EXACTLY identical to R24
  (L01: 23 hits, L02: 87 hits, all static scenery tones, zero
  differences) — no hat pixels touch any edge in any sampled frame, and
  the changed shots (#19/#23/#27) report zero hits.

ABSENT:
- **The 320px face floor is NOT reached — and the delivered face is now
  the smallest of the three rounds.** Bé Tí in #23: **148px** median
  (range 146–148), vs R24's 234px solo and R23's 218px two-shot. The
  partner-preserving first fit is a WIDE group shot: all three faces
  read 134–152px. The floor miss now dominates this shot — it reads as a
  group wide, not a reaction close-up. The `_standing_box`
  drawn-geometry rework remains the prerequisite for any finer rung;
  without it the floor cannot be reached while keeping the partner.
- **R25-D1 (LOW, new): An's raised hand clips the left frame edge** in
  #23 (84/117 frames; dark pixels at x<3, y279–297; viewed zoom
  `l02_s23_r25_f116_handzoom.png` — fingertips cut at x=0). Heads and
  hats are unaffected; the hand still reads as raised, but the fingers
  are visibly truncated. A framing-margin miss for gesture extremities.
- Birds-eye subject too small (Loop 02 #6, byte-identical): unchanged.

Score reasoning: no movement. Closing the R24 solo regression (+1 worth)
is offset by the face-size cost of the fix itself (148px, the smallest
delivered reaction face yet — the floor gap widened) plus the new minor
hand-clip in the same shot. The shot is coherent and the partner rule
was explicitly ordered, so this is not scored as a regression — but it
is not net progress toward the reference's large readable reaction
faces either.

## Character — 87 (R24: 87, unchanged)

PRESENT:
- PREMIUM_STICKMAN read holds — Loop 01 byte-identical; Loop 02 changed
  shots keep the same head/body geometry (the #23 reframe shows the same
  three characters at a wider scale; #19/#27 changes are arm poses only).
- Elder stoop HOLDS (Loop 02 #17–#20: #20 byte-identical; #19 differs
  only in Bà Tư's arm/key after f43 — the stoop posture is unchanged).
- Stocky bulk HOLDS (#13/#14 byte-identical); front-view stocky body
  HOLDS (#27 framing identical; Chú Sáu's bulk + hat + beard read in
  front view on all viewed frames).
- Wave hand reads with spread fingers (viewed #27 f39 — unchanged from
  R24; the gesture pose itself is untouched, only the release is new).

ABSENT (unchanged): fingers remain mitten-like with no articulated digits
outside the wave gesture pose (Mai's decision pending — do not re-nag);
gaze movement subtle at full-frame distance (Mai: characters still read
NPC-like, "chưa có hồn"); beard/hat reads flat decals at close range
(Chú Sáu's beard still a dark mass under the chin in front view, viewed
#27 f39/f100).

Score reasoning: no movement — no character-art work landed in R25.

## Animation — 89 (R24: 88)

PRESENT (holds re-measured + new exercise):
- Speech-locked nod, walk swing, squash at hammer contact, rim-diff step
  structure, sit persistence, shield disc, birds-eye: all HOLDS by
  byte-identity (Loop 01 identical; the Loop 02 shots carrying these are
  0-differing).
- Front HOLD: Loop 02 #27 — all four characters face front for the whole
  shot (framing identical; disc scans 5 discs = 4 heads + 1 cloud on all
  samples, 0 edge touches).
- **Wave RELEASE — VERIFIED in delivered frames, TWO shots** (hand-zone
  measurement `wave_r25.json` + viewed stills):
  - #27 (SC06_SH03): the wave window shows rise + oscillation (zone
    diffs 3073/1215/1004 px at f36/f42/f48 — genuine sway, same order as
    R24); after the window the arm LOWERS (zone dark count 4406 at f54 →
    2942 at f60 → 1928 baseline at f65) and stays down (tail median =
    pre-window baseline 1928, diffs 0–3) through f140. Viewed: f39 arm
    up + spread fingers → f60 arm mid-height lowering → f100/f140 both
    arms down at rest. The 3.6s held wave is gone; the release completes
    ~0.5s after the window with no snap (smooth per-frame progression).
  - #19 (SC05_SH02): the same fix generalizes — frames f44–f84 differ
    from R24 (contiguous tail); viewed f60/f84, Bà Tư's arm (and the key
    in her hand) lowers from head height to her hip and rests there,
    where R24 held the key up beside her head to the shot end. The
    release completes by ~f60 with no snap.
- **NO frozen tail anywhere**: #19/#27 motion curves show the release
  then a settled rest (not a freeze — the rest pose differs from the
  raised pose and matches the pre-window rest); all other shots hold by
  identity.

ABSENT / NOT VERIFIED:
- Squash exists ONLY at the hammer strike: no squash on landings, sits,
  or impacts elsewhere (unchanged).
- No secondary motion (hair/cloth/bag sway), no anticipation/overshoot
  beyond the strike cycle, walk remains a single shared gait family.
- The release is a straight lower (no overshoot/settle bounce) — reads
  natural at this scale, but the reference's gestures carry more
  follow-through.

Score reasoning: +1. The R24-D2 named absent item is closed with hard
evidence in two independent shots: the wave now has a complete
rise–sway–release arc and the arm rests naturally. The unchanged
squash/secondary-motion/gait gaps hold the category back.

## Environment — 83 (R24: 83, unchanged)

PRESENT:
- 12 archetypes + distinct dressing per location (unchanged; no
  environment code changed in R25 — all environment-bearing shots
  byte-identical except #19/#23/#27, whose changes are character
  pose/framing, not dressing).
- Time-of-day identity, roof dome, hanging pots, kitchen readability,
  puddle rain-gate, animated smoke + cloud puffs: all HOLDS by
  byte-identity.
- #23's wider first fit shows MORE of the existing farmyard dressing
  (path, chest panel, houses, hills, fences) coherently; no dressing
  occlusions introduced.

ABSENT (unchanged): clouds still carry the flat grey underside bar and
read as cut-outs; backgrounds remain flat-shaded with limited texture
depth vs the reference; no weather systems; flue pipe/kettle readability
still weak (carried).

Score reasoning: no movement — no environment work landed in R25.

## Effects — 85 (R24: 85, unchanged)

PRESENT (Loop 01 byte-identical — the R23/R24 localized measurements
govern unchanged behaviour):
- Impact ring + star flash, speed lines, ember persistence, dust strong
  phase (12 strong frames f19–f30), debris variety / glow pulse: all
  HOLDS by identity.

ABSENT / NOT VERIFIED:
- Burst variety ACROSS strikes: NOT VERIFIABLE (mechanism only — no
  script has a 2nd strike). Not defected.
- No impact shake (forbidden by the D2 fixed-camera rule — correctly
  absent, noted not defected); no weather systems.

Score reasoning: no movement — Loop 01 is pixel-identical, so every
Effects hold carries by identity; burst variety remains untestable.

## Subtitles — 84 (R24: 84, unchanged)

PRESENT: subtitle JSONs BYTE-IDENTICAL R24→R25 — Loop 01: 7 cues, 28
phrases; Loop 02: 10 cues, 42 phrases; max phrase 30 chars, font 64px,
one size, max 1 line visible in all viewed frames, no overflow. Windows
align to voice lines (voice audio byte-identical → same windows). No
subtitle-over-face overlap in any viewed frame — #23 clearance is now
315px (R24: ~6px), and #27/#19 subtitles sit below all faces. Loop 01
subtitles hold by byte-identity.

ABSENT (unchanged): no karaoke/word-highlight (ruled out); no
speaker-colour differentiation; subtitles occasionally overlap lower
bodies/feet though always legible; no on-screen text integration beyond
subtitles + end card.

Score reasoning: no movement — the rules held in R24 and hold in R25;
the #23 clearance gain is a framing side effect, not a subtitle-system
change.

## Audio — 76 (R24: 76, unchanged)

PRESENT (structure/sync/levels only):
- **Delivered mixes SAMPLE-IDENTICAL R24→R25** (`audio_r25.json`):
  Loop 01: 59/59 identical seconds, Loop 02: 96/96 identical seconds,
  per-second max diff 0.0 everywhere; sample counts, durations, RMS and
  peaks identical (Loop 01: 2,852,864 samples, peak 0.8405; Loop 02:
  4,624,384 samples, peak 0.8395).
- **Voice pinning — VERIFIED directly.** All per-line voice WAVs are
  BYTE-IDENTICAL R24→R25 (7/7 Loop 01, 10/10 Loop 02); dialogue.wav,
  narration.wav, foley.wav, mix.wav and ambience.wav byte-identical in
  both loops. Voices manifest diffs are job-id paths only. VM stand-in
  TTS engine (Meta Shortwave), not VieNeu — as expected on the VM.
- **Foley gate HOLDS.** Loop 02 placements 45 = R24 (foley_sync.json
  differs only in a restraint-measurement value and a job path);
  per-shot placements and footstep times identical. The Loop 02
  footsteps.wav stem file is longer than R24's by 1,450,560 samples of
  pure digital silence (max abs 0) — padding, not content; the audible
  mix is identical.
- R23-D3 remains CLOSED (ECU/holds 0 placements, walks unchanged).

ABSENT / UNVERIFIED / FLAGGED:
- **Pronunciation UNVERIFIED** — the tester cannot listen. No claim about
  voice naturalness, tone, or correct Vietnamese pronunciation. Mai's
  listening verdict on the audition packs is still awaited.
- **No BGM** — script BGM is NONE; the BGM decision is awaiting Mai. The
  reference uses music beds; these renders have none.
- No SFX beyond the scripted set; no combat SFX (combat system is
  visual-only in phase 1 — not exercised by the loop scripts).

Score reasoning: no movement — the delivered audio is sample-identical
to R24; the BGM and listening gaps are unchanged and still cap the
category.

## Holds summary (all re-verified on delivered frames)

| Hold | Result |
|------|--------|
| R19-D1 lamp visibility (#17 L02) | HOLDS (byte-identical) |
| R19-D2 key/bag clearance (#11 L02) | HOLDS (byte-identical) |
| R20-D1 ECU reframe (#21 L02) | HOLDS (byte-identical, tightness ~63.4K px) |
| #15/#16 insert framing | HOLDS (byte-identical) |
| Speech-locked nod beat (#11 L01) | HOLDS (byte-identical) |
| Walk swing envelope (#6 L01 / #9 L02) | HOLDS (byte-identical) |
| Squash dip (#3 L01) | HOLDS (byte-identical) |
| Rim-diff step structure (#12 L01) | HOLDS (byte-identical) |
| Sit persistence (#12/#13 L02) | HOLDS (byte-identical) |
| Child scale | HOLDS (discs identical wherever the crop is unchanged) |
| D12 kitchen readability | HOLDS (byte-identical) |
| Shield disc (#7 L01) | HOLDS (byte-identical) |
| Birds-eye (#6 L02) | HOLDS by byte-identity |
| Night identity + dome | HOLDS (byte-identical) |
| Puddle rain-gate (#0 L02) | HOLDS (byte-identical) |
| Animated smoke + cloud puffs (#5 L01) | HOLDS (byte-identical) |
| Ring + star (#3 L01) | HOLDS (byte-identical) |
| Speed lines (#3 L01) | HOLDS (byte-identical) |
| Ember persistence / debris / glow (#3 L01) | HOLDS (byte-identical) |
| Elder stoop (#17–#21 L02) | HOLDS (byte-identical; #19 arm-only diff) |
| F1 give_to tracking (#18 L02) | HOLDS (byte-identical) |
| Subtitles / TTS cache / mix | HOLDS (byte-identical / sample-identical) |
| Front hold | HOLDS + wave release VERIFIED (see Animation) |
| R22-D1 guard (#26 L02) | HOLDS (3 whole heads, all 73 frames) |
| Dust strong phase (#3 L01) | HOLDS (byte-identical) |
| Brim-clip fix | HOLDS (sweep exactly identical to R24) |
| Foley gate (R23-D3) | HOLDS (45 placements, same per-shot pattern) |
| contact_audit / staging_duplication_audit | Same verdicts as R24 (pre-existing, NOT regressions) |

## New defects (R25)

- **R25-D1 (LOW): An's raised hand clips the left frame edge in Loop 02
  #23.** Fingertips touch/cut at x=0 on 84/117 frames (dark pixels at
  x<3, y279–297, from f33 when the arm raises; viewed zoom confirms
  fingers truncated at the edge). Heads and hats are fully in frame; the
  hand still reads as raised. New in R25 because An joins this shot's
  framing for the first time. The staging fit's frame margins cover
  heads and hats but not gesture extremities.
- No other new defects. The R24-D1 solo and R24-D2 held wave are both
  closed (see per-item verdicts).

## Per-item verdicts (R25 order)

| # | Item | Verdict |
|---|------|---------|
| 1 | R24-D1 refit preserves partner | **VERIFIED FIXED** — 3 discs on all 117 frames of #23, 0 edge touches, 315px subtitle clearance; coherent group reaction. Trade-off stated honestly: Bé Tí's face is 148px (R24: 234px, R23: 218px) — the 320px floor is further than ever and still needs the `_standing_box` rework |
| 2 | R24-D2 wave recovery | **VERIFIED FIXED** — arm lowers smoothly after the window in #27 (release complete ~f65, rest through f140) AND in #19 (down by f60, rest through f84); oscillation in the window unchanged |
| 3 | Carried polish | **OPEN** — flue/kettle, squash beyond strike, shackle-beat, beard integration, birds-eye subject size, burst variety (needs a 2nd strike), weather systems; no work landed |
| 4 | Regression sweep | **CLEAN except R25-D1** — diffmap footprint fully accounted for (245 = 117+41+87); Loop 01 pixel-identical; audio sample-identical; subtitles byte-identical; brim sweep identical to R24 |

## R26 fix order

1. **R25-D1 (framing, low):** gesture extremities need a frame margin —
   An's raised hand clips the left edge in #23. Extend the staging-fit
   margin check (or the refit guard) to cover raised hands, or nudge the
   first fit's left margin when a staged character's gesture reaches the
   edge. Re-measure (0 dark pixels at x<3 in the hand zone).
2. **Face floor (framing, structural):** 148px in #23 is the honest
   delivered value of the partner-preserving fit. The 320px floor still
   needs the `_standing_box` drawn-geometry rework (framing-wide change,
   its own round) — or an honest restatement of the achievable value
   with the partner rule in place. Do not carry "320px" as an open
   target without that rework.
3. **Polish (carried):** flue pipe/kettle readability, squash beyond the
   strike, shackle-beat richness, beard integration (flat-decal read in
   front view), birds-eye subject size, across-strike burst variety
   (needs a second strike in a test script), weather systems.
4. **Awaiting Mai (do not re-nag):** BGM decision, listening verdict
   (audition packs), fingers keep/remove, which script for the first
   YouTube clip, the 233 binary files for stick-man.
