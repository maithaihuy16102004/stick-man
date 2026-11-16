# ATLAS frame audit — Zeus round-1 re-render (req_4d4db02aaef5)

Draft: 284.42s, 6826 frames, 1920x1080 24fps, TECHNICAL_PASS
(mp4_verification 40/40 lines, 0 failures — the tail fix held in the
real pipeline run), CREATIVE_REVIEW_REQUIRED, contact audit 4/4 PASS.
Drive: project folder 05_ZEUS_FULL_DRAFT, draft.mp4
1dTWqn0QBpdPM8JJO7XZl998iGxz8CqDF + QA_REPORT.md
1xAvDJwo-romwg4PCXt-RMRcI5eJ1OSKq (pipeline also uploaded to the TEST
folder, file 1NqWqy3goncqewpXv78W_xbEpk0A66spB).
Method: 8 targeted mid-frames (shots 4, 25, 48, 54, 55, 59, 60, 72),
firsthand, 2026-11-14 15:1x +07. Shot numbering is the new 84-shot
re-timed plan; Nov 13 shot numbers do not map 1:1.

## Fixed vs Nov 13 baseline (verified in frames)

- Cyclops ONE eye + one brow: CONFIRMED in z54 (left figure, insert)
  and z60 (leftmost figure). Reads clearly and distinctively.
- Cronus scale: CONFIRMED in z4 — visibly ~1.8x the other figure.
- Brows present everywhere sampled; faces readable (two oval eyes).
- Forge environment reads better: anvil + sparks + furnace + workbench
  in z60 (was mostly empty in Nov 13).
- Subtitles clean and readable in all sampled frames, no overflow.

## Still open (seen in this draft)

- INSERT DISEASE (severe, systemic): z55 (bolt handover) shows only
  legs + a tiny bolt, no head, no context; z72 (Hades helmet insert)
  shows empty hands + legs, NO helmet visible at all; z59 shows a
  torso fragment + glowing bolt under a subtitle line about Hades's
  helmet (visual/narration mismatch). The prop+hand-union insert
  anchor crops too tight and the signature props do not read.
- Glow wash (Z-F1) persists: the golden furnace halo swallows the
  figure's torso in z59/z60.
- Amalthea horns (z25): a tiny bent line on the head reads as an
  antenna, not curved golden-brown horns.
- Chain undrawn (z48) — known residual, no placement evidence.
- Tartarus gate (z48) reuses the identical cave set as SC04 (same
  torch, same boxes): location identity weak.
- One-eyed middle figure in shot 48 (actor Zeus): possible one-eye
  trait leak to the wrong character — needs identity verification.
- Dotted diagonal artifact in frame corners (z54/z55/z59 top-right):
  rendering artifact, investigate.
- "v" artifact + thin ground lines under feet persist (z4/z25/z48/z60).
- Trident does not read clearly in z60 (thin stick at hand level).
- Characters still largely indistinguishable: same face/body, only
  scale + one-eye + tiny horn differentiate.

## Records (job dir)

- coverage_audit: FAILED 12 (same count as the QA_FAILED run).
- action_trace: gaps 12, unsupported 94 (58 VOCABULARY_GAP).
- sfx_music: V1 cues 17/26 rendered, 9 unmapped (same as Nov 13).
- Renderer: code_renderer (VM Chrome WebGL blocked, as before).
