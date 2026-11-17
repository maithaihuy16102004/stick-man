# Loop 02 — R25 Coverage (partner-preserving refit, wave release, regression hunt)

**Renders.** R25: `req_e6108a8a5c70` (2312 frames, 29 shots, 1920×1080
24fps, 96.34s). Control: R24 `req_7a5ef702f385` (2312 frames, 29 shots,
identical shot map and frame counts — global frame numbers align
exactly). Probes in `r25_probes/`; raw measurements in
`r25_probe_results.json` / `diffmap_r25.json` / `disc_scans_r25.json` /
`wave_r25.json` / `audio_r25.json` / `brim_sweep_r25.json`; stills in
`r25_probes/stills/`. **Do not score** any other job dir.

**Diffmap (every frame, all shots, R24→R25).** Changed shots: #19
(41/85 frames, f0044–f0084 contiguous), #23 (117/117, all), #27 (87/141,
f0054–f0140 contiguous). Byte-identical: all other 26 shot dirs. Flat
frames: 2067/2312 identical; the 245 differing frames are exactly
41 + 117 + 87 — the two R25 fixes and nothing else. Everything not
listed here is byte-identical to R24, and holds below that rest on
identity cite this diffmap.

**Shot map (counts from shot dirs; identical to R24).** #0 tracking 122f ·
#1 establishing 87f · #2 medium 96f · #3 medium 125f · #4 medium 83f · #5
close_up 91f · #6 establishing (birds-eye) 19f · #7 medium 77f · #8
establishing 63f · #9 tracking 64f · #10 medium 71f · #11 medium 96f · #12
close_up 80f (dome shot) · #13 reaction 89f · #14 medium 129f (Chú Sáu) ·
#15 object_insert 41f · #16 object_insert 27f · #17 medium 55f (kitchen) ·
#18 shot_reverse_shot 94f (HAND_OVER) · #19 shot_reverse_shot 85f · #20
reaction 92f · #21 extreme_close_up 29f/1.20s · #22 medium 53f/2.20s ·
#23 reaction 117f (face-floor shot) · #24 reaction 65f · #25 medium 64f ·
#26 reaction 73f (guard shot) · #27 medium 141f (SC06_SH03 front shot) ·
#28 establishing 72f (end card). Timeline frames 0–2299 + 12 tail flat
frames = 2312. Compare by shot index directly — the map is unchanged.

## 1. R24-D1 PARTNER-PRESERVING REFIT (#23) — VERIFIED FIXED

**Claim:** the face-floor refit no longer spends the reaction partner;
#23 keeps the group framing with all heads whole and clear of the
subtitle band.

**Measurement** (all 117 frames scanned, `disc_scans_r25.json`):
disc-count histogram **{3: 117}** — three heads on EVERY frame (R24:
{1: 117} solo; R23: {2: 117} two-shot). Edge touches: 0. Disc sizes:
An median w 150px (x0 min 78), Bà Tư 134px, Bé Tí **148px** median
(range 146–148). Bé Tí disc bottom max 516px; subtitle band top ~831px
— **315px clearance** (R24: ~6px; R23: ~38px). Sample bboxes — f0000:
An (82,234,234×234… w152), Bà Tư (362,324,134×134), Bé Tí
(1008,368,148×146); f0058: An (84,234), Bà Tư (360,324), Bé Tí
(1000,368); f0116: An (80,234), Bà Tư (358,324), Bé Tí (996,368).

**Viewed** (`l02_s23_r25_f0000/f0058/f0116.png`): a coherent wide group
reaction — An (red cap, left, arm raised), Bà Tư (bun, centre-left,
holding the key), Bé Tí (yellow, centre-right, gesturing), chest panel
with padlock visible, subtitle legible below all heads with a large
margin. Good group composition; no head is cut or crowded.

**Judgment: VERIFIED FIXED, with the trade-off stated.** The partner
rule works exactly as ordered: the refit is rejected, the first fit
stands, all three reaction heads stay fully in frame. BUT the delivered
face size is the cost: Bé Tí 148px is SMALLER than R24's 234px solo
and R23's 218px two-shot, and far short of the 320px floor. The shot
now reads as a group wide, not a reaction close-up. The 320px floor
remains unreached and still needs the `_standing_box` drawn-geometry
rework — the partner rule and the floor cannot both be satisfied by the
current framing geometry. New minor blemish in this shot: R25-D1 (see
§5).

## 2. R24-D2 WAVE RELEASE (#27 + #19) — VERIFIED FIXED

**Claim:** the wave now releases — the arm lowers after the event window
instead of holding raised to the shot end.

