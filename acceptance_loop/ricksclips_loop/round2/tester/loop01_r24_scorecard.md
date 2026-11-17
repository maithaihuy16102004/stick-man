# Loop 01 — R24 Scorecard (STRICT rubric: absolute resemblance to RicksClips reference frames only)

**Renders scored.** R24: Loop 01 `req_81a9776af221` (1426 frames, 15 shots,
1920×1080 24fps, 59.42s); Loop 02 `req_7a5ef702f385` (2312 frames, 29 shots,
96.33s). Controls: R23 Loop 01 `req_b0b608a0a2d3` (1426 frames, identical
timeline — shot/frame comparisons exact); R23 Loop 02 `req_0d211163cdd4`
(2312 frames, 28 shots). R24 Loop 02 has 29 shots: the 2.2s fragment is now
its own shot (#22) after the ECU (#21, 29f + 53f = R23's 82f), so global
frame numbers align exactly with R23 after the ECU; comparisons after #21
are by shot content. Drive drafts: Loop 01 file
`1ZmOnLcajTOOim-kXdePF6s12ObLiqP_X`, Loop 02 file
`1r8AbaMVp1VVHsceQ5MvXOw0LqpDpn0br` (folder
`1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu`).

**Method.** Same reference set and evidence format as the R21/R22/R23
scorecards. Every claim below was measured on DELIVERED FRAMES (probes in
`r24_probes/`, raw measurements in `r24_probe_results.json` /
`disc_scans_r24.json` / `ecu_r24.json` / `diffmap_r24.json` /
`content_diffs_r24.json` / `audio_r24.json` / `brim_sweep_r24.json`,
stills in `r24_probes/stills/`); code readings are not evidence. Audio =
sync/levels/structure only — pronunciation is UNVERIFIED (the tester
cannot listen). A claim not verifiable on delivered frames is NOT
VERIFIED, with the reason stated. Reference traits are those named in the
R21 scorecard and the FB reference study; there are no literal RicksClips
frame grabs in the workspace.

**Diffmaps (whole-loop, every frame, R23→R24).** Loop 01: **1426/1426 flat
frames byte-identical, all 15 shot dirs 0 differing** — the R24 Loop 01
video is pixel-identical to R23; every Loop 01 visual hold below rests on
this identity, and the only Loop 01 change is audio (foley gate). Loop 02:
1585/2312 flat frames identical; the 727 differing frames are exactly the
ECU region (82) + #11/#13 (185, brim reframe) + the SC06 #23–#27 region
(460). Byte-identical: #0–#10, #12, #14–#20. Content-matched diffs (see
Loop 02 coverage §9): #26 vs R23 #25 median 10K px (phase only); #28 vs
R23 #27 and #14 vs R23 #14 fully identical; #11/#13 median ~111K px (small
reframe, same composition); #23/#24/#25 median ~1.2–1.3M px (reframed);
#27 median 837K px (4th character + wave).

**Standard gates:** both MP4s 1920×1080, 24/1 fps, video+audio streams
(ffprobe-verified). No black bars. No cut-off final line (end cards present;
Loop 02 #28 is the end-card hold, byte-identical to R23 #27). Subtitles:
Loop 01 7 cues / 28 phrases, Loop 02 10 cues / 42 phrases, max phrase 30
chars, font 64px (band height 68–72px measured on delivered frames).
Audio present in both mixes.

## Scores

| Category   | R23 | R24 | Gate |
|------------|-----|-----|------|
| Camera     | 82  | 82  | 90   |
| Character  | 86  | 87  | 90   |
| Animation  | 87  | 88  | 90   |
| Environment| 83  | 83  | 90   |
| Effects    | 85  | 85  | 90   |
| Subtitles  | 84  | 84  | 90   |
| Audio      | 75  | 76  | 90   |

**No category at 90.** Character +1: the stocky body type now has a
delivered front view (closes a named absent item). Animation +1: the
front-view wave is verified with real oscillation AND the frozen ECU tail
is gone — both R23 cancellations removed. Audio +1: the foley gate is
verified in the delivered mix stems (wrong footsteps removed, walks
preserved). Camera unchanged: the ECU tightness restoration and brim
safety are offset by the #23 solo reframe (reaction partner lost, floor
still missed). Environment/Effects/Subtitles: no frame evidence moves
them (Loop 01 byte-identical; no new work in these categories).

