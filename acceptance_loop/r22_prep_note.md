# R22 prep note — investigated 2026-11-16 while the combat full suite runs
# NOTHING here is applied yet. Edits wait for the suite result so the
# suite stays a clean read of the combat-complete code.

## Item 2 — hanging-pot keep_visible (PREPARED)
- Edit script: acceptance_loop/r22_pot_edit.py (4 anchors, each verified 1x).
  Builder flags pots extra={"keep_visible": True}; _dressing_rects honours
  it past the wall-trim skip.
- Test file written: ai_clip_studio/tests/test_keep_visible_round22.py
  (builder flag test + real-path spy test on Loop 02 #17).
- Pre-fix evidence: probe r22_pot_probe.py — 0 hanging pots in the
  dressing rects for #17 and #19; stills viewed (r22_pot_stills_17/19).
  The visible pot (x +2.6) is clear in the helper stills, but the loop
  has no knowledge of the pots at all — the mechanism gap is proven.
- After the suite: run r22_pot_edit.py, run the new test module, re-run
  the probe (pots must appear in rects), view #17/#19 stills.

## Item 3 — elder resting stoop (DESIGNED, not implemented)
- No stoop exists in the render path. "bent back" / posture appears
  NOWHERE in trait_derivation / adapter / product_flow / renderer.
  The only stoop knowledge: cinematic_contracts.py posture field
  (unconnected) + locomotion.py _POSTURE_LEAN stooped 0.28 vs upright
  0.12 + the "elderly" GaitProfile (posture="stooped") — the rendered
  path uses _locomote with GAIT_DEFAULT and chars carry no gait_profile.
- Hook (sequencer-safe): AFTER all fn assembly in _render_shot, wrap
  fns[name] for stooped characters with
  _sequence_fns([], [(0.0, duration, stoop_fn)], assembled_fn) —
  windows empty so the assembled fn runs as idle_fn, then the overlay
  adds the stoop. One wrap point covers event shots, held-pose shots
  (R16 L02-D8 fallback) and idle shots uniformly.
- The overlay MUST be idempotent: track the delta it applied and
  subtract before re-adding (base fns that never touch torso_lean
  would otherwise accumulate the delta frame over frame).
- Posture source (general system): derive posture="stooped" in
  trait_derivation from BODY_TYPE text markers (bent back, còng, gù,
  hunched, stooped) — NOT from age alone. The adapter cast dict picks
  explicit keys: add "posture" to that list so it reaches the char dict.
- Values to probe: lean delta ~+0.16 (0.28-0.12) + head_look
  compensation so the face stays forward; tune on Bà Tư stills.
  Verify: stoop present at rest AND during/after action windows
  (overlay survives sequencing), no runaway lean across frames.

## Item 4 — teal oval (IDENTIFIED)
- Element: `dome` (kind "dome", id "dome", BG blob, centre (3.6, 3.8,
  -11.2), size (1.6, 1.0, 1.6), colour (52, 98, 168), parent house3
  on_top) — the blue dome on the tallest Mediterranean house,
  built in _build_mediterranean_island (~line 1439).
- Proof (r22_teal_spy2.py): dome projects staging (1059.5, 191.4) ->
  delivered (1196, 306), rx~96 ry~60, exactly the oval seen in the
  #12 still; oval pixels (59, 85, 90) = night-shaded dome colour,
  highlight (128, 144, 148). The two sky_clouds are separate dark
  clouds at delivered (915, 241) / (1040, 283).
- Mechanism: _draw_dome_blob draws a FULL ellipse + lighter highlight
  ellipse. The lower half hangs below the roofline against the sky,
  so the eye reads "floating balloon", not "dome on a roof".
- Fix design: kind-split in _draw_blob's dome branch — kind "dome"
  gets a half-dome draw (upper pieslice + flat base chord at the
  element bottom + highlight cap kept inside the upper half);
  "coal"/"boulder" keep the current heap draw (shared _BLOB_DOME_KINDS
  must not change behaviour for piles).
- Verify: re-render #12 still, view the dome reads as a roof dome;
  also check a DAY Mediterranean render (same kind, daylight palette)
  so the fix is general, not night-only.

## Item 5 — #22 face-size floor (DESIGNED, not implemented)
- Shot #22 = SC06_SH02, type reaction, eye_level, speaker Bé Tí,
  71.47-76.33s. The reaction branch (~line 8113) puts ALL names'
  walk-path-widened head boxes in _anchor_subjects with no max scale,
  so safe_frame pulls back to fit everyone and faces shrink to d=231.
- Mechanism: after the fit, if the lead face at the fitted scale is
  below the floor, demote non-lead subjects to _anchor_others and
  refit with the lead only (safe_frame rule 2: others fully in or
  fully out). Narrow reaction shots keep current behaviour; the floor
  binds only on wide spreads.
- Floor value TBD — start 320px delivered face diameter; the tester
  calibrates against reference reaction frames. Record the chosen
  value + its evidence in the design doc, never a bare constant.

## Item 6 — front-view depth (DESIGNED, not implemented)
- Code gap (character_art.py ~1476): in front view, ALL 8 limb joints
  come from FIXED offsets (elbows shoulder +/-0.09H, hands hanging at
  shoulder +/-0.11H). The rig's J — which carries every gesture — is
  ignored entirely, so a wave/reach scripted while facing front
  renders as still hanging arms. Confirmed visible at Loop 02 #0 f48.
- Design: project rig hand motion into the frontal plane for the ARMS
  only (legs stay synthetic — the order scopes to arm gestures).
  Frontal hand = (shoulder_x +/- spread, J hand height) where spread
  = base 0.11H + k x forward extension (J hand x minus shoulder x
  along facing, clamped); elbow midway with a slight outward bow.
  A wave then reads as a raised, swaying hand in front view.
- Front hold (script side): front view ONLY occurs mid-turn today
  (resolve_view: turn_u in the (0.35, 0.65) window -> front; u=1 is
  profile again). A "front-facing reaction shot" needs a general
  hold mechanism, not a slow turn: design direction is a FACE_CAMERA
  action (compiler verb + primitive easing turn_u to 0.5 and
  holding), to be decided with a probe at implementation time.
  Open question to resolve then: the view plumbing from shot
  character_view to the draw_character_v4 call.
- Verify: front-hold shot renders with animated front arms across
  many frames (not 1); profile/three-quarter views byte-identical.

## Item 7 — dust tail (DESIGNED, not implemented)
- Mechanism (product_renderer.py ~9891): dust alpha = 150 x (1-age/10),
  dist = 16+7xage, r = 5+1.6xage, inside the impact block whose OUTER
  gate is 0 <= age_f < 10. Dust life is capped twice (gate + fade).
- Design: extend the OUTER moment-search gate to the dust lifetime
  (e.g. 18 frames). Glow (<8), ring (<3) and star (<2) self-gate, so
  extending the outer gate changes nothing for them — only dust gains
  frames. Dust fade becomes tail-heavy: alpha = 150 x max(0,1-age/18)
  ^1.5, slower expansion (dist 16+5xage, r 5+1.2xage) so late dots do
  not diffuse into invisibility. Tune by probe.
- Verify with the R21 dust method: tan-lift mask in the below-contact
  band must stay above baseline through ~age 16 on a single-strike
  shot; re-measure the R21 hammer shot to confirm no regression in
  the early window.

## Item 8 — carried polish (not yet investigated)
- Flue/kettle readability, stockier read, squash beyond the strike,
  ECU lock size, weather systems, shackle-beat richness,
  across-strike variety. Then closeout renders + tester.
