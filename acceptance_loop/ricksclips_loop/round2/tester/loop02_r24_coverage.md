# Loop 02 — R24 Coverage (staging-from-events, ECU restore, foley gate, face floor, brim fix, R24-D4 refutation, regression hunt)

**Renders.** R24: `req_7a5ef702f385` (2312 frames, 29 shots, 1920×1080
24fps, 96.33s). Control: R23 `req_0d211163cdd4` (2312 frames, 28 shots).
Probes in `r24_probes/`; raw measurements in `r24_probe_results.json` /
`disc_scans_r24.json` / `ecu_r24.json` / `diffmap_r24.json` /
`content_diffs_r24.json` / `audio_r24.json` / `brim_sweep_r24.json`;
stills in `r24_probes/stills/`. **Do not score** any other job dir.

**Diffmap (every frame, all shots, R23→R24).** Changed shots: #11, #13
(brim reframe — all frames, median ~111K px, same composition), #21 (ECU
restore, 82→29 frames), #22 (new fragment shot, 53 frames), #23/#24/#25
(reframed — median ~1.2–1.3M px; see §§2/6), #26 (phase only, median 10K
px), #27 (4th character + wave, median 837K px), #28 (new index; content
byte-identical to R23 #27). Byte-identical: #0–#10, #12, #14–#20. Flat
frames: 1585/2312 identical; the 727 differing frames are exactly the ECU
region (82) + #11/#13 (185) + the SC06 #23–#27 region (460). Everything
not listed here is byte-identical to R23, and holds below that rest on
identity cite this diffmap.

**Shot map (counts from shot dirs; global alignment with R23 preserved:
29f ECU + 53f fragment = R23's 82f).** #0 tracking 122f · #1 establishing
87f · #2 medium 96f · #3 medium 125f · #4 medium 83f · #5 close_up 91f ·
#6 establishing (birds-eye) 19f · #7 medium 77f · #8 establishing 63f · #9
tracking 64f · #10 medium 71f · #11 medium 96f · #12 close_up 80f (dome
shot) · #13 reaction 89f · #14 medium 129f (Chú Sáu) · #15 object_insert
41f · #16 object_insert 27f · #17 medium 55f (kitchen) · #18
shot_reverse_shot 94f (HAND_OVER) · #19 shot_reverse_shot 85f · #20
reaction 92f · #21 extreme_close_up 29f/1.20s (was 82f) · #22 medium 53f/
2.20s (NEW — the unmerged fragment) · #23 reaction 117f (face-floor shot,
was #22) · #24 reaction 65f (was #23) · #25 medium 64f (was #24) · #26
reaction 73f (guard shot, was #25) · #27 medium 141f (SC06_SH03 front
shot, was #26) · #28 establishing 72f (end card, was #27). Timeline
frames 0–2299 + 12 tail flat frames = 2312. Compare by shot content, not
raw shot index, after #21.

## 1. R23-D2 STAGING-FROM-EVENTS (#27) — VERIFIED

**Claim:** Chú Sáu is staged in SC06_SH03 with the other three characters,
all front-facing, and the wave reads.

**Measurement** (face-disc scans, every 5th frame + all 38 wave-window
frames f20–f57): 4 round head discs + 1 cloud blob + 1 cream-torso strip
on EVERY sample, 0 edge touches. The wave window (global 87.97–89.17s =
shot-local f24–f53) shows the arm rising (hand-region diff 705px at f23)
and OSCILLATING (hand-region diffs 2133/1308/1070px at f36/f42/f48).

**Viewed** (stills `l02_s27_r24_f05/f39/f60/f100.png`): f05 (pre-window) —
all four idle, arms down, subtitle "Tôi nhìn Chú Sáu cười," naming a
character who IS on screen (R23's defect: he was absent). f39 (in window)
— Chú Sáu's left arm raised beside his head, fingers spread, waving;
An (red cap), Bà Tư (bun), Bé Tí (yellow) face front. f60/f100 — the arm
holds raised (see R24-D2). Chú Sáu's straw brim is whole (~190px clear
of the left edge). **VERIFIED.** The staging-from-events rule works and
is shot-scoped (see §6).

## 2. FACE FLOOR (#23) — PARTIAL + REGRESSION (R24-D1)

**Claim:** lead (Bé Tí) face-disc diameter at delivered scale; heads whole;
no subtitle-over-face overlap; reaction context survives.

**Measurement** (all 117 frames scanned): disc-count histogram **{1: 117}**
— Bé Tí ALONE on every frame; Bà Tư fully out (R23: {2: 117}). Edge
touches: 0. Bé Tí fill diameter median **234px** (range 232–238, h
230–236), up from R23's 218px. Disc bottom max 826px; subtitle band top
~831px — **~6px clearance** (R23: ~38px). Sample bboxes — f0000:
(784,590,234×234); f0058: (770,592,234×232); f0116: (766,592,236×232).

**Viewed** (`l02_s23_r24_f58.png`): a solo reaction close-up — Bé Tí
centred, head whole, gesturing with his right arm, subtitle "hóa ra là
kho báu của máy" legible below the head (across his torso/legs, which
extend below the frame bottom). Coherent as a solo, but the reaction
partner is gone.