**Measurement — #27** (hand-zone analysis, `wave_r25.json`, zone
x460–560/y230–400 beside Chú Sáu's head): pre-window dark-count median
1780 (baseline); window median 4425 (arm in the zone) with oscillation
diffs 3073/1215/1004px at f36/f42/f48 (genuine sway, same order as R24's
2133/1308/1070); release: 4406 at f54 → 2942 at f60 → 1928 (baseline)
at f65; tail median 1928 = baseline, diffs 0–3, through f140. The
release completes ~0.5s after the window end with a smooth per-frame
progression (no snap: f55/f60 zone diffs 1573/2567, then 0). The
differing-frame footprint f0054–f0140 (87 frames) is exactly the
release plus the new lowered rest pose.

**Viewed — #27** (stills `l02_s27_r25_f0039/f0060/f0070/f0100/f0140.png`):
f39 (in window) — arm raised beside the head, fingers spread, waving;
f60 — arm at mid-height, visibly lowering; f70/f100/f140 — both arms
down at rest. The 3.6s held wave is gone.

**Measurement + viewed — #19** (SC05_SH02, the second wave): differing
frames f0044–f0084 (41, contiguous tail). Viewed R24 vs R25 f60/f84
(`l02_s19_r24_f0060/f0084.png`, `l02_s19_r25_f0043/f0060/f0084.png`):
R24 holds Bà Tư's arm up with the key beside her head through f84; R25
lowers the arm (key travelling with the hand to her hip) by f60 and
rests there through f84. The release generalizes to the second wave
shot with no snap and no staging side effect (the other character and
the kitchen dressing are untouched — f43 and earlier are byte-identical).

**Judgment: VERIFIED FIXED.** The wave now has a complete
rise–sway–release arc in both delivered wave shots, and the rest pose
matches the pre-window rest. R24-D2 is CLOSED.

## 3. FRONT-VIEW WAVE + FRONT HOLD (#27) — HOLDS + RELEASE

**Claim:** the front-view wave still reads in the window; the front hold
still stages all four characters.

**Measurement:** disc scans (every 5th + all 38 wave-window frames):
5 discs (4 heads + 1 cloud blob) on EVERY sample, 0 edge touches —
identical structure to R24. The wave-window oscillation is re-measured
above (§2).

**Viewed:** f39 — the wave reads unambiguously (raised arm, spread
fingers) with all four front-facing; f100 — all four at rest, front
facing, Chú Sáu's straw brim whole. **HOLDS**, with the release now
completing the gesture.

## 4. ECU #21 + GUARD #26 + FRAGMENT #22 — HOLD

**ECU #21:** byte-identical to R24 (29 frames, tightness ~63.4K px face,
brass key + padlock + chest in all frames — the R24-D4 refutation
stands by identity). Disc scan: {1: 29}, edge touches = ECU grammar
(head cut at top).

**Guard #26:** disc scan {3: 73}, 0 edge touches — the R22-D1 guard
holds; the shot is byte-identical to R24.

**Fragment #22:** byte-identical to R24; disc scan (every 5th) 6–8 discs
(4 heads + clouds/torso strips), 0 edge touches — same as R24.

## 5. NEW DEFECT R25-D1 — HAND CLIP AT THE #23 FRAME EDGE (LOW)

**Finding:** An's raised hand touches/clips the left frame edge on 84 of
117 frames of #23. Measurement: dark limb pixels at columns x<3 in the
hand zone (y200–360) on 84 frames, starting f33 when the arm raises,
settling at 38px in y279–297. Viewed zoom
(`l02_s23_r25_f116_handzoom.png`): the leftmost fingers are truncated
at x=0 — the hand geometry extends past the frame boundary. An's head
(x0 min 78) and red cap are fully in frame; only the gesture extremity
clips.

