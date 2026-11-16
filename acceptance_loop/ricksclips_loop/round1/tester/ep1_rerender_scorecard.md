# Tester Re-Score — Ep1 Round-1 Re-Render (`req_ede439b89b4d`)

**Role:** independent visual QA tester (read-only). This scorecard re-measures
the round-1 Ep1 re-render against the same RicksClips reference dossier and
the same method as the baseline, so the scores are directly comparable. It is
a measurement report for ATLAS, not a verdict — **Mai is the final judge** of
whether any draft reaches 90% similarity. No category below is declared as
passing the ≥90 gate.

**IMPORTANT — what this draft is:** rendered 2026-11-14 after the round-1
fixes (always-on thick brows, toothbrush moustache geometry, back-of-head
hairline, map-shot cast/props suppression, subtitle lift on map shots, anchor
tiers, map framing alternation, locomotion widening, insert anchor union,
declared-signature-prop fix). Baseline for comparison: the Nov 13 draft
`req_2d272798ce5e` (33 shots, 86.38 s), scored in
`tester_baseline_scorecard.md`. This draft: 32 shots, 83.62 s — the shorter
duration is real-TTS re-timing (54.8 s voice), not a cut; shot count differs
because the timeline was re-planned on measured durations.

## Draft evaluated

| Draft | Job | File | Duration | Frames | Shots |
|---|---|---|---|---|---|
| Hitler Ep1 round-1 re-render | `req_ede439b89b4d` | `agent/jobs/req_ede439b89b4d/draft.mp4` | 83.62 s | 2007 | 32 |

1920×1080, 24 fps, H.264/AAC (verified by ffprobe). Technical QA:
TECHNICAL_PASS (`mp4_verification.json`: 9/9 lines, 0 failures);
`technical_qa` stage TECHNICAL_PASS; status CREATIVE_REVIEW_REQUIRED.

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

- Extracted the MIDDLE frame of every shot (32 frames), one ffmpeg invocation
  per frame (`-nostdin`, `-ss` before `-i`), boundaries from
  `timeline.json` (`start_sec` + `duration`, verified tiling continuously:
  last shot ends 83.14 s, plus tail to 83.62 s).
- Built 4 labeled contact sheets (shot index / scene / type / start–end) and
  viewed all of them firsthand.
