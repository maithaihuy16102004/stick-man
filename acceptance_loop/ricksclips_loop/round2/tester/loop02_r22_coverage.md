# Loop 02 — R22 Coverage (stoop, dome, pots, face floor, front arms, ECU + regression hunt)

**Renders.** R22: `req_d9fba13153f5` (2118 frames, 27 shots, 1920×1080 24fps,
CREATIVE_REVIEW_REQUIRED). Control: R21 `req_7fb12d9d28be` (2118 frames, identical
timeline — TTS cache-pinned: 9/9 cache hits, 0 misses). R19 control where noted:
`req_db6a67ff9ca3`. Probes in `r22_probes/` (`probe_diffmap_r22.py`,
`probe_facefloor_r22.py`, `probe_ecu_r22.py`, `probe_turn_r22.py`,
`probe_stoop_dome_pots_r22.py`, `probe_dome_stoop2_r22.py`,
`probe_stocky_r22.py`, `probe_gates_r22.py`, `probe_audio_diff_r22.py`).
**Do not score** any other job dir.

**Diffmap (every frame, all 27 shots, R21→R22).** 1069/2107 timeline frames differ,
in 15 shots: #0 (1 frame, f48 only), #11, #12, #13, #14, #17, #18, #19, #20, #21,
#22, #23, #24, #25 (all frames). Shots #1–#10 (except #0 f48), #15, #16, #26 are
byte-identical, including the 11 tail flat_frames (f2107–f2117, verified separately).
Per-shot median diffs: #0 0 (max 9,922 @ f48) · #11 4,968 · #12 3,130 (constant —
the static dome) · #13 4,855 · #14 3,971 · #17 34,953 · #18 79,270 · #19 82,864 ·
#20 201,216 · #21 1,398,498 · #22 2,015,574 · #23 103,907 · #24 35,039 · #25
2,028,794. The ~2M-px medians in #22/#25 are whole-frame crop changes (the face-floor
refits); the ~1.4M in #21 is the ECU crop tightening; the rest are character-geometry
changes (stoop/sturdy) at 4K–200K px. Everything not listed here is byte-identical to
R21, and holds below that rest on identity cite this diffmap.

**Shot map (flat-frame ranges, verified from timeline.json).** #0 tracking 0–121 ·
#1 establishing 122–208 · #2 medium 209–304 · #3 medium 305–429 · #4 medium 430–512 ·
#5 close_up 513–603 · #6 establishing (birds-eye) 604–622 · #7 medium 623–699 · #8
establishing 700–762 · #9 tracking 763–825 · #10 medium 826–897 · #11 medium 898–993 ·
#12 close_up 994–1073 (dome shot) · #13 reaction 1074–1162 · #14 medium 1163–1291
(Chú Sáu) · #15 object_insert 1292–1332 · #16 object_insert 1333–1359 · #17 medium
1360–1413 (kitchen) · #18 shot_reverse_shot 1414–1508 (HAND_OVER) · #19
shot_reverse_shot 1509–1592 · #20 reaction 1593–1685 · #21 extreme_close_up 1686–1714
(29f) · #22 reaction 1715–1831 (117f, face-floor shot) · #23 reaction 1832–1896 · #24
medium 1897–1961 · #25 reaction 1962–2034 · #26 establishing 2035–2106.

## 1. ELDER STOOP (#17/#18/#19/#20/#21) — VERIFIED

**Claim:** Bà Tư reads stooped (torso leaning forward, head forward of hips) in every
window including the #18 handover, while An/Bé Tí/Chú Sáu stay upright, and her face
stays readable.

**Measurement** (`probe_dome_stoop2_r22.py`, `dome_stoop2_r22.json`; head discs from
the face-fill mask; feet = dark components in the ground band of Bà Tư's column,
#17 same crop both rounds). Head-minus-feet offset (head cx − feet midpoint x):

| #17 frame | R21 head cx | R21 offset | R22 head cx | R22 offset | Swing |
|-----------|-------------|------------|-------------|------------|-------|
| f00 | 734.1 | −21.5 | 762.1 | +7.9 | +29.4 |
| f27 | 744.8 | −13.2 | 771.8 | +9.4 | +22.6 |
| f53 | 752.9 | −8.6 | 780.9 | +22.3 | +30.9 |

Controls: An's head disc is pixel-identical both rounds (cx 385.3/398.9/411.8 at
f00/f27/f53); Bé Tí's is pixel-identical (1682.4/1387.5/1281.1). Only Bà Tư's head
moved (+28px), with her feet planted — a rotation (lean), not a staging translation.
Head diameter unchanged (164–165px); head cy only +2–3px (the lean is forward, not
downward, as designed).