**Severity: LOW.** The hand still reads as a raised hand; the clip is a
few fingertip pixels. But it is visible on close inspection and it is
NEW in R25 (An joins this shot's framing for the first time). The
staging fit's frame margins cover heads and hats but not gesture
extremities. Fix direction: extend the margin check to raised hands, or
nudge the first fit's left margin when a staged gesture reaches the
edge. Re-measure: 0 dark pixels at x<3 in the hand zone.

## 6. BRIM-CLIP SWEEP — CLEAN (IDENTICAL TO R24)

**Method:** every 12th frame of every shot of both loops (same detector
as R24): straw-tan and cap-red pixels touching the left/right/top edges
in y<500.

**Result:** hit sets and counts EXACTLY identical to R24 (Loop 01: 23
hits; Loop 02: 87 hits; zero keys added, removed, or changed). All hits
are the same static scenery tones as R24 (identical counts across all
samples of a shot) or insert props. The changed shots (#19/#23/#27)
report zero hits. **No hat/edge clipping anywhere; the brim fix holds.**

## 7. FOLEY GATE (R23-D3) — HOLDS

**Placements:** Loop 02 45 = R24; foley_sync.json differs only in a
restraint-measurement value and a job-id path; per-shot placements and
footstep times identical. The footsteps.wav stem file is longer than
R24's by 1,450,560 samples of pure digital silence (max abs 0) — file
padding, not content; the delivered mix is sample-identical (see
scorecard Audio). **R23-D3 remains CLOSED.**

## 8. STRAY-BEHAVIOUR + SCOPING CHECK — CLEAN

**Claim to check:** no wave/release behaviour leaks into shots without a
wave; no staging changes outside #23.

**Measurement:** the diffmap footprint is exactly #19/#23/#27 — no other
shot differs by even one frame. #19's diff starts at f44 (after its wave
window) and #27's at f54 (after its wave window); all pre-window frames
are byte-identical, so no gesture starts early and no other character's
pose changes. #24/#25/#26 are byte-identical (no reframe drift from the
refit-guard change). No Chú Sáu staging change outside #27; no new
characters in any shot.

**Viewed:** #19 f43 (last identical frame, arm up) vs f60/f84 (arm down,
rest of the shot untouched); #23 f0/f58/f116 (stable 3-character
staging throughout). **No stray behaviour; both fixes are scoped to
their shots.**

## 9. REGRESSION HUNT + NEW-DEFECT SWEEP

**Sweep method:** diffmap footprint + disc scans (#23 all frames, #26 all
frames, #21 all frames, #22/#27 sampled + full wave window) + hand-zone
wave curve + R24-vs-R25 still pairs (#19) + brim sweep + ECU identity +
foley/audio/subtitle audits (see scorecard) + 13 viewed stills.

**Findings:**
- **R25-D1 (LOW, new): hand clip at the #23 left edge** (see §5).
- R24-D1: CLOSED (see §1). R24-D2: CLOSED (see §2).
- No other half-cut heads (all scanned discs edge-touch False except the
  ECU's grammar cut), no hidden faces, no floating props, no broken
  staging, no dressing occlusions in any changed shot. The dark beam at
  the top edge of #23/#26 is a pre-existing foreground dressing element,
  not new.
- The #23 reframe is a coherent group wide, not a defect — but the
  148px delivered face is recorded honestly as the cost of the
  partner-preserving fit (see §1).

## 10. HOLDS (Loop 02)

| Hold | Result |
|------|--------|
| Birds-eye (#6) | HOLDS by byte-identity |
| Puddle rain-gate (#0) | HOLDS by byte-identity |
| Sit persistence (#12/#13) | HOLDS by byte-identity |
| F1 transfer (#18) | HOLDS by byte-identity |
| Shield / walk (#9) | HOLDS by byte-identity |
| Elder stoop (#17–#20) | HOLDS (byte-identical; #19 arm-only diff) |
| Roof dome (#12) | HOLDS by byte-identity |
| Hanging pots / lamp (#17/#19) | HOLDS (byte-identical; #19 arm-only diff) |
| R19-D1 lamp / R19-D2 key-bag | HOLDS by byte-identity |
| R20-D1 ECU geometry | HOLDS by byte-identity |
| Front-view arms (#0 f48) | HOLDS by byte-identity |
| Subtitles / TTS cache | HOLDS (byte-identical) |
| Audio structure | HOLDS + foley gate verified (see §7) |
| R22-D1 guard (#26) | HOLDS (3 whole heads, all 73 frames) |
| #15/#16 object inserts | HOLDS by byte-identity |
| End card (#28) | HOLDS by byte-identity |
| Brim-clip fix | HOLDS (sweep exactly identical to R24) |
| Front-view wave | HOLDS + release VERIFIED (see §2) |

## 11. R26 FIX ORDER (Loop 02 items)

1. **R25-D1:** gesture-extremity frame margin — An's raised hand clips
   the left edge in #23. Re-measure (0 dark pixels at x<3 in the hand
   zone).
2. **Face floor (structural):** 148px is the honest delivered value of
   the partner-preserving fit in #23. The 320px floor needs the
   `_standing_box` drawn-geometry rework or an honest restatement — do
   not carry "320px" as an open target without that rework.
3. **Polish (carried):** flue/kettle, squash beyond the strike,
   shackle-beat, beard integration, birds-eye subject size, burst
   variety (needs a 2nd strike in a test script), weather systems.
4. **Awaiting Mai (do not re-nag):** BGM, listening verdict, fingers.
5. **Closed, no action:** R24-D1 (partner preserved), R24-D2 (wave
   release), R24-D4 (refuted in R24 — key visible in all 29 ECU frames).