**Judgment: PARTIAL + REGRESSION.** The 320px floor is still NOT reached
(234px), and the shot lost the two-shot reaction context R23 had. The
refit spends the partner for +16px the floor doesn't reach. New defect
R24-D1 (moderate-low). The honest restatement (floor = trigger, 320px
needs the `_standing_box` drawn-geometry rework) stands; the solo
composition is the new problem.

## 3. FRONT-VIEW WAVE — VERIFIED (with R24-D2 note)

**Claim:** the wave reads in front view (arm rise/spread in the event
window).

**Measurement:** see §1 — rise + spread + oscillation all measured in the
window. After the window (f54+), hand-region diffs drop to 12–103px
(idle sway only): the arm holds raised, static, through f140.

**Viewed:** f05 arms down → f39 arm up + spread fingers → f60/f100 arm
still up. The gesture reads unambiguously as a wave in front view — the
first delivered front-view arm gesture.

**Judgment: VERIFIED.** R24-D2 (low): no recovery phase — the arm stays
raised ~3.6s past the window. Reads as a held wave in context; a recovery
would read more natural.

## 4. STOCKY BULK (#13/#14) — HOLDS

**Claim:** Chú Sáu reads stockier than An at delivered scale.

**Measurement:** #14 byte-identical to R23 (bulk geometry identical).
#13 reframed by the brim fit (median 112K px diff, same composition).

**Viewed** (`l02_s13_r24_f44.png`): Chú Sáu (straw hat, right) has a broad
white torso, clearly wider than An's slim blue column; brim whole (right
tip x=1819, 100px clear of the right edge); subtitle legible. **HOLDS.** Front-view bulk
also verified in #27 (see §1).

## 5. ECU #21 (R23-D1) — FIXED + TIGHTNESS RESTORED

**Claim to judge:** the ECU is capped at its action duration (~1.2s) with
no frozen tail, and the R22 tightness is restored.

**Measurement** (per-frame analysis, all 29 frames, `ecu_r24.json`):
29 frames = 1.20s. Per-frame diffs 10,189–73,526px on EVERY frame — motion
throughout, ZERO frozen frames (R23: f30–f81 mostly exact 0). Face px at
f28: **63,392** (R23: 33,475; R22: 63,230) — tightness restored. Brass px
6,245–13,479 on every frame; centroid travels (1298,643) → (1524,513)
— the key moves to the lock and stays.

**Viewed** (stills `l02_s21_r24_f00/f14/f28.png` vs `l02_s21_r23_f28.png`):
f00 — brass key in An's hand at the bag, padlock closed on the chest
panel; f14 — key inserted, hand gripping; f28 — shackle popped open, key
in the lock. Head cut at top (normal ECU grammar). The R24 crop is tight
like R22's; the R23 loosening is gone.