**Viewed frames** (stills `s17_r21_f27.png` / `s17_r22_f27.png` + /tmp views of #18
f47, #19 f42, #20 f46): R21 #17 f27 Bà Tư UPRIGHT, head above hips; R22 #17 f27
leaning forward, head forward of hips, face readable, An/Bé Tí unchanged upright.
R22 #18 f47 (handover): Bà Tư leans INTO the reach, stoop holds during the event
window, key at An's hand, no distortion. R22 #19 f42: stooped, holding the key out,
face readable. R22 #20 f46: stoop present, all heads whole. **VERIFIED.** The
first-pass offset metrics (head-minus-legs/torso bands) were confounded by the
moving column window and gesture ink and are discarded; the head-vs-planted-feet
measurement above + the viewed frames govern.

## 2. HANGING-POT keep_visible (#17/#19) — VERIFIED (hold; protection unexercised)

**Claim:** the 3 hanging pots are visible AND no character head is hidden behind
dressing.

**Measurement** (`probe_stoop_dome_pots_r22.py`, `stoop_dome_pots_r22.json`): the
in-frame pot in #17 is a STABLE component at (1440.6, 192.8, area 3878) identical in
both rounds on all sampled frames; the #19 pot at (1328.5, 321.7, area 8547) is
likewise identical. Exactly ONE pot is visible in the #17/#19 crops (top-right by
the window); the other two pots (world x −4.6/−2.6) fall outside these framings. No
head overlaps any pot or the lamp in any viewed frame of #17/#19 in either round;
the lamp (beige shade + dark pole behind Bà Tư) is visible and clear in both rounds.

**Honest status:** the keep_visible protection produces NO pixel change in these
shots — the pot pixels are byte-identical R21→R22 (the #17/#19 diffs are Bà Tư's
stoop). The protection is armed, not visibly exercised: the delivered frames already
showed pots visible + heads clear in R21. The latent gap (pots classified as wall
trim, unprotected by the dressing loop) is closed in code; the delivered-frame claim
"pots visible AND heads clear" HOLDS. (The probe's first-pass "overlaps" were false
positives — the dark-pot mask matched head outlines/hair; the stable components
cited here are the real pots.) **VERIFIED as a hold.**

## 3. TEAL OVAL = ROOF DOME (#12) — VERIFIED

**Claim:** the dome reads as a roof dome sitting on the roofline, not a floating
balloon; the flat base meets the roofline.

**Measurement** (`probe_dome_stoop2_r22.py`, `dome_stoop2_r22.json`; shaded dome
colour mask (59,85,90)±20):

| Metric (#12 f40) | R21 | R22 |
|------------------|-----|-----|
| Dome bbox y | 246–364 | 246–345 |
| Bottom-row width | 30px | 142px |
| Bottom ratio (bottom / max width) | 0.158 | **0.747** |
| Bottom-5 row widths | [70,68,52,32,30] | [152,150,148,142,142] |

**Viewed 2x crops** (stills `dome_r21_f40.png` / `dome_r22_f40.png`, full-res cols
1000–1500 × rows 180–420): R21 shows a FULL ellipse, rounded bottom bulging BELOW
the roofline (floating balloon read); R22 shows a FLAT BASE sitting exactly on the
roofline, highlight inside the upper half (roof-dome read). The #12 diff is a
constant 3,130px/frame — the static dome element only. **VERIFIED.** (The first dome
mask failed — sampled colour (72,111,128)±25 missed the shaded dome pixels by 1 unit
on the green channel; the re-sampled mask above governs.)

## 4. #22 FACE-SIZE FLOOR (#22 + #20/#23/#25/#13; Loop 01 #9/#11/#12) — PARTIAL

**Claim:** the lead (Bé Tí) face is enlarged in #22 vs R21 (~231px reference in the
R21 record — An's head; Bé Tí's own R21 diameter was 135px); other heads fully in or
fully out, never half-cut.

**Measurement** (`probe_facefloor_r22.py`, `facefloor_r22.json`; face-fill discs,
static sky discs excluded by fixed position across frames):

| Shot (mid-frame) | R21 discs (cx, cy, d) | R22 discs (cx, cy, d) |
|------------------|----------------------|----------------------|
| #22 f58 | An (222,287,230), Bà Tư (585,401,172), Bé Tí (1156,433,135) | Bà Tư (341,646,277), Bé Tí (1211,694,216); An OUT |
| #23 f32 | (629,470,313), (1182,639,280), (1685,724,271) | (629,470,313), (1228,643,279), (1685,724,271) |
| #25 f36 | (600,348,101), (926,297,189), (1331,403,191), (1678,468,203) | (279,853,351 = sun), An (976,767,492), Bé Tí (1892,1011,178, **CUT**) |
| #20 f46 | (265,286,229), (947,395,159), (1270,431,132) | (362,288,223), (973,397,158), (1270,431,132) |
| #13 f44 | 5 discs incl. (1021,389,196) | identical (within gesture noise) |
| L01 #11 f64 | (239,490,241), (752,497,208), (1542,700,226) | **identical** |
| L01 #12 f38 | (452,472,307), (1320,491,204), (1746,667,179) | **identical** |
| L01 #9 f50 | 3 discs d≈182 | 3 discs d≈182, all whole |