## Camera — 82 (R23: 82, unchanged)

PRESENT (reference traits, with frame evidence):
- Fixed camera within shots, angle change by cut: all shots hold a frozen
  crop (Loop 01 byte-identical; Loop 02 changed shots show no within-shot
  camera drift — diff curves are character motion only).
- Diverse shot scales: unchanged set (MCU/establishing/reaction/strike MCU/
  object insert/tracking/OTS/medium/end card); birds-eye (Loop 02 #6,
  byte-identical) and ECU insert (Loop 02 #21, tight again — see below)
  exist; plus the CHARACTER_VIEW front shot (Loop 02 #27) now with its
  full cast.
- **ECU tightness RESTORED — VERIFIED** (all-frame ECU probe,
  `ecu_r24.json`, stills `l02_s21_r24_f00/f14/f28.png` vs
  `l02_s21_r23_f28.png`): Loop 02 #21 face px at f28 **63,392** (R23:
  33,475; R22: 63,230) — the R22 tightness is back. Brass centroid
  (1524, 513) at f28 (R23: (1434, 442)); the crop is tight, the head cut
  at top is ECU grammar, the lock + key + chest read large and clear.
- **R22-D1 guard HOLDS** (face-disc scan of all 73 frames of #26):
  **3 whole heads on ALL 73 frames, ZERO edge-touching discs**; Bé Tí's
  disc rightmost x1 max 1788 (identical to R23). Group framing survives;
  content-matched diff vs R23 #25 is phase-only (median 10K px).
- **Brim-clip fix — VERIFIED, no clips anywhere** (edge sweep, every 12th
  frame, both loops, `brim_sweep_r24.json` + viewed stills): zero hat
  pixels touch any frame edge in any sampled frame. Chú Sáu's straw brim
  is whole in the fragment #22 (left tip ~30px), the front shot #27
  (~190px), #11 and #13. All sweep hits are static scenery tones
  (identical counts across samples; validated by viewing #20 f48: a tan
  wall) or insert props — not hats.
- **#24/#25 reframes improve margins** (viewed vs R23 #23/#24): R23 #24
  had An crammed at the left edge (cap tip ~35px); R24 #25 stages all three
  full-body with clear margins. R24 #24 keeps a valid reaction scale with
  more depth staging. Both coherent, no defects.
- Loop 01 reaction shots #11/#12: BYTE-IDENTICAL to R23 — all heads whole,
  no solo framing.

ABSENT:
- **The 320px face floor is NOT reached — and #23 regressed to a solo**
  (see R24-D1): lead Bé Tí delivered **234px** (median, range 232–238),
  up from R23's 218px but far short of 320; Bà Tư is now fully OUT of the
  shot on all 117 frames (R23: a coherent two-shot). Head bottom clears
  the subtitle band by only ~6px at closest (R23: ~38px). The floor
  remains a trigger, not a guarantee — and the refit now spends the
  reaction partner for +16px.
- Birds-eye subject too small (Loop 02 #6, byte-identical): the figure
  reads as a small red disc from above; the reference keeps the subject
  readable from height.
- ECU lock size: FIXED as a side effect of the tightness restoration (the
  lock reads large in the tight ECU; the R23 regression is closed). No
  longer absent.

Score reasoning: no movement. The ECU restoration + brim safety + margin
gains (+1 worth) are offset by the #23 solo reframe (−1): one composition
regression in the same category. The floor miss was already counted in
R23 and remains counted.

## Character — 87 (R23: 86)

PRESENT:
- PREMIUM_STICKMAN read holds — round heads (ratio 0.34), thick even
  outlines, oval eyes, small mouths, thin limbs with rounded joints,
  minimal hands, ground shadows; costume differentiation; child scale; 8
  expression states visible across shots (Loop 01 byte-identical; Loop 02
  changed shots keep the same head geometry wherever the crop is
  unchanged).
- Elder stoop HOLDS (Loop 02 #17–#20 byte-identical to R23).
- Stocky bulk HOLDS: Loop 02 #14 byte-identical to R23 (torso geometry
  identical); #13 viewed (f44) — Chú Sáu's broad white torso reads ~2×
  An's slim column, as in R23.
- **Front view of the stocky body type — VERIFIED, closes the carried
  absent item** (viewed `l02_s27_r24_f05/f39/f100.png`): Chú Sáu faces
  front for all 141 frames of #27 — straw hat, beard, broad cream torso,
  both eyes visible, feet spread. He now reads via bulk + hat + beard in
  front view, not only in profile. The 4-character front group (Chú Sáu,
  An, Bà Tư, Bé Tí) is the first delivered full-cast front shot.
- Wave hand reads with spread fingers (viewed f39): distinct finger
  separation in the gesture pose.

ABSENT (unchanged unless noted):
- Fingers remain mitten-like with no articulated digits outside the wave
  gesture pose (Mai's decision pending — do not re-nag); gaze movement is
  subtle at full-frame distance (Mai: characters still read NPC-like,
  "chưa có hồn").
- Beard/hat reads are flat decals at close range (unchanged). Chú Sáu's
  beard still reads as a dark mass under the chin in front view (viewed
  #22 f25 / #27 f39) — the beard-integration polish item is still open.
- No front view of the stocky body type: CLOSED (see above).

Score reasoning: +1 for the delivered front-view stocky body — a genuine,
visible, first-of-its-kind read that closes a named absent item. The
beard and fingers gaps hold the category back.

## Animation — 88 (R23: 87)

PRESENT (holds re-measured + new exercise):
- Speech-locked nod: Loop 01 #11 BYTE-IDENTICAL → holds.
- Walk swing: Loop 02 #9 byte-identical → envelope holds. Loop 01 #6
  byte-identical → holds.
- Squash at hammer contact: Loop 01 #3 BYTE-IDENTICAL → the R22/R23
  measurement governs unchanged behaviour.
- Rim-diff step structure: Loop 01 #12 byte-identical → holds.
- Sit persistence: Loop 02 #12 byte-identical → holds.
- Shield disc (Loop 01 #7): byte-identical → holds.
- Birds-eye (Loop 02 #6): byte-identical → holds.
- Front HOLD: Loop 02 #27, 141 frames — all four characters face front
  for the whole shot (viewed f05/f39/f60/f100; disc scans consistent).
- **Front-view WAVE — VERIFIED with real motion** (hand-region diff
  curve + viewed f05/f39/f60/f100): Chú Sáu's arm rises beside his head
  (f23–f39), the hand OSCILLATES in the wave window (hand-region diffs
  2133/1308/1070 px at f36/f42/f48 — genuine side-to-side motion, not a
  static pose), fingers spread. The front-view arm-gesture evidence now
  exists. The arm then holds raised through the shot end (see R24-D2
  note — reads as a held wave, not a stuck limb).
- **NO frozen tail anywhere** (per-shot diff curves, all SC06 shots):
  ECU #21 motion on all 29 frames (diff min 10,189px); fragment #22
  median 8,412px, zero frozen frames; #24/#25/#26 medians 8,555/2,657/
  4,371px with no frozen runs. The R23-D1 2.2s dead hold is gone.

ABSENT / NOT VERIFIED:
- Wave has no recovery phase (R24-D2, low): the arm stays raised ~3.6s
  past the event window. Reads as a held wave in context; a recovery
  would read more natural.
- Squash exists ONLY at the hammer strike: no squash on landings, sits,
  or impacts elsewhere (unchanged).
- No secondary motion (hair/cloth/bag sway), no anticipation/overshoot
  beyond the strike cycle, walk remains a single shared gait family.

Score reasoning: +1. Both R23 cancellations are removed: the wave is
verified with oscillation, and the frozen tail is gone. The R23 scorecard
said the front hold (+1) was cancelled by exactly these two items; with
both closed, the point counts. The held-arm note and the unchanged
squash/secondary-motion gaps hold the category back.

## Environment — 83 (R23: 83, unchanged)

PRESENT:
- 12 archetypes + distinct dressing per location (unchanged; no
  environment code changed in R24 — all environment-bearing shots
  byte-identical except #11/#13/#21–#27, whose changes are
  character/framing/pacing, not dressing).
- Time-of-day identity (unchanged, byte-identical shots); roof dome HOLDS
  (Loop 02 #12 byte-identical); hanging pots HOLDS (Loop 02 #17/#19
  byte-identical); kitchen readability HOLDS (viewed #20 f48);
  puddle rain-gate HOLDS (Loop 02 #0 byte-identical); animated smoke +
  cloud puffs HOLDS (Loop 01 byte-identical).
- The new shot #22 reuses the existing farmyard dressing (path, chest
  panel, houses, hills) coherently; #27's staging reads against the same
  dressing.

ABSENT (unchanged): clouds still carry the flat grey underside bar and
read as cut-outs; backgrounds remain flat-shaded with limited texture
depth vs the reference; no weather systems; flue pipe/kettle readability
still weak (carried; viewed #20 f48 — the kettle reads as a small dark
pot silhouette).

Score reasoning: no movement — no environment work landed in R24.

## Effects — 85 (R23: 85, unchanged)

PRESENT (Loop 01 byte-identical — the R23 localized measurements govern
unchanged behaviour):
- Impact ring + star flash (HOLDS by identity); speed lines (HOLDS by
  identity); ember persistence (HOLDS by identity); dust strong phase —
  12 strong frames f19–f30 (HOLDS by identity); debris variety / glow
  pulse (HOLDS by identity).

ABSENT / NOT VERIFIED:
- Burst variety ACROSS strikes: NOT VERIFIABLE (mechanism only — the dust
  fan rotates per impact-moment index, but no script has a 2nd strike).
  Not defected.
- No impact shake (forbidden by the D2 fixed-camera rule — correctly
  absent, noted not defected); no weather systems.

Score reasoning: no movement — Loop 01 is pixel-identical, so every
Effects hold carries by identity; burst variety remains untestable.

## Subtitles — 84 (R23: 84, unchanged)

PRESENT: subtitle JSONs verified — Loop 01: 7 cues, 28 phrases; Loop 02:
10 cues, 42 phrases; max phrase 30 chars, font 64px (band height 68–72px
measured on delivered frames), one size, max 1 line visible in all viewed
frames, no overflow (widest measured text span 1039px on #25 f32, inside
the frame with margin). Windows align to voice lines (voice audio
byte-identical → same windows; Loop 02 windows unchanged — same global
timeline). No subtitle-over-face overlap in any viewed frame — including
#23, where the head clears the band by ~6px (tight but clear), and #27,
where the subtitle sits below all four faces. Loop 01 subtitles hold by
byte-identity.

ABSENT (unchanged): no karaoke/word-highlight (ruled out); no
speaker-colour differentiation; subtitles occasionally overlap lower
bodies/feet though always legible; no on-screen text integration beyond
subtitles + end card.

Score reasoning: no movement — the rules held in R23 and hold in R24.

## Audio — 76 (R23: 75)

PRESENT (structure/sync/levels only):
- **Voice pinning — VERIFIED directly.** All per-line voice WAVs are
  BYTE-IDENTICAL R23→R24 (7/7 Loop 01, 10/10 Loop 02); dialogue.wav and
  narration.wav byte-identical in both loops. Per-character voices in the
  manifest: An, Chú Sáu, Bà Tư, Bé Tí (Loop 02); Linh, Ông Ba, Bé Nam
  (Loop 01). VM stand-in TTS engine (Meta Shortwave), not VieNeu — as
  expected on the VM.
- **The R24 audio change is EXACTLY the foley gate.** Of all mix stems,
  ONLY footsteps.wav differs R23→R24 in both loops (+ mix.wav as a
  consequence); foley.wav is identical. Mix sample counts, durations,
  and peaks are identical (Loop 01: 2,852,864 samples, peak 0.8405;
  Loop 02: 4,624,384 samples, peak 0.8395); RMS shifts are at SFX scale
  (0.0759→0.0758, 0.0774→0.0773).
- **Footstep foley — VERIFIED correct** (foley_sync.json + stems):
  Loop 02 128→45 placements: ECU #21 6→0, holds #23–#27 all 0 (R23: 9/9/
  9/10), fragment #22 0 (9 suppressed); walk shots UNCHANGED (#1: 6,
  #3: 7, #8: 6, #12: 6); partial shots keep the walker's steps and
  suppress only bystander sway (#11: 8→4, #17/#19: 11→8, #20: 10→0).
  Loop 01 80→35: walks #0/#1/#3/#10 unchanged; #6 13→6 (Linh's 6 kept,
  Bé Nam's 3 + Ông Ba's 4 sway suppressed); holds #12/#13 9/10→0.
  R23-D3 is CLOSED.

ABSENT / UNVERIFIED / FLAGGED:
- **Pronunciation UNVERIFIED** — the tester cannot listen. No claim about
  voice naturalness, tone, or correct Vietnamese pronunciation. Mai's
  listening verdict on the audition packs is still awaited.
- **No BGM** — script BGM is NONE; the BGM decision is awaiting Mai. The
  reference uses music beds; these renders have none.
- No SFX beyond the scripted set; no combat SFX (combat system is
  visual-only in phase 1 — not exercised by the loop scripts).

Score reasoning: +1. The R23 flag is closed with hard stem-level evidence:
wrong footsteps are gone from ECUs and holds while real walks keep
theirs. The BGM and listening gaps are unchanged and still cap the
category.

## Holds summary (all re-verified on delivered frames)

| Hold | Result |
|------|--------|
| R19-D1 lamp visibility (#17 L02) | HOLDS (byte-identical) |
| R19-D2 key/bag clearance (#11 L02) | HOLDS (reframe only; viewed, no occlusion) |
| R20-D1 ECU reframe (#21 L02) | HOLDS + TIGHTNESS RESTORED (face 63.4K px ≈ R22) |
| #15/#16 insert framing | HOLDS (byte-identical) |
| Speech-locked nod beat (#11 L01) | HOLDS (byte-identical) |
| Walk swing envelope (#6 L01 / #9 L02) | HOLDS (byte-identical) |
| Squash dip (#3 L01) | HOLDS (byte-identical) |
| Rim-diff step structure (#12 L01) | HOLDS (byte-identical) |
| Sit persistence (#12/#13 L02) | HOLDS (#12 byte-identical; #13 reframe only) |
| Child scale | HOLDS (discs identical wherever the crop is unchanged) |
| D12 kitchen readability | HOLDS (byte-identical; viewed #20) |
| Shield disc (#7 L01) | HOLDS (byte-identical) |
| Birds-eye (#6 L02) | HOLDS by byte-identity |
| Night identity + dome | HOLDS (byte-identical) |
| Puddle rain-gate (#0 L02) | HOLDS (byte-identical) |
| Animated smoke + cloud puffs (#5 L01) | HOLDS (byte-identical) |
| Ring + star (#3 L01) | HOLDS (byte-identical) |
| Speed lines (#3 L01) | HOLDS (byte-identical) |
| Ember persistence / debris / glow (#3 L01) | HOLDS (byte-identical) |
| Elder stoop (#17–#21 L02) | HOLDS (byte-identical) |
| F1 give_to tracking (#18 L02) | HOLDS (byte-identical) |
| Subtitles / TTS cache / mix | HOLDS (voice stems byte-identical; see Audio) |
| Front hold | HOLDS + wave VERIFIED (see Animation) |
| R22-D1 guard (#26 L02) | HOLDS (3 whole heads, all 73 frames) |
| Dust strong phase (#3 L01) | HOLDS (byte-identical) |
| contact_audit / staging_duplication_audit | Same verdicts as R23 (pre-existing, NOT regressions) |

## New defects (R24)

- **R24-D1 (MODERATE-LOW): Loop 02 #23 face-floor refit solos the lead.**
  The reaction shot now shows ONLY Bé Tí (1 disc, all 117 frames; Bà Tư
  fully out), where R23 showed a coherent two-shot (Bà Tư 277px + Bé Tí
  218px). Delivered lead face 234px — up 16px but still far short of the
  320px floor — and the head clears the subtitle band by only ~6px (R23:
  ~38px). The refit spends the reaction partner for a marginal size gain
  the floor doesn't reach. The refit rule should prefer keeping the
  partner when the floor can't be reached anyway.
- **R24-D2 (LOW): wave has no recovery phase.** Chú Sáu's arm stays
  raised ~3.6s past the wave event window (hand-region motion drops to
  idle sway after f53; arm still up at f100/f140). Reads as a held wave
  in context — noted, not strongly defected. A recovery phase would read
  more natural.
- **R24-D4 (ATLAS FLAG) — REFUTED on delivered frames.** The flag claimed
  the full-render ECU shows only An's face with the key occluded. The
  delivered R24 ECU shows the brass key + padlock + chest in ALL 29
  frames: brass pixels on every frame (6.2K–13.5K, centroid travelling
  to the lock), viewed f00 (key in hand + closed padlock), f14 (key
  inserted), f28 (shackle open). The flag came from direct `_render_shot`
  probe renders, which mis-frame vs the pipeline output. No defect in
  the delivered video. Process note: probe-render framing findings need
  pipeline confirmation before being flagged.

## Per-item verdicts (R24 order)

| # | Item | Verdict |
|---|------|---------|
| 1 | R23-D2 staging-from-events | **VERIFIED** — 4 discs + wave in #27; SC06_SH01/SH02 do not gain Chú Sáu; #24/#25 show no stray behaviour |
| 2 | R23-D1 merge cap + ECU tightness | **VERIFIED** — ECU 1.20s (29f), no frozen tail, face 63.4K px ≈ R22; fragment its own 2.20s shot with motion |
| 3 | R23-D3 foley gate | **VERIFIED** — ECU/holds 0 placements, walks unchanged, stems confirm footsteps.wav is the only differing stem |
| 4 | Face floor | **PARTIAL + REGRESSION (R24-D1)** — 234px (R23: 218px), 320 NOT reached; shot regressed to a solo, partner lost |
| 5 | Front-view wave | **VERIFIED** — arm rise + spread + oscillation in the event window; held raised after (R24-D2 note) |
| 6 | Carried polish | **MOSTLY OPEN** — ECU lock size FIXED (tightness restoration); brim-clip FIXED (no clips anywhere); flue/kettle, squash beyond strike, shackle-beat, beard, birds-eye, burst variety, weather still open |
| 7 | Brim-clip framing | **VERIFIED** — no hat/edge clips in any sampled frame of either loop |
| 8 | Regression sweep | **CLEAN except R24-D1/R24-D2** — Loop 01 pixel-identical; Loop 02 footprint fully accounted for; R24-D4 refuted |

## R25 fix order

1. **R24-D1 (framing):** the face-floor refit must not spend the reaction
   partner for a floor it doesn't reach. Prefer keeping all reaction
   heads fully in frame when the refit cannot reach 320px; re-measure
   (2 discs in #23, partner present, head clear of the subtitle band by
   >20px). The 320px floor itself still needs the `_standing_box`
   drawn-geometry rework (framing-wide change, its own round) — or an
   honest restatement of the achievable value. Do not carry "320px" as
   an open target without that rework.
2. **R24-D2 (animation polish):** give the wave a recovery phase so the
   arm lowers after the event window instead of holding raised to the
   shot end. Re-measure the hand-region curve past the window.
3. **Polish (carried):** flue pipe/kettle readability, squash beyond the
   strike, shackle-beat richness, beard integration (flat-decal read in
   front view), birds-eye subject size, across-strike burst variety
   (needs a second strike in a test script), weather systems.
4. **Awaiting Mai (do not re-nag):** BGM decision, listening verdict
   (audition packs), fingers keep/remove, which script for the first
   YouTube clip, the 233 binary files for stick-man, R24-D4 is closed
   (refuted — no action needed).
