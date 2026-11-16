# Tester Baseline Scorecard — RicksClips Loop, Round 1

**Role:** independent visual QA tester (read-only). This scorecard measures the two
currently delivered drafts against the RicksClips reference dossier. It is a
measurement report for ATLAS, not a verdict — **Mai is the final judge** of
whether any draft reaches 90% similarity. No category below is declared as
passing the ≥90 gate.

**IMPORTANT — what these drafts are:** both drafts were rendered on 2026-11-13
and do **NOT** contain the round-1 face fixes (always-on thick brows, toothbrush
moustache geometry, back-of-head hairline, one-eye trait wiring). Those are
unrendered code changes. Every face/eye/brow observation below describes the
OLD rendering. Re-measurement after the next render round is required before
any face-category score can move.

## Drafts evaluated

| Draft | Job | File | Duration | Frames | Shots |
|---|---|---|---|---|---|
| Hitler Ep1 (corrected) | `req_2d272798ce5e` | `agent/jobs/req_2d272798ce5e/draft.mp4` | 86.38 s | 2073 | 33 |
| Zeus Ep1 v3 | `req_b2287c8ab641` | `agent/jobs/req_b2287c8ab641/draft.mp4` | 284.71 s | 6833 | 88 |

Both: 1920×1080, 24 fps, H.264/AAC (verified by ffprobe).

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

- 16:9 (Mai) vs the reference's 9:16 Shorts.
- First-person per-character voices (prerequisite rule) vs the reference's
  single external narrator. The narrator approach is forbidden; voice structure
  is not penalized.
- Head ratio locked at 0.34 vs the reference's ~0.20–0.25 varying head. The
  ratio itself is not scored; only face readability, expression, and trait
  distinctiveness within the locked design are scored.
- Short-phrase 64 px subtitles (Mai's QA rule) vs the reference's word-by-word
  karaoke. Subtitle scoring covers readability, splits, timing, and
  obstruction — not the karaoke style itself.
- Open decisions NOT assumed resolved: fingers (reference has none, ours has
  3 splayed fingers) and head-ratio variation are noted as gaps but weighted
  lightly, since Mai has not ruled on them.

## Method

- Extracted the MIDDLE frame of every shot from the delivered MP4s (33 + 88 =
  121 frames), one ffmpeg invocation per frame (`-nostdin`, `-ss` before `-i`),
  boundaries from each job's `timeline.json` (`start_sec` + `duration`, verified
  tiling continuously: Ep1 ends 85.87 s, Zeus 284.21 s, plus tails).
- Built 11 labeled contact sheets (shot index / scene / type / start–end /
  directive shot id) and viewed all of them firsthand.
- Extracted targeted detail strips for severe-defect verification: Ep1 scene-1
  sequence (6 frames), Ep1 line-8 subtitle band (6 frames), Ep1 end card
  (2 frames), Ep1 walk (3 frames), Zeus #51 exit (3 frames), Zeus handover
  (3 frames), Zeus forge heads (crop), Zeus walk strips #16/#44/#50/#69.
- Cross-checked records in the job dirs (read-only): `subtitles.json`,
  `mp4_verification.json`, `isolation_audit.json`, `coverage_audit.json`,
  `timeline.json`. Audio levels measured with ffmpeg `volumedetect` on the
  delivered MP4s.
- Quantified near-identical adjacent framing: mean absolute pixel difference
  (MAD) between consecutive mid-frames at 160×90 grayscale. Median MAD is
  ~40 (Ep1) / ~37 (Zeus); pairs below 3.0 are objectively near-identical.
- Prior QA findings (`qa_testing/ep1/FINDINGS.md`, `qa_testing/zeus/FINDINGS.md`,
  62 defects) were used as a checklist; every severe defect below was
  RE-VERIFIED firsthand from the MP4s in this pass. One prior finding did NOT
  reproduce (Ep1 D15, end-card alignment — see Ep1 defect list).
- **UNVERIFIED by this pass (cannot listen):** pronunciation, voice naturalness,
  SFX audibility/quality by ear, music balance by ear. The audio scores below
  cover ONLY sync, completeness, levels, and isolation as measured from
  records and waveforms, and say so.

## Scoring scale

Scores are similarity to the reference dossier traits within the deliberate
differences above, 0–100. 90+ = matches the reference, trivial gaps only.
70–89 = recognizably close, visible gaps. 50–69 = partial, major traits missing
or broken in a substantial minority of shots. 30–49 = weak, systemic breakage.
Under 30 = mostly absent or broken. Scores are whole numbers; no false
precision is claimed.

---

