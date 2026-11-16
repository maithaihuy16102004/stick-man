# Loop 01 — R22 Scorecard (STRICT rubric: absolute resemblance to RicksClips reference frames only)

**Renders scored.** R22: `req_51209f418a59` (1426 frames, 15 shots, 1920×1080 24fps,
CREATIVE_REVIEW_REQUIRED). Control: R21 `req_92bfac980854` (1426 frames, identical
timeline — TTS cache-pinned, so shot/frame comparisons are exact). Loop 02 R22:
`req_d9fba13153f5` (2118 frames, 27 shots); control R21 `req_7fb12d9d28be`. R19
controls where noted: Loop 01 `req_020fca22ae34`, Loop 02 `req_db6a67ff9ca3`.

**Method.** Same reference set and evidence format as the R21 scorecard. Every claim
below was measured on DELIVERED FRAMES (probes in `r22_probes/`); code readings are
not evidence. Audio = sync/levels/structure only — pronunciation is UNVERIFIED (the
tester cannot listen). A claim not verifiable on delivered frames is NOT VERIFIED,
with the reason stated. Reference traits are those named in the R21 scorecard and the
FB reference study; there are no literal RicksClips frame grabs in the workspace.

**Diffmap (whole-loop, every frame, R21→R22, `diffmap_r22.json`,
`probe_diffmap_r22.py`).** Loop 01: **1033/1413** timeline frames differ — shots #3
(91, all), #5 (141, all), #6 (67, all), #7 (145, all), #8 (102, all), #9 (101, all),
#10 (96, all), #11 (129, all), #12 (76, all), #13 (84, all), #14 (1 frame, f0 only);
shots #0/#1/#2/#4 are byte-identical, and the 13 tail flat_frames (f1413–f1425) are
byte-identical (verified separately). Loop 02: **1069/2107** differ — #0 (1 frame, f48
only), #11, #12, #13, #14, #17, #18, #19, #20, #21, #22, #23, #24, #25 (all frames);
shots #1–#10 (except #0 f48), #15, #16, #26 byte-identical, and the 11 tail flat_frames
(f2107–f2117) byte-identical. Any claim requiring changes outside this footprint is
false; every hold below that rests on byte-identity cites this diffmap.

