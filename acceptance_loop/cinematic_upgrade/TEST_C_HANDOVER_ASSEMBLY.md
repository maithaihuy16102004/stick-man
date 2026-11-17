# TEST C — Zeus Lightning Handover: assembly (job req_8cdd4014e941, 2026-11-13)

Verdict: MECHANICS PASS, VISUAL FRAMING PARTIAL. The handover is correct in
staging-plane telemetry and audio, but the object_insert shot that should
SHOW it crops to the characters' legs. Do not present this as a full visual
pass — the insert framing fix is the top RicksClips-loop item.

## Mechanics (measured on the rendered job, all PASS)

- HAND_OVER SC08_SH02_ACT01 prop_lightning [196.6, 198.1]: holders
  Cyclopes -> Zeus, transition_t 196.6417, recipient Zeus, 35 held frames,
  gap 0.0 px, visibility 1.0. PASSED.
- RECEIVE_PROP SC08_SH02_ACT02 prop_lightning [198.1, 199.1]: holder Zeus,
  gap 0.0 px, visibility 1.0. PASSED. (Recipient hand: right, per the
  role-resolution record — SC08_SH02_ACT01 recipient_hand "r".)
- HAMMER_STRIKE SC08_SH01_ACT02 prop_forge_hammer [189.77, 191.57]: gap 0.0,
  visibility 1.0. PASSED.
- SFX_009 forge strikes: measured 190.305 / 191.205 vs planned 190.31 /
  191.21 (error -0.005 s each), metal_strike synth, present. PASSED.
- Contact audit overall: 4/4. §19 verifier: PASSED, 40/40 lines, max onset
  error 0.025 s. Technical QA: 10/10.

## Visual (frames viewed firsthand from draft.mp4)

- Shot 62 (object_insert, 196.6-199.9, carries both handover events):
  DEFECTIVE. Frames at 197.0 / 198.0 / 199.0 show the characters' LEGS and
  the forge floor; the bolt's golden glow sits at the right frame edge, cut
  off. The frozen crop anchors on the prop's frame-0 rest position while
  the bolt travels to the hand — the known object_insert defect, now proven
  on the story's climactic prop moment. The viewer does NOT see the bolt
  pass into Zeus's right hand in this shot.
- Shot 63 (reaction, 199.9-203.55): full forge scene reads well (anvil,
  sparks, 4 characters, bolt glow visible near Zeus). The handover RESULT
  is visible; the TRANSFER moment is not.
- Evidence sheets: sheet_handover.png (4 frames), sheet_scene10.png
  (scene-10 bus check — NO bus in any of 13 shots).

## What completes TEST C visually

The insert two-pass render (or standing-hand anchor) fix: anchor the insert
crop on the prop's position DURING the focal event, not its frame-0 rest.
Until then TEST C stays PARTIAL. The telemetry half is done and pinned by
the contact audit on this job.

## Update 2026-11-13 ~06:00 — insert two-pass fix, verified visually

Fix landed in product_renderer.py: multi-frame object_insert shots now
render pass 1 (full frames + grip telemetry), freeze the crop from the
prop's telemetry MEDIAN via _insert_anchor_from_telemetry, and re-frame
the saved frames in pass 2 (crop + occluder + subtitles; never rebuilds
a frame — construction is stateful). Stills/split-screen keep the
frame-0 path. 9 new tests (test_insert_two_pass.py).

Visual proof (fixture render of Zeus shot 44, sheet.png in
insert_twopass_proof/): the mid-shot frame now shows the BOLT IN HAND,
centered, with its glow — versus legs-only in the production render.
Framing: FIXED. Remaining, honestly: the bolt geometry reads small/dark
(a dark blob + tiny yellow zigzag at this zoom) and the energy glow
washes the last frame at 3.4x crop zoom. Those are prop-geometry/glow
calibration items, not framing — next in the loop. Full-production
confirmation rides on the next Zeus re-render.

## Update 2026-11-13 06:13 — production confirmation (job req_a15b3f41660e)

Full Zeus re-render with the two-pass fix: TECHNICAL_PASS 10/10, §19
PASSED, contact 4/4, 6833 frames. Shot 62 ran the two-pass (anchor
telemetry_median, bolt, 80 draws, crop [646, 368, 1211, 686]). Frames
at 197/198/199s viewed firsthand: the bolt IS IN HAND, centered, in
all three — the transfer moment is now visible. TEST C framing: PASS.
Mechanics: PASS. Remaining loop items (unchanged): bolt geometry reads
small/dark; glow washes at crop zoom. Evidence: sheet_handover2.png.

## Update 2026-11-13 06:51 — production confirmation v3 (job req_b2287c8ab641)

Bolt-outline fix in production: TECHNICAL_PASS 10/10, §19 PASSED,
contact 4/4. Frames 197/198/199s viewed: the yellow zigzag reads
clearly in hand in all three. TEST C: mechanics PASS, framing PASS,
bolt readability PASS at insert scale. Remaining: dark grip mass
below the bolt, glow wash at zoom. Evidence: sheet_handover3.png.
