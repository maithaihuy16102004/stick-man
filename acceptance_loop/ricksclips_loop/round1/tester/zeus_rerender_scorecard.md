# Tester Re-Score — Zeus Round-1 Re-Render (`req_4d4db02aaef5`)

**Role:** independent visual QA tester (read-only). This scorecard re-measures
the round-1 Zeus re-render against the same RicksClips reference dossier and
the same method as the baseline, so the scores are directly comparable. It is
a measurement report for ATLAS, not a verdict — **Mai is the final judge** of
whether any draft reaches 90% similarity. No category below is declared as
passing the ≥90 gate.

**IMPORTANT — what this draft is:** rendered 2026-11-14 after the round-1
fixes (always-on thick brows, back-of-head hairline, one-eye trait wiring,
map-shot suppression, anchor tiers, locomotion widening, insert anchor union,
declared-signature-prop fix, trailing-silence verifier fix) and after the
QA_FAILED run `req_760502875643` was re-rendered with the fixed verifier.
Baseline for comparison: the Nov 13 draft `req_b2287c8ab641` (88 shots,
284.71 s), scored in `tester_baseline_scorecard.md`. This draft: 84 shots,
284.42 s — the shot count differs because the timeline was re-planned on
measured durations; **Nov 13 shot numbers do not map 1:1** to this draft.
Shots below are identified by new-plan index + scene + time.

## Draft evaluated

| Draft | Job | File | Duration | Frames | Shots |
|---|---|---|---|---|---|
| Zeus Ep1 round-1 re-render | `req_4d4db02aaef5` | `agent/jobs/req_4d4db02aaef5/draft.mp4` | 284.42 s | 6826 | 84 |

1920×1080, 24 fps, H.264/AAC (verified by ffprobe). Technical QA:
TECHNICAL_PASS (`mp4_verification.json`: 40/40 lines, 0 failures);
status CREATIVE_REVIEW_REQUIRED; `contact_audit.json`: 4/4 interactions
passed (see Effects — the 4 audited interactions are potion, hammer, and
bolt ×2; trident/helmet are NOT among them).

## Reference

`acceptance_loop/cinematic_upgrade/RICKSCLIPS_REFERENCE_DOSSIER.md` — traits
observed from two full @RicksClips3000 Shorts (33M- and 28M-view videos):
big round white head with thick black outline; small dot/oval eyes; **thick
short eyebrows carrying most expression**; thin stick arms/legs, **no fingers**,
small oval feet; 1–2 flat costume colors + ONE role-identifying accessory;
no full walk cycle (poses, pose shifts, sliding; speed from cuts); hard cuts
between STATIC shots (~5–6 s average); medium/full dominant, face close-ups for
expression, clean object inserts; detailed photographic 3D backgrounds with
THREE depth layers including BLURRED FOREGROUND; strong time-of-day palettes;
word-by-word karaoke subtitles; single narrator; light music; sparse SFX.

## Deliberate differences (Mai's locked rules — NOT scored as defects)

Same as baseline: 16:9; first-person per-character voices (narrator forbidden);
head ratio locked at 0.34 (only face readability, expression, and trait
distinctiveness within the locked design are scored); short-phrase 64 px
subtitles (readability, splits, timing, obstruction — not karaoke style).
Open decisions NOT assumed resolved: fingers (reference has none, ours has
3 splayed fingers) and head-ratio variation are noted as gaps but weighted
lightly, since Mai has not ruled on them.

## Method

- Extracted the MIDDLE frame of every shot (84 frames), one ffmpeg invocation
  per frame (`-nostdin`, `-ss` before `-i`), boundaries from
  `timeline.json` (`start_sec` + `duration`, verified tiling continuously:
  last shot ends 283.91 s, plus tail to 284.42 s).
- Built 7 labeled contact sheets (shot index / scene / type / start–end /
  actor / props / holder) and viewed all of them firsthand.