## Score table

| Category | Ep1 `req_2d272798ce5e` | Zeus v3 `req_b2287c8ab641` | Gate ≥90 |
|---|---:|---:|---|
| Camera (angles / framing / cuts) | **45** | **40** | NOT MET |
| Character (design / proportions / face / expression) | **55** | **50** | NOT MET |
| Animation (locomotion / acting / readability) | **50** | **45** | NOT MET |
| Environment (depth / detail / palette) | **45** | **45** | NOT MET |
| Effects (SFX / VFX / glow integration) | **60** | **50** | NOT MET |
| Subtitles (readability / splits / timing) | **60** | **60** | NOT MET |
| Audio (voice / SFX / music — verified axes only) | **70** | **65** | NOT MET |

**No category in either draft reaches 90. The loop gate is not met.**

---

## Ep1 — per-category evidence

### Camera — 45

What matches the reference: hard cuts throughout; 20/33 shots static-anchored;
medium and two-shot framing in scene 4 (#15/#16/#17/#19) is the strongest
camera work in the draft — whole bodies, clear staging, distinct angles.

What fails, all verified firsthand:

- **E-C1 (severe). Opening wallet action out of frame, shots #0–#1 identical.**
  Six frames across 0.50–5.50 s (`detail/strip_ep1_sc1.png`) show the same
  giant head in the same position; the wallet only peeks at the bottom edge
  (brown rectangle + hand at t=1.45/2.60/3.50 s). The take-out / open / look /
  put-away story beats are invisible. Reference inserts show the object.
- **E-C2 (severe). Four identical map shots #5–#8** (~10 s). Adjacent-frame
  MAD 1.31 / 1.44 / 1.28 (median 40.32) — objectively the same frame. #8 is
  labeled `close_up` with identical framing to the medium/establishing shots.
  No highlight or zoom change between cuts.
- **E-C3 (severe). Character standing ON the map, #21–#24.** Full-body figure
  with feet on the Balkans/Adriatic, obscuring Austria-Hungary/Serbia, in four
  consecutive shots including an `object_insert` (#23). Scene-2 map shots
  correctly have no character.
- **E-C4 (severe). Insert #11 (0.56 s) is visual noise** — red surface, one leg
  from the top edge, a floating pen, no hand, no paper, no readable context
  (`ep1_sheet_1.png`).
- **E-C5 (medium). Inserts #9/#13 cut the head at the top edge** with the
  hand + pen at the left edge; the pen-on-paper contact is not shown.
- **E-C6 (medium). Repeated framing:** #26/#27 near-identical giant heads;
  #29/#30 near-identical (MAD 2.27); #22/#23/#24 MAD ~5.1.
- **E-C7 (medium). Shot #4 nearly static for 3.6 s** (giant head, same
  position; only small face-mark changes).
- **E-C8 (medium). Close-up overuse:** 6 close-ups + 2 reactions, most showing
  only a giant head; the reference uses close-ups for expression, but here the
  faces carry no readable expression (see Character).
- **E-C9 (mild).** #17 cuts the soldier at the lower legs; #25 places the
  character at the right edge with a mostly empty frame; #2 is mostly empty
  cobblestone with the character small at mid-right.
- Average shot length 2.6 s vs the reference's ~5–6 s; 13/33 shots use
  scripted dolly/pan/tracking modes (allowed by directive, noted, not
  penalized — but the "tracking" shots do not visibly travel; see Animation).

### Character — 55

What matches: consistent design across all shots (round white head, thick dark
outline, thin limbs, flat fills); the soldier's face (2 oval eyes + mouth)
reads clearly at medium distance (#17/#19); feet generally on the ground;
Cronus-scale contrast N/A here; no modern costume elements.

What fails:

- **E-H1 (severe). The protagonist's face is unreadable in close-up.** In
  #0/#1/#4/#26/#27/#31 the moustache renders as a dark U-shaped block and the
  eyes are not separately visible; no expression (thoughtful, disappointed,
  tired, afraid) can be distinguished. The reference's expression system is
  brows + eyes; this draft (pre-round-1-fix) has neither readable brows nor
  visible eyes on the protagonist. Contrast: the soldier's face in the same
  draft reads clearly.
- **E-H2 (medium). No brows anywhere** (pre-fix code); neutral faces are blank.
- **E-H3 (medium). OTS #18: the soldier's back-of-head is a solid dark disc**
  (dark top, white crescent below) — reads as a foreign object, not a head.
- **E-H4 (medium). No role-identifying accessories:** Hitler and the soldier
  differ only by the face mark; no hat/helmet/insignia distinction of the kind
  the reference uses. The marching bag is absent in #20 and all trench shots
  (script requires a cloth marching bag; hands are empty).
- **E-H5 (mild).** 3 splayed fingers vs the reference's fingerless stick hands
  (open decision — weighted lightly). Detached ground shadow ~300 px left of
  the feet in #20, plus a small "v" artifact under the feet.
- Head ratio 0.34 is a locked deliberate difference and is not scored.

### Animation — 50

What matches: leg cycles read in medium shots (#3, #20, #29) with alternating
legs and feet near the ground; no visible foot sliding or deep sinking in
sampled frames; the reference itself avoids full walk cycles, so cycle
complexity is not the bar — readability is.

What fails:

- **E-A1 (medium). Tracking shots do not travel.** Three samples of #3
  (9.50/10.50/11.50 s) show the leg cycle but the character and background
  (bench, lamp post) stay at the same screen position — walk-in-place with a
  static camera. Same family as the Zeus #44 finding. (Prior QA called #3's
  walk "readable"; the cycle reads, the travel does not — both are true.)
- **E-A2 (medium). Key actions unreadable or absent:** the wallet sequence is
  out of frame (E-C1); the startle/shoulder-shrug in #26 and the slow head
  raise in #27 do not read (giant-head framing, minimal movement);
  `coverage_audit.json` records 2 FAILED action events — SC03_SH02_ACT03
  (WRITE) and SC03_SH02_ACT04 (SIGN) "rendered in no shot" (span overflow).
- **E-A3 (medium). Near-static shots:** #4 (3.6 s), #26/#27 — the head barely
  moves for seconds.
- **E-A4 (medium). No background extras move:** scene 1 has Hitler alone on an
  empty street across 15 sampled frames, although the script calls for
  civilians passing by; the march in #20 is a single figure, no formation.
- **E-A5 (mild).** #14: the character reads as "wearing" the desk (desk hides
  the legs and sits tight to the torso); a lone pen lies on the rug.

### Environment — 45

What matches: each location reads at minimum — Munich street (cream houses,
red roofs, cobbles), office (wooden desk, cabinet, rug), barracks (brick
house, fence, crates), trench (sandbags, planks, mud, rain), and the Europe
map (7 labels present: Anh/Pháp/Đức/Áo-Hung/Serbia/Bỉ/Nga; real 1914
boundaries; no modern elements seen). Scene-1 story correctness holds: no
wallet on the ground, no rain, no bend-pickup in any scene-1 frame.

What fails vs the reference's detailed 3D backgrounds with 3 depth layers:

- **E-V1 (medium). No blurred foreground layer anywhere; no consistent depth
  system.** Backgrounds are flat painted planes; the reference's blurred
  foreground + detailed mid/background layering is absent in all 33 shots.
- **E-V2 (medium). Sparse and repetitive:** #2 is over two-thirds empty
  repeating cobblestone; the countryside in #20 is a flat green box + dirt
  road; the office and barracks reuse the same few boxes.
- **E-V3 (medium). Abstract sky ellipses in the trench** (#25–#27: two flat
  gray ellipses floating in the sky; #28: orange ellipses cut at the right
  edge) — read as foreign objects, not clouds or smoke.
- **E-V4 (mild).** Tilted lamp post slicing the corner in #2/#3; flag cut at
  the edge in #15; map label "Bỉ" very small and crowded, "Nga" at the edge.
- No strong time-of-day palette shifts (the reference's night/sunset/day
  palettes); all scenes share flat daylight except the trench's gray-blue.

### Effects — 60

What matches: rain streaks + puddles read in the trench (#25–#31); soft ground
shadows under feet in most shots; SFX_001 (wallet opening) is anchored to the
OPEN_WALLET contact moment in `mp4_verification.json` (planned 1.45 s,
contact 1.458 s); `coverage_audit.json` records 18/18 audio cues IMPLEMENTED.

What fails / limits:

- **E-F1 (mild).** One detached shadow (#20, ~300 px from the feet).
- **E-F2 (limit).** No glow/VFX integration to judge in this episode (no
  emissive props); visible effects are rain + shadows only. SFX audibility by
  ear is UNVERIFIED (records only).
- No glow wash, blob, or effect artifacts were observed in Ep1.

### Subtitles — 60

What matches: present throughout all speech, one consistent 64 px size, bold
white with outline, centered lower frame, no overflow, no single-token
orphans, text matches the script lines checked.

What fails:

- **E-S1 (severe). Subtitles cover the mandatory map attribution line** in
  every spoken map shot (#6–#8, #21–#24). The CC BY 4.0 credit line sits at
  the bottom edge exactly where subtitles render; two-line subtitles at
  ~62.5 s cover nearly all of it. The attribution is fully readable only in
  #5 (no subtitle). Verified in `ep1_sheet_1/2/3.png` and
  `detail/strip_ep1_sub8.png`.
- **E-S2 (medium). Record-vs-render timing divergence ~2.5 s at line 8.**
  `subtitles.json` records "Cuối năm 1914," ending at 59.986 s, but the
  burned-in phrase is still on screen at 59.80/60.80/61.80/62.20 s, with the
  next phrase appearing only ~62.50 s (`detail/strip_ep1_sub8.png`). Whether
  the burned timing matches the SPOKEN audio is UNVERIFIED (needs listening);
  the record and the render provably disagree.
- **E-S3 (medium). Three compound splits:** "công / dân" (line wrap, #12,
  visible in `ep1_sheet_2.png`); "số / 16" (line wrap, #23/#24, visible in
  `detail/strip_ep1_sub8.png` at 62.50/63.00 s); "hùng / dũng" (split ACROSS
  TIME between consecutive phrases in `subtitles.json`, line 9, boundary
  74.240 s; the wrap in #28 also shows "đoàn / quân").

### Audio — 70 (verified axes only)

Verified from records + waveform measurement (NOT listening):

- `mp4_verification.json`: PASSED, failures []; 9/9 lines found in the
  rendered MP4 audio, max onset error 0.02 s; A/V duration diff 0.005 s.
- `isolation_audit.json`: PASSED, 47 checks (scene-local beds, rain span,
  mute spans).
- All 6 stems exist (`audio/`: narration, dialogue, foley, footsteps,
  ambience, music + mix). Language check clean, 0 violations.
- MP4 audio levels: mean −19.9 dB, max −1.5 dB (healthy, no clipping).
- First-person per-character voices are the required structure, not a
  reference deviation to penalize.

UNVERIFIED: pronunciation, voice naturalness, SFX audibility/quality by ear,
music-vs-speech balance by ear. The 2 suspect TTS lines from earlier work
("hốt hoảng", "May quá.") were not listening-checked in this pass. The score
covers sync/completeness/levels/isolation only; if listening finds
pronunciation defects, this score falls.

### Ep1 defect list (consolidated, all re-verified firsthand except noted)

Severe: E-C1 (wallet out of frame #0–#1), E-C2 (identical map shots #5–#8),
E-C3 (standing on map #21–#24), E-C4 (insert #11 noise), E-H1 (protagonist
face unreadable), E-S1 (subtitles cover attribution).
Medium: E-C5 (inserts cut heads #9/#13), E-C6 (repeated framing #26/#27,
#29/#30, #22–#24), E-C7 (#4 near-static), E-C8 (close-up overuse), E-H2
(no brows), E-H3 (OTS disc head #18), E-H4 (no accessories / missing bag),
E-A1 (walk-in-place), E-A2 (unreadable/absent key actions), E-A3
(near-static shots), E-A4 (no moving extras), E-V1 (no depth layers),
E-V2 (sparse environments), E-V3 (sky ellipses), E-S2 (subtitle timing
divergence), E-S3 (compound splits).
Mild: E-C9 (edge cuts #17/#25, empty #2), E-H5 (fingers, detached shadow),
E-A5 (#14 desk staging), E-V4 (lamp post, flag, map labels), E-F1 (detached
shadow #20).

**NOT reproduced — correction to prior QA:** Ep1 D15 (end card text
left-aligned) did NOT reproduce. The end card is centered at 83.50 s, 84.37 s
(mid-frame), and 85.50 s (`detail/strip_ep1_endcard.png`, `ep1_sheet_3.png`).
Disclaimer + episode title are centered and readable. D15 is withdrawn for
this draft.

### Ep1 verdict paragraph

Ep1 is a technically complete, story-correct draft whose camera system
repeatedly hides or repeats what the viewer needs to see: the opening wallet
story plays out of frame, four map shots are pixel-identical, and the hero
stands on the map for four more. The protagonist's face — the reference's
primary expression carrier — is unreadable in exactly the close-ups that
dominate the first and last minutes, and the environments are flat and sparse
against the reference's layered photographic backgrounds. Audio sync and
subtitle readability are genuinely strong on the axes that can be measured
without listening. The draft is furthest from the reference in camera,
environment, and character face; closest in audio sync and subtitle form.

---

## Zeus v3 — per-category evidence

### Camera — 40

What matches the reference: 88/88 shots `static_anchored` with hard cuts —
the reference's core camera principle is honored in camera *movement*. Medium
and establishing shots are generally well-framed (temple, coastal town, forge
wides). Average shot length 3.23 s (reference ~5–6 s; closer than Ep1).

What fails, all verified firsthand:

- **Z-C1 (severe). Object inserts are systemically broken — 7 of 13.**
  Legs-only with heads cut: #17, #20, #30, #47 (three pairs of legs, heads
  cut), #58; heads-only with the object tiny: #42 (4 giant heads, stone a
  small hexagon), #57 (2 giant heads, bolt a small mark on a chest); no
  object at all: #56 (2 figures standing, 5.58 s), #76 (one leg + empty
  floor, no object). Verified across `zeus_sheet_2/3/4/5/7.png`.
- **Z-C2 (severe). Shot #51 (ECU, 160.14–163.62 s): the subject walks out of
  the frozen crop.** At 160.50 s the head is at the lower left; at 162.00 s
  and 163.40 s only a sliver of head remains at the right edge plus a torch —
  the last ~1.5 s is an empty dark frame
  (`detail/strip_zeus_exit51.png`). This is the known frozen-close-up-on-a-
  walking-shot failure.
- **Z-C3 (severe). Handover insert #62 does not read as a handover.**
  At 197/198/199 s the frame shows legs only, a small yellow bolt zigzag on a
  solid black blob larger than the bolt, and a yellow glow wash covering the
  whole frame (`detail/strip_zeus_handover.png`). No hands, no giver, no
  receiver are visible; a viewer cannot tell two people are exchanging
  anything. (Bolt visibility alone was previously and narrowly called a pass;
  storytelling readability fails.)
- **Z-C4 (medium). Figure overlap in 11 shots** — heads stack into two-headed
  figures: #31/#33 (cave), #43/#44/#46/#48/#49 (lineups), #73, #77, #83,
  #84 (second figure has two stacked heads), #85 (two heads overlap into a
  figure-8). Verified in sheets 3/4/5/7/8.
- **Z-C5 (medium). Repeated identical framing:** #0/#1 (MAD 1.52, objectively
  near-identical), #10/#11, #12/#13 (close_up and medium with the same
  framing), #75/#78 (same 5-figure lineup); very similar pairs #14/#15,
  #43/#44, #71/#72 (MAD 4.0–5.1).
- **Z-C6 (medium). Shot-type / framing mismatch:** #8 labeled `close_up`
  renders wide with small figures; #12 `close_up` identical to medium #13;
  #45 `close_up` shows 6 distant figures.
- **Z-C7 (medium). Edge cuts in 10 shots:** #5, #18 (giant limb at the right
  edge), #22 (head cut at top), #32, #41, #61, #63, #74, #82, #86 (half
  figure at the right edge).
- **Z-C8 (medium). Giant-head ECU/close-ups:** #68 (3 heads, right cut,
  5.94 s), #74 (3 heads, right cut, 5.87 s), #79 (2 giant heads on a plain
  dark background), #85.
