# Loop Test 01 — Round 7 Scorecard (independent tester)

- Draft: job `req_3ee64748a857`, rendered 2026-11-15 via the standard
  flow (validate → analyze → preflight → draft). MP4: 32,865,949 bytes,
  1920×1080, 24 fps, 62.08 s. Verdict: TECHNICAL_PASS /
  CREATIVE_REVIEW_REQUIRED. Script hash `1fe762f0…` (same Loop Test 01
  script as R1–R6; Linh / Ông Ba / Bé Nam; 4 scenes).
- Shot map (17 shots, from `timeline.json`): #0 medium_close_up
  SC01_SH02 4.8 s; #1 establishing SC01_SH01 3.21; #2 reaction 3.57;
  #3 medium_close_up SC02_SH02 3.8 (**strike**); #4 object_insert
  SC02_SH03 1.0 (**insert**); #5 establishing SC02_SH01 3.21 (**lift**);
  #6 reaction 3.55; #7 tracking 2.8; #8 over_the_shoulder SC03_SH01 3.38
  (**shield**); #9 reaction 3.74; #10 medium SC03_SH02 4.31
  (**pedestal**); #11 medium 4.2; #12 medium SC04_SH01 4.38; #13 reaction
  SC04_SH02 5.15; #14 reaction 3.58; #15 medium 3.92; #16 establishing
  end card 3.0.
- Reference: `acceptance_loop/cinematic_upgrade/RICKSCLIPS_REFERENCE_DOSSIER.md`
  (browser observation 2026-11-13, two Shorts). Deliberate differences
  are NOT scored as defects: 16:9, first-person per-character voices,
  head ratio 0.34, short-phrase subtitles (not karaoke). Fingers and
  head-ratio variation are weighted lightly (open decisions with Mai).
- Scale (same as R6): 90+ matches the reference; 70–89 recognizably
  close; 50–69 partial; 30–49 weak; <30 mostly absent/broken. Whole
  numbers. No category reaches 90.

## Scores

| Category | R6 | R7 | Δ |
|---|---|---|---|
| Camera | 62 | **68** | +6 |
| Character | 82 | **84** | +2 |
| Animation | 62 | **67** | +5 |
| Environment | 58 | **64** | +6 |
| Effects | 60 | **65** | +5 |
| Subtitles | 78 | **78** | 0 |
| Audio | 75 | **75** | 0 |

Nothing reaches 90. The stop-coding gate (≥90 in every category) is
not met.

---

## Round-7 claim verification (each claim checked against DELIVERED frames)

### 1. R6-D1 hammer-over-face — FIXED (strike window clean, all 91 frames)

Method: R6's metal-in-head-bbox series, recomputed for delivered shot
#3 (face-color head tracking; metal = near-grey pixels). Metal pixels
inside Ông Ba's head bbox hold at a flat 255 baseline for f0–f64 — the
entire HAMMER_STRIKE (f0–30), CRACK (f30–47) and EMIT (f47–65) spans.
No intrusion at any frame of the strike. During his retreat walk
(f65–90) the count flickers to 836–1,217 px on 7 frames; the f76 crop
(`ongba_head_f76.png`) shows this is his OWN grey hair cap + beard
moving inside the face bbox as he walks, not a prop. The hammer never
leaves Linh's zone (moving-metal tracking: hammer head x841–1070
throughout, Ông Ba's head x≥1265). Heads fully in frame for all 91
frames (Linh head y0 ≥ 44, never 0 — the R6 top-cut is gone; Ông Ba
y0 ≥ 293). The f50-equivalent worst frame of R6 has no counterpart:
the f45 mid-frame shows the hammer raised beside Linh with Ông Ba
clear at right. R6-D1: FIXED.
**BUT see R7-D1 below:** the same audit family now fails on the
striker's OWN face during the wind-up.

### 2. R6-D2 insert pan — FIXED (crop frozen, stone on anvil)