- Extracted targeted detail strips/crops for severe-defect verification:
  walk-travel strips #31/#65 (3 frames each), ECU-exit strip #49 (3 frames),
  handover strip #59 (3 frames), full-res frames #25/#42/#53/#68/#72,
  head crops (#48 middle, #52 both, #54 Cyclops, #38 OTS, #25 Amalthea),
  corner crops (#54/#55/#56/#57/#58/#59/#60), hammer frame at 189.5 s,
  subtitle band at 172.5 s ("sở / hữu").
- Cross-checked records in the job dir (read-only): `subtitles.json`,
  `mp4_verification.json`, `isolation_audit.json`, `coverage_audit.json`,
  `contact_audit.json`, `timeline.json`, `frames/motion_report.json`
  (per-shot `prop_draws` telemetry, `locomotion_widened`, anchor tiers),
  `character_design.json`. Audio levels measured with ffmpeg
  `volumedetect` on the delivered MP4.
- Quantified near-identical adjacent framing: mean absolute pixel difference
  (MAD) between consecutive mid-frames at 160×90 grayscale. Median MAD is
  31.18 (baseline ~37); pairs below 3.0 are objectively near-identical.
- The baseline scorecard's Zeus defect list (Z-C1…Z-F3) was used as a
  checklist; every severe defect below was RE-VERIFIED firsthand from this
  MP4. ATLAS's audit (`zeus_rerender_audit/ATLAS_AUDIT.md`) was context
  only — every claim below was checked independently in this pass,
  including the four flagged items: (a) the shot-48 one-eye identity,
  (b) trident/helmet visibility across ALL their shots, (c) the dotted
  diagonal corner artifact, (d) readability of ALL object_insert shots.
- **UNVERIFIED by this pass (cannot listen):** pronunciation, voice naturalness,
  SFX audibility/quality by ear, music balance by ear. The audio score below
  covers ONLY sync, completeness, levels, and isolation as measured from
  records and waveforms, and says so.

## Scoring scale

Same as baseline, 0–100. 90+ = matches the reference, trivial gaps only.
70–89 = recognizably close, visible gaps. 50–69 = partial, major traits missing
or broken in a substantial minority of shots. 30–49 = weak, systemic breakage.
Under 30 = mostly absent or broken. Scores are whole numbers; no false
precision is claimed.

---

## Score table

| Category | Baseline Zeus v3 `req_b2287c8ab641` | Round-1 Zeus `req_4d4db02aaef5` | Δ | Gate ≥90 |
|---|---:|---:|---:|---|
| Camera (angles / framing / cuts) | **40** | **48** | +8 | NOT MET |
| Character (design / proportions / face / expression) | **50** | **62** | +12 | NOT MET |
| Animation (locomotion / acting / readability) | **45** | **47** | +2 | NOT MET |
| Environment (depth / detail / palette) | **45** | **48** | +3 | NOT MET |
| Effects (SFX / VFX / glow integration) | **50** | **52** | +2 | NOT MET |
| Subtitles (readability / splits / timing) | **60** | **60** | 0 | NOT MET |
| Audio (voice / SFX / music — verified axes only) | **65** | **65** | 0 | NOT MET |

**No category in this draft reaches 90. The loop gate is not met.** The
biggest move (+12) is Character, driven by the Cyclopes one-eye fix landing
visibly and the signature props now being drawn. Camera improved (+8) on the
frozen-crop exit fix and fewer pixel-identical pairs, but the insert family
did not improve at all. Animation, Environment, and Effects moved only
slightly; Subtitles and Audio are unchanged on the measured axes — the
subtitle splits reproduce exactly, and the audio records are identical in
every measured number.

---

## Per-category evidence

### Camera — 48 (baseline 40, +8)

What matches the reference: 84/84 shots `static_anchored` with hard cuts;
medium and establishing shots are generally well-framed (temple, coastal
town, forge wides); average shot length 3.39 s (baseline 3.23 s; reference
~5–6 s). Camera angles on paper: 50 eye-level, 22 high, 10 low, 1 OTS.

What changed vs baseline, all verified firsthand:

- **Z-C2 FIXED (severe). No subject exits the frozen crop in any sampled
  ECU.** Three samples of ECU #49 (161.8/163.0/164.4 s,
  `detail_r2z/strip_ecu49.png`) show both figures staying in frame
  throughout — the Nov 13 failure (subject walks out, last ~1.5 s an empty
  frame) does not reproduce. Cause visible in the records: 13 shots are
  `locomotion_widened`, including ECUs #49 and #64 — the widening prevents
  the exit by widening the crop. The trade-off is Z-C6 (below): the "ECU"
  no longer frames as an ECU.
- **Z-C5 PARTIAL (medium). Fewer pixel-identical pairs, same staging
  repetition.** Only ONE adjacent pair is objectively near-identical
  (#0/#1, MAD 1.62); very-similar pairs #12/#13 (5.16), #41/#42 (4.76),
  #67/#68 (4.04). But the planner itself flags 23 shots with
  `repeated_framing_warning`, and visually the same staging repeats across
  whole scenes: the 5-figure Titanomachy lineup in 9 consecutive shots
  (#62–#70), the siblings lineup in 7 (#41–#47), the temple two-shot in
  10 (#4–#13). MAD does not flag these because figure positions and glow
  differ slightly — the framing identity is what matters and it is visible.
- **Z-C1 STILL BROKEN (severe). Object inserts: 11 of 13 broken, 2 partial,
  0 clean.** Graded shot by shot from full-res mid-frames (see insert table
  below). The prop+hand-union insert anchor did not fix the family: the
  inserts still frame legs without heads, heads without the object, or
  nothing at all. The dedicated helmet insert #72 (actor Hades) shows legs
  + empty splayed-finger hands and NO helmet — telemetry confirms no prop
  draw in that shot at all.
- **Z-C3 STILL BROKEN (severe). The bolt handover does not read.** Three
  samples of #59 (195.6/196.5/198.5 s, `detail_r2z/strip_handover59.png`)
  show the same tight crop in all three: legs + torso fragment + a glowing
  bolt at hand level. No heads, no giver, no receiver, no give/receive
  motion across the 3 s span. The contact audit's HAND_OVER PASS
  (visibility 1.0) is record-only; the story beat is invisible.
- **Z-C4 (medium). Figure overlap in ~8 shots** — heads stack into
  two-headed figures: #29, #31 (walk strip frame 1), #42 (Cronus head over
  a sibling head), #47, #65 (strip frame 1), #73, #80, #81. Same family
  and similar count as baseline (11).
- **Z-C6 (medium). Shot-type / framing mismatch persists, 7+ shots:**
  #6/#9 `close_up` render wide; #43 `close_up` shows the 5-figure lineup;
  #49 `extreme_close_up` renders a wide two-shot; #64 `extreme_close_up`
  renders the 5-figure lineup; #81 `close_up` renders wide; #53
  `object_insert` renders a medium two-shot; #40 `object_insert` renders
  4 giant heads.
- **Z-C7 (medium). Edge cuts in ~8 shots:** #15 (foot intrudes at right),
  #20 (head cut at top), #30 (head cut at right), #38 (OTS), #49 (figure
  sliver at right edge), #58 (head cut at right), #70/#78 (head cut at
  right).
- **Z-C8 (medium). Giant-head ECU/close-ups persist:** #2 (giant head,
  5.6 s), #54 (2 giant heads), #70 (3 giant heads), #75 (2 giant heads on
  plain dark background).
