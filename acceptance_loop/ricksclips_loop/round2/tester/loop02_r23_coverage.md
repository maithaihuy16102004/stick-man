# Loop 02 — R23 Coverage (R22-D1 guard, face floor, front shot, stocky bulk, ECU defect, regression hunt)

**Renders.** R23: `req_0d211163cdd4` (2312 frames, 28 shots, 1920×1080 24fps,
96.33s). Control: R22 `req_d9fba13153f5` (2118 frames, 27 shots, 88.25s).
Probes in `r23_probes/`; raw measurements in `r23_probe_results.json` /
`r23_dust.json`. **Do not score** any other job dir.

**Diffmap (every frame, all shots, R22→R23).** Changed shots: #11, #13, #14
(bulk — all frames), #21 (ECU extension, 29→82 frames), #22/#23/#24/#25 (all
frames — see §§1/4/6/9), #26 (new shot, 141 frames; R22's #26 end card is
now #27). Byte-identical: #0–#10, #12, #15–#20. Everything not listed here
is byte-identical to R22, and holds below that rest on identity cite this
diffmap.

**Shot map (global starts verified by md5-matched flat_frames; counts from
shot dirs).** #0 tracking 122f · #1 establishing 87f · #2 medium 96f · #3
medium 125f · #4 medium 83f · #5 close_up 91f · #6 establishing (birds-eye)
19f · #7 medium 77f · #8 establishing 63f · #9 tracking 64f · #10 medium 71f
· #11 medium 96f · #12 close_up 80f (dome shot) · #13 reaction f1074, 89f ·
#14 medium f1163, 129f (Chú Sáu) · #15 object_insert 41f · #16 object_insert
27f · #17 medium 55f (kitchen) · #18 shot_reverse_shot 94f (HAND_OVER) · #19
shot_reverse_shot 85f · #20 reaction 92f · #21 extreme_close_up f1686, 82f
(was 29f) · #22 reaction f1768, 117f (face-floor shot) · #23 reaction f1885,
65f · #24 medium f1950, 64f (was 65f) · #25 reaction f2014, 73f (was 72f) ·
#26 medium f2087, 141f (NEW, CHARACTER_VIEW: front) · #27 establishing 72f
(end card). Timeline frames 0–2299 + 12 tail flat frames = 2312. Shots #22+
sit 53 frames later than in R22; compare by shot content, not raw frame
number.

## 1. R22-D1 GUARD (#25) — VERIFIED

**Claim:** every head fully in frame on every frame of #25; group reaction
framing survives.

**Measurement** (face-disc scan of all 73 frames, face fill (247,243,232),
min area 1500px): disc-count histogram **{3: 73}**; **EDGE-TOUCHING discs:
0**. Sample geometry — f0000: (825,206,190×189), (1245,313,193×192),
(1561,371,206×204); f0036: (834,204,190×189), (1265,310,194×192),
(1574,367,206×205); f0072: (845,210,190×189), (1266,317,193×192),
(1583,374,206×205). Bé Tí's rightmost x1 max 1788 — 131px clear of the
right edge.

**Viewed** (stills `l02_s25_r23_f36.png` / `l02_s25_r22_f36.png`): R23 shows
three whole heads (An with cap, Bà Tư with bun, Bé Tí) in a group reaction,
subtitle below the faces. R22 showed a solo giant An head with the subtitle
across her face and Bé Tí as a half-cut sliver at the right edge. **The
guard works; the defect is fixed; reaction context survives. VERIFIED.**

## 2. FACE FLOOR (#22) — PARTIAL (holds, no gain)

**Claim:** lead (Bé Tí) face-disc diameter at delivered scale; heads whole;
no subtitle-over-face overlap.

**Measurement** (all 117 frames scanned): disc-count histogram {2: 117};
edge-touching frames: 0. Bé Tí fill diameter median **218px** (range
216–218, h 212–215); Bà Tư median 277px (range 276–279). Sample bboxes —
f0000: Bà Tư (209,507,278×278), Bé Tí (1113,587,217×214); f0058: (207,507,
277×277), (1098,587,218×215); f0116: (199,507,279×277), (1095,588,218×213).
Subtitle band top ≈840px; Bé Tí disc bottom ≈802px — ~38px clear.

**Viewed** (`l02_s22_r23_f58.png` vs `l02_s22_r22_f58.png`): a coherent
two-shot reaction, both faces readable, subtitle legible below the faces;
An fully out. The two rounds are visually near-identical (same-frame diff
16,000px — small pose/expression phase differences only).

**Judgment: PARTIAL.** Heads whole and subtitle clear, but the delivered
lead size (218px) is unchanged from R22's 216px — the 320px floor is still
NOT reached. The finer ladder was reverted (it cut the posed head / pushed
it into the subtitle band); the floor remains a trigger, not a guarantee.

