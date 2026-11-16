# Loop Test 02 — Round 15 Coverage Re-check (independent tester, read-only)

**Job:** `req_80be4e5ca4dd` · **Draft:** `~/workspace/agent/jobs/req_80be4e5ca4dd/draft.mp4`
(40,720,256 bytes, 1920×1080, 24fps, 88.46s, 2123 flat frames, TECHNICAL_PASS /
CREATIVE_REVIEW_REQUIRED) · **Drive draft:** `1HDCOCKHgjjVgHjcZaqcQMpCucliv39AH`
**Previous render:** `req_b1f6b9669724` (43,934,314 bytes) — assessed in
`loop02_coverage.md` (defects L02-D1…D14).
**Script:** `agent/examples/loop_test_02_brass_key.studio.md` — same script,
same hash `88adfcc7…` (job `script.txt`, manifest, `action_events.json` all
agree; the brief's `8cf64d73…` was the request hash, not the script hash).
**Rubric:** same STRICT ABSOLUTE resemblance-to-reference ruler as the R14/R15
scorecards. This document is COVERAGE, not a second scorecard: no separate
0–100 scores are issued here — the R15 scorecard remains the measurement of
record. Verdicts below are FIXED / PARTIAL / STILL OPEN on delivered frames,
with frame evidence. R15 changes were verified by LOOKING at delivered
frames, not by trusting the fix claims.

## Identity check

- Same structure as the previous render: 27 timeline shots, identical
  per-shot frame counts, 2123 flat frames. Frame-hash comparison (parent
  agent): 2039/2123 frames differ; the only identical range is the end
  card (f2039–f2122, 84 frames). This is fresh R15 code, not a re-render.
- Subtitles data BYTE-IDENTICAL to the previous render (md5 match): 9 cues,
  38 phrases, max 30 chars. `mp4_verification`: failures `[]`.
- Unsupported actions: IDENTICAL 7 (same IDs, same directive text, same
  categories) — no R15 item touched action compilation.
- Voices: same 4 Meta Shortwave stand-ins (NOT VieNeu). Pronunciation
  UNVERIFIED (tester cannot listen). No listening was performed.

## R15 fix verification (Loop 02 items)

### 1. Dusk pink sky_mid band — VERIFIED (present, graded, reads at a glance)

- #7 f38 reads SUNSET at a glance: purple-blue upper sky grading through
  pink to an orange glow around the large low sun. The pink is visibly
  stronger than the previous render's flatter purple.
- Vertical sky profile, identical column (x120–200, left of the sun),
  old → new: y20 (78,80,137)→(82,80,138); y140 (97,88,131)→(115,91,138);
  y200 (116,98,127)→(138,101,136); y320 (134,106,123)→(170,111,136).
  Red rises at every height, increasingly toward the horizon (+36 R at
  y320). The band is a real gradient, not a flat tint.
  (`probe_lo2_r15.py`, `s_loop02_r15.json`)

### 2. Lit windows at dusk, capped — VERIFIED on the dusk street (no blowout)

- #7 f38: EVERY facade window now reads warm-lit amber. Warm-lit pixel
  fraction in the facade band (x650–1900, y100–420): 0.0009 → **0.301**.
  Three sampled panes, old → new: (76,77,89)→(253,194,90),
  (67,73,88)→(254,196,90), (63,71,88)→(254,197,90) — dark blue-grey to
  warm amber. The morning control is UNCHANGED (warm fraction 0.0219 in
  both renders — awnings, not windows), so the rule fires on time-of-day,
  not everywhere.
- NO acid-yellow blowout: the street shows warm light pools on the
  cobbles and a warmer facade ((103,65,43)→(242,127,59) in the facade
  box), but the frame still reads as dusk, the characters stay readable,
  and no region floods to uniform yellow. The cap holds visually.
- RESIDUAL (see L02-D16): the seaside HUT windows at night are still
  dark — the rule lights street facades, not hut windows.

### 3. Brass key — VERIFIED (brass everywhere it appears)

- #15 f20 insert: the key is unmistakably BRASS — round gold bow with ink
  outline, gold shaft and teeth. Brass-pixel count in the key box: 0 →
  **12,487**; brass median **(203,160,72)**. Dark-navy key pixels fell
  9,177 → 5,485 (remainder is outline + background in the box).
- The key reads brass in hand (#1 f8, #13 f26, #14 f64, #18 f47), on the
  ground (#11 f48), in the insert (#15 f20), and at the brow (#4 f41).
  L02-D10 CLOSED. L02-D4 CLOSED with it: at #4 f41 the small gold key at
  An's brow reads as a key, not a dark facial smudge.

### 4. Night-cloud haze — PARTIAL (dimmer, still saucer-shaped, still colliding)

- Cloud colour moved toward the sky: #12 f40 cloud boxes (50,42,35) →
  (31,29,29); distance from the local sky median 33.2/31.9 → **19.3/19.3**
  (nearly halved). The sky itself is unchanged ((22,28,46) both renders).
- BUT the SHAPE verdict is unchanged: the clouds still read as flat dark
  discs with hard edges and pale spots. In #12 f40 a dark oval with a
  pale spot still sits adjacent to An's cap; in #11 f48 a dark disc sits
  directly in front of the moon's halo; in #14 f64 a dark disc floats
  beside An's cap. The haze dimmed the saucers; it did not un-saucer
  them. L02-D5: PARTIAL, still open in kind.

### 5. Moon/head avoidance — VERIFIED on all four night shots sampled

- #12 f40: moon top-right, clear of An's head. #13 f26: moon far left,
  clear of both heads. #14 f64: moon top-centre, clear of Chú Sáu's head
  — the previous render had the moon directly behind his head (pale disc
  peeking over his head-top, reading as a halo cap; confirmed by viewing
  the OLD #14 f64). #11 f48: moon top-centre with halo, clear of both
  heads (the previous render had the halo behind An's cap).
- A pixel moon detector was attempted and DISCARDED as contaminated (it
  merged the moon with pale faces in closeups). This verdict is visual,
  on four frames, old-vs-new compared. L02-D6 CLOSED.
- Caveat (from the fix design, not re-probed): avoidance uses staging
  positions only — a character walking under the disc mid-shot could
  still pass behind it. No such pass was observed in the sampled frames.

### 6. 'túi thư' renders as a BAG — VERIFIED (kind fixed; worn attachment still pending, as expected)

- #1 f8 (carry window, 5.1–6.1s): An holds a TAN SATCHEL with a handle at
  her side — a rectangular bag, not an envelope. Tan-pixel fraction in
  the prop box: 0.0 → **0.378**. The bag reads clearly as a bag at
  full-frame distance.
- The bag is HAND-HELD at waist level, not worn cross-body — the worn
  attachment is the declared R16 item and is NOT expected here. The
  kind half of L02-D3 is FIXED; the worn half stays open (see below).

### 7. Blue contact-shadow observation — CONFIRMED, and it is NOT the contact shadow

- The blue ellipse is real on R15 frames and IDENTICAL to the previous
  render (sample (52,74,110), B−R +58, both renders). In #1 f8 it sits
  under An's feet and reads as a puddle. In #0 f60 it sits DETACHED, to
  the right of her feet on the pavement, while her actual contact shadow
  (a dark soft patch) sits under her feet — so the ellipse is a separate
  element (misplaced shadow or decoration), not the contact shadow.
- It is archetype-specific: Loop 01's shadows sample warm, not blue
  (#1 f38: under-feet (158,140,109) vs path control (163,145,115)).
- Filed as NEW defect L02-D15 (mild). Pre-existing, unchanged by R15.

## Per-defect verdicts

| ID | Previous | R15 verdict | Evidence |
|---|---|---|---|
| L02-D1 | major | **STILL OPEN** | #6 f9: ground plane reads top-down (cobbles, foreshortened lamp post), An stands as a fully upright frontal billboard — full face, vertical body, red cap. Unchanged in kind. The character renderer has no top-down view. |
| L02-D2 | major | **STILL OPEN** | #21 f16: ECU of An's FACE filling the frame; no key, no lock, no coop. The key-into-lock actions remain unsupported (same 7). Climax beat still has no visual. |
| L02-D3 | moderate | **PARTIAL (kind fixed, worn open)** | Bag kind renders (§6); no cross-body worn bag on the torso in any frame (#0/#1/#4/#18 checked). Worn attachment is the R16 item. |
| L02-D4 | mild | **FIXED** | #4 f41: gold key at the brow reads as a key. Brass fill distinguishes it from a facial mark. |
| L02-D5 | moderate | **PARTIAL** | §4: clouds dimmer (sky-distance halved) but still disc-shaped with pale spots, still colliding with caps and the moon halo. |
| L02-D6 | mild | **FIXED** | §5: moon clear of heads on all four night shots; old-vs-new #14 f64 comparison confirms the move. |
| L02-D7 | moderate | **STILL OPEN** | Floating/detached props persist: key floats mid-air in the #15 insert; key lies on the ground beside An's foot while "held" (#11 f48); the bag hangs at the hand with a visible gap. Kinds/materials fixed, attachment not. |
| L02-D8 | moderate | **STILL OPEN** | #13 f26 (flat f1100): An STANDS, full body, in the segment after the sit — the POSE_HELD sit from #12 does not survive into #13. In #12's closeup the sit still reads as sinking, not sitting (no seat, no bent knees visible). Fix deferred to R16 (pose persistence) — confirmed still needed. |
| L02-D9 | mild | **STILL OPEN** | No straw hat on Chú Sáu in #11/#14 (head-top now visible — the moon moved — and no brim is there). "Stocky" build not visibly distinct: same slim stick limbs. |
| L02-D10 | mild | **FIXED** | §3: brass (203,160,72) everywhere the key appears. |
| L02-D11 | moderate | **STILL OPEN** | #3 f38: An is almost entirely hidden behind the FG trunk — only half her face, cap edge, one leg and the key-bearing arm peek out. The crouch beat cannot be judged. The dark diamond shadow artifact on the clearing floor is also still present. |
| L02-D12 | mild | **STILL OPEN** | Kitchen (#17/#18): warm interior, furniture, rug — still nothing says kitchen (no stove, pots, table setting). Forest background still reuses village houses (#3/#4/#5). |
| L02-D13 | mild | **STILL OPEN** | Bà Tư 783px / scale 1.0 — identical to An in `character_design.json` and at full-frame distance (#22 f58: same height, upright posture, no bent back). Age reads only via bun + costume. |
| L02-D14 | hygiene | **UNCHANGED** | Script duplication untouched (no render harm; no action taken — correct). |
| L02-D15 | — | **NEW, mild** | Blue ellipse artifact on the morning-street pavement reads as a puddle; detached from the feet in #0 f60. Pre-existing, unchanged by R15. See §7. |
| L02-D16 | — | **NEW, mild (R13-D2 residual)** | Seaside hut windows stay DARK at night (#12 f40: (42,69,116) both renders) while street facades light up. The lit-window rule does not cover hut windows. R13-D2 is closed for the dusk street, open for night huts. |

**R13-D2 status:** PARTIALLY CLOSED — the outdoor-dusk lit-window state now
reads (dusk street, §2); the night-hut window state is still absent
(L02-D16). The dusk sun half was already covered.

## Holds / no regressions observed

- Low angle (#4/#5), shot-reverse-shot (#18/#19), high-angle establishing
  (#1/#8) still read as in the previous assessment. SRS handover beat
  reads in #18 (arm extended, brass key in hand).
- Archetype identity unchanged: 4 distinct, forest partial (village
  skyline behind trees), kitchen weak. No location substitution.
- No trait leak: cap only on An, bun only on Bà Tư, beard only on Chú
  Sáu, child scale only on Bé Tí, in every shared frame checked.
- Head ratio 0.34 on all four characters (`character_design.json`).
- Moon disc + halo on all night shots; sea band reads; no disc indoors.
- Dusk shadows: soft directional patch at An's feet in #7 (unchanged in
  kind). No long shadows anywhere (the long-shadow directive remains
  ENVIRONMENT-routed and unrendered).
- Tracking (#0) still reads as a static medium of a walk cycle (static
  by design — not a defect, label over-promises as before).

## Coverage verdict

R15 closes the two material defects it targeted on this script — the brass
key (L02-D10/D4) and the moon-behind-heads placement (L02-D6) — and delivers
the dusk street's lit windows plus a genuinely pinker sunset sky, which
together make #7 the strongest dusk frame delivered so far. The bag-kind fix
(L02-D3, half) lands cleanly. What did not move is all staging and posing:
the birds-eye billboard, the wrong ECU subject, the non-persisting sit, the
occluding foreground trunk, the undressed kitchen, the un-aged Bà Tư, and
the floating props are all still open, and the night clouds are dimmer but
still saucers. The two major gaps (L02-D1, L02-D2) remain framing-system
gaps, not per-script issues.

**Strongest frames:** #7 f38 (dusk sun + pink sky + lit windows), #18/#19
(SRS pair + brass handover), #15 f20 (brass key insert), #1 f8 (bag + key).
**Weakest frames:** #6 f9 (billboard), #21 f16 (wrong ECU subject),
#3 f38 (subject behind tree), #12 f40 (saucer-cloud at cap, standing "sit").

---

## Method notes / limits

- All verdicts from delivered frames in
  `~/workspace/agent/jobs/req_80be4e5ca4dd/frames/` (shot_NNN/fNNNN.png),
  compared against `req_b1f6b9669724` where a change is claimed. Frame
  numbers above are shot-local unless marked "flat".
- `probe_lo2_r15.py` / `s_loop02_r15.json` (in `r15_probes/`): dusk
  warm-fraction + pane samples, sky profile, night-cloud distances,
  key brass counts, bag tan fraction, shadow colour. The moon pixel
  detector in that probe was CONTAMINATED (merged moon with pale faces)
  and its numbers were discarded; the moon verdict is visual.
- Visual reads govern where methods disagree. No code was edited, no
  video rendered, no file uploaded in this pass. The only files written
  are this document and the probe outputs under `r15_probes/`.
- No listening was performed; no pronunciation or voice verdict is
  implied anywhere in this document.