Wall pixel-identity across insert shot #4: left-wall zone MAD = 0.000
exactly for every frame pair (f0/f6/f12/f18/f23); right-wall MAD =
0.24 (glow-edge flicker only). Column-profile pan test (R6 method):
best match at dx=0 (MAD 0.77), worse at every shift including ±375
(1.41/2.83) — no pan, vs R6's ~375 px drift. Full-frame MAD 2.7–5.1
between frames is the glow/stone animation only. The stone rests ON
the orange workpiece on the anvil, centered, with a ramping warm halo
(`insert_strip.png`, f0→f23). R6-D2: FIXED. Residual: a large dark
claw hand enters from the bottom-right from f12 (Ông Ba's EMIT reach)
— the insert is no longer character-free (R2-C4 residual).

### 3. R6-D3 spark/contact timing — FIXED (pulse gated to contact)

Anvil ROI warm-pixel series (x900–1060/y480–580, R6's spark mask):
baseline 257 px flat f0–17, dip to 41 at f18 (hammer occludes the
workpiece), pulse f20–22 (493/401/500, ~2× baseline), baseline 257
again from f23 through f40. The strike produces exactly one pulse,
time-locked to contact (hammer bottom reaches the workpiece at f18–19,
see §5), lasting 3 frames (~0.125 s). No burst fires while the hammer
is away. R6-D3: FIXED. Note: the pulse is a glow flash on the
workpiece, not flying streaks — the streaks above the anvil are a
separate frozen texture (see R7-D4).

### 4. R6-D4 hat-brim layering — FIXED

Shot #12: Bé Nam stands well clear of Ông Ba (seated, far left); the
hat crop (`hat_s12b.png`) shows dome on brim, brim on head outline, no
gap, no overlap with any other head. No head-bbox overlap is measured
in any mid-frame (nearest head edges ≥ 60 px apart in #12). R6-D4:
FIXED.

### 5. Hammer contact (R5-A2 residual) — FIXED

Moving-metal tracking (hammer head = metal pixels not in the static
f0 mask): the hammer rises f1–f5, descends f16–f18, and at f18–19 its
component (4,925/4,310 px) MERGES with the static anvil metal — bottom
edge y=528/526, overlapping the workpiece bar (top y=509). The f18 crop in `hammer_anvil_crops.png` shows the hammer
head sitting ON the workpiece, slightly over-penetrating the slab face
rather than floating. The 15–17 px gap of R5/R6 is gone (gap ≤ 0).
R5-A2: FIXED.

### 6. Two-hand lift — PARTIAL (two-hand hold, but no rising lift)

TAKE span = shot #5 local f24–48. Crops (`lift_crops.png`): f22–26 the
stone sits on the anvil while Linh reaches; f30 the stone is in her
RIGHT hand only, at face height; f36 the left hand approaches the
stone's lower edge; f42–48 both hands flank the stone at chest/waist
(two-hand hold reads). So the hold half improved vs R6 (one-handed
~90% of span → two-handed for the last ~40%). BUT the lift itself does
not read: the stone pops from the anvil to face height between f26 and
f30 (no frame shows it travelling up from the surface), then LOWERS to
waist hold — the grasp-high→hold-low arc ATLAS caveated is exactly
what the frames show. No bend/reach-down, no rising motion. A viewer
sees a stone appear at her face and sink to her waist, not a lift.
R2-A3 lift half: still PARTIAL.

### 7. Shield — PARTIAL (real shield; crouch and protection still weak)

SHIELD span = shot #8 local f24–48. The shield is now a round wooden
disc: wood-mask bbox 296×296 px at f36–48 (x1312–1608, y635–931), with
plank seams and a dark boss (`shield_crops.png`) — vs R6's ~90 px grey
kite. BUT: (a) it scales from ~72 px at f30 to 296 px at f36 — a 4×
pop in 6 frames, reading as materializing rather than being raised
(R7-D3); (b) the crouch reads only as a slight knee bend / braced
stance in the OTS framing, not a clear crouch + lean-back; (c) Bé Nam
stands BESIDE the shield, fully visible — his head tucks behind Ông
Ba's shoulder, but his body is clear left of the disc, so the
"protected behind the shield" beat does not read; the shield guards
Ông Ba, with Bé Nam beside him. R2-A3 shield half: PARTIAL, improved.

### 8. Pedestal — PARTIAL (exists and glows; reads as a table, occluded)

Shot #10: the pedestal is lighter and taller than R6's dark crate, and
a stone-on-pedestal + glow moment EXISTS (EMIT f19–43; warm glow and a
pale stone shape visible behind Ông Ba's shoulder at f30,
`pedestal_f30_full.png`). BUT: (a) the structure reads as a small pale
TABLE (flat slab on thin legs), not a stone pedestal with base/shaft/
cap; (b) it sits right-of-center, mostly OCCLUDED by Ông Ba in this
shot — only its right portion peeks out; (c) the placement is not
acted — Linh stands at frame left, far from the pedestal, and the
stone appears there via the glow, the same teleport family as the
lift. R2-V1: PARTIAL (up from UNCHANGED).

### 9. Sky bar — FIXED (A/B vs R6)

R6 shot #0 top-right rows: 159/161/162/161/**98.4/92.6**/152/167 — the
dark band at y80–100. R7 shot #0: smooth 171→176, no dip; sky uniform
(144,180,217) left and right. Shot #1's top rows show terrain only, no
bar. R2-V2 residual: FIXED. All three R2-V2 artifact families are now
closed.

### 10. Pacing — IMPROVED (still short of the 5–6 s reference rhythm)

Content-shot durations (#0–#15): 4.8/3.21/3.57/3.8/1.0/3.21/3.55/2.8/
3.38/3.74/4.31/4.2/4.38/5.15/3.58/3.92 = 58.6 s, average **3.66 s**
(R6: 2.87 s). Zero content shots under 2 s except the deliberate 1.0 s
insert (R6: 8 of 20 under 2 s). Frame counts confirm the durations
(e.g. #13: 123 frames = 5.125 s). The merge did its job, but the
average is still ~2 s short of the reference ~5–6 s. R2-C6: IMPROVED,
not closed.

### 11. Grass tuft — VERIFIED (village fans, cave clean)

Shot #1 ground crop (`village_ground_s1.png`): a 5-blade fan of
varied height/lean at the road edge by Linh's feet. Cave floor crops
(#8/#10): no tufts on rock — the outdoor-only gating holds. The tuft
reads as grass, distinct from the old "v" artifact. (The thin
horizontal ground strokes under feet persist separately — R2-H4.)

### 12. Child brow + blink — FIXED (both)

Brows (two-pass fit: eye band first, brow zone above eye-top,
least-squares per component; full table in `brow_fits2.json`). Bé Nam
slants in ALL 10 shots where he appears with a visible face: #1
−17.4/+13.6, #2 −14.2/+12.6, #7 −13.6/+13.6, #8 −13.3/+12.5, #10
−12.2/+11.6, #11 −13.6/+13.6, #12 −15.2/+14.2, #13 −12.8/+12.2, #14
−15.2/+14.5, #15 −15.3/+12.7 — vs R6's 0.0° in three shots. Visually
confirmed in the #2 and #12 hat crops (worried slant under up-gaze).
Linh slants in 11/14 face shots (11.6–14.9°); flat-neutral in #6/#8/#9
(verified genuine neutral in `linh_brow_s6.png`/`linh_brow_s9.png`).
Ông Ba's neutral bars are flat by design; his #9 happy-arc face is
unmeasurable. R4-H6: FIXED.
Blinks (eye-band dark-fraction dips <40% of track median, 1–4 frames;
`blink_results.json`): 46 raw dips → **37 measurable** after excluding
7 dips on unmeasurable tracks (happy-arc faces + the OTS back view,
median <0.05) and 2 occlusion artifacts in shot #3 (value exactly 0.0
at f5–f8/f15 = the stone covering Linh's eyes, not blinks — see
R7-D1). EVERY content shot has ≥1 measurable dip (R6: 7 blink-free
shots incl. 3.8 s #5). Two dips visually confirmed as real blinks:
#0 f38 (open→half→closed lines→open, `blink_s0_f38.png`) and #2 f45
(`blink_s2_f45.png`). Dip local frames differ across shots (no repeat
schedule — R4-L1 holds). Blink coverage: FIXED.

### 13. Time-of-day palettes — PARTIAL (measurable shifts, not strong)

A/B vs R6 mid-frames, same sample boxes: village morning sky
(127,171,216) → (144,180,217), brighter/warmer; house dusk wall
(104,94,74) → (147,132,105), +43/+39/+31 warmer/brighter — the dusk
interior reads warm and lamp-lit. Forge wall (68,57,47) → (63,51,43)
and cave wall ~unchanged dark brown: midday/afternoon interiors do not
read distinctly. Only one location is outdoors, so no outdoor
afternoon/dusk sky exists to compare. The reference's STRONG shifts
(night deep blue + moon, sunset pink–orange) are not reached. R2-V4:
PARTIAL (up from UNCHANGED).

### 14. Shot-type framing — PARTIAL (#0 fixed, #3 still wide)

Median head heights from full-frame head tracks: #0 medium_close_up
356 px (proper head/shoulders close framing ✓, vs R6's wide two-shot);
#3 medium_close_up **148 px** — the same scale as the establishing
shots (#1: 121, #5: 129) — two full figures + the room, confirming
ATLAS's note that the strike shot still reads wide (clearance widening
+ pullback). Mediums #7/#8/#10/#11/#12/#15: 175–195 px, consistent.
Reactions #2/#6/#9/#13: 259–316 px (face close-ups, per the reference).
R2-C2: PARTIAL. NEW edge cut: the kneel in #0 drops Linh's head below
the frame bottom for 6 frames (f14–19, head y1=1079, `s0_f15.png`) —
R7-D2. No top cuts anywhere this round.

---

## Per-category evidence

### Camera — 68 (+6)

- **R6-D2 (mild → FIXED).** Insert crop frozen (wall MAD 0.000);
  stone on anvil with glow.
- **R2-C6 (mild → IMPROVED).** Average 3.66 s; 0 sub-2 s content
  shots excl. the insert (was 8/20).
- **R2-C2 (medium → PARTIAL).** #0 now frames as a medium close-up;
  #3 still reads wide (148 px heads). R7-D2: kneel bottom-cut, 6
  frames.
- **R6-D4 (mild → FIXED).** No hat-brim/head overlap in #12.
- **R2-C1 (HOLDS).** 0/136 mid-frame pairs MAD < 12 (lowest 18.18
  full-frame, 20.51 subtitle-excluded) — identical staging stays gone.
- **R2-C3 (HOLDS).** No FG column splits any subject in any mid-frame;
  blurred FG crates/columns frame several shots.
- Holds: OTS #8 reads (back-of-head + partner visible); hard cuts
  throughout; end card correct. No real per-shot viewpoint change: the
  systemic F9 gap (zoom/scale-only camera) is unchanged.
- Score: +6 for the insert, pacing, #0 framing and D4 fixes. #3
  framing, the kneel cut, and the viewpoint gap keep it in "partial".

### Character — 84 (+2)

- **R4-H6 (mild → FIXED).** Child brow slants 11.6–17.4° in 10/10
  face shots (was 0.0° in three R6 shots).
- **R3-H1 (HOLDS).** Beard top edge: slope −0.0145, max deviation
  1.51 px / 179 columns (shot #12); apron reads on Ông Ba.
- **R3-H5 (HOLDS).** Hat dome/brim/head join clean in #2 and #12.
- **R2-H2 (HOLDS).** Brows carry expression (Linh 11–15° in 11/14;
  neutral-flat verified genuine in #6/#9); happy closed-arc eyes +
  smiles read (#9, #12–#15).
- **R2-H3 (mild).** 3 splayed fingers still read as a claw (insert
  hand, Bé Nam's hands in the cave crop). Open decision with Mai;
  weighted lightly.
- **R2-H4 (mild).** Thin ground strokes/"v" marks still visible under
  feet in village, forge, cave and house crops.
- Holds: distinct palettes (Linh red, Ông Ba grey/brown, Bé Nam
  green); child scale 0.748 measured (shot #2 heads 321 vs 240 px);
  worn traits (bun, scarf, grey hair, hat) read; seated pose reads.
- Minor observation (not defected): in #6/#9 Linh's outer brow end
  touches the head outline ring.
- Score: +2 for the child-brow fix with all holds intact. Fingers and
  ground strokes remain.

### Animation — 67 (+5)

- **R6-D1 (medium → FIXED).** No hammer over the bystander's face in
  any of 91 frames (see §1).
- **R5-A2 (mild → FIXED).** Hammer reaches the workpiece at f18–19
  (overlap, no gap).
- **R2-A3 (medium → PARTIAL, improved).** Lift: two-hand hold for the
  last ~40% of the span, but the stone pops to face height and sinks —
  no rising lift. Shield: real 296 px round wooden disc, but scale-pop
  entry, weak crouch, Bé Nam beside it, not behind it.
- **R7-D1 (medium). NEW: wind-up props cross the striker's own face.**
  In shot #3 f4–f16, metal pixels inside LINH's head bbox reach
  1,700–4,300 px (baseline 0–29), and the f7 crop (`linh_head_f7.png`)
  shows the grey stone drawn over her right eye and the hammer head
  over her forehead/hair, handle crossing her face, for ~0.5 s. The
  head-intrusion audit guards other characters' heads but not the
  actor's own. Same family as R6-D1, less severe (own face, 0.5 s).
- **Blink coverage (mild → FIXED).** 37 measurable dips; every
  content shot covered; 2 visually confirmed.
- **R2-A1 (HOLDS).** Walk travels +323/+376 px (shot #1), +344 px
  (#3 retreat), +358 px (#7).
- **R4-A5 (mild → MEASURED).** Within-shot gaze is LOCKED: std 1.1 px
  (#9 Linh) and 1.0 px (#9 Ông Ba) across 89 frames; one discrete
  shift in #2 (60→88 px, event-driven) then lock. No saccadic
  variation. Mid-frame mutual gaze holds (converging pairs in 13/14
  multi-head shots, magnitudes 1–87 px; #13's +111.5 px middle-head
  reading is an unverified outlier and is not cited).
- **R2-A4 (mild).** 3 unsupported KIND fields, same as R6 (prop KIND:
  stone/hammer/shield); all 28 action events compiled.
- Life signs hold: idle head motion 11–46 px (x) in static shots;
  blink schedules differ across shots; brows slant.
- Score: +5 net — two fixed defects plus blink coverage and shield
  progress, minus the new R7-D1. The two acting beats still read
  partial.

### Environment — 64 (+6)

- **R2-V2 (medium → FIXED).** Sky bar gone (A/B §9); furnace flame
  attached with bright core (holds); grey sphere stays grounded (dark
  rock blocks read in cave crops).
- **R2-V1 (medium → PARTIAL).** Pedestal lighter/taller with a real
  stone+glow moment, but reads as a table and is occluded (see §8).
- **R2-V4 (mild → PARTIAL).** Measurable tod shifts (morning sky,
  dusk house); forge/cave indistinct (see §13).
- **Tuft (new → VERIFIED).** Village grass fans present; cave clean.
- **R2-V3 (HOLDS).** No dotted seam at 2× contrast on forge or cave
  floors.
- Systemic: backgrounds remain flat 2D painted fills vs the
  reference's detailed photographic 3D backgrounds (maximum-detail
  review outstanding). The village bush reads as a flat green box
  (`s0_f15.png`); the road is a flat tan strip. FG blur layer and
  three-depth staging read in several shots and remain the closest
  environment match.
- Score: +6 for the sky bar, tod shifts, tufts and pedestal progress.
  Pedestal identity, flatness, and weak tod keep it in "partial".

### Effects — 65 (+5)

- **R6-D3 (mild → FIXED).** Spark pulse gated to contact (f20–22
  only, gone by f23; see §3).
- **R2-F1 (HOLDS).** Insert glow: halo around the stone on the anvil,
  wall spill, no leg wash (no leg in frame).
- **R7-D4 (mild). NEW: frozen spark texture.** The streaks above the
  anvil hold at exactly 48 warm px for f0–40 — a static painted
  pattern, not an animated effect; the strike's only reaction is the
  glow flash. No flying-spark burst exists at contact.
- Furnace flame reads attached with a bright core. No other effect
  families are present to score; the reference's photographic light
  play remains out of reach of the flat renderer.
- Score: +5 for the gating fix. The frozen streaks and glow-only
  pulse keep it in "partial".

### Subtitles — 78 (unchanged)

- 25 phrases, 0 compound splits (5 compounds checked), max 34 chars
  (the same 34-char phrase as R5/R6, exceeding the 30-char target),
  min window 0.62 s. Burned-vs-record boundary verified: 18.20 s shows
  "Ông Ba bảo viên đá này không" (window to 18.33), 18.50 s shows
  "giống đá thường." The 34-char phrase renders single-line with no
  overflow.
- R2-S1: UNCHANGED (residual: one 34-char phrase; boundaries correct).
- No subtitle fixes were claimed this round. Short-phrase format is a
  deliberate difference, not scored against the reference's karaoke
  style.
- Score: unchanged at 78.

### Audio — 75 (unchanged, verified axes only)

- **R2-U1 (PARTIAL, holds).** 4 ambience beds verified present:
  street/crackle/drip/room_tone spanning scenes (−32.7/−36.7/−40.7/
  −40.8 dB per scene), present in the delivered mix (gap 14.0–15.2 s:
  MP4 −36.2 dB = mix stem −36.2 dB). No music stem on disk (script
  BGM: NONE).
- **R2-F2 audio half (HOLDS).** SFX_002 −24.1 dB vs −91.0 dB in
  neighboring windows; SFX_001 −21.1 dB. 2 SFX cues + 4 beds rendered.
- Sync/levels hold: `mp4_verification` failures [], 7/7 lines, max
  onset error 0.0233 s (tolerance 0.1 s); MP4 mean −22.3 dB / max
  −1.5 dB; end card silent (−91 dB); 3 distinct voices, 0 reuse
  (paloma/ronan/MAI_03 stand-ins). Footsteps stem present with energy
  in walk (−45.5 dB) and still (−48.8 dB) windows — also present in
  R6; placement appropriateness unverified by ear.
- Limits (unchanged): pronunciation, naturalness, and mix-by-ear are
  UNVERIFIED — no listening was performed. VM voices are Meta
  Shortwave stand-ins, not VieNeu.
- Score: unchanged at 75. No audio fixes were claimed this round.

---

## Defect status vs the previous scorecard (every R2/R3/R4/R5/R6 defect dispositioned)

| Defect | Previous | This render | Evidence |
|---|---|---|---|
| R2-C1 identical shots | FIXED | **HOLDS** | 0/136 pairs MAD < 12; lowest 18.18 / 20.51 excl. subtitles |
| R2-C2 framing mismatch | medium | **PARTIAL** | #0 reads MCU (356 px); #3 still wide (148 px) |
| R2-C3 FG wall column | FIXED | **HOLDS** | no splitting column in 17 mids |
| R2-C4 insert partial | PARTIAL | **PARTIAL** | anvil + static + glow fixed; claw hand enters f12+ |
| R2-C5 edge cuts | mild | **PARTIAL** | top cut fixed, D4 fixed; NEW bottom cut R7-D2 (#0 kneel) |
| R2-C6 pacing | mild | **IMPROVED** | avg 3.66 s; 0 sub-2 s excl. insert; ref ~5–6 s |
| R3-H1 beard/apron | HOLDS | **HOLDS** | beard edge dev 1.51 px; apron reads |
| R2-H2 static brows | HOLDS | **HOLDS** | slants 11–17°; neutral-flat verified genuine |
| R3-H5 hat dome gap | FIXED | **HOLDS** | join clean in #2 and #12 |
| R2-H3 splayed fingers | mild | **UNCHANGED** | claw in insert + cave crops (open decision) |
| R2-H4 "v" + ground lines | mild | **UNCHANGED** | thin strokes under feet in all locations |
| R2-A1 walk-in-place | HOLDS | **HOLDS** | +323/+376 px (#1), +344 (#3), +358 (#7) |
| R2-A2 / R5-A2 hammer gap | mild | **FIXED** | overlap at f18–19, gap ≤ 0 |
| R2-A3 lift/shield | PARTIAL | **PARTIAL** | two-hand hold + real shield; no rising lift, weak protection |
| R2-A4 unsupported | mild | **UNCHANGED** | 3 KIND fields, same as R6 |
| R2-V1 cave/pedestal | medium | **PARTIAL** | lighter + moment exists; reads as table, occluded |
| R2-V2 floating artifacts | PARTIAL | **FIXED** | sky bar gone; donut + sphere hold fixed |
| R2-V3 dotted seam | FIXED | **HOLDS** | not found at 2× contrast |
| R2-V4 no time-of-day | mild | **PARTIAL** | sky +40 house warmth measured; forge/cave indistinct |
| R2-F1 glow integration | FIXED | **HOLDS** | halo on anvil stone, no wash |
| R2-F2 SFX_002/shield | FIXED | **HOLDS** | SFX_002 −24.1 dB; shield 296 px disc |
| R2-U1 no ambience/music | PARTIAL | **PARTIAL** | 4 beds hold; no music stem |
| R2-S1 subtitle slack | mild | **UNCHANGED** | boundaries correct; 34-char phrase remains |
| R4-L1 blink synchrony | HOLDS | **HOLDS** | schedules differ; coverage now complete |
| R4-H6 weak child brow | PARTIAL | **FIXED** | 10/10 slanted, 11.6–17.4° |
| R4-A5 gaze lock / sway | NOT RE-MEASURED | **MEASURED, mild** | within-shot gaze std ~1 px (locked); 1 discrete shift in #2 |
| R6-D1 hammer over face | NEW medium | **FIXED** | 255 flat, f0–64; walk flicker = own beard/hair |
| R6-D2 insert camera pan | NEW mild | **FIXED** | wall MAD 0.000; dx=0 best |
| R6-D3 spark/contact timing | NEW mild | **FIXED** | pulse f20–22 only |
| R6-D4 hat-brim layering | NEW mild | **FIXED** | no overlap in #12 |
| R7-D1 props over own face | — | **NEW, medium** | stone + hammer over Linh's face, #3 f4–f16 |
| R7-D2 kneel bottom cut | — | **NEW, mild** | head below frame bottom, #0 f14–19 (6 frames) |
| R7-D3 shield scale-pop | — | **NEW, mild** | 72→296 px in 6 frames (f30–36) |
| R7-D4 frozen spark streaks | — | **NEW, mild** | anvil streaks constant 48 px; glow flash only |

**Severe:** none.
**Medium:** R2-C2 (partial), R2-A3 (partial), R2-V1 (partial), R7-D1.
**Mild:** R2-C4 (partial), R2-C5 (partial), R2-C6 (residual: rhythm),
R2-H3, R2-H4, R2-A4, R2-V4 (partial), R2-U1 (residual: no music),
R2-S1 (residual: one 34-char phrase), R4-A5, R7-D2, R7-D3, R7-D4.
**Confirmed good:** identical staging eliminated; FG no longer splits;
dotted seam gone; sky bar gone; furnace flame attached; grey sphere
grounded; insert frozen with stone on anvil + glow; hammer contact
overlap; sparks gated to contact; SFX_002 + 4 ambience beds in the
delivered mix; hat join clean; beard reads; apron present; child brow
consistent; blink coverage complete (37 measurable dips, 2 visually
confirmed); mutual gaze converges; walk travels; subtitle compound
protection (0 splits in 25 phrases); child scale 0.748; OTS reads;
end card correct; no narrator; 3 distinct voices, 0 reuse; audio sync
(max onset error 0.0233 s); contact audit no longer over-claims
(target_contact NOT_MEASURED, audit v2).

### R7 verdict paragraph

Round 7 is the cleanest defect-clearing round in the loop: all four
R6-new defects are verified fixed on delivered frames, plus the hammer
contact gap, the child brow, blink coverage, the sky bar, and the
pacing cluster — nine closures in one round, and four categories move
at once. The strike scene, the loop's worst visual in R6, is now
watchable: the bystander is clear, the hammer meets the workpiece, and
the spark pulse fires once, on contact. But the round's two acting
beats still land halfway: the lift is a stone appearing at face height
and sinking to the waist, and the shield — now a real round disc —
guards its bearer while the child stands beside it. And the staging
audit that saved the bystander missed the striker herself: the hammer
and stone sweep across Linh's own face during the wind-up. Framing
still does not follow shot-type labels in the strike shot, the
pedestal reads as a table behind its own audience, and the camera
still only zooms. The next round's leverage is acting arcs: props must
travel through space with hands on them, and the intrusion audit must
cover the actor's own head.

---

## Round-8 fix list (most impactful first)

1. **Wind-up arc constraint + self-head audit (R7-D1).** Constrain
   the hammer/stone arc to stay clear of the ACTOR's head bbox as well
   as bystanders'; extend the head-intrusion audit to self-heads.
   Verify on shot #3 f0–30, every frame.
2. **True lift arc (R2-A3 lift half).** The stone must rise from the
   surface with both hands on it from the grasp frame — bend/reach,
   rising path, no face-height pop. Verify the stone's centroid rises
   monotonically from the anvil through the span.
3. **Shot-type framing + kneel headroom (R2-C2, R7-D2).**
   `medium_close_up` must frame head/shoulders even after clearance
   widening (shot #3 reads 148 px, establishing scale). The camera
   must keep the head in frame through the kneel drop (shot #0 f14–19
   bottom cut).
4. **Shield acting completion (R2-A3 shield half, R7-D3).** Raise
   animation instead of the 4× scale pop; readable crouch + lean-back;
   stage Bé Nam behind the shield disc FROM THE CAMERA'S VIEW so the
   protection beat reads.
5. **Pedestal readability (R2-V1).** Stone pedestal identity
   (base/shaft/cap, not a table); unoccluded staging; acted placement
   — Linh's hand must travel to it.
6. **Spark life (R7-D4).** Animate the anvil streaks; add a flying
   spark burst at contact instead of (or with) the glow flash.
7. **Gaze life (R4-A5).** Within-shot micro-saccades (std ~1 px now);
   keep the converging mutual gaze.
8. **Residuals:** ground strokes (R2-H4); fingers (R2-H3, awaits
   Mai); stronger tod distinction for forge midday / cave afternoon
   (R2-V4); pacing toward 5–6 s (R2-C6); music needs a BGM decision
   (R2-U1).
9. **Unverified outlier:** re-check the #13 middle-head gaze reading
   (+111.5 px) against the intended look target.

---

## Method notes / limits

- MAD comparability with R5/R6 holds (same 160×90 grayscale method on
  subtitle-burned mid-frames), plus a subtitle-band-excluded
  recomputation; both agree at 0 pairs < 12. (The subtitle band sits
  at y~830–910, so the excluded computation keeps one row of text;
  immaterial — the full-frame result agrees.)
- Head tracking: face-color (247,243,232) connected components,
  ≥800 px, near-square; counts stable per shot (1/2/2/2/0/2/2/3/3/3/
  3/3/3/3/3/3/0). The OTS back-of-head disc tracks as a head (no face).
- Hammer/contact/spark series use the metal color (150,156,162) and
  the warm-spark mask (R>200, 90<G<210, B<120); the hammer is the
  moving-metal component against the static f0 mask; the workpiece
  bar top (y509) comes from wide orange runs (≥15 px/row), excluding
  thin streaks. The first hammer-gap attempt (whole-frame light-grey
  mask) locked onto a static beard-colored object and was discarded.
- Blink counts are method-sensitive (threshold 40% of track median,
  1–4 frames); happy-arc faces and the OTS back view are unmeasurable
  and excluded, not counted as zero; two dips in shot #3 coincide
  with the stone occluding the eyes and are excluded as artifacts,
  not blinks. Two blinks were visually confirmed on frame strips.
- Brows: two-pass (eye band → brow zone above eye-top), connected
  components + least-squares; single-component detections are
  reported as found; happy-arc faces unmeasurable. Character identity
  by hat/beard cues, with three mislabels corrected by shot cast
  (shots #3/#5/#6/#9/#13/#14 second heads are Ông Ba).
- Gaze: dark eye-component centroid vs head centroid on mid-frames;
  within-shot series on shots #9 (both heads) and #2. The #13
  middle-head value is a single-frame outlier and is flagged, not
  relied on.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only. One
  background measurement job was interrupted by a runtime restart and
  re-run with incremental per-shot saves; no measurement was taken
  from the interrupted run.

Camera 68, Character 84, Animation 67, Environment 64, Effects 65, Subtitles 78, Audio 75.