## 3. FRONT-VIEW SHOT (#26, NEW) — PARTIAL (hold verified, subject failed)

**Claim:** Chú Sáu faces FRONT for the whole shot (the hold), and the wave
reads in front view.

**Measurement:** 3 discs on all 15 samples (every 10th frame), 0 edge
touches. Diff curve: median 2,527px, small periodic idle/ambient motion —
a sustained hold, not a frozen frame. The wave event window (global
87.97–89.17s = shot-local frames 24–53) shows no arm raise.

**Viewed** (`l02_s26_r23_f05.png`, `l02_s26_r23_f38_wavewindow.png`,
`l02_s26_r23_f135.png` + f63): all staged characters face front for the
whole shot — both eyes visible, symmetric bodies, feet spread. The hold is
demonstrated. **BUT Chú Sáu is ABSENT from every viewed frame** — the shot
shows An, Bà Tư, and Bé Tí standing idle; no wave, no fourth character.
Mechanism (job data, read-only): SC06 `visible_characters` = An, Bà Tư,
Bé Tí (the scene CHARACTERS list lacks CHAR_CHU_SAU), while action events
SC06_SH03_ACT01 (IDLE) and ACT02 (WAVE) exist for CHAR_CHU_SAU but are never
staged. The subtitle "Tôi nhìn Chú Sáu cười" names a character who is not
on screen.

**Judgment: PARTIAL.** Hold VERIFIED (the first delivered sustained front
view); wave/subject FAILED — new defect R23-D2. The front-view arm-gesture
evidence is still missing.

## 4. STOCKY BULK (#13/#14; Loop 01 Ông Ba) — VERIFIED

**Claim:** Chú Sáu reads stockier than An at delivered scale.

**Measurement** (suit-colour torso spans, delivered frames): #14 f64 —
Chú Sáu cream-torso span **117px** (R22: 78px), An blue-torso span **59px**
(unchanged, median over 191 rows, max 66px). #13 f44 — Chú Sáu span **133px**
(R22: 89px). Ratio: Chú Sáu ≈ 2.0× An's torso width. (R22: +2px,
imperceptible.)

**Viewed** (`l02_s14_r23_f64.png` / `l02_s14_r22_f64.png`): Chú Sáu (straw
hat, right) has a broad white torso, clearly wider than An's slim blue
column (left, mid-stride). He reads stocky — bulk, not only hat + beard.
**VERIFIED.** Loop 01: Ông Ba shots #5–#13 all re-rendered with the same
treatment; head geometry byte-identical (see scorecard).

## 5. ECU #21 (R23-D1) — DEFECT CONFIRMED

