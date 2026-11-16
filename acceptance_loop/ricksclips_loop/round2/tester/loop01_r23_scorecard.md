# Loop 01 — R23 Scorecard (STRICT rubric: absolute resemblance to RicksClips reference frames only)

**Renders scored.** R23: Loop 01 `req_b0b608a0a2d3` (1426 frames, 15 shots,
1920×1080 24fps, 59.42s); Loop 02 `req_0d211163cdd4` (2312 frames, 28 shots,
96.33s). Controls: R22 Loop 01 `req_51209f418a59` (1426 frames, identical
timeline — shot/frame comparisons exact); R22 Loop 02 `req_d9fba13153f5`
(2118 frames, 27 shots). Loop 02 shots #22+ sit 53 frames later than in R22
(the #21 extension); all Loop 02 comparisons are by shot content, not raw
frame number. Drive drafts: Loop 01 file `1V8GcFtE25uWSCkj6bfiyFm523IDGddh3`,
Loop 02 file `1jXcfB2VsqKMmEGNIMpmw2hyPy-FMRjpN` (folder
`1RugK0pkCczC_-CWk2V_IzMh3sc2t4fyu`).

**Method.** Same reference set and evidence format as the R21/R22 scorecards.
Every claim below was measured on DELIVERED FRAMES (probes in `r23_probes/`,
raw measurements in `r23_probe_results.json` / `r23_dust.json`); code readings
are not evidence. Audio = sync/levels/structure only — pronunciation is
UNVERIFIED (the tester cannot listen). A claim not verifiable on delivered
frames is NOT VERIFIED, with the reason stated. Reference traits are those
named in the R21 scorecard and the FB reference study; there are no literal
RicksClips frame grabs in the workspace.

**Diffmaps (whole-loop, every frame, R22→R23).** Loop 01: **1033/1426** flat
frames differ — shots #3, #5–#13 (all frames); #0/#1/#2/#4/#14 byte-identical
and the 13 tail flat frames identical. The footprint is exactly the dust (#3)
+ sturdy-bulk (Ông Ba) shots; head geometry in the changed shots is
byte-identical (see Regression sweep). Loop 02: shots #11/#13/#14 (bulk),
#21 (ECU, 29→82 frames), #22/#23/#24/#25 (all frames — see below), #26 (new
shot, 141 frames; R22's #26 was the end card, now #27) differ; #0–#10, #12,
#15–#20 byte-identical. #22/#23/#24 re-render with the same compositions but
small pose/expression phase differences (same-frame diffs 16K/40K/7K px of
2M, no frame-shift match) — the pacing merge re-timed SC06 events; no framing
change, no defect, noted for the record.

**Standard gates:** both MP4s 1920×1080, 24/1 fps, video+audio streams
(ffprobe-verified). No black bars. No cut-off final line (end cards present;
Loop 02 #27 is the end-card hold). Subtitles: Loop 01 7 cues / 28 phrases,
Loop 02 10 cues / 42 phrases (new cue for SC06_SH03), max phrase 30 chars,
font 64px everywhere. Audio present in both mixes.

## Scores

| Category   | R22 | R23 | Gate |
|------------|-----|-----|------|
| Camera     | 81  | 82  | 90   |
| Character  | 85  | 86  | 90   |
| Animation  | 87  | 87  | 90   |
| Environment| 83  | 83  | 90   |
| Effects    | 84  | 85  | 90   |
| Subtitles  | 84  | 84  | 90   |
| Audio      | 75  | 75  | 90   |

**No category at 90.** Camera +1: R22-D1 is fixed — the #25 defect that
cancelled the #22 gain in R22 is gone, so the gain now counts. Character +1:
stocky bulk is now a visible, measured, multi-shot body trait (closes a
carried absent item). Effects +1: the dust strong phase reaches 10+ frames
(closes a carried absent item). Animation unchanged: the verified front hold
is cancelled by the new frozen ECU tail and the still-missing front-view
wave. Environment/Subtitles/Audio: no frame evidence moves them.

## Camera — 82 (R22: 81)

PRESENT (reference traits, with frame evidence):
- Fixed camera within shots, angle change by cut: all shots hold a frozen
  crop (unchanged shots byte-identical; changed shots show no within-shot
  camera drift — #21's diff curve is character motion only, then frozen).
- Diverse shot scales: unchanged set (MCU/establishing/reaction/strike MCU/
  object insert/tracking/OTS/medium/end card); birds-eye (Loop 02 #6,
  byte-identical) and ECU insert (Loop 02 #21, looser — see below) exist;
  plus the first delivered CHARACTER_VIEW front shot (Loop 02 #26).
- **R22-D1 FIXED — VERIFIED** (face-disc scan of all 73 frames,
  `r23_probe_results.json` via the #25 scan, stills `l02_s25_r23_f36.png` /
  `l02_s25_r22_f36.png`): Loop 02 #25 shows **3 whole heads on ALL 73
  frames, ZERO edge-touching discs**; Bé Tí's disc rightmost x1 max 1788
  (131px clear of the right edge). Group framing, reaction context survives.
  R22: Bé Tí half-cut at the right edge on all 72 frames, Bà Tư out, subtitle
  across An's face. The refit keep-guard now respects fully-in-or-fully-out.
- **#22 face floor — HOLDS, no gain** (all 117 frames scanned): 2 discs on
  every frame, 0 edge touches; Bé Tí fill diameter median **218px**
  (range 216–218), Bà Tư 277px — unchanged from R22's 216px. Heads whole,
  subtitle clear of faces (~38px gap at f58). The 320px floor is still NOT
  reached (see Absent).
- Loop 01 reaction shots #11/#12: head geometry BYTE-IDENTICAL R22→R23
  (#11: d=243/260/229; #12: lead d=308) — all heads whole, no solo framing.
- Loop 02 #23/#24: 3 discs, no edge touches on all samples; no stray
  behaviour (see Loop 02 coverage §9).

ABSENT:
- The 320px face floor is NOT reached on delivered frames: #22 lead is
  218px. The floor remains a trigger, not a guarantee (the finer ladder was
  reverted after cutting the posed head / pushing it into the subtitle band).
- **#21 ECU loosened vs R22** (see R23-D1): at matched phase f28, face px
  63,230 (R22) → 33,475 (R23); brass centroid (1546, 514) → (1434, 442);
  the crop is wider and shifted. Still a coherent ECU insert (key + lock +
  hand readable, head cut at top = ECU grammar, no edge-cramming) — not
  defected as framing, but the R22 tightening is lost and the "ECU lock
  size" carried item went the wrong way.
- Birds-eye subject too small (Loop 02 #6, byte-identical): the figure reads
  as a small red disc from above; the reference keeps the subject readable
  from height.
- ECU lock size (Loop 01 #4 insert, byte-identical): readable but the
  reference pushes object inserts tighter.

Score reasoning: +1. The R22 scorecard said the #22 gain was cancelled by
the #25 defect; the defect is now fixed while #22 holds, so the gain counts.
The ECU loosening is real but small and is defected under R23-D1
(pacing/crop), not double-counted here.

## Character — 86 (R22: 85)

PRESENT:
- PREMIUM_STICKMAN read holds — round heads (ratio 0.34), thick even
  outlines, oval eyes, small mouths, thin limbs with rounded joints, minimal
  hands, ground shadows; costume differentiation; child scale; 8 expression
  states visible across shots (unchanged shots byte-identical; changed shots
  keep the same head geometry wherever the crop is unchanged).
- Elder stoop HOLDS (Loop 02 #17–#20 byte-identical to R22).
- **Stocky bulk — VERIFIED, closes the carried absent item** (torso-span
  measurement on delivered frames, stills `l02_s14_r23_f64.png` /
  `l02_s14_r22_f64.png`): Loop 02 #14 f64 — Chú Sáu torso span **117px**
  (R22: 78px) vs An **59px** (unchanged) — 2.0×; #13: 133px (R22: 89px).
  Viewed: Chú Sáu reads broad-shouldered and stocky beside An's slim column;
  he now reads via bulk, not only hat + beard. Loop 01 Ông Ba shots (#5–#13)
  re-rendered with the same treatment (head geometry identical).
- **Front-view hold — VERIFIED on delivered frames** (see Animation): the
  staged characters in Loop 02 #26 face front for all 141 frames — the first
  delivered sustained front view. BUT the shot's subject is absent (see
  R23-D2): no stocky front view of Chú Sáu exists.

ABSENT (unchanged unless noted):
- Fingers remain mitten-like with no articulated digits (Mai's decision
  pending — do not re-nag); gaze movement is subtle at full-frame distance
  (Mai: characters still read NPC-like, "chưa có hồn").
- Beard/hat reads are flat decals at close range (unchanged). Ông Ba's beard
  still reads as a flat grey semicircle floating under the chin (viewed
  Loop 01 #11 f64, `l01_s11_r23_f64.png`) — the hard horizontal top edge
  cuts across below the mouth, wider than the face.
- No front view of the stocky body type: Chú Sáu is absent from the only
  front shot (R23-D2).

Score reasoning: +1 for the bulk treatment — a genuine, visible, measured,
multi-shot body differentiation, the first of its kind. The front hold adds
no further point here because its subject is missing.

## Animation — 87 (R22: 87, unchanged)

PRESENT (holds re-measured + new exercise):
- Speech-locked nod: Loop 01 #11 head discs IDENTICAL R22→R23 — untouched.
- Walk swing: Loop 02 #9 byte-identical → envelope holds. Loop 01 #6 changed
  by sturdy geometry only (head discs identical); the walk mechanism is
  untouched.
- Squash at hammer contact: NOT re-measured head-track this round. The
  strike timeline is identical, the squash code is untouched in R23, and the
  contact staging was viewed (f18 — hammer on anvil, spark streaks; f19 is
  the dust-curve contact frame). The R22 17-frame head-track measurement
  governs unchanged behaviour; the #3 pixel diff is fully accounted for by
  bulk + dust/ember overlay changes.
- Rim-diff step structure: Loop 01 #12 head discs identical → holds.
- Sit persistence: Loop 02 #12 byte-identical → holds.
- Shield disc (Loop 01 #7): changed by sturdy geometry only; mechanism
  untouched.
- Birds-eye (Loop 02 #6): byte-identical → holds.
- **Front HOLD — VERIFIED on delivered frames** (closes the carried
  "NOT VERIFIED" item): Loop 02 #26, 141 frames — the staged characters face
  front for the whole shot (viewed f05/f38/f63/f135; 3 discs on all 15
  samples; diff curve shows only small periodic idle/ambient motion, median
  2,527px). The sustained front hold now has delivered-frame evidence.
  BUT the wave does NOT read: no arm rises in the wave window (viewed f38,
  inside the 87.97–89.17s wave event) because the wave's actor, Chú Sáu, is
  not staged (R23-D2). The front-view arm-gesture evidence is still missing.

ABSENT / NOT VERIFIED:
- **R23-D1 frozen tail:** Loop 02 #21's motion ends at ~f29 (1.2s); frames
  f30–f81 (2.2s) are near-frozen (diff curve mostly exact 0, blips ≤4.8K).
  A 2.2s dead hold reads as a stretched static shot, not a beat.
- Front-view wave/gesture: still no delivered-frame evidence (the wave event
  exists for an absent character).
- Squash exists ONLY at the hammer strike: no squash on landings, sits, or
  impacts elsewhere (unchanged).
- No secondary motion (hair/cloth/bag sway), no anticipation/overshoot
  beyond the strike cycle, walk remains a single shared gait family.

Score reasoning: no movement. The verified front hold (+1 worth) is
cancelled by the new frozen ECU tail and the still-missing wave (−1): one
absent item closed, one new defect added, the gesture gap unchanged.

## Environment — 83 (R22: 83, unchanged)

PRESENT:
- 12 archetypes + distinct dressing per location (unchanged; no environment
  code changed in R23 — all environment-bearing shots byte-identical except
  #11/#13/#14/#21–#26, whose changes are character/pacing, not dressing).
- Time-of-day identity (unchanged, byte-identical shots); roof dome HOLDS
  (Loop 02 #12 byte-identical); hanging pots HOLDS (Loop 02 #17/#19
  byte-identical); kitchen readability HOLDS; puddle rain-gate HOLDS
  (Loop 02 #0 byte-identical); animated smoke + cloud puffs HOLDS (Loop 01
  #5 changed by sturdy geometry only).
- The new shot #26 reuses the existing farmyard dressing (path, coop door,
  houses, hills) coherently.

ABSENT (unchanged): clouds still carry the flat grey underside bar and read
as cut-outs; backgrounds remain flat-shaded with limited texture depth vs
the reference; no weather systems; flue pipe/kettle readability still weak
(carried).

Score reasoning: no movement — no environment work landed in R23.

## Effects — 85 (R22: 84)

PRESENT (all localized measurements, Loop 01 #3 strike MCU unless noted;
`r23_dust.json`):
- **Impact ring + star flash (HOLDS):** anvil-neighbourhood bright px R23
  f06/f17 = 110/89 (identical to R22), f19/f20/f21 = 2958/2572/2411 (R22:
  3068/2611/2356) — the gated flash reads; deltas are the dust/ember overlay
  changes, as expected.
- **Speed lines (HOLDS):** the line-drawing code is untouched in R23, the
  strike timeline is identical, and the impact overlay re-measures intact
  (above). The R21 hammer-centred measurement governs unchanged behaviour.
- **Ember persistence (HOLDS):** the R22 ember overlay is untouched in R23;
  viewed f26/f29 show round ember dots above the anvil as in R22.
- **Dust strong phase — VERIFIED, closes the carried absent item**
  (tan-lift curve, ROI x400–800/y700–950, stills `l01_s03_r23_f26_dust.png` /
  `l01_s03_r23_f29_dust.png`): tan-count >2000 for **12 frames, f19–f30**
  (8365 → 8513 peak at f29 → 5401 at f30), vs R22's 2 frames at the same
  threshold (strong ~5–6 by alpha judgment). Viewed f26 (age 7) and f29
  (age 10): dense grey-tan puffs around the anvil base, clearly visible.
  The "10+ strong frames" target is MET. Fade completes by f32 (baseline).
- **Debris variety / glow pulse (HOLDS):** the dust-curve structure
  preserves the glow peak (f29 peak 8513); no mechanism change.

ABSENT / NOT VERIFIED:
- Burst variety ACROSS strikes: NOT VERIFIABLE this round (mechanism only —
  the dust fan rotates per impact-moment index, but no script has a 2nd
  strike; the Loop 01 2nd-strike change was reverted). Not defected.
- No impact shake (forbidden by the D2 fixed-camera rule — correctly
  absent, noted not defected); no weather systems.

Score reasoning: +1. The dust strong phase fully closes a carried absent
item with a measured 12 strong frames and visible puffs. Burst variety
remains untestable, holding the category back.

## Subtitles — 84 (R22: 84, unchanged)

PRESENT: subtitle JSONs verified — Loop 01: 7 cues, 28 phrases; Loop 02: 10
cues, 42 phrases (new cue: "Tôi nhìn Chú Sáu cười, / và hiểu ra: / kho báu
lớn nhất là cả nhà / ngồi ăn cùng nhau."); max phrase 30 chars, font 64px
everywhere, one size, max 1 line visible in all viewed frames, no overflow
(widest measured text span 1086px on #25 f36, inside the frame with margin).
Windows align to voice lines (same cache-pinned durations → same windows;
Loop 02 windows shift only after #21, consistently with the new timeline).
No subtitle-over-face overlap in any viewed frame — including #25, where R22
ran the subtitle across An's face (fixed by the camera guard, not the
subtitle system).

ABSENT (unchanged): no karaoke/word-highlight (ruled out); no speaker-colour
differentiation; subtitles occasionally overlap lower bodies/feet though
always legible; no on-screen text integration beyond subtitles + end card.

Score reasoning: no movement — the rules held in R22 and hold in R23; the
new cue follows them.

## Audio — 75 (R22: 75, unchanged)

PRESENT (structure/sync/levels only):
- **Voice pinning / TTS cache — VERIFIED again.** Loop 01: 7/7 cached.
  Loop 02: 9/9 prior lines cached; line 10 (new SC06_SH03 narration,
  An/paloma) freshly synthesized, as expected. Per-character voices in the
  manifest: An=paloma, Chú Sáu=ronan, Bà Tư=MAI_01, Bé Tí=MAI_03.
- **Loop 02 mix: first 70s bit-identical to R22** (per-second max diff 0
  for s0–s69; divergence starts at s70 = the #21 extension, as expected).
  Mix length 4,623,840 samples (96.33s) vs R22 4,236,000 (88.25s) — the
  +8.08s is the #21 extension + new shot #26.
- **Footstep foley:** Loop 01 placements identical 80/80, all 15 shots.
  Loop 02 112→128: the only changes are shot #21 (placed 0→6) and the new
  shot #26 (10) — see R23-D3 flag below. All other 25 shots identical.

ABSENT / UNVERIFIED / FLAGGED:
- **Pronunciation UNVERIFIED** — the tester cannot listen. No claim about
  voice naturalness, tone, or correct Vietnamese pronunciation. Mai's
  listening verdict on the audition packs is still awaited.
- **No BGM** — script BGM is NONE; the BGM decision is awaiting Mai. The
  reference uses music beds; these renders have none.
- **R23-D3 (FLAG, needs a listen):** 6 footfall placements now appear in
  the #21 ECU key close-up (R22: 0) and 10 in the static #26 hold. The
  tester cannot verify audibly whether footsteps sound during a key insert
  or a standing hold; if audible, they are wrong. Flagged, not defected.
- No SFX beyond the scripted set; no combat SFX (combat system is
  visual-only in phase 1 — not exercised by the loop scripts).

Score reasoning: no movement — pinning holds, the pre-#21 mix is
bit-identical, and the new placements are unverified rather than verified
wrong. The BGM and listening gaps are unchanged.

## Holds summary (all re-verified on delivered frames)

| Hold | Result |
|------|--------|
| R19-D1 lamp visibility (#17 L02) | HOLDS (byte-identical) |
| R19-D2 key/bag clearance (#11 L02) | HOLDS (shot changed by bulk only; viewed, no occlusion) |
| R20-D1 ECU reframe (#21 L02) | HOLDS in geometry, LOOSER crop (see R23-D1; no edge-cramming return) |
| #15/#16 insert framing | HOLDS (byte-identical) |
| Speech-locked nod beat (#11 L01) | HOLDS (head discs identical R22→R23) |
| Walk swing envelope (#6 L01 / #9 L02) | HOLDS (#9 byte-identical; #6 bulk geometry only) |
| Squash dip (#3 L01) | HOLDS (timeline identical, code untouched; head-track not re-measured) |
| Rim-diff step structure (#12 L01) | HOLDS (head discs identical) |
| Sit persistence (#12/#13 L02) | HOLDS (#12 byte-identical; #13 bulk only) |
| Child scale | HOLDS (head discs identical wherever the crop is unchanged) |
| D12 kitchen readability | HOLDS (byte-identical) |
| Shield disc (#7 L01) | HOLDS (bulk geometry only) |
| Birds-eye (#6 L02) | HOLDS by byte-identity |
| Night identity + dome | HOLDS (byte-identical) |
| Puddle rain-gate (#0 L02) | HOLDS (byte-identical) |
| Animated smoke + cloud puffs (#5 L01) | HOLDS (bulk geometry only) |
| Ring + star (#3 L01) | HOLDS (re-measured, gated) |
| Speed lines (#3 L01) | HOLDS (mechanism untouched, overlay intact) |
| Ember persistence / debris / glow (#3 L01) | HOLDS (re-measured / viewed) |
| Elder stoop (#17–#21 L02) | HOLDS (byte-identical) |
| F1 give_to tracking (#18 L02) | HOLDS (byte-identical) |
| Subtitles / TTS cache / mix | HOLDS (see Audio; 70s bit-identical) |
| Front hold | VERIFIED (was NOT VERIFIED) — see Animation |
| contact_audit / staging_duplication_audit | Same verdicts as R22 (pre-existing, NOT regressions) |

## New defects (R23)

- **R23-D1 (MODERATE): Loop 02 #21 ECU — stretched static hold + loosened
  crop.** The 3.4s ECU completes its action in ~1.2s (motion ends ~f29);
  frames f30–f81 (2.2s) are near-frozen (diff curve mostly exact 0). The
  extension reads as a dead hold, not a beat. The crop also loosened vs R22
  (face 63K→33K px at f28). The pacing merge must not extend insert shots
  past their action, and the ECU anchor must keep the R22 tightness.
- **R23-D2 (MODERATE): Loop 02 #26 front shot — subject absent, wave lost.**
  The shot's subject, Chú Sáu, appears in NO frame (3 discs on all samples;
  scene `visible_characters` lacks him) while his IDLE/WAVE events exist and
  the subtitle names him ("Tôi nhìn Chú Sáu cười"). The front-view wave has
  no delivered evidence. Staging must include every character with action
  events in the shot, or the shot must not name an absent character.
- **R23-D3 (FLAG): foley placements in #21 ECU (0→6) and static #26 hold
  (10).** Needs a listen check: footsteps during a key close-up / standing
  hold would be wrong. Not defected (tester cannot listen).

## Per-item verdicts (R23 order)

| # | Item | Verdict |
|---|------|---------|
| 1 | R22-D1 guard (#25 L02) | **VERIFIED** — 3 whole heads, 0 edge touches, all 73 frames; group context survives |
| 2 | Face floor (#22 L02) | **PARTIAL** — heads whole, no subtitle overlap, but lead 218px (R22: 216px); 320 floor NOT reached |
| 3 | Front-view shot (#26 L02) | **PARTIAL** — hold VERIFIED (141 frames front-facing); wave/subject FAILED (Chú Sáu absent, R23-D2) |
| 4 | Stocky bulk | **VERIFIED** — Chú Sáu torso 117px vs An 59px (R22: 78px); reads stockier |
| 5 | Dust strong phase (#3 L01) | **VERIFIED** — 12 strong frames (f19–f30) vs R22's ~5–6; target met |
| 6 | R23-D1 (#21 ECU + stray check) | **DEFECT CONFIRMED** — 2.2s frozen tail + loosened crop; NO stray behaviour in #22–#24 |
| 7 | Burst variety | **NOT VERIFIABLE** — mechanism only, no 2nd strike in any script |
| 8 | Regression sweep | **CLEAN except R23-D1/D2/D3** — L01 geometry identical, subtitles hold, audio placements hold (see flags) |

## R24 fix order

1. **R23-D2 (staging/visibility):** a character with action events in a shot
   must be staged in that shot. Fix the SC06 `visible_characters` /
   event-staging mismatch so Chú Sáu appears in #26 and the front-view wave
   reads; re-measure (4 discs, wave visible in the event window). General
   rule, not a per-script patch: staging must derive from the shot's event
   actors.
2. **R23-D1 (pacing):** insert/ECU shots must not be extended past their
   action. Cap the #21 ECU at the action duration (~1.2s) or add a real
   settling beat (hand withdraw, door creak-open); restore the R22 ECU
   tightness (face ~62K px at end phase). Re-measure the diff curve: no
   >0.5s frozen tail on any shot.
3. **R23-D3 (audio gate):** footstep foley must be suppressed in ECU
   inserts and static holds (or verified inaudible by a listen check).
   Re-check placements: #21 back to 0, #26 to 0 unless characters walk.
4. **Face floor (restate or reach):** the 320px floor was not reached in
   R22 or R23 (216/218px). Either reach it within safe_frame's rules or
   restate the floor honestly as the achievable trigger value, and stop
   carrying it as an open target.
5. **Front-view wave:** once R23-D2 is fixed, verify the wave reads in
   front view (arm rise/spread in the event window) — the gesture evidence
   is still missing.
6. **Polish (carried):** flue pipe/kettle readability, squash beyond the
   strike, ECU lock size (now regressed — see R23-D1), weather systems,
   shackle-beat richness, across-strike burst variety (needs a second
   strike in a test script), beard integration (Ông Ba's floating-beard
   read), birds-eye subject size.
7. **Awaiting Mai (do not re-nag):** BGM decision, listening verdict
   (audition packs), fingers keep/remove.