**Judgment: FIXED.** The pacing merge no longer extends the ECU, there is
no frozen tail, and the R22 tightness is restored. The fragment renders
as its own shot (#22, see §7).

## 6. STRAY-BEHAVIOUR + SCOPING CHECK (#22–#26) — CLEAN (with reframes noted)

**Claim to check:** no wave/stand belonging to #27 leaks into earlier
shots; SC06_SH01/SH02 do not gain Chú Sáu; #24/#25 reframes are coherent.

**Measurement:** #24/#25 content-matched diffs vs R23 #23/#24 are large
(median 1.33M/1.30M px) — both shots reframed (wider, more margin/depth;
see below). #26 vs R23 #25 is phase-only (median 10K px). No Chú Sáu
disc appears in any #21/#23 scan.

**Viewed** (`l02_s24_r24_f32.png`, `l02_s25_r24_f32/f63.png`,
`l02_s23_r23_f32.png`, `l02_s24_r23_f32.png`): #24 — three heads (An
laughing, Bà Tư, Bé Tí), no raised arms, no Chú Sáu; wider and deeper
than R23 #23's tight 3-head framing, still a valid reaction. #25 — all
three full-body with clear margins (R23 #24 had An crammed at the left
edge, cap tip ~35px); An steps in place across f32→f63. No wave, no
stand, no 4th character in any pre-#27 shot. **No stray behaviour; D2
scoping holds.** The reframes are coherent; #23's solo is defected
separately (R24-D1).

## 7. FRAGMENT SHOT (#22, NEW) — VERIFIED

**Claim:** the 2.2s cue-weight fragment renders as its own medium shot
with motion and a full cast, not a frozen tail.

**Measurement:** 53 frames = 2.20s. Per-frame diffs median 8,412px, min
901px, ZERO frozen frames. Disc scan (every 5th): 3 round heads + cloud
+ torso strips — 4 characters (viewed).

**Viewed** (`l02_s22_r24_f25.png`): all four characters staged (Chú Sáu
large at left with whole straw brim, left tip ~30px; An with red cap;
Bà Tư holding the key; Bé Tí), chest panel with open padlock
centre-left. A real medium group shot. **VERIFIED.** The brim-clip fix
is demonstrated here: the previously clipped brim is fully drawn.

## 8. R24-D4 (ECU KEY OCCLUSION FLAG) — REFUTED

**Claim to judge (ATLAS flag):** the full-render ECU shows only An's face
with the key occluded behind it; the still path shows the key correctly.

**Measurement:** brass pixels present on ALL 29 delivered ECU frames
(6.2K–13.5K); centroid travels to the lock and holds; face px 59.5K–
63.9K (head cut at top, ECU grammar — the face does not cover the lock
region).

**Viewed:** f00/f14/f28 (see §5) — key, padlock, and chest panel clearly
visible in every viewed frame, at the start, middle, and end of the shot.

**Judgment: REFUTED.** The delivered pipeline output shows the key in
every frame. The flag came from direct `_render_shot` probe renders,
which mis-frame vs the pipeline output. No defect in the delivered
video; no action needed. Process note for ATLAS: probe-render framing
findings need pipeline confirmation before being flagged.

## 9. BRIM-CLIP SWEEP — CLEAN

**Method:** every 12th frame of every shot of both loops (ECU excluded):
straw-tan and cap-red pixels touching the left/right/top edges in y<500.