**Claim to judge:** does the 3.4s ECU hold read as a legitimate beat or a
stretched static shot? (Grew 1.2s → 3.4s because the pacing merge absorbed
another shot's action-lead.)

**Measurement** (per-frame diff curve, all 82 frames): strong motion
f0–f28 (16K–77K px/frame — hand rises, key inserts, latch opens), then
f30–f81 near-frozen (mostly exact 0, blips ≤4.8K — ambient only). The action
completes in ~1.2s; the remaining **2.2s (53 frames) are a dead hold**.
ECU geometry at f28: face px 33,475 (R22: 63,230), brass 7,265px, centroid
(1433.6, 442.3) (R22: (1546.2, 514.4)) — the crop loosened vs R22's
tightening.

**Viewed** (`l02_s21_r23_f02.png` / `f28` / `f80`, `l02_s21_r22_f28.png`):
f02 — hand holds key near the bag, padlock closed; f28/f80 — key inserted,
hand gripping, shackle open, head cut at top (normal ECU grammar). The
f28→f80 span is the same frozen pose. The R23 crop is wider than R22's
(more scene visible, smaller head, door fully in frame with ~190px right
margin vs R22's ~70px). No R20-D1 return: no edge-cramming, no distortion,
lock+key readable — but the R22 tightness is lost.

**Judgment: STRETCHED STATIC — defect R23-D1 (moderate).** The extension
adds no motion and no beat; it is a frozen hold, and the crop regressed
looser. The pacing merge must not extend insert shots past their action.

## 6. STRAY-BEHAVIOUR CHECK (#22–#24) — CLEAN

**Claim to check:** no wave/stand belonging to the new shot #26 leaks into
#22–#24.

**Measurement:** #23/#24 sampled every 6th frame — 3 discs, 0 edge touches
on all samples. #22 full scan — 2 discs, 0 edge touches (see §2). The wave
event is time-scoped to shot 26 (87.97–89.17s); shots #22–#24 span
73.67–83.96s — no time overlap.

**Viewed** (`l02_s23_r23_f32.png`, `l02_s24_r23_f32.png`): #23 — three
heads, An laughing, Bà Tư smiling, Bé Tí neutral; no raised arms. #24 —
An walking mid-stride, Bà Tư and Bé Tí behind; no wave, no stand. **No
stray behaviour.** Note: #22/#23/#24 re-rendered vs R22 with small
pose/expression phase differences (same-frame diffs 16K/40K/7K px) — the
pacing merge re-timed SC06 events; compositions unchanged, not a defect.
#24 is 1 frame shorter (64 vs 65) — rounding from the re-time; no content
loss observed.

## 7. BURST VARIETY — NOT VERIFIABLE

Mechanism only (dust fan rotates 24° per impact-moment index); no script
has a 2nd strike, so no delivered frame can show across-strike variety.
The Loop 01 2nd-strike change was reverted after breaking suite fixtures.
Noted, not defected. Needs a second strike in a test script before it can
be tested.

## 8. #15/#16 OBJECT INSERTS — BYTE-IDENTICAL, READ CORRECTLY

#15 and #16 are byte-identical to R22 on all frames (diffmap). #16: brass
11,361px centred (cx 891.8), face 0 — hands-only by design (R22
measurement governs). No regression.

## 9. REGRESSION HUNT + NEW-DEFECT SWEEP

**Sweep method:** every changed shot measured and/or viewed (L02 #11 f48
diffmap-only, #13 f44, #14 f64, #21 full diff curve + f02/f28/f40/f80,
#22 full 117-frame scan, #23/#24 sampled scans + viewed f32, #25 full
73-frame scan, #26 sampled scan + viewed f05/f38/f63/f135; L01 #3 dust
curve + viewed f18/f26/f29, #11/#12 head-geometry audit) + the diffmap
footprint + subtitle/audio audits (see scorecard).

**Findings:**
- **R23-D1 (MODERATE, new): #21 ECU stretched static hold + loosened crop**
  (see §5).
- **R23-D2 (MODERATE, new): #26 subject absent, wave lost** (see §3).
  Staging must include every character with action events in the shot.
- **R23-D3 (FLAG): foley placements in #21 ECU (0→6) and static #26 hold
  (10)** — needs a listen check; not defected (tester cannot listen).
- No other half-cut heads (all scanned discs edge-touch False), no hidden
  faces, no floating props, no broken staging, no dressing occlusions in
  any changed shot. The dark beam at the top edge of #22/#25 is a
  pre-existing foreground dressing element, not new.
- The #22/#23/#24 re-render phase differences are neutral, not defects.

## 10. HOLDS (Loop 02)

| Hold | Result |
|------|--------|
| Birds-eye (#6) | HOLDS by byte-identity |
| Puddle rain-gate (#0) | HOLDS by byte-identity |
| Sit persistence (#12/#13) | HOLDS (#12 byte-identical; #13 bulk only) |
| F1 transfer (#18) | HOLDS by byte-identity |
| Shield / walk (#9) | HOLDS by byte-identity |
| Elder stoop (#17–#20) | HOLDS by byte-identity |
| Roof dome (#12) | HOLDS by byte-identity |
| Hanging pots / lamp (#17/#19) | HOLDS by byte-identity |
| R19-D1 lamp / R19-D2 key-bag | HOLDS (byte-identical / bulk only) |
| R20-D1 ECU geometry | HOLDS in geometry, LOOSER crop (see §5) |
| Front-view arms (#0 f48) | HOLDS by byte-identity |
| Subtitles / TTS cache | HOLDS (9/9 prior lines cached; new line 10 fresh) |
| Audio structure | HOLDS (mix bit-identical 0–70s; see R23-D3 flag) |

## 11. R24 FIX ORDER (Loop 02 items)

1. **R23-D2:** stage every character with action events in the shot (SC06
   must include Chú Sáu); verify 4 discs + wave in the event window.
2. **R23-D1:** cap insert/ECU shots at their action duration; restore the
   R22 ECU tightness; no >0.5s frozen tail on any shot.
3. **R23-D3:** suppress footstep foley in ECU inserts and static holds (or
   verify inaudible by listening).
4. **Face floor:** restate honestly or reach 320px (216/218px two rounds
   running).
5. **Front-view wave:** verify the gesture reads once R23-D2 is fixed.
6. **Polish (carried):** flue/kettle, squash beyond the strike, ECU lock
   size, weather, shackle-beat, across-strike variety, beard integration,
   birds-eye subject size.
7. **Awaiting Mai (do not re-nag):** BGM, listening verdict, fingers.