- **Z-C9 (mild).** 12 shots with large empty foreground bands (#4, #7, #8,
  #40, #55, #66, #71–#73, #76, #81, #83) — figures small in the upper half,
  subtitles sitting alone in the empty band.

### Character — 50

What matches: consistent design across 88 shots; full 14-character cast
present (Cyclopes at the forge, siblings in scene 6); Cronus's 1.8× scale
reads clearly against the other figures; feet generally grounded; no floating
or deeply sunken feet in sampled mid-frames; cave shots readable.

What fails:

- **Z-H1 (severe). Cyclopes have 2 eyes** in shots #57–#65 while the
  narration says "những người khổng lồ một mắt". Verified by enlarged crop of
  a forge head at 191.40 s: two oval eyes + line mouth, no brow
  (`detail/detail_forge60_heads_crop.png`). Direct story contradiction.
  (Trait-level fix exists in unrendered code; this draft predates it.)
- **Z-H2 (medium). Hecatoncheires drawn as an ordinary 2-armed figure** (#75)
  although the narration stresses "một trăm cánh tay" — no distinguishing
  feature at all.
- **Z-H3 (medium). OTS #40: the foreground head is a two-tone disc** (navy
  upper half, white lower half) — reads as a color error, not the back of a
  head.
- **Z-H4 (medium). No brows anywhere;** all neutral faces are blank ovals
  with two dot eyes. The reference's primary expression carrier is absent
  (pre-fix code). Expressions across 88 shots are effectively one neutral
  face, with mouth-shape variation only.
- **Z-H5 (medium). No distinguishing accessories:** the 14 characters are
  near-identical stick figures differing mainly in scale; the reference's
  "one identifying accessory per character" is absent (no trident, no helmet,
  no crown/scepter differentiation visible).
- **Z-H6 (mild).** 3 splayed fingers vs the reference's fingerless hands
  (open decision — weighted lightly).
- **Z-H7 (severe, props under Character staging). Four declared props are
  never drawn in any of the 88 mid-frames: trident, invisibility helmet,
  chain, boulder.** `coverage_audit.json` confirms all four FAILED with
  "drawn in no shot" — the record removes the mid-frame sampling caveat. The
  trident is named in narration at #62 ("Poseidon nhận cây đinh ba") with no
  trident visible; the helmet is named at #63 with no hat on any figure.
  (Stone hexagon, bolt, cup, anvil, hammer-adjacent forge tools ARE drawn;
  the hammer itself is not distinctly visible in any mid-frame.)

### Animation — 45

What matches: leg cycles with alternating legs read in traveling walks; the
#16 cave walk shows slight real travel (~120 px full-res over 1.5 s) with a
leg cycle; #50 reads as walking; the stone pickup bend at #29 is attempted;
figures hold poses cleanly with no jitter observed in sampled strips.

What fails:

- **Z-A1 (medium). Tracking shots that do not travel:** #44 (4 frames over
  4.5 s: 6 figures hold position, legs barely shift —
  `detail/strip_zeus_walk44.png`); #69 (3 frames: figures essentially
  frozen — `detail/strip_zeus_walk69.png`).