- **Z-C9 (mild).** Large empty foreground bands in 10+ shots (#3, #17,
  #62–#70 — in #68 the bottom 35% is empty brown floor + subtitle).

#### Insert table — all 13 `object_insert` shots, graded from full-res frames

| Shot | Scene/time | Object | Grade | What the frame shows |
|---|---|---|---|---|
| #15 | sc3 48.8–50.1 | stone | PARTIAL | Stone hexagon large at hand; head cut at top; no visible grip; foot intrudes at right edge |
| #16 | sc3 50.1–52.1 | stone | BROKEN | Giant head + floating stone hexagon, no hand contact; giant limb fills right edge |
| #18 | sc3 55.0–57.8 | stone | BROKEN | Legs-only; stone at hand; head cut |
| #21 | sc3 66.1–71.0 | stone | PARTIAL | Legs + stone at hand; head cut at top |
| #28 | sc4 84.7–85.9 | stone/boulder | BROKEN | Legs-only; stone at crotch level; heads cut; no boulder |
| #34 | sc4 106.7–109.4 | stone/boulder | BROKEN | Legs-only + stone; head cut; no boulder |
| #40 | sc6 130.2–132.8 | stone/potion/trident/helmet | BROKEN | 4 giant heads; stone a small hexagon between heads; no trident/helmet visible |
| #45 | sc6 147.4–150.2 | stone/potion/trident/helmet | BROKEN | Legs-only; heads cut; stone at hand; no trident/helmet visible |
| #53 | sc7 178.9–184.1 | chain | BROKEN | Medium two-shot; NO object at all (chain undrawn); not an insert framing |
| #54 | sc8 184.1–186.0 | bolt/trident/helmet/hammer | BROKEN | 2 giant heads; bolt a small zigzag between them; one-eye reads, object does not |
| #55 | sc8 186.0–187.2 | bolt/trident/helmet/hammer | BROKEN | Legs-only + tiny bolt zigzag at crotch; no heads, no context |
| #59 | sc8 195.3–201.6 | bolt/trident/helmet/hammer | BROKEN | Torso fragment + glowing bolt; no heads; subtitle narrates Hades's helmet (visual/narration mismatch); no helmet |
| #72 | sc10 244.8–246.1 | stone/trident/helmet | BROKEN | Legs + empty hands; NO helmet; no head; no context; telemetry: zero prop draws |

### Character — 62 (baseline 50, +12)

What matches: consistent design across all 84 shots; full 14-character cast
present; Cronus's 1.8× scale reads clearly (#4, #41–#47, #62–#70); feet
generally grounded; brows now present on every face sampled; mouth-shape
variation exists (line, open oval, small "o" — e.g. #52 left figure).

What changed vs baseline, all verified firsthand:

- **Z-H1 FIXED (severe). Cyclopes have ONE eye + one brow.** Verified in
  every scene-7/8 appearance: enlarged crops of #48 (middle figure),
  #52 (right figure), #54 (left head), #56/#58/#60/#61 (leftmost figure)
  all show a single central oval eye + one brow. The trait reads clearly
  and distinctively.
- **(a) One-eye identity — NO LEAK.** The shot-48 concern is resolved:
  shot 48's visible cast is `['Zeus', 'Cyclopes', 'Hecatoncheires']` and
  exactly ONE figure in the shot is one-eyed; the one-eyed figure changes
  screen position across shots (#48 middle, #49/#50/#52 right, #51
  middle) while the cast always contains exactly one `Cyclopes` entry.
  Crucially, NO one-eyed figure appears in any shot whose visible cast
  lacks Cyclopes — none in scenes 1–6 or 9–10 across all 84 mid-frames.
  The trait is correctly scoped to the Cyclopes figure, not leaked onto
  Zeus or anyone else. (The script's "three Cyclopes" render as a single
  Cyclopes figure — a cast-count simplification, not a trait leak.)
- **Z-H4 PARTIAL (medium). Brows exist everywhere, but carry no
  expression.** Every close-up sampled shows two short flat horizontal
  dashes; brow angle never changes across 84 shots, so no emotion
  (angry, afraid, thoughtful, joyful) can be distinguished from the
  brows. Expression variation is mouth-only. The reference's expression
  system is present in form but not in variation — the same limit the
  Ep1 re-score found.
- **Z-H7 PARTIAL (severe). Trident and helmet are now DRAWN; chain and
  boulder are not.** Renderer telemetry (`prop_draws`) records trident +
  helmet draws in 17 shots each (#42–#44, #47, #57, #59–#60, #65, #68–#70,
  #75, #77, #79–#82); `coverage_audit.json` now lists only 2 FAILED props
  (chain, boulder) vs 4 in the baseline. Visually confirmed at full res:
  in closer framings the trident reads as a 3-pronged fork (#42 rightmost
  figure, #57 middle figure at 189.5 s) and the helmet as a gray dome
  held in hand (#42 leftmost figure, #57 right figure). BUT in wide shots
  they shrink to ~40–50 px marks that do not read at normal viewing size
  (#68: trident a tiny fork, helmet a small dome), and they are ABSENT
  from the shots that exist to show them (#72 helmet insert: zero draws;
  #40/#45/#54/#55 inserts: no trident/helmet visible). The fix landed at
  draw level; the camera defeats it. Chain: no chain in any of the 84
  mid-frames, coverage FAILED "drawn in no shot" (sc7 #48–#53). Boulder:
  no boulder in any mid-frame, coverage FAILED (the gray hexagon on the
  ground in #25/#41 is the swaddled stone, not a boulder).
- **Z-H5 (medium). Characters still largely indistinguishable.** All 14
  share one face/body system in two suit colors (#3a4a5f / #c9b18c per
  `character_design.json`); only scale (Cronus), the one-eye trait, and
  the tiny hand-held props differentiate anyone. No worn accessories
  (no helmet ON a head, no crown, no robe color per character). The
  reference's "one identifying accessory per character" is still absent
  as a worn, readable trait.
- **Z-H2 (medium). Hecatoncheires: no multi-arm figure anywhere.** No
  figure with more than 2 arms appears in any of the 84 mid-frames, and
  shot #71 (actor Hecatoncheires, "Hecatoncheires đứng canh cổng") has a
  visible cast of only the 6 siblings — the gate guard is not in the
  shot at all. The "một trăm cánh tay" narration has no visual
  counterpart.
- **Z-H3 PARTIAL (medium). OTS #38: curved boundary, still reads as a
  disc.** Enlarged crop (`detail_r2z/ots38_head.png`) shows a dark navy
  upper ~40% with a curved boundary over a white lower crescent. The
  boundary is curved (hairline-like in form), but at this size the head
  still reads as a two-tone disc / beach ball, not the back of a head.
- **Amalthea horns (new detail, mild).** Full-res #25: the middle figure
  (actor Amalthea) has ONE thin dark bent line on top of the head,
  reading as an antenna or stray hair — not curved golden-brown horns
  (no curve, no gold-brown color, only one line, not a pair).
- **Z-H6 (mild).** 3 splayed fingers vs the reference's fingerless hands
  (open decision — weighted lightly). Clearly visible in #72's empty
  hands and throughout.
- **Z-H5-adjacent (mild).** The "v" artifact + thin ground lines under
  the feet persist in most shots (#4, #25, #41, #53, #68); detached
  shadows persist (#27, #31).

### Animation — 47 (baseline 45, +2)

What matches: leg cycles with alternating legs read in traveling walks;
figures hold poses cleanly with no jitter in sampled strips; the bend at
#27 attempts the stone pickup; the bolt's glow follows the holder's hand
in medium shots.

What fails:

- **Z-A1 (medium). Tracking shots still do not travel.** Three samples
  of #31 (93.5/95.5/97.5 s, `detail_r2z/strip_walk31.png`) show legs
  cycling but screen positions essentially unchanged over 4 s; three
  samples of #65 (218.6/219.8/221.0 s, `detail_r2z/strip_walk65.png`)
  show the lineup holding position with minimal leg movement. Same
  walk-in-place family as the baseline's #44/#69.
- **Z-A2 (medium). Titanomachy still reads static.** #62–#70 show the
  same 5-figure standing lineup; #66's narration says "vẫn đang ném sét
  vào họ hàng" but there is no throwing pose and no bolt visible in any
  hand in the mid-frame. Fight actions remain vocabulary gaps in the
  records (58 classified gaps).
- **Z-A3 (medium). The handover has no readable motion** (Z-C3): the
  bolt sits glowing in one hand across the whole #59 span; ownership
  change is record-only.
- **Z-A4 (medium).** `coverage_audit.json`: 58 IMPLEMENTED + 4
  PARTIALLY_IMPLEMENTED action events (same 4-partial count as baseline,
  incl. the hammer strike and bolt receive falling back in ≥1 shot);
  94 unsupported entries, 58 vocabulary gaps — identical pattern to
  the Nov 13 draft. A large share of scripted actions never becomes
  motion.
- **Z-A5 (mild).** #27: the figure bends while the head stays level
  (same disjointed pickup pose as baseline #29). #16: a giant dark limb
  fills the right edge, unreadable as anyone's body part.
- The +2 reflects only that the bolt/hammer contact moments now have
  visible props in hand (record-verified contact + visible glow), where
  the baseline had contact records with no visible prop.

### Environment — 48 (baseline 45, +3)

What matches: the forge is still the best environment (furnace with glow
ring, anvil + visible sparks, workbench, crates, brick walls — #56–#61,
and the anvil/sparks read better than in Nov 13); temple, coastal town,
cave, and battlefield all read at minimum; no bus in any scene-10 shot;
no brown-box props; cave shots are readable; the end card + disclaimer
are correct and centered (#83).

What fails vs the reference's detailed 3D backgrounds with 3 depth layers:

- **Z-V1 (medium). ENV-BLOB persists:** flat magenta ellipses on white
  plinths (#17, #35); flat blue dome ellipses on white rooftops (#35,
  #39); flat gray cloud ellipses in the battlefield sky (#62–#70, and
  #70's are cut at the top edge). Same shapes, same shots family as
  baseline.
- **Z-V2 (medium). Depth system partial at best.** A BLURRED FOREGROUND
  element now exists in the temple scenes — a blurred column at the
  left edge (#0, #3, #41–#47) that reads as a coherent foreground
  object, better than the Ep1 re-score's "smear" finding. But it is
  confined to the temple set: cave, forge, coastal town, and
  battlefield shots still have a flat painted background with no
  3-layer staging, and 10+ shots have large empty foreground bands.
- **Z-V3 (medium). Flat, repetitive, monotonous — plus location reuse.**
  The cave is brick floor + black featureless boxes + one torch
  (#24–#32, #48–#53); the coastal town repeats the same white boxes;
  the battlefield is bare brown planks. NEW explicit finding: Tartarus
  (sc7, #48–#53) reuses the IDENTICAL cave set as scene 4 (same brick,
  same boxes, same torch) — location identity is weak; nothing
  distinguishes the underworld gate from the Cretan cave.
- **Z-V4 (mild).** No strong time-of-day palettes — flat blue sky or
  flat dark cave throughout; the reference's night/sunset/day shifts
  are absent. Trees are identical blob-canopy lollipops in every
  outdoor scene.
- **Z-V5 (mild).** Floating yellow glow ring detached from the furnace
  persists (#56, #58, #61) — reads as an unexplained floating object
  in those framings.
- **R2Z-N1 (mild, NEW). Dotted diagonal seam artifact.** A thin dotted/
  dashed diagonal line crosses the background wall in tight forge/cave
  crops, confirmed at full res in #55 and #59 top-right corners and
  visible in the #57 frame at 189.5 s (vertical dotted seam left of
  center + diagonal at top-right). It reads as a texture-tile seam
  exposed by the crop zoom. Localized to tight crops; not visible in
  wide shots.

### Effects — 52 (baseline 50, +2)

What matches: the lightning bolt reads (gold zigzag) and its glow reads
on the holder's hand in medium shots (#57, #60, #65, #68); the FORGE
HAMMER is now distinctly visible (gray head + brown handle in hand at
189.5 s, #57 — the baseline's sampling-only "hammer not visible" no
longer holds); forge sparks read; anvil reads; `mp4_verification.json`
records 6 SFX measured with 0 failures; rain N/A in Zeus.

What fails / limits:

- **Z-F1 (medium, improved but open). Glow wash + black grip mass in
  the handover insert #59.** The halo is now LOCALIZED around the
  hand/bolt (~1/3 of frame width) rather than covering the whole frame
  as in the Nov 13 #62 — a real improvement. But it still swallows the
  torso fragment, and the black grip blob under the bolt is still
  larger than the bolt itself (`detail_r2z/strip_handover59.png`). The
  glow integration that works in medium shots still fails at insert
  zoom.
- **Z-F2 (medium). 9 of 26 audio cues FAILED in `coverage_audit.json`
  — identical to Nov 13:** 5 genuinely unmapped sounds + 4 NONE-flag
  coexistence cases (SFX_002/005/010/012 — SFX_010, lightning-first-
  grip, still has no sound). SFX coverage is incomplete by the same
  amount.
- **Z-F3 (mild).** The cup/potion reads only faintly (small white
  trapezoid at a hand in #42; `prop_draws` records the potion in exactly
  1 shot). The cup-handover inserts (#40/#45) show heads and legs
  instead of the cup.
- SFX audibility by ear is UNVERIFIED (records only).

### Subtitles — 60 (baseline 60, 0)

What matches: present throughout all 40 lines, one consistent 64 px size,
bold white with outline, centered lower frame, no overflow, no
single-token orphans at line wrap, text matches the script lines checked.

What fails — UNCHANGED from baseline, verified 1:1:

- **Z-S1 (medium). All 9 compound splits ACROSS TIME reproduce exactly,
  verified 9/9 directly in `subtitles.json` (same lines, same fragment
  durations):** "tương / tự." (L3, lone "tự." 0.18 s), "quyền / lực."
  (L3, 0.24 s), "vị / thần," (L2, 0.30 s), "đánh / bại…" (L11),
  "giải / thoát." (L21, 0.35 s — visible across #44 "được giải" → #45
  "thoát."), "tham / chiến," (L32, 0.33 s), "tạo / ra." (L27, 0.16 s),
  "bắt / đầu." (L36, 0.22 s), "mặc / áo…" (L25). Lone fragments flash
  for 0.16–0.35 s (7 of 9). The phrase-tiling defect is untouched.
- **Z-S2 (medium). Both compound splits at line wrap persist:** "năm
  anh / chị em" (visible in #2: line 1 ends "năm anh", line 2 is
  "chị em"); "sở / hữu" (verified in the burned frame at 172.5 s:
  line 1 ends "…khổng lồ sở", line 2 starts "hữu một" —
  `detail_r2z/sub_sohuu_band.png` — although the phrase is intact in
  `subtitles.json`, the render wrap still splits it).
- "tiết kiệm" is intact (previously split) — confirmed in #12.
- No subtitle-timing record-vs-render check was repeated for Zeus in
  this pass beyond the splits above; the Ep1 re-score found a ~1.7 s
  record-vs-render lag in that draft, but no equivalent Zeus claim is
  made here.

### Audio — 65 (baseline 65, 0; verified axes only)

Verified from records + waveform measurement (NOT listening):

- `mp4_verification.json`: PASSED, failures []; 40/40 lines found in the
  rendered MP4 audio, max onset error 0.0233 s (baseline 0.025 s); A/V
  duration diff 0.0033 s (baseline 0.002 s).
- `isolation_audit.json`: PASSED, failures [] (scene-local beds, mute
  spans).
- All 6 stems exist (`audio/`: narration, dialogue, foley, footsteps,
  ambience, music + mix). Language check clean, 0 violations.
- MP4 audio levels: mean −21.4 dB, max −1.5 dB — IDENTICAL to the
  baseline numbers (healthy, no clipping).
- First-person per-character voices are the required structure, not a
  reference deviation to penalize.

Drags: 9 FAILED audio cues in coverage (Z-F2) — over a third of the
planned SFX/ambience cues render no sound, unchanged from Nov 13.
UNVERIFIED: pronunciation, voice naturalness, SFX audibility/quality by
ear, music-vs-speech balance by ear. The score covers
sync/completeness/levels/isolation only; if listening finds
pronunciation defects, this score falls.

### Zeus round-1 defect list (vs baseline IDs)

**Fixed:** Z-C2 (subject exits frozen crop — no exit in any sampled ECU),
Z-H1 (Cyclopes 2 eyes → one eye + one brow, correctly scoped, no leak).
**Partial:** Z-C1 (inserts: 2 partial, 11 broken — anchor change did not
fix the family), Z-C5 (1 pixel-identical pair vs several; staging
repetition persists, 23 planner warnings), Z-H3 (OTS curved boundary,
still disc-like), Z-H4 (brows present, zero angle variation),
Z-H5 (props drawn but tiny/unworn; characters still indistinguishable),
Z-H7 (trident/helmet drawn in 17 shots, readable only in close framings;
chain/boulder still undrawn), Z-F1 (glow localized, still washes
inserts), Z-V1 (blobs persist; blurred FG pillar in temple only),
Z-V2 (depth partial, temple only).
**Still open:** Z-C3 (handover unreadable), Z-C4 (overlap ~8 shots),
Z-C6 (type/framing mismatch 7+ shots), Z-C7 (edge cuts ~8 shots),
Z-C8 (giant-head ECUs), Z-C9 (empty foreground bands), Z-H2
(Hecatoncheires 2-armed/absent), Z-H6 (fingers, "v" artifact), Z-A1
(walk-in-place), Z-A2 (static Titanomachy), Z-A3 (handover motion),
Z-A4 (partial/unsupported actions, identical counts), Z-V3 (flat/
repetitive env), Z-V4 (no time-of-day palettes), Z-V5 (floating ring),
Z-F2 (9 failed audio cues), Z-F3 (faint cup), Z-S1 (9 time-splits,
exact), Z-S2 (2 wrap splits).
**New in this draft:** R2Z-N1 — dotted diagonal texture seam in tight
forge/cave crops (#55/#59/#57); R2Z-N2 — visual/narration mismatch in
#59 (bolt visual vs helmet narration); R2Z-N3 — Tartarus reuses the
scene-4 cave set identically (location identity); R2Z-N4 — Amalthea
horns read as a single antenna line (trait present in form only).
**Still confirmed good:** no bus in scene 10 (0/13 shots), no brown-box
props, full 14-character cast, readable cave shots, "tiết kiệm" intact,
end card + disclaimer correct and centered (#83).

### Zeus verdict paragraph

The round-1 Zeus re-render fixes the single sharpest story contradiction
— the Cyclopes finally have one eye, correctly scoped, with no leak onto
any other character — and the signature props have moved from "never
drawn" to "drawn but small": in closer framings the trident, helmet, and
hammer genuinely read. Brows exist on every face now, and the frozen-crop
exit failure is gone. But the improvement stops at the camera: eleven of
thirteen inserts still show legs, giant heads, or nothing at all; the
dedicated helmet insert contains no helmet; the climactic bolt handover
is still a glowing bolt in a cropped hand with no giver and no receiver;
and the Titanomachy is still the same five figures standing in a row for
nine shots while the narration describes a ten-year war. The subtitle
splits reproduce exactly, the missing SFX cues are identical, and the
characters remain indistinguishable except for scale and the one eye.
The draft is furthest from the reference in camera inserts, animation
acting, and character distinctiveness; closest in audio sync and subtitle
form. Nothing in this pass is within striking distance of the ≥90 gate;
the gap is still systemic, now with one category (Character) showing that
trait-level fixes do move the measurement when they land visibly.

---

## Cross-draft observations for ATLAS (round prioritization input, not code)

1. **The record-vs-visual gap is now the sharpest QA finding.** Three
   systems report success that the frames contradict: `prop_draws`
   telemetry + coverage say trident/helmet are IMPLEMENTED, but they
   read only in close framings and are absent from their own inserts;
   `contact_audit` passes the handover 4/4 while no handover story is
   visible; `coverage_audit` passes the subtitle record while the
   burned render splits "sở / hữu". Verification that reads the
   RENDERED pixels — not the telemetry — is what the next round needs
   for props, contact, and subtitles alike.
2. **Inserts are the binding camera constraint, and the anchor fix did
   not move them.** 11/13 broken with the same three failure shapes as
   the baseline (legs-only, heads-only, no object). The anchor tiers
   (51 head / 30 head_hands / 2 full) suggest the crop system itself
   defaults to head-anchored framings that cut the hands holding the
   object — the exact opposite of what an insert needs.
3. **Locomotion widening traded one failure for another.** It fixed the
   frozen-crop exit (Z-C2) by widening 13 shots, but two of those are
   ECUs (#49, #64) that now render as wide shots — the shot-type
   contract broke instead. Widening needs a floor that preserves the
   requested shot type.
4. **Character distinctiveness is the next trait frontier after the
   one-eye win.** One eye + scale + tiny hand props are the only
   differentiators across 14 characters; Hecatoncheires (100 arms),
   Amalthea (horns), and worn accessories (helmet ON Hades, crown,
   robe colors) are all still unrendered as readable traits.
5. **Subtitle work needs phrase-level compound protection, not wrap
   tweaks.** All 9 time-splits and both wrap splits reproduce exactly;
   the tiling that splits "giải / thoát." across phrases and "sở / hữu"
   across wrap lines is unchanged by the round-1 code.
6. **Audio sync remains the strongest measured area** (max onset error
   0.0233 s, isolation passing, healthy levels, identical to baseline).
   What would change the audio score is listening verification and the
   9 missing SFX cues — both still outside this pass's evidence.

## Evidence files (this directory)

- Contact sheets: `zeus_r2_sheet_1.png` … `zeus_r2_sheet_7.png`
  (84 mid-frames).
- Mid-frames: `frames_zeus_r2/mid_00.png` … `mid_83.png` (full
  1920×1080).
- Shot table: `zeus_r2_shot_table.json`.
- Detail strips: `detail_r2z/strip_walk31.png` (Z-A1),
  `detail_r2z/strip_walk65.png` (Z-A1), `detail_r2z/strip_ecu49.png`
  (Z-C2 fixed), `detail_r2z/strip_handover59.png` (Z-C3/Z-F1),
  `detail_r2z/corners_strip.png` (R2Z-N1 seam).
- Detail crops: `detail_r2z/crop60_trident_hand.png`,
  `detail_r2z/crop41_lineup_left/right.png`,
  `detail_r2z/crop56_forge_left.png`,
  `detail_r2z/full72_helmet_insert.png` (Z-C1/Z-H7),
  `detail_r2z/corner_tr_54/55/59.png` + `corner_tl_*` (R2Z-N1),
  `detail_r2z/ots38_head.png` (Z-H3),
  `detail_r2z/amalthea25_head.png` (R2Z-N4),
  `detail_r2z/cyclops54_head.png` (Z-H1),
  `detail_r2z/shot48_middle_head.png` + `shot52_*_head.png` +
  `shot53_*_head.png` + `shot49_right_head.png` (one-eye identity),
  `detail_r2z/hammer_1895.png` + `hammer_1895_crop.png` (hammer/
  trident/helmet read), `detail_r2z/sub_sohuu_1725.png` +
  `sub_sohuu_band.png` (Z-S2).
- Detail source frames: `detail_r2z/walk31_*.png`, `walk65_*.png`,
  `ecu49_*.png`, `handover59_*.png`.

## Method notes / limits

- Mid-frame sampling: prop absence claims for chain/boulder are backed
  by `coverage_audit.json` ("drawn in no shot") AND by `prop_draws`
  telemetry (zero draws in all 84 shots), not sampling alone.
  Trident/helmet presence claims rest on telemetry (17 shots each) +
  full-res visual confirmation in #42/#57/#60/#68; their absence from
  inserts #40/#45/#54/#55/#72 rests on full-res mid-frames + telemetry
  (zero draws in #72; draws present but not visible in the others'
  mid-frames — a mid-frame could in principle miss a draw that appears
  in other frames of the same shot, but the insert mid-frames are
  representative of their shots' tight crops).
- The one-eye identity conclusion rests on: visible-cast records per
  shot + exactly one one-eyed figure per scene-7/8 shot + zero
  one-eyed figures in any shot without Cyclopes in the cast. Character
  identity within a frame is inferred from the cast list, not from a
  per-figure identity label in the render.
- Walk-travel assessments rest on 3 samples each over 2.4–4 s; they
  establish "cycle reads, travel does not" for those shots, not a
  full-shot motion measurement.
- The #0/#1 identical-framing claim is backed by pixel MAD (1.62);
  the staging-repetition claims for the lineup scenes are visual
  (MAD does not flag them) and are corroborated by the planner's own
  23 `repeated_framing_warning` flags.
- No listening was performed; no pronunciation, naturalness, or
  mix-balance claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user
  contacted in this pass. All reads of job dirs were read-only.