**Judgments:**
- **#22 — IMPROVED.** Lead Bé Tí 135 → 216px (+60%); Bà Tư 172 → 277px (+61%);
  both heads whole; viewed R22 f58 (`s22_r22_f58.png`) is a coherent two-shot
  reaction with readable faces. BUT the 320px floor was NOT reached (216px) — the
  floor is a trigger, not a guarantee. An is fully out (acceptable: the two-shot
  reads well).
- **#25 — REGRESSED (R22-D1, moderate).** The refit zooms to a solo An close-up
  (d=492) and leaves Bé Tí's head HALF-CUT at the right edge on ALL 72 frames
  (edge-touch at f00/f24/f36/f48/f71; diameter shrinking 224 → 116px as the head
  slides out); Bà Tư fully out. Viewed `s25_r22_f36.png`: a sliver of face + one
  eye at the extreme right edge. R21 #25 had 4 whole heads. The refit breaks the
  group reaction framing and violates fully-in-or-fully-out.
- **#20 — NO GAIN.** Crop shifted (+97px on the lead disc), lead face 229 → 223px
  (−3%). All heads whole. Neutral outcome, not a defect.
- **#23/#13 — UNCHANGED.** No refit; all heads whole; healthy diameters.
- **Loop 01 #9/#11/#12 — UNCHANGED, no solo framing.** Head geometry byte-identical
  R21→R22; all heads whole. The feared solo outcome does not occur in delivered
  Loop 01. (The builder's solo-framing note concerned a helper-render timeline,
  not the delivered Loop 01 timeline.)

**PARTIAL.** The floor mechanism works in #22 (big enlargement, whole heads) but
misses its 320px target and regresses #25. R23 must gate the refit on the other
heads' fully-in-or-fully-out status.

## 5. FRONT-VIEW ARMS (#0 turn) — VERIFIED-THIN (arms) / HOLD NOT VERIFIED

**Claim:** the mid-turn front frame (~f48) shows arms following the motion (not
still hanging arms as in R21); the front hold persists.

**Measurement** (`probe_turn_r22.py`, `turn_r22.json`): #0 has EXACTLY ONE changed
frame (diffmap: f48 only, 9,922px). Head-disc track IDENTICAL R21=R22 (cx 1025.1 →
969.6 at f48 → 1015.5; cy dip 317.6 at f48; area 31,202–31,693). The f48 diff lies
ENTIRELY within the arm band below the head bottom.

**Viewed pair** (stills `turn_f48_r21.png` / `turn_f48_r22.png`): R21 f48 arms hang
in the fixed front pose; R22 f48 right arm extends OUTWARD to the side (hand
separated from torso/bag, elbow out) — the arm follows the rig's turn motion; no
distortion, hand clear of the face. Viewed f100 (turn aftermath): An stands in
profile walking, coherent, no oddity. **Arms VERIFIED, THIN** — exactly one
delivered frame (42ms).

**Hold NOT VERIFIED on delivered frames.** Neither loop script declares
CHARACTER_VIEW, so no delivered shot holds a front view. The builder's 72-frame
hold proof is a synthetic probe render, not a loop draft. The hold has no
delivered-frame evidence and is not scored. (The turn probe's full-width arm_ink
measurement was background-dominated and is discarded.)

## 6. STOCKY READ (#14 Chú Sáu; Loop 01 Ông Ba) — PARTIAL

**Claim:** the sturdy build reads stockier than slim/standard characters at
delivered scale. The builder calls this PARTIAL already.