- **Z-A2 (medium). Titanomachy reads static:** #69/#70 show 5 figures
  standing in a row; #70's narration says "vẫn đang ném sét vào họ hàng" but
  there is no throwing pose and no bolt visible in any hand. Fight actions
  are vocabulary gaps in the records (58 classified gaps), and the visual
  result is a standing lineup.
- **Z-A3 (medium). The handover does not read** (Z-C3): no visible give /
  receive motion in the insert; the bolt's ownership change is record-only.
- **Z-A4 (medium).** `coverage_audit.json`: 4 PARTIALLY_IMPLEMENTED action
  events (dispatched but fell back to idle/legacy pose in ≥1 shot, incl. the
  hammer strike and the bolt receive); 94 unsupported entries, of which 58
  are classified vocabulary gaps — a large share of scripted actions never
  becomes motion.
- **Z-A5 (mild).** #29: the figure bends to pick up while the head stays
  level — slightly disjointed pose. #18: a giant dark limb fills the right
  edge, unreadable as anyone's body part.

### Environment — 45

What matches: the forge is the best environment in either draft (furnace with
glow ring, anvil, sparks, crates, brick walls — #59–#65); temple, coastal
town, cave, and battlefield all read at minimum; no bus in any of the 13
scene-10 shots (verified across sheets 7–8); no brown-box props; cave shots
are readable (previously dark/unreadable).

What fails vs the reference's detailed 3D backgrounds with 3 depth layers:

- **Z-V1 (medium). ENV-BLOB persists in 6+ shots:** flat magenta ellipses on
  white plinths (#19, #21, #37 — #37's is cut at the left edge and covers a
  large area); flat blue dome ellipses on white rooftops (#36–#41); flat gray
  cloud ellipses in the battlefield sky (#66–#74). All verified in sheets
  2/4/6/7.
- **Z-V2 (medium). No blurred foreground layer; no 3-layer depth** in any
  shot. Foreground is either empty bands (12 shots, Z-C9) or flat floor.
- **Z-V3 (medium). Flat, repetitive, monotonous:** the cave is brick floor +
  black featureless boxes + one torch (#31/#35/#55: a large plain black
  rectangle fills the right foreground); the coastal town repeats the same
  white boxes; the battlefield is bare brown planks.
- **Z-V4 (mild).** No strong time-of-day palettes — flat blue sky or flat
  dark cave throughout; the reference's night/sunset/day shifts are absent.
  Trees are identical blob-canopy lollipops in every outdoor scene.
- **Z-V5 (mild).** Floating yellow ring between two figures at #65 reads as
  an unexplained object (it is the furnace glow ring, detached from the
  furnace in that framing).

### Effects — 50

What matches: the lightning bolt reads (gold zigzag) and its glow reads on
the holder's hand in medium shots (#60/#64); forge sparks read; anvil reads;
SFX_009 hammer strikes are anchored and verified in `mp4_verification.json`
(measured 190.30/191.217 s vs planned 190.31/191.21 s); rain N/A in Zeus.

What fails:

- **Z-F1 (severe). Glow wash + black grip mass in the handover insert #62:**
  the yellow halo covers nearly the whole frame and the bolt sits on a solid
  black blob larger than the bolt (`detail/strip_zeus_handover.png`). The
  glow integration that works in medium shots fails at insert zoom.
- **Z-F2 (medium). 9 of 26 audio cues FAILED in `coverage_audit.json`:** 5
  genuinely unmapped sounds (sea breeze/birds, goat bleat, bronze shields,
  cup clink, divine release — honestly recorded, no substitute) + 4
  NONE-flag coexistence cases (SFX_002/005/010/012 — SFX_010,
  lightning-first-grip, has no sound). SFX coverage is incomplete.
- **Z-F3 (mild).** The cup reads only faintly (small white rectangle at a
  hand in #44/#45); the cup-handover inserts (#42/#47) show heads and legs
  instead of the cup.

### Subtitles — 60

What matches: present throughout all 40 lines, one consistent size, no
overflow, no single-token orphans at line wrap, text matches the script.

What fails:

- **Z-S1 (medium). 9 compound splits ACROSS TIME, verified 9/9 directly in
  `subtitles.json`:** "tương / tự." (L3, lone "tự." 0.18 s), "quyền / lực."
  (L3, 0.23 s), "vị / thần," (L2, 0.30 s), "đánh / bại…" (L11),
  "giải / thoát." (L21, 0.32 s — visible across #46 "được giải" → #47
  "thoát."), "tham / chiến," (L32, 0.32 s — #71 shows lone "chiến,"),
  "tạo / ra." (L27, 0.16 s), "bắt / đầu." (L36, 0.23 s — #80 shows
  "…Olympus bắt"), "mặc / áo…" (L25). Lone fragments flash for 0.16–0.32 s
  (7 of 9). Systemic phrase-tiling defect.
- **Z-S2 (medium). 2 compound splits at line wrap:** "năm anh / chị em" (#3,
  visible in `zeus_sheet_1.png`), "sở / hữu" (#54, visible in
  `zeus_sheet_5.png`).
- "tiết kiệm" is intact (previously split) — confirmed in #13.

### Audio — 65 (verified axes only)

Verified from records + waveform measurement (NOT listening):

- `mp4_verification.json`: PASSED, failures []; 40/40 lines found, max onset
  error 0.025 s; A/V duration diff 0.002 s.
- `isolation_audit.json`: PASSED, 52 checks.
- All 6 stems exist. Language check clean, 0 violations.
- MP4 audio levels: mean −21.4 dB, max −1.5 dB (healthy, no clipping).
- First-person per-character voices are the required structure.

Drags: 9 FAILED audio cues in coverage (Z-F2) — over a third of the planned
SFX/ambience cues render no sound. UNVERIFIED: pronunciation, voice
naturalness, SFX audibility/quality by ear, music balance by ear. The score
covers sync/completeness/levels/isolation only.

### Zeus defect list (consolidated, all re-verified firsthand)

Severe: Z-C1 (7 broken inserts), Z-C2 (#51 subject exits frame), Z-C3
(handover unreadable #62), Z-H1 (Cyclopes 2 eyes), Z-H7 (4 props never
drawn), Z-F1 (glow wash + black grip mass #62).
Medium: Z-C4 (11 overlap shots), Z-C5 (repeated framing), Z-C6 (type/framing
mismatch), Z-C7 (10 edge cuts), Z-C8 (giant-head ECUs), Z-H2 (Hecatoncheires
2-armed), Z-H3 (OTS two-tone disc #40), Z-H4 (no brows), Z-H5 (no
accessories), Z-A1 (walk-in-place #44/#69), Z-A2 (static Titanomachy),
Z-A3 (handover motion unreadable), Z-A4 (partial/unsupported actions),
Z-V1 (ENV-BLOB), Z-V2 (no depth layers), Z-V3 (flat/repetitive env), Z-F2
(9 failed audio cues), Z-S1 (9 time-splits), Z-S2 (2 wrap splits).
Mild: Z-C9 (empty foreground bands), Z-H6 (fingers), Z-A5 (bend pose #29,
giant limb #18), Z-V4 (no time-of-day palettes), Z-V5 (floating ring #65),
Z-F3 (faint cup).

Confirmed FIXED vs the older audit (re-verified in this pass): no bus in
scene 10 (0/13 shots), no brown-box props, full 14-character cast, readable
cave shots, "tiết kiệm" intact, end card + disclaimer correct and centered
(#87).

### Zeus verdict paragraph

Zeus v3 is the stronger draft on story breadth — 14 characters, a readable
forge, a full 40-line narration with excellent measured audio sync — but its
camera system fails systemically where the viewer most needs it: seven of
thirteen inserts show legs, giant heads, or nothing at all; one ECU loses its
subject entirely to an empty frame; and the climactic bolt handover, the
episode's central prop moment, is visually unreadable behind a glow wash and
a black grip mass. Two script-explicit character traits (one-eyed Cyclopes,
hundred-armed giants) are drawn as ordinary figures, and four named props
never appear at all. The environments are flat and repeat the same blob
shapes the reference's layered backgrounds never show. The draft is furthest
from the reference in camera, character traits, and animation acting; closest
in audio sync and subtitle form.

---

## Cross-draft observations for ATLAS (round prioritization input, not code)

1. **Camera framing is the binding constraint in both drafts.** The failure
   families are the same: inserts that frame the wrong subject (legs/heads/
   empty), repeated identical framing across cuts, subjects exiting frozen
   crops, and figures overlapping into two-headed shapes. The reference's
   rule — every cut is a new, clean, static angle — is violated in about
   21 of Ep1's 33 shots and over half of Zeus's 88 shots by the defect
   lists above.
2. **Character face is the second constraint.** Both drafts predate the
   round-1 face fixes; re-measurement after the re-render is the only way to
   move the Character scores. The Cyclopes one-eye trait and the Hitler
   moustache/eye readability are the two sharpest face defects.
3. **Environment depth is the largest reference gap that no single shot
   fixes:** no blurred foreground layer, no 3-layer staging, flat palettes,
   and blob shapes (magenta/blue/gray ellipses) in both drafts.
4. **Subtitle compound splitting is systemic in both drafts** (wrap-level in
   Ep1, time-level in Zeus) and needs phrase-level compound protection, not
   another wrap tweak. The Ep1 attribution obstruction (E-S1) is additionally
   a license-compliance defect, not just a readability one.
5. **Audio sync is the strongest measured area in both drafts** (max onset
   error 0.02–0.025 s, isolation audits passing, healthy levels). What would
   change the audio scores is listening verification (pronunciation,
   naturalness, balance) and the 9 missing Zeus SFX cues — both outside this
   pass's evidence.
6. **No score above 70 was awarded anywhere**, and the highest scores are the
   narrowest in scope (audio = records only). Nothing in this baseline is
   within striking distance of the ≥90 gate; the gap is systemic, not a
   polish pass.

## Evidence files (this directory)

- Contact sheets: `ep1_sheet_1.png` … `ep1_sheet_3.png` (33 mid-frames),
  `zeus_sheet_1.png` … `zeus_sheet_8.png` (88 mid-frames).
- Mid-frames: `frames_ep1/mid_00.png` … `mid_32.png`,
  `frames_zeus/mid_00.png` … `mid_87.png` (full 1920×1080).
- Shot tables: `ep1_shot_table.json`, `zeus_shot_table.json`.
- Detail strips: `detail/strip_ep1_sc1.png` (D1), `detail/strip_ep1_sub8.png`
  (D12 + D4 + D11), `detail/strip_ep1_endcard.png` (D15 correction),
  `detail/strip_ep1_walk3.png`, `detail/strip_zeus_exit51.png` (Z-C2),
  `detail/strip_zeus_handover.png` (Z-C3/Z-F1),
  `detail/detail_forge60_heads_crop.png` (Z-H1),
  `detail/strip_zeus_walk16.png`, `detail/strip_zeus_walk44.png`,
  `detail/strip_zeus_walk50.png`, `detail/strip_zeus_walk69.png`.
- Detail source frames: `detail/*.png` (38 full-resolution extractions).

## Method notes / limits

- Mid-frame sampling: prop absence claims for the 4 Zeus props are backed by
  `coverage_audit.json` ("drawn in no shot"), not sampling alone. The hammer
  claim is sampling-only ("not distinctly visible in any mid-frame").
- The Ep1 #0/#1 identical-framing claim is visual (same head position/size
  and background across 6 strip frames); pixel MAD did not flag the pair
  because face/hand changes dominate the difference — the framing identity is
  what matters and it is visible.
- The Ep1 #3 and Zeus #16 walk-travel assessments rest on 3–4 samples each;
  they establish "cycle reads, travel minimal" for those shots, not a
  full-shot motion measurement.
- No listening was performed; no pronunciation, naturalness, or mix-balance
  claim is made anywhere in this scorecard.
- No code was edited, no video rendered, no file uploaded, no user contacted
  in this pass. All reads of job dirs were read-only.