**Standard gates** (`probe_gates_r22.py`, `gates_r22.json`): both MP4s 1920×1080,
24/1 fps, video+audio streams; durations 59.42s / 88.25s. No black bars. Timelines
identical R21→R22. Subtitles byte-identical R21→R22 (L01: 7 cues, 28 phrases, max
phrase 30 chars; L02: 9 cues, 38 phrases, max 30 chars). No cut-off final line
(end-card frames viewed; L01 #14 f0 end card + hold, L02 #26 unchanged). Audio present
in both mixes.

## Scores

| Category   | R21 | R22 | Gate |
|------------|-----|-----|------|
| Camera     | 81  | 81  | 90   |
| Character  | 84  | 85  | 90   |
| Animation  | 87  | 87  | 90   |
| Environment| 82  | 83  | 90   |
| Effects    | 82  | 84  | 90   |
| Subtitles  | 84  | 84  | 90   |
| Audio      | 75  | 75  | 90   |

**No category at 90.** Character +1: the elder stoop is a genuine, visible,
multi-shot posture trait (closes a carried absent item). Environment +1: the teal
oval now reads as a roof dome (closes a carried absent item). Effects +2: ember
persistence closes a carried absent item and the dust tail visibly extends. Camera
unchanged: the #22 framing gain is cancelled by the new #25 half-cut-head defect
(R22-D1). Animation/Subtitles/Audio: no frame evidence moves them.

## Camera — 81 (R21: 81, unchanged)

PRESENT (reference traits, with frame evidence):
- Fixed camera within shots, angle change by cut: all shots hold a frozen crop
  (wall MAD 0.0 structure preserved; unchanged shots byte-identical).
- Diverse shot scales: unchanged set (MCU/establishing/reaction/strike MCU/object
  insert/tracking/OTS/medium/end card); birds-eye (Loop 02 #6, byte-identical) and
  ECU insert (Loop 02 #21, tighter — see below) exist.
- **#22 face-size floor — improvement, Loop 02 #22** (`probe_facefloor_r22.py`,
  `facefloor_r22.json`, stills `s22_r21_f58.png` / `s22_r22_f58.png`): lead Bé Tí
  face diameter **135px (R21) → 216px (R22), +60%**; Bà Tư 172 → 277px (+61%);
  both heads WHOLE, no half-cuts; An fully out. Viewed R22 f58: a coherent two-shot
  reaction, both faces readable, subtitle legible. The wide-reframe small-face
  problem is substantially reduced in this shot.
- **Loop 02 #21 ECU — no R20-D1 return, tighter framing** (`probe_ecu_r22.py`,
  `ecu_r22.json`, stills `ecu21_r21_f14.png` / `ecu21_r22_f14.png`): f14 face px
  48,372 (R19/R21) → **62,299** (R22, +29%); brass 7,169 → 7,156px, centroid
  (1506.5, 483.2) → (1520.2, 514.0), right margin 238 → 225px; head disc 62,199px
  @ cx 1097.1. Viewed: head at top, arm reaching to the brass key in the padlock,
  bag at her side — the same framing family, tighter. Lock+key centred and
  readable; no edge-cramming (R20: face 13px, brass cx 1670, margin 92).
- **Loop 02 #15/#16 object inserts — byte-identical to R21**, read correctly
  (#16: brass 11,361px, cx 891.8, face 0 — hands-only by design; see Loop 02
  coverage §9).
- Loop 01 reaction shots #11/#12: head geometry BYTE-IDENTICAL R21→R22
  (#11: d=241/208/226; #12: lead d=307) — the refit did not fire here, all heads
  whole, no solo framing. The feared Loop 01 solo outcome does NOT occur on
  delivered frames.

ABSENT (reference traits, with frame evidence):
- **R22-D1 (NEW DEFECT, moderate): Loop 02 #25 half-cut head.** The face-floor
  refit zooms to An (d=492) but leaves Bé Tí's head HALF-CUT at the right edge on
  all 72 frames (facefloor probe: disc (1892, 1011, d=178, edge-touch) at f36,
  shrinking 224 → 116px across the shot as it slides out; viewed `s25_r22_f36.png`:
  a sliver of face + one eye at the extreme right edge, Bà Tư fully out). R21 #25
  had 4 whole heads (d=101/189/191/203). The refit's keep-guard checks only lead
  enlargement, not the other heads' fully-in-or-fully-out status. See Loop 02
  coverage §9.
- The 320px face floor is NOT reached on delivered frames: #22 lead is 216px, not
  320px. The floor is a trigger, not a guarantee (safe_frame caps the refit).
  Loop 02 #20's refit produced NO gain (lead 229 → 223px, crop shifted only).
- #21's framing still cuts the head at the top edge (disc bbox y 0–171; lower face
  + one eye visible) — the R19/R21 framing family, tighter, not a fully centred
  reference composition. Not defected.
- Birds-eye subject too small (Loop 02 #6, byte-identical): the figure reads as a
  small red disc from above; the reference keeps the subject readable from height.
- ECU lock size (Loop 01 #4 insert, byte-identical): readable but the reference
  pushes object inserts tighter.

Score reasoning: unchanged. The #22 gain (+1 worth on its own) is cancelled by the
#25 regression (−1): one reaction shot better, one worse, one neutral (#20). The
floor target itself (320px) was not reached anywhere.

## Character — 85 (R21: 84)

PRESENT:
- PREMIUM_STICKMAN read holds — round heads (ratio 0.34), thick even outlines,
  oval eyes, small mouths, thin limbs with rounded joints, minimal hands, ground
  shadows; costume differentiation; child scale; 8 expression states visible
  across shots (all unchanged shots byte-identical; changed shots keep the same
  head geometry — head discs identical R21→R22 wherever the crop is unchanged).
- **Elder stoop — VERIFIED, closes the carried absent item**
  (`probe_stoop_dome_pots_r22.py`, `probe_dome_stoop2_r22.py`, `dome_stoop2_r22.json`,
  stills `s17_r21_f27.png` / `s17_r22_f27.png`): Loop 02 #17 — Bà Tư's head sits
  **+23 to +31px further forward of her planted feet** in R22 vs R21 (head−feet
  offset: f00 −21.5 → +7.9; f27 −13.2 → +9.4; f53 −8.6 → +22.3), while An's and
  Bé Tí's head discs are pixel-identical controls (cx 398.9 / 1387.5 both rounds).
  Viewed R22 #17 f27: torso leaning forward, head forward of hips, face readable;
  An/Bé Tí upright. Viewed #18 f47 (handover): the stoop HOLDS during the reach,
  Bà Tư leans into the handover, key at An's hand, no distortion. Viewed #19 f42:
  stooped, holding the key out, face readable. Viewed #20: stoop present, all
  heads whole. Face orientation is preserved (look compensation works — no
  head-angle distortion in any viewed frame).
- **Front-view arms follow the rig — VERIFIED, THIN** (see Animation): Loop 02 #0
  f48, the mid-turn front frame, now shows the right arm extended outward following
  the turn motion (R21→R22 diff 9,922px, ALL within the arm band below the head;
  stills `turn_f48_r21.png` / `turn_f48_r22.png`). The synthetic-hang gap is
  closed on this one frame.

ABSENT (unchanged unless noted):
- Fingers remain mitten-like with no articulated digits (Mai's decision pending —
  do not re-nag); gaze movement is subtle at full-frame distance (Mai: characters
  still read NPC-like, "chưa có hồn").
- **Stocky bulk — NOT perceptible** (see item 8, Loop 02 coverage §8): the sturdy
  width scale change produces +2px on Chú Sáu's ~20px shirt column (+8–11%) and
  ~1px on limbs — numerically real, visually imperceptible at delivered scale.
  Chú Sáu still reads via hat + beard, not bulk. A bulk treatment is R23 work.
- Front-view limbs: only ONE delivered frame (f48) exercises the rig-following
  arms; the sustained front hold has NO delivered-frame evidence (see Animation).
- Beard/hat reads are flat decals at close range (unchanged).

Score reasoning: +1 for the stoop — a genuine, visible, multi-shot
per-character posture trait, the first resting-posture differentiation in the
system. The front-view arms (1 frame) and the imperceptible stocky change do not
add further points.

## Animation — 87 (R21: 87, unchanged)

PRESENT (holds re-measured + new exercise):
- Speech-locked nod: Loop 01 #11 head discs IDENTICAL R21→R22
  (d=241/208/226, same positions) — the nod motion is untouched; the #11 pixel
  diff (median 19,629px) is body-width geometry only. Beat silence holds by
  identical head geometry (R21: beat range 0.6px, rim-strip 7/7 frozen).
- Walk swing: Loop 02 #9 byte-identical → envelope holds. Loop 01 #6 changed by
  sturdy geometry only (median 5,055px); the walk mechanism is untouched.
- Squash/stretch at hammer contact: **re-measured on the changed shot #3**
  (head-track probe, 17 frames f10–f26): Linh's head-disc track is IDENTICAL
  R21=R22 on ALL 17 frames (dip to cy 352.4 at f21 from ~290 baseline; diameter
  constant 245–248px; area 40.2–40.8K). The R22 effects overlay does not disturb
  the squash. HOLDS exactly.
- Rim-diff step structure: Loop 01 #12 head discs identical → holds.
- Sit persistence: Loop 02 #12 changed ONLY by the static dome pixels (constant
  3,130px/frame diff — the dome element); An's head disc in #13 identical
  (1021, 389, d=196). Sit holds.
- Shield disc (Loop 01 #7): changed by 1,673px median (0.08%) — body-width
  geometry only; the shield mechanism is untouched and the disc reads correctly
  in the viewed sweep frame.
- Birds-eye (Loop 02 #6): byte-identical → holds.
- **Front-view arms — VERIFIED, THIN** (`probe_turn_r22.py`, `turn_r22.json`):
  Loop 02 #0 f48 is the ONLY changed frame in the shot (diffmap: 1/122 frames).
  Head-disc track IDENTICAL R21=R22 (cx 1025.1 → 969.6 at f48 → 1015.5; cy dip
  317.6 at f48; area 31,202–31,693). The f48 R21→R22 diff (9,922px) lies ENTIRELY
  in the arm band below the head bottom. Viewed pair: R21 f48 arms hang in the
  fixed front pose; R22 f48 right arm extends OUTWARD to the side (hand separated
  from torso/bag, elbow out), following the rig's turn motion; no distortion,
  hand clear of the face. The turn exercise is now complete — but the evidence
  remains exactly ONE delivered frame (42ms).
- **Front HOLD — NOT VERIFIED on delivered frames.** Neither loop script declares
  CHARACTER_VIEW, so no delivered shot holds a front view. The builder's 72-frame
  hold proof is a synthetic probe render, not a loop draft. The hold mechanism
  may exist; it has no delivered-frame evidence. Recorded honestly, not scored.

ABSENT / NOT VERIFIED:
- Squash exists ONLY at the hammer strike: no squash on landings, sits, or impacts
  elsewhere (unchanged).
- No secondary motion (hair/cloth/bag sway), no anticipation/overshoot beyond the
  strike cycle, walk remains a single shared gait family.
- Front-view lean/arms: exercised for 1 frame only — thin, not full proof. The
  sustained hold is unverified on delivered frames (see above).

Score reasoning: no movement. The 1-frame arm improvement completes the turn
exercise but adds no new behaviour category; the absent list is untouched.

## Environment — 83 (R21: 82)

PRESENT:
- 12 archetypes + distinct dressing per location (unchanged); time-of-day identity
  (unchanged, byte-identical shots); cloud puffs (Loop 01 #5 changed by sturdy
  geometry only — the cloud shapes are untouched); kitchen readability (Loop 02
  #17/#19: stove, pots, lamp hold — see below); puddle rain-gate (Loop 02 #0:
  only f48 changed, the turn frame — the puddle band is untouched).
- **Teal oval = roof dome — VERIFIED, closes the carried absent item**
  (`probe_dome_stoop2_r22.py`, `dome_stoop2_r22.json`, stills `dome_r21_f40.png` /
  `dome_r22_f40.png`): Loop 02 #12 night frames. Dome-component geometry (shaded
  dome colour mask): R21 bbox y 246–364, bottom-row width 30px, bottom ratio
  **0.158**, widths tapering [70,68,52,32,30] — a full ellipse. R22 bbox y
  246–345, bottom-row width 142px, bottom ratio **0.747**, widths [152,150,148,
  142,142] — a flat chord. Viewed 2x crops: R21 shows a full ellipse bulging
  below the roofline (floating balloon read); R22 shows a FLAT BASE sitting
  exactly on the roofline with the highlight inside the upper half (roof-dome
  read). Day + night both fixed (builder stills; night verified here).
- **Hanging pots — visible + heads clear, HOLDS**
  (`probe_stoop_dome_pots_r22.py`, `stoop_dome_pots_r22.json`): the in-frame pot
  in #17 (stable component at (1440.6, 192.8), area 3878) and in #19 (1328.5,
  321.7, area 8547) are IDENTICAL in both rounds on all sampled frames; no head
  overlaps any pot or the lamp in any viewed frame of #17/#19 in either round.
  The keep_visible protection produces NO pixel change in these shots (the pots
  were already clear) — the protection is armed, not visibly exercised. Honest
  status: the latent gap is closed in code; the delivered frames show pots
  visible + heads clear, as in R21. (The probe's first-pass "overlaps" were
  false positives — the dark-pot mask matched head outlines/hair; the real pot
  components are the stable ones cited here.)

ABSENT (unchanged): clouds still carry the flat grey underside bar and read as
cut-outs; backgrounds remain flat-shaded with limited texture depth vs the
reference; no weather systems; flue pipe/kettle readability still weak (carried).

Score reasoning: +1. The dome fix is a visible, measured environment-read
improvement that closes a carried absent item. The pot protection is real but
unexercised on delivered frames, so it adds nothing further.

## Effects — 84 (R21: 82)

PRESENT (all localized measurements, Loop 01 #3 strike MCU unless noted;
`probe_effects_r22.py`, `effects_r22.json`):
- **Impact ring + star flash (HOLDS):** anvil-neighbourhood bright px R22
  f19/f20/f21 = 123/194/173 (R21: 124/199/173); gated, 0 at f06/f17/f22.
- **Speed lines (HOLDS, not re-measured with the hammer-centred method):** the
  line-drawing code is untouched in R22, the strike timeline is identical, and
  the impact overlay re-measures intact (ring/star above); the #3 diff is fully
  accounted for by sturdy + ember + dust pixels. The R21 hammer-centred
  measurement (f16/f17/f18 = 566/542/909) governs unchanged behaviour.
- **Ember persistence — VERIFIED, closes the carried absent item:** spark-mask
  track R22 stays elevated f32–f46 (773/833/834/898/1065/1289/1207/1064) vs R21
  (597/475/409/414/484/701/644/577); round components R22 f32=6, f34=4, f42=6,
  f46=6 vs R21 3/0/2/1; **R22 f48/f50/f52 EXACTLY equal R21** (486/477/358,
  identical component areas) — dots gone by f48. Air-window R21→R22 diff:
  f36–f48 ≈ 1.4K plateau (1383–1498), **f49+ = 0 exactly**. Viewed anvil crops
  (`anvil_r21_f46.png` / `anvil_r22_f46.png`): R22 f46 shows 4 round orange
  ember dots floating above the anvil; R21 f46 shows only thin ambient streaks.
  Dots persist through ~f47 (R21: gone by ~f34). VERIFIED.
- **Dust tail — PARTIAL, extended:** dust-band R21→R22 diff f19–f35 all >0
  (2,555 growing to 20,715 at f28, ~17–20K through f35), **f36+ = 0 exactly** —
  dust present through the full 18-frame gate (contact f18.3 + 18 = f36.3).
  Viewed anvil crops at f28 (`anvil_r21_f28.png` / `anvil_r22_f28.png`): R22
  shows a soft tan haze around the anvil base; R21's floor is clean. BUT the
  strong phase is short: tan-lift R22 f19–f23 = 2127/2055/2105/2713/2530,
  decaying to near-baseline by f24–f26 (924/810/747 vs baseline 572–583). Strong
  ≈ 5–6 frames (R21: ~4), then faint haze to f36. The "10+ strong frames" target
  was NOT met. PARTIAL.
- **Debris variety (HOLDS):** f40 identical [244,883] (variety holds); f28/f32
  fewer ground components in R22 (n=0/3 vs 2/6) — consistent with dots staying
  airborne instead of landing early.
- **Glow pulse (HOLDS):** tan-lift peak structure preserved (f22–f23 stronger in
  R22: 2713/2530 vs R21 1712/825).
- **Animated smoke (HOLDS):** Loop 01 #5 changed by sturdy geometry only; the
  plume mechanism is untouched.

ABSENT / NOT VERIFIED:
- Dust strong phase past ~f24 (see above — faint haze, not strong puffs, to f36).
- No impact shake (forbidden by the D2 fixed-camera rule — correctly absent,
  noted not defected); no weather systems; burst variety ACROSS strikes still
  untestable (one strike cluster per window in #3).

Score reasoning: +2. Ember persistence fully closes a carried absent item (+1);
the dust tail visibly extends to the full gate with a readable haze (+1), held
back from more by the short strong phase. The reference's effects still read
bigger and longer.

## Subtitles — 84 (R21: 84, unchanged)

PRESENT: subtitle JSONs byte-identical to R21 (Loop 01: 7 cues, 28 phrases;
Loop 02: 9 cues, 38 phrases); short-phrase splits, one font size, max 2 lines,
≤30 chars per phrase, no overflow (verified by byte-identity + viewed frames:
"hóa ra là kho báu của mấy" in #22, "không phải cánh cửa nào cũng" in #25,
"chỉ có nhà Bà Tư thôi." in #14 — all inside the frame, legible). Windows align
to voice lines (same cache-pinned durations → same windows; timelines identical).

ABSENT (unchanged): no karaoke/word-highlight (ruled out); no speaker-colour
differentiation; subtitles occasionally overlap lower bodies/feet though always
legible; no on-screen text integration beyond subtitles + end card.

Score reasoning: no movement — byte-identical.

## Audio — 75 (R21: 75, unchanged)

PRESENT (structure/sync/levels only):
- **Voice pinning / TTS cache — VERIFIED again.** R22 voices_manifest: Loop 01
  cache hits 7/7, misses 0; Loop 02 hits 9/9, misses 0; all lines `cached:
  true`. Loop 01: all 8 audio files byte-identical to R21.
- **Loop 02 mix: one footfall shifted, NOT a sync break**
  (`probe_audio_diff_r22.py`): `footsteps.wav` + `mix.wav` differ ONLY in seconds
  67.7–69.21 (max abs diff 1867/32768 ≈ 5.7% FS; per-second max 1861/1867/1051
  at s67–69, 0 elsewhere; same length 4,236,000 samples @48kHz) — inside shot
  #20 (66.4–70.2s). Foley placements identical 112/112, per-shot counts
  identical, gain −24.0 both, unresolved shots {0, 6} identical;
  restraint_attempts differ only in float noise (3rd decimal). Interpretation:
  one footfall's rendered sample shifted within #20 (consistent with the stoop
  geometry change). 86.7 of 88.25s bit-identical. Honest caveat: the exact
  footfall time shift is not in the JSON; the placement data says no placement
  moved.
- Footstep foley structure unchanged otherwise.

ABSENT / UNVERIFIED:
- **Pronunciation UNVERIFIED** — the tester cannot listen. No claim about voice
  naturalness, tone, or correct Vietnamese pronunciation. Mai's listening verdict
  on the audition packs is still awaited.
- **No BGM** — script BGM is NONE; the BGM decision is awaiting Mai. The reference
  uses music beds; these renders have none.
- No per-character voice differentiation evidence on the tester's side; SFX remain
  sparse (2 per loop script); no foley beyond footsteps + scripted SFX; no combat
  SFX (combat system is visual-only in phase 1 — not exercised by the loop scripts).

Score reasoning: no movement — the delivered mix is bit-identical except one
shifted footfall sample; pinning holds.

## Holds summary (all re-verified on delivered frames)

| Hold | Result |
|------|--------|
| R19-D1 lamp visibility (#17 L02) | HOLDS (lamp visible + clear, both rounds; pots identical) |
| R19-D2 key/bag clearance (#11 L02) | HOLDS (shot changed by sturdy geometry only; no occlusion in viewed frame) |
| R20-D1 ECU reframe (#21 L02) | HOLDS + tighter (see Camera; no return of the defect) |
| #15/#16 insert framing | HOLDS (byte-identical to R21) |
| Speech-locked nod beat (#11 L01) | HOLDS (head discs identical R21→R22) |
| Walk swing envelope (#6 L01 / #9 L02) | HOLDS (#9 byte-identical; #6 sturdy geometry only) |
| Squash dip + constant head diameter (#3 L01) | HOLDS, re-measured: cy track identical all 17 frames, diam 245–248 |
| Rim-diff step structure (#12 L01) | HOLDS (head discs identical) |
| Sit persistence (#12/#13 L02) | HOLDS (#12 dome-only diff; #13 head disc identical) |
| Child scale | HOLDS (head discs identical wherever the crop is unchanged) |
| D12 kitchen readability | HOLDS (stove/pots/lamp viewed, both rounds) |
| Shield disc (#7 L01) | HOLDS (0.08% diff, mechanism untouched, viewed) |
| Birds-eye (#6 L02) | HOLDS by byte-identity |
| Night identity | HOLDS + dome fixed (see Environment) |
| Puddle rain-gate (#0 L02) | HOLDS (only f48 changed — the turn frame) |
| Animated smoke + cloud puffs (#5 L01) | HOLDS (sturdy geometry only) |
| Ring + star (#3 L01) | HOLDS (re-measured, gated) |
| Speed lines (#3 L01) | HOLDS (not re-measured hammer-centred; mechanism untouched, overlay intact) |
| Debris variety / glow pulse (#3 L01) | HOLDS (re-measured) |
| Front-view lean | EXERCISED, thin (1 frame, f48 — arms now follow the rig; hold unverified) |
| F1 give_to tracking (#18 L02) | HOLDS (stoop holds through the handover; transfer viewed at f47) |
| Subtitles / TTS cache / mix | HOLDS (byte-identical; 7/7 + 9/9 cache hits; one footfall sample shifted) |
| contact_audit / staging_duplication_audit | Same verdicts as R21 (pre-existing, NOT regressions) |

## New defects (R22)

- **R22-D1 (MODERATE): Loop 02 #25 — half-cut head + lost reaction context.**
  The R22-5 face-floor refit zooms to a solo lead close-up (An d=492) and leaves
  Bé Tí's head half-cut at the right edge on all 72 frames, with Bà Tư fully out
  (facefloor probe + viewed `s25_r22_f36.png`). R21 #25 had 4 whole heads. The
  refit's keep-guard checks only lead enlargement, not the other heads'
  fully-in-or-fully-out status. R23 must make the refit respect rule 2 for
  non-lead heads or reject the refit when it clips a head.
- No other new defects. New-defect sweep: every changed shot was measured and/or
  viewed at contact-sheet scale (L01 #3/#5/#6/#7/#8/#9/#10/#11/#12/#13/#14-f0;
  L02 #0-f48/#11/#12/#13/#14/#17/#18/#19/#20/#21/#22/#23/#24/#25). No other
  half-cut heads, hidden faces, floating props, or broken staging. The #21 ECU
  tightening and the #22 two-shot reframe are improvements, not defects. The
  #20 crop shift (no face gain) is a neutral outcome, not a defect.

## Per-item verdicts (R22 order)

| # | Item | Verdict |
|---|------|---------|
| 1 | Ember persistence (#3 L01) | **VERIFIED** — dots through ~f47, gone by f49; viewed f46 |
| 2 | Hanging-pot keep_visible (#17/#19 L02) | **VERIFIED (hold)** — pots visible, heads clear; protection armed, no pixel change |
| 3 | Elder stoop (#17–#21 L02) | **VERIFIED** — head +23–31px forward of planted feet; face readable; others upright |
| 4 | Teal oval = roof dome (#12 L02) | **VERIFIED** — flat base on roofline, bottom ratio 0.158 → 0.747 |
| 5 | #22 face-size floor | **PARTIAL** — lead 135 → 216px (+60%), whole heads; 320px floor NOT reached; #25 regressed (R22-D1) |
| 6 | Front-view arms + hold (#0 L02) | **VERIFIED-THIN (arms, 1 frame)** / **NOT VERIFIED (hold, no delivered frames)** |
| 7 | Dust tail (#3 L01) | **PARTIAL** — extended to f36, visible haze; strong phase ~5–6 frames, not 10+ |
| 8 | Stockier read (#14 L02, Ông Ba L01) | **PARTIAL** — mechanism +2px on torso column; no perceptible read at delivered scale |
| 9 | Regression hunt | **1 NEW DEFECT (R22-D1, moderate)**; ECU no return; #15/#16 hold; no other defects |

## R23 fix order

1. **R22-D1:** make the face-floor refit respect fully-in-or-fully-out for
   non-lead heads (or reject the refit when it clips one); re-measure #25 (must
   show no edge-touching head) and #22 (must keep the gain).
2. **Face floor calibration:** the 320px floor was not reached on delivered
   frames (216px in #22; no gain in #20). Either reach it within safe_frame's
   rules or restate the floor honestly as the achievable trigger value.
3. **Front-view hold:** add a front-facing shot to the test script
   (CHARACTER_VIEW: front) so the hold + front-view arm gestures get
   delivered-frame evidence beyond 1 frame.
4. **Stocky bulk treatment:** widen the torso silhouette, not just line width
   (+2px is imperceptible); Chú Sáu must read stockier than An at delivered
   scale.
5. **Dust strong phase:** 10+ strong frames, not 5–6 + faint haze.
6. **Polish (carried):** flue pipe/kettle readability, squash beyond the strike,
   ECU lock size, weather systems, shackle-beat richness, across-strike burst
   variety (needs a second strike in the test script).
7. **Awaiting Mai (do not re-nag):** BGM decision, listening verdict (audition
   packs), fingers keep/remove.