**Measurement** (`probe_stocky_r22.py`, `stocky_r22.json`; bright-shirt column
width, Chú Sáu's torso, #14 f64): R21 shirt spans 24/18/12/10px at y=400/450/500/
550 → R22 26/20/14/11px — **+2px (+8–11%)**, matching the 1.15 → 1.25 width-scale
change. Head discs identical both rounds. (The first torso-width method saturated
at the ±150px window on background ink and is discarded; the leg scanlines were
unmeasurable against the night ground.)

**Viewed pair** (#14 f64, R21 vs R22): indistinguishable at delivered scale. Chú
Sáu reads as "the man with the straw hat and beard" — his identity comes from
hat + beard, not bulk. His torso column and limbs are ~1–2px wider in R22, below
the threshold of a perceptible stockier read. **PARTIAL** — mechanism verified
numerically, no perceptible read. A bulk treatment (torso silhouette, not line
width) is R23 work.

## 7. ECU #21 — NO R20-D1 RETURN (tighter framing)

**Claim to check:** all 29 frames changed vs R21 (Bà Tư's stoop shifts the insert
anchor): head must stay in frame, lock+key visible and correctly placed, no return
of R20-D1 (head out, key pushed to the edge).

**Measurement** (`probe_ecu_r22.py`, `ecu_r22.json`; face + brass masks as in R21):

| Metric (#21 f14) | R19 | R21 | R22 |
|------------------|-----|-----|-----|
| Face px | 48,372 | 48,372 | **62,299** |
| Brass px (lock region) | 7,169 | 7,169 | 7,156 |
| Brass centroid | (1506.5, 483.2) | (1506.5, 483.2) | (1520.2, 514.0) |
| Brass right margin | 238px | 238px | 225px |
| Head disc | 48,289 @ cx 1086.4 | 48,289 @ cx 1086.4 | 62,199 @ cx 1097.1 |

Series: R22 face range 60,426–64,741 (R19/R21: 45,540–49,716); brass cx range
1341.8–1553.0; margin min 181 (R19/R21: 194). **Viewed** (`ecu21_r22_f14.png` vs
R21 still): head at top of frame, arm reaching to the brass key in the padlock on
the coop door, bag at her side — the same framing family, tighter. Head MORE
present, still cut at the top edge (y=0, as in R19/R21). Lock+key centred and
readable. **No R20-D1 return (R20: face 13px, brass cx 1670, margin 92). No
regression.** The 29-frame change is the stoop-shifted anchor + tighter crop, not
a framing break.

## 8. #15/#16 OBJECT INSERTS — BYTE-IDENTICAL, READ CORRECTLY

#15 and #16 are byte-identical to R21 on all frames (diffmap). #16: brass 11,361px
centred (cx 891.8), face 0 — hands-only by design, key gripped beside the bag,
readable. No regression. (The R22-5 refit does not apply to object inserts, and
the R21 dressing-skip for deferred-insert shots is undisturbed.)

## 9. REGRESSION HUNT + NEW-DEFECT SWEEP

**Sweep method:** every changed shot measured and/or viewed at contact-sheet scale
(R22 mid-frames: #0 f48/f100, #11 f48, #12 f40, #13 f44, #14 f64, #17 f27, #18 f47,
#19 f42, #20 f46, #21 f14, #22 f58, #23 f32, #24 f32, #25 f36) + the facefloor
head audit (all reaction/medium shots, both loops) + the diffmap footprint.

**Findings:**
- **R22-D1 (MODERATE, new): #25 half-cut head + lost reaction context** (see §4).
  The only new defect found.
- #20 crop shift with no face gain: neutral, not a defect.
- #21 ECU tightening: improvement-family, not a defect (see §7).
- #22 two-shot reframe: improvement, not a defect (see §4).
- No other half-cut heads (facefloor audit: all other sampled discs edge-touch
  False), no hidden faces, no floating props, no broken staging, no dressing
  occlusions in any changed shot. The dark beam at the top edge of #22/#25 is a
  pre-existing foreground dressing element (present in R21 framings too), not new.
- The #25 defect is the ONLY regression; it is attributable to the R22-5 refit
  mechanism (keep-guard checks lead enlargement only).

## 10. HOLDS (Loop 02)

| Hold | Result |
|------|--------|
| Birds-eye (#6) | HOLDS by byte-identity |
| Puddle rain-gate (#0) | HOLDS (only f48 changed) |
| Sit persistence (#12/#13) | HOLDS (#12 dome-only diff; #13 head disc identical) |
| F1 transfer (#18) | HOLDS (stoop holds through the handover; transfer viewed at f47) |
| Shield / walk (#9) | HOLDS by byte-identity |
| R19-D1 lamp / R19-D2 key-bag | HOLDS (see §§1–2) |
| Subtitles / TTS cache | HOLDS (byte-identical; 9/9 cache hits) |
| Audio structure | HOLDS (one footfall sample shifted in #20's seconds; placements identical — see Loop 01 scorecard Audio) |

## 11. R23 FIX ORDER (Loop 02 items)

1. **R22-D1 (#25):** refit must respect fully-in-or-fully-out for non-lead heads.
2. **Face floor calibration:** 320px not reached (216px in #22; no gain in #20).
3. **Front-view hold:** a CHARACTER_VIEW: front shot in the test script.
4. **Stocky bulk treatment** for Chú Sáu.
5. **Polish (carried):** flue/kettle, squash beyond the strike, ECU lock size,
   weather, shackle-beat, across-strike variety.
6. **Awaiting Mai (do not re-nag):** BGM, listening verdict, fingers.