**Result:** zero hat pixels touch any edge in any sampled frame. All
detector hits are static scenery tones (identical counts across all
samples of a shot — e.g., L02 #20's tan wall, validated by viewing f48)
or insert props (#15/#16). The brim-fix shots (#11/#13/#22/#27) are all
clean with measured brim margins (30–190px). **No brim/hat clipping
anywhere in R24.**

## 10. FOLEY GATE (R23-D3) — VERIFIED

**Placements** (foley_sync.json, independently re-checked): Loop 02
128→45. ECU #21: 6→0. Holds #23–#27: all 0 (R23: 9/9/9/10). Fragment #22:
0 (9 suppressed). Walk shots unchanged: #1: 6, #3: 7, #8: 6, #12: 6.
Partial shots keep the walker's steps, suppress bystander sway: #11:
8→4, #17/#19: 11→8, #20: 10→0. Loop 01 80→35 with the same pattern
(walks #0/#1/#3/#10 unchanged; #6 13→6 = Linh's 6 kept).

**Stems:** of all mix stems, ONLY footsteps.wav differs R23→R24 in both
loops; dialogue.wav, narration.wav, foley.wav, and every per-line voice
WAV are byte-identical. **R23-D3 is CLOSED** — verified in structure and
in the delivered mix.

## 11. REGRESSION HUNT + NEW-DEFECT SWEEP

**Sweep method:** diffmap footprint + content-matched diffs + disc scans
(#21/#23/#26 all frames, #22/#27 sampled + full wave window) + brim
sweep + ECU all-frame analysis + hand-region wave curve + per-shot
motion curves (#22–#26) + 17 viewed stills + subtitle/audio audits (see
scorecard).

**Findings:**
- **R24-D1 (MODERATE-LOW, new): #23 face-floor refit solos the lead**
  (see §2). Partner lost; floor still missed (234px); subtitle clearance
  only ~6px.
- **R24-D2 (LOW, new): wave has no recovery phase** (see §3). Arm holds
  raised to the shot end.
- **R24-D4: REFUTED** (see §8). Not a defect.
- No other half-cut heads (all scanned discs edge-touch False except the
  ECU's grammar cut), no hidden faces, no floating props, no broken
  staging, no dressing occlusions in any changed shot. The dark beam at
  the top edge of #23/#26 is a pre-existing foreground dressing element,
  not new.
- The #24/#25 reframes are coherent improvements in margin/depth, not
  defects. The #11/#13 reframes preserve their compositions.

## 12. HOLDS (Loop 02)

| Hold | Result |
|------|--------|
| Birds-eye (#6) | HOLDS by byte-identity |
| Puddle rain-gate (#0) | HOLDS by byte-identity |
| Sit persistence (#12/#13) | HOLDS (#12 byte-identical; #13 reframe only) |
| F1 transfer (#18) | HOLDS by byte-identity |
| Shield / walk (#9) | HOLDS by byte-identity |
| Elder stoop (#17–#20) | HOLDS by byte-identity |
| Roof dome (#12) | HOLDS by byte-identity |
| Hanging pots / lamp (#17/#19) | HOLDS by byte-identity |
| R19-D1 lamp / R19-D2 key-bag | HOLDS (byte-identical / reframe only) |
| R20-D1 ECU geometry | HOLDS + TIGHTNESS RESTORED (see §5) |
| Front-view arms (#0 f48) | HOLDS by byte-identity |
| Subtitles / TTS cache | HOLDS (voice WAVs byte-identical; see scorecard) |
| Audio structure | HOLDS + foley gate verified (see §10) |
| R22-D1 guard (#26) | HOLDS (3 whole heads, all 73 frames) |
| #15/#16 object inserts | HOLDS by byte-identity |
| End card (#28) | HOLDS by byte-identity (vs R23 #27) |

## 13. R25 FIX ORDER (Loop 02 items)

1. **R24-D1:** face-floor refit must preserve the reaction partner when
   the floor can't be reached anyway; re-measure (2 discs in #23,
   subtitle clearance >20px). The 320px floor needs the `_standing_box`
   drawn-geometry rework or an honest restatement — do not carry "320px"
   as an open target without that rework.
2. **R24-D2:** wave recovery phase — the arm should lower after the
   event window. Re-measure the hand-region curve past the window.
3. **Polish (carried):** flue/kettle, squash beyond the strike,
   shackle-beat, beard integration, birds-eye subject size, burst
   variety (needs a 2nd strike in a test script), weather systems.
4. **Awaiting Mai (do not re-nag):** BGM, listening verdict, fingers.
5. **Closed, no action:** R24-D4 (refuted — key visible in all 29 ECU
   frames); ECU lock size (fixed by the tightness restoration).