- Extracted targeted detail strips for severe-defect verification: walk #3
  travel (3 frames at 9.0/10.0/11.0 s), line-8 subtitle band (4 frames at
  59.6/60.6/61.6/62.4 s), face close-up crops (#0, #27), OTS #18 foreground
  head crop.
- Cross-checked records in the job dir (read-only): `subtitles.json`,
  `mp4_verification.json`, `isolation_audit.json`, `coverage_audit.json`,
  `contact_audit.json`, `timeline.json`. Audio levels measured with ffmpeg
  `volumedetect` on the delivered MP4.
- Quantified near-identical adjacent framing: mean absolute pixel difference
  (MAD) between consecutive mid-frames at 160×90 grayscale. Median MAD is
  42.52 (baseline 40.32); pairs below 3.0 are objectively near-identical.
  Non-adjacent pairs were also measured for the map shots (see Camera).
- The baseline scorecard's Ep1 defect list (E-C1…E-F1) was used as a
  checklist; every severe defect below was RE-VERIFIED firsthand from this
  MP4. ATLAS's audit (`ep1_rerender_audit/ATLAS_AUDIT.md`) was context
  only — every claim below was checked independently in this pass.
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

| Category | Baseline Ep1 `req_2d272798ce5e` | Round-1 Ep1 `req_ede439b89b4d` | Δ | Gate ≥90 |
|---|---:|---:|---:|---|
| Camera (angles / framing / cuts) | **45** | **55** | +10 | NOT MET |
| Character (design / proportions / face / expression) | **55** | **65** | +10 | NOT MET |
| Animation (locomotion / acting / readability) | **50** | **52** | +2 | NOT MET |
| Environment (depth / detail / palette) | **45** | **48** | +3 | NOT MET |
| Effects (SFX / VFX / glow integration) | **60** | **60** | 0 | NOT MET |
| Subtitles (readability / splits / timing) | **60** | **62** | +2 | NOT MET |
| Audio (voice / SFX / music — verified axes only) | **70** | **70** | 0 | NOT MET |

**No category in this draft reaches 90. The loop gate is not met.** The two
biggest moves (+10 each) are Camera and Character, both driven by the
headline round-1 fixes landing visibly. Animation, Environment, and Subtitles
moved only slightly; Effects and Audio are unchanged on the measured axes.

---

## Per-category evidence

### Camera — 55 (baseline 45, +10)

What matches the reference: hard cuts throughout; 20/32 shots
`static_anchored` (same count as baseline); medium and two-shot framing in
scene 4 (#15/#16/#17/#19) remains the strongest camera work — whole bodies,
clear staging, distinct angles; scene-5 map shots (#21–#24) now show the map
only, with no character on it.

What changed vs baseline, all verified firsthand:

- **E-C1 FIXED (severe). Opening wallet action is in frame.** Shot #0
  (close_up, 0.0–2.9 s) shows the brown wallet clearly in the hand with the
  full body visible; the take-out / look / put-away beats read across #0–#1.
  `contact_audit.json`: TAKE_OUT and PUT_AWAY both PASS, visibility 1.0.
  The locomotion widening is visible: #0 is a full-body framing, not the
  giant head of the baseline.
- **E-C2 PARTIAL (severe). Four map shots are now TWO framings alternating,
  not four identical frames.** Scene-2 map shots #5–#8 run wide / tight /
  wide / tight. Adjacent-frame MAD is now 9.79 / 9.59 / 9.55 (baseline 1.31 /
  1.44 / 1.28) — clearly distinct cuts. But the non-adjacent pairs are still
  near-identical: #5↔#7 MAD 1.42, #6↔#8 MAD 1.39. The viewer still sees each
  framing twice in ~10 s. Same A-B-A-B pattern in scene 5 (#21 wide / #22
  tight / #23 wide / #24 tight, consecutive MAD ~9.6–9.8).
- **E-C3 FIXED (severe). No character standing on the map.** Scene-2 shots
  #5–#8 and scene-5 shots #21–#24 are map-only frames; the cast/props
  suppression works in both scenes.
- **E-C4 PARTIAL (severe). Insert #13 now reads; insert #11 is unchanged
  noise.** #13 (31.37–34.45 s) shows the pen IN the hand, the paper on the
  desk, and the desk — the insert anchor fix works here. #11 (27.73–28.29 s,
  0.56 s) is still a red surface, one leg/foot from the top edge, a floating
  pen, no hand, no paper. Root cause is upstream and unchanged:
  `coverage_audit.json` records the same 2 FAILED events as the baseline,
  SC03_SH02_ACT03 (WRITE) and SC03_SH02_ACT04 (SIGN), "rendered in no shot"
  (span overflow).
- **E-C5 (medium). Inserts #9/#13 still cut the head at the top edge.**
  #9 shows hand + pen + paper (the pen-on-paper contact reads), but the head
  is cut; #13 cuts the head so far that the eyes are out of frame and only
  the moustache shows.
- **E-C6 (medium). Repeated framing improved, not gone.** #26/#27 are now
  clearly distinct (MAD 24.24; head in different screen positions, vs
  baseline near-identical). #29/#30 are borderline: MAD 3.02, visually
  similar trench framings with the character only slightly repositioned.
  #22/#23/#24 (scene 5, new numbering) are distinct cuts (~9.6–9.8 MAD).
- **E-C7 (medium). Shot #4 is no longer a static giant head** — it is now a
  wide walking shot (locomotion widening). The near-static giant-head
  problem moved to #26/#27 (see Animation).
- **E-C8 (medium). Close-up overuse persists:** 5 close-ups + 2 reactions,
  most showing only a giant head (#0, #4, #26, #27). The close-ups now carry
  a readable face (see Character), which softens this, but the count and the
  giant-head dominance are unchanged.
- **E-C9 (mild).** #2 is still mostly empty cobblestone with the character
  small at mid-right; #25 places the character at the right edge with a
  mostly empty frame; #18 OTS foreground soldier is cut at the right edge.
- Average shot length 2.6 s, unchanged (reference ~5–6 s). 12/32 shots use
  scripted dolly/pan/tracking modes (allowed by directive, noted, not
  penalized — but the "tracking" shots do not visibly travel; see Animation).

### Character — 65 (baseline 55, +10)

What matches: consistent design across all 32 shots (round white head, thick
dark outline, thin limbs, flat fills); the soldier's face (2 oval eyes +
mouth) reads clearly at medium distance (#16/#17/#19); feet generally on the
ground; no modern costume elements.

What changed vs baseline, all verified firsthand:

- **E-H1 LARGELY FIXED (severe). The protagonist's face is readable in
  close-up.** Enlarged crop of #0 (`detail_r2/face00_crop.png`): two short
  thick brows, two separate tall oval eyes, and a horizontal toothbrush
  moustache bar below them. The baseline's "dark U-shaped block with no
  separately visible eyes" is gone. Remaining limits: the moustache bar
  touches the bottoms of both eye-ovals, so at a glance the dark mass still
  reads as one connected U/H shape; and the face shows exactly ONE neutral
  configuration in every close-up sampled (#0/#4/#26/#27) — brows never
  change angle, so no expression (thoughtful, disappointed, tired, afraid)
  can be distinguished. The reference's expression system is present in form
  but not in variation.
- **E-H2 FIXED (medium). Brows are present in every close-up sampled** —
  thick, short, horizontal dashes above the eyes.
- **E-H3 FIXED (medium). OTS #18: the soldier's back-of-head is now a curved
  hairline cap** (dark upper cap with a curved boundary over a white lower
  crescent — `detail_r2/ots18_crop.png`). It reads as hair on the back of a
  head, not a foreign object. The two-tone disc is gone.
- **E-H4 (medium). No role-identifying accessories — persists.** Hitler and
  the soldier still differ only by the face mark; no hat/helmet/insignia.
  The marching bag is absent in #20 and all trench shots (hands empty);
  `contact_audit.json` confirms the CARRY (prop_military_bag) interaction
  FAILED: grip fan repainted in 0% of hold frames, finger strokes cross the
  prop in 0%.
- **E-H5 (mild).** 3 splayed fingers vs the reference's fingerless stick
  hands (open decision — weighted lightly). Detached ground shadow ~300 px
  left of the feet in #20 persists, and the small "v" artifact + thin lines
  under the feet persist (#3 walk strip, #18).
- Head ratio 0.34 is a locked deliberate difference and is not scored.

### Animation — 52 (baseline 50, +2)

What matches: leg cycles read in medium/wide shots (#3, #20, #29) with
alternating legs and feet near the ground; no visible foot sliding or deep
sinking in sampled frames; the reference itself avoids full walk cycles, so
cycle complexity is not the bar — readability is.

What fails:

- **E-A1 (medium). Tracking shots still do not travel.** Three samples of #3
  (9.0/10.0/11.0 s, `detail_r2/walk3_*.png`) show the leg cycle alternating
  but the character, the bench, and the lamp post at identical screen
  positions across 2 s — walk-in-place with a static camera, exactly as in
  the baseline. The locomotion widening changed the framing, not the travel.
- **E-A2 (medium). Key actions: wallet now reads, WRITE/SIGN still absent,
  startle still unreadable.** The wallet take-out / put-away is visible and
  contact-verified (improvement — this is the +2). But
  `coverage_audit.json` records the same 2 FAILED action events as the
  baseline (WRITE, SIGN — "rendered in no shot"), and the startle/shoulder-
  shrug in #26 and the slow head raise in #27 still do not read: both shots
  are giant heads with no body in frame.
- **E-A3 (medium). Near-static shots:** #26 (1.2 s) and #27 (3.0 s) — the
  head barely moves for seconds. #4 is no longer in this family (now a
  walking wide shot).
- **E-A4 (medium). No background extras move:** scene 1 has Hitler alone on
  an empty street across all sampled frames, although the script calls for
  civilians passing by; the march in #20 is a single figure, no formation.
- **E-A5 (mild, improved).** #14: the desk is now behind the character with
  the legs visible, so the character no longer reads as "wearing" the desk;
  the staging is still odd (character standing on the rug in front of the
  desk, small in frame) and a lone pen lies on the rug.

### Environment — 48 (baseline 45, +3)

What matches: each location reads at minimum — Munich street (cream houses,
red roofs, cobbles), office (wooden desk, cabinet, rug), barracks (brick
house, fence, crates), trench (sandbags, planks, mud, rain), and the Europe
map (7 labels present: Anh/Pháp/Đức/Áo-Hung/Serbia/Bỉ/Nga; real 1914
boundaries; no modern elements seen). Scene-1 story correctness holds: no
wallet on the ground, no rain, no bend-pickup in any scene-1 frame.

What fails vs the reference's detailed 3D backgrounds with 3 depth layers:

- **E-V1 (medium, partial). A blurred foreground layer now exists in places,
  but it is inconsistent and often reads as a smear.** A dark blurred
  horizontal bar sits at the bottom-left corner in #3/#4, and a blurred
  vertical brown post smears the left edge in #18. These read as dark
  foreground objects, not the reference's coherent blurred-foreground /
  midground / background layering, and most shots still have a flat painted
  background with no depth system.
- **E-V2 (medium). Sparse and repetitive — unchanged:** #2 is over two-thirds
  empty repeating cobblestone; the countryside in #20 is a flat green box +
  dirt road; the barracks yard in #18 is a flat beige plane; the office and
  barracks reuse the same few boxes.
- **E-V3 (medium). Abstract sky ellipses in the trench — unchanged.**
  #25–#27: two flat gray ellipses floating in the sky, flanking the head in
  the close-ups; #28: orange ellipse cut at the right edge. They still read
  as foreign objects, not clouds or smoke.
- **E-V4 (mild).** Tilted lamp post slicing the corner in #2/#3/#4; flag cut
  at the edge in #15/#17; map label "Serbia" half-cut at the bottom edge in
  #6/#8/#23/#24; "Nga" at the edge.
- No strong time-of-day palette shifts (the reference's night/sunset/day
  palettes); all scenes share flat daylight except the trench's gray-blue.

### Effects — 60 (baseline 60, 0)

What matches: rain streaks + puddles read in the trench (#25–#31); soft
ground shadows under feet in most shots; SFX_001 (wallet opening) is anchored
to the OPEN_WALLET contact moment in `mp4_verification.json` (planned
1.45 s, measured 1.45 s, onset error 0.0 s); `coverage_audit.json` records
18/18 audio cues IMPLEMENTED; all 7 SFX in `mp4_verification.json` are
present with onset errors 0.0–0.005 s.

What fails / limits:

- **E-F1 (mild).** One detached shadow (#20, ~300 px from the feet) —
  unchanged from baseline.
- **E-F2 (limit).** No glow/VFX integration to judge in this episode (no
  emissive props); visible effects are rain + shadows only. SFX audibility by
  ear is UNVERIFIED (records only).
- No glow wash, blob, or effect artifacts were observed in Ep1.

### Subtitles — 62 (baseline 60, +2)

What matches: present throughout all speech, one consistent 64 px size, bold
white with outline, centered lower frame, no overflow, no single-token
orphans, text matches the script lines checked.

What changed vs baseline, all verified firsthand:

- **E-S1 FIXED (severe). The map attribution line is readable in every
  sampled map shot.** The 80 px subtitle lift works: in #6/#7/#8/#21–#24 and
  in all four line-8 detail frames, the CC BY 4.0 credit line sits fully
  visible below the subtitle. The license-compliance defect is closed for
  the sampled shots.
- **E-S2 (medium). Record-vs-render timing divergence persists, smaller.**
  `subtitles.json` records the line-8 phrase "Cuối năm 1914," ending at
  57.91 s, but the burned-in phrase is still on screen at 59.6 s
  (`detail_r2/sub8_a.png`); the next phrase appears only between 59.6 and
  60.6 s — a lag of ~1.7–2.7 s at that boundary (baseline: ~2.5 s). The
  following boundary lags less (record switch 60.59 s; burned switch between
  60.6 and 61.6 s). Whether the burned timing matches the SPOKEN audio is
  UNVERIFIED (needs listening); the record and the render provably disagree.
- **E-S3 (medium). Compound splits persist — three of them, one in a new
  place.** "công / dân" still splits at line wrap in #12 (visible in
  `ep1r2_sheet_2.png`: line 1 ends "…Dù là công", line 2 starts "dân Áo,").
  "đoàn / quân" still splits at line wrap in #28 ("những đoàn" / "quân
  hùng"). "hùng / dũng" still splits ACROSS TIME between consecutive phrases
  in `subtitles.json`, line 9, boundary 71.99 s ("…đoàn quân hùng" →
  "dũng tiến qua đồng cỏ,"). "số / 16" is fixed in the phrase record (the
  phrase "Trung đoàn Bộ binh Dự bị Bavaria số 16 của" is intact in
  `subtitles.json`), but it splits AGAIN at render wrap: at 60.6 s the burned
  subtitle reads "Trung đoàn Bộ binh Dự bị Bavaria số" / "16 của"
  (`detail_r2/sub8_b.png`) — the long phrase wraps and orphans "16" on line
  2. Minor: at 60.6 s the subtitle overlaps the map label "Pháp".

### Audio — 70 (baseline 70, 0; verified axes only)

Verified from records + waveform measurement (NOT listening):

- `mp4_verification.json`: PASSED, failures []; 9/9 lines found in the
  rendered MP4 audio, max onset error 0.0217 s (baseline 0.02 s); A/V
  duration diff 0.005 s (83.625 s video vs 83.62 s audio).
- `isolation_audit.json`: PASSED, 47/47 checks (scene-local beds, rain span,
  mute spans).
- All 6 stems exist (`audio/`: narration, dialogue, foley, footsteps,
  ambience, music + mix). Language check clean, 0 violations.
- MP4 audio levels: mean −19.2 dB, max −1.6 dB (baseline −19.9/−1.5) —
  healthy, no clipping.
- First-person per-character voices are the required structure, not a
  reference deviation to penalize.

UNVERIFIED: pronunciation, voice naturalness, SFX audibility/quality by ear,
music-vs-speech balance by ear. The 2 suspect TTS lines from earlier work
("hốt hoảng", "May quá.") were not listening-checked in this pass. The score
covers sync/completeness/levels/isolation only; if listening finds
pronunciation defects, this score falls.

### Ep1 round-1 defect list (vs baseline IDs)

**Fixed:** E-C1 (wallet in frame #0–#1), E-C3 (no character on map, both
scenes), E-H1 (face readable — brows + separate eyes + moustache bar),
E-H2 (brows everywhere), E-H3 (OTS hairline cap #18), E-S1 (attribution
readable on all sampled map shots).
**Partial:** E-C2 (map shots now 2 alternating framings, each still repeated
once), E-C4 (#13 insert reads; #11 still noise), E-C5 (#9/#13 show pen +
paper, heads still cut), E-C6 (#26/#27 distinct now; #29/#30 borderline
MAD 3.02), E-A2 (wallet action reads; WRITE/SIGN still failed), E-A5 (#14
desk behind character now), E-V1 (blurred foreground elements appear, read
as smears), E-S2 (divergence ~2.5 s → ~1.7 s at the line-8 boundary),
E-S3 ("số/16" fixed in the record, splits again at render wrap).
**Still open:** E-C4 #11, E-C7→#26/#27 (near-static giant heads), E-C8
(close-up overuse), E-C9 (empty #2, edge cuts #18/#25), E-H4 (no accessories
/ missing bag), E-H5 (fingers, detached shadow, "v" artifact), E-A1
(walk-in-place #3), E-A3 (near-static #26/#27), E-A4 (no moving extras),
E-V2 (sparse environments), E-V3 (sky ellipses), E-V4 (lamp post, flag, map
labels), E-F1 (detached shadow #20), E-S2, E-S3.
**New in this draft:** R2-N1 — shot #1 (reaction, walking) cuts the feet at
the bottom edge; R2-N2 — dark blurred bar at bottom-left in #3/#4 (FG blur
element reads as a smear); R2-N3 — subtitle overlaps map label "Pháp" at
60.6 s (minor); R2-N4 — #29/#30 borderline near-identical (MAD 3.02).

**D15 (end card):** still centered and readable in #31 — remains withdrawn
for this draft, as in the baseline.

### Ep1 verdict paragraph

The round-1 re-render is a real step forward where the fixes were aimed at
the camera and the face: the opening wallet story finally plays in frame, the
map no longer has a character standing on it, the attribution line is
readable, and the protagonist's face — brows, separate eyes, moustache — is
readable in the close-ups that dominate the episode. But the improvement is
narrow. The map still shows each framing twice, one of the two writing
inserts is still visual noise because the WRITE/SIGN events never render, the
walk still does not travel, the trench still has floating gray ellipses for
a sky, and the subtitles still split compounds and lag their own record by
~1.7 s. The draft is furthest from the reference in environment depth and
animation acting; closest in audio sync and subtitle form. Nothing in this
pass is within striking distance of the ≥90 gate; the gap is still systemic,
now with two categories (Camera, Character) showing that targeted fixes do
move the measurement.

---

## Cross-draft observations for ATLAS (round prioritization input, not code)

1. **The fixes that landed were the ones with a direct visual target.**
   Wallet-in-frame, brows, OTS hairline, attribution lift, and map
   suppression all moved their scores. The fixes that did not land are the
   ones whose root cause sits upstream of the renderer: WRITE/SIGN span
   overflow (#11 insert), walk travel (frozen crop + static camera), and
   subtitle phrase tiling (record fixed, render wrap still splits).
2. **Map framing alternation is half a fix.** Two framings alternating
   A-B-A-B still repeats each framing once in ~10 s; the reference's rule is
   a new, clean angle at every cut. A third distinct framing (or a
   per-shot highlight window) would close E-C2.
3. **Environment depth is now the largest unmoved gap:** one category
   moved +3 on the strength of two smeary foreground blobs. No 3-layer
   staging, no palette shifts, and the trench ellipses are untouched.
4. **Subtitle work needs to be judged at the burned render, not the
   record.** The "số/16" case proves it: the phrase is intact in
   `subtitles.json` and still splits on screen because the long phrase
   wraps. The ~1.7 s record-vs-render lag at line 8 is the same family.
5. **Audio sync remains the strongest measured area** (max onset error
   0.0217 s, isolation 47/47, healthy levels). What would change the audio
   score is listening verification — still outside this pass's evidence.

## Evidence files (this directory)

- Contact sheets: `ep1r2_sheet_1.png` … `ep1r2_sheet_4.png` (32 mid-frames).
- Mid-frames: `frames_ep1r2/mid_00.png` … `mid_31.png` (full 1920×1080).
- Shot table: `ep1r2_shot_table.json`.
- Detail strips: `detail_r2/walk3_a.png`, `walk3_b.png`, `walk3_c.png`
  (E-A1 walk travel); `detail_r2/sub8_a.png` … `sub8_d.png` (E-S2 timing,
  E-S3 "số/16" render wrap); `detail_r2/face00_crop.png` (E-H1 face),
  `detail_r2/face27_crop.png`, `detail_r2/ots18_crop.png` (E-H3 hairline).

## Method notes / limits

- Mid-frame sampling: WRITE/SIGN absence is backed by `coverage_audit.json`
  ("rendered in no shot"), not sampling alone. The bag-carry claim is backed
  by `contact_audit.json` (grip fan 0%, finger strokes 0%).
- The #0/#1 framing-similarity note is visual (same giant-head position and
  background); pixel MAD for the pair is 4.38, above the 3.0 near-identical
  threshold — the framing identity is what matters and it is visible.
- The #3 walk-travel assessment rests on 3 samples over 2 s; it establishes
  "cycle reads, travel does not" for that shot, not a full-shot motion
  measurement.
- The E-S2 lag (~1.7 s) is measured at one phrase boundary (line 8,
  record switch 57.91 s vs burned switch between 59.6 and 60.6 s). Other
  boundaries were not sampled frame-by-frame; the lag is a family defect,
  not a single timestamp.
- No listening was performed; no pronunciation, naturalness, or mix-balance
  claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user contacted
  in this pass. All reads of job dirs were read-only.
