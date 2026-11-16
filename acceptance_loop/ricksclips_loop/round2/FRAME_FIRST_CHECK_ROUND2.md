# Frame-first check — round-2 proofs (independent read, 2026-11-14 ~16:52 +07)

Rule applied (Mai, 16:45 +07): code tests passing is NOT done. This note
records only what the rendered pixels show. I read the proof frames
directly; no test count is cited as evidence of visual quality.

## Frames read
- `round2/hero_insert_proof/sheet.png` (1920x3240, 3 stacked 1920x1080 panels)
- `round2/hero_insert_proof/pen_lean/shot_005/f0009.png` (full frame)
- `round2/shield_proof.png`
- `round2/twohand_probe/shot_015/f0040.png` (system-4 probe, BEFORE state)

## 1. Hero prop insert — NOT yet a hero-prop frame
- Pen full frame: the head DISC still fills ~45% of the right side.
  Eyes/mouth are out of frame (lean worked), but the blank white disc
  itself dominates. The pen is a thin diagonal line with a tiny tip;
  the "hand" is a dark blob that does not visibly grip the pen.
  Paper is a blank white rectangle. Verdict: framing moved the face
  features out, but the prop does not lead the frame — prop/hand art
  is the blocker now, not the crop. This matches the design doc's
  known limit (b) but is stronger: the disc, not just the features,
  must leave the frame (pose-level head distance).
- Bolt panel: bolt + glow ARE visible and centred, legs no longer
  dominate. But the bolt is still small vs the frame and the grip fan
  reads as a dark blob. Also FLAG (unverified): the subtitle burned
  on this panel reads "Còn Hades nhận chiếc mũ có thể khiến ông…"
  — a helmet line — over a bolt image. Check whether the sheet paired
  the wrong caption or the subtitle track is misaligned for shot 044.
- Scene-10 panel: nearly empty stone floor, two leg slivers at the
  frame edges, one claw-like hand at right. This is a broken frame,
  honestly recorded by the clamp (staging defect, Zeus hip x=-11
  off-frame). Must not ship in any draft; staging must project the
  cast inside the frame.

## 2. SHIELD pose — reads, but weakly, and on a blank stage
- Right figure's raised/forearm pose does read as a guard vs the idle
  left figure. But it can also read as shrug/wave; there is no shield
  object and no threat/protected target in frame, so the intent is
  ambiguous without context.
- Background is empty beige — no scene, no depth. A system proof on a
  blank stage cannot prove the pose works in a real shot.
- Two art defects visible in this proof itself: (a) the hat floats —
  dome + brim hover above the head with a visible gap; (b) the small
  "v" artifact under the feet (Ep1 audit open item) is STILL present
  under both figures.

## 3. Two-hand probe frame (shot_015, f0040) — the strongest frame seen
- Temple plaza: stone walls, doors, columns, shaded foliage, a blurred
  foreground column at left giving real FG/MG/BG depth, foot shadows.
  This proves the environment system CAN deliver detailed, layered
  scenes when the location has architecture.
- Remaining weakness in this same frame: all three characters have the
  identical neutral face and the same blue-grey costume — the palette
  root cause (trait_derivation DEFAULT_JACKET_COLOR; Zeus 8/14 default
  + 6/14 beige) is visible here, not just in code. Character
  differentiation, not environment, is now the thinnest layer in this
  frame. Hands reach toward each other but do not clearly meet an
  object — the exact gap system 4 must close.

## Bottom line for the detail review (Mai, 16:47 +07)
- Environment depth works where locations have architecture (probe
  frame); it is thin where the location is bare (shield proof).
- Character differentiation (face + costume) and hand/prop
  articulation are the thinnest components in the frames read — they
  decide whether the next draft looks detailed, more than another
  framing system does.
- No round-2 system should be called done on tests + a proof still
  alone: each proof above still contains a visible defect (head disc,
  floating hat, "v" artifact, empty staging frame). The next draft
  render + tester re-score is the real verdict, per the loop rules.
