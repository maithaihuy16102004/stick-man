# ATLAS frame audit — Ep1 round-1 re-render (req_ede439b89b4d)

Draft: 83.62s, 2007 frames, 1920x1080 24fps, TECHNICAL_PASS (mp4_verification 9/9 lines, 0 failures).
Drive: project folder 04_HITLER_FULL_DRAFT, file 1C_NBTnKDMXtQOFT3L1hAFv1aY5v1AxW1
(pipeline also uploaded to TEST_CHIEC_VI_TRONG_MUA, file 1BEItjaay0AJXaaJXmyhBR-HXWZaBRxr1).
Method: 13 targeted mid-frames from draft.mp4 (shots 0,1,4,5,6,7,8,11,13,18,26,27,31)
+ MAD between map mid-frames at 160x90. Firsthand, 2026-11-14 14:1x +07.

## Fixed vs Nov 13 baseline (verified in frames)

- E-C1 wallet in frame: shot 0 shows the wallet clearly in hand, full body visible.
  Contact audit: TAKE_OUT + PUT_AWAY PASS, visibility 1.0.
- E-H2 brows: thick short brows visible in every close-up sampled.
- E-H1 face readable: brows + separate oval eyes + horizontal moustache bar
  distinguishable in s00/s27 (was an unreadable U-block).
- E-H3 OTS back of head: curved hairline cap in s18 (was a solid dark disc).
- E-S1 attribution: readable on all sampled map shots s05-s08 (subtitle lift works).
- E-C2 map shots: now TWO framings alternating (wide s05/s07, tighter s06/s08)
  instead of 4 identical. MAD: s05-s07 1.42, s06-s08 1.39 (near-identical pairs,
  but the sequence alternates; the low-res MAD understates the visible crop
  difference between the two framings).
- E-C3: no character on the map in scene-2 shots sampled (s05-s08).
- E-C4 partial: shot 13 insert now shows pen IN hand + paper on desk.
- D15: end card still centered (s31, byte-identical frame to the Nov 13 check).

## Still open (seen in this draft)

- E-C4 shot 11 insert STILL broken: floating pen, a leg/foot on the red desk,
  no hand, no paper. Root cause is upstream: WRITE/SIGN events
  (SC03_SH02_ACT03/ACT04) FAILED in coverage again (span overflow, rendered in
  no shot) — same 2 events as Nov 13.
- E-V3 trench sky ellipses persist (s26/s27: two flat gray ellipses flanking
  the head, read as foreign objects).
- E-C8/E-A2: scene-6 close-ups s26/s27 are giant heads with no body; the
  startle/shrug cannot read.
- E-C5: insert s13 still cuts the head at the top edge (eyes out of frame).
- E-V2 sparse environments: mostly empty cobblestone (s04), flat beige
  barracks yard (s18).
- E-V4: lamp post slicing the corner (s04); "Serbia" label half-cut (s06/s08).
- E-H5: small "v" artifact + thin lines under the feet (s04, s18).
- Letter handover: contact audit still 87% visibility, grip fan 0%
  (same as Nov 13).
- NEW minor: shot 1 (reaction, walking) cuts the feet at the bottom edge;
  shot 4 has a dark blurred bar at bottom-left (FG blur element?);
  shot 18 OTS foreground soldier cut at the right edge.

## Records (job dir)

- coverage_audit: 2 FAILED = WRITE + SIGN (above). action_trace: 13 gaps.
- contact_audit: 2/4 passed (wallet TAKE_OUT + PUT_AWAY); 2 failed (letter).
- Duration 83.62s vs Nov 13 86.38s: real-TTS re-timing (54.8s voice), expected.
- Renderer: code_renderer (VM Chrome WebGL blocked, as before).
