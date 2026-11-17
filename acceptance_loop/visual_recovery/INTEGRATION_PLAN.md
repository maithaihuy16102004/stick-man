# VISUAL RECOVERY — Integration Plan (ATLAS, 2026-11-12)

Status: A + B landed and ATLAS-verified. Full suite green: 1413/1413 + 11/11
(sync fix: PRIMITIVE_NAMES 16 -> 33). This plan is the wiring order for the
pipeline integration. All edits are ATLAS-only files.

## Verified architecture facts (read from code, not assumed)

- `_render_shot` (`product_renderer.py:2676`) renders one shot, multiprocessing-
  safe, no state crosses shots (CUT boundary). Special cases: end_card,
  graphic_insert. Main path: cast -> staging -> per-shot `viewpoint_for_shot`
  camera (Stage 3 F9, fixed within shot) -> `build_scene_ex` -> bus boxes ->
  static bg via `Scene25D` + `render_frame` (`renderer25d/render.py`) -> fg
  layer -> shadow tile -> cue-based pose fns -> `_build_frame` (shadows,
  characters, fg, rain, puddle, cue-based prop) -> `safe_frame` 2D crop.
- `plan_shots` (`product_renderer.py:1835`) builds shots from `timeline`
  list[dict]; `render_product_video` (3545) drives `_render_shot` (workers=2).
- `product_flow.run_product_job`: stage 5 animation (estimated durations,
  SUPPORTED_CUES validation, animation_plan.json) runs BEFORE stage 6 TTS;
  real durations exist only after TTS measurement. `timeline_entries`
  list[dict] (with `wav`) feeds `_mix_audio` + `render_product_video`.
- `resolve_expression` at `product_renderer.py:602`.
- B's `plan_shot` calls `viewpoint_for_shot` (camera_planner.py:1460) — the
  executed viewpoint engine stays the single source of truth; P6 adds
  accounting/framing on top. Do NOT fork viewpoint computation.
- Box shadows come from `renderer25d/render.py` (`render_frame`); the
  character shadow is the fixed 320x48 `shadow_tile` pasted at feet
  (product_renderer.py:3024, 3136). BOTH need the lighting cap.
- A's `compile_actions` needs real timeline spans: supply from `plan_shots`
  output / `timeline_entries` (shot_id -> (start, end)) at render-plan time.
- Front view ignores rig limb joints (pre-existing). Rig-driven acting reads
  in profile / three_quarter / back. Proof-clip staging must choose views
  where acting reads, and the limit stays documented.

## Wiring order

### W1. Shadow cap (B item 2) — renderer25d/render.py + _render_shot
- Box shadows in `render_frame`: apply `lighting.shadow_ellipse_spec` /
  shadow contract (width <= 1.3x footprint, height <= 0.31x width,
  alpha <= 0.55, depth-capped, ground slabs get no shadow, horizon-clipped).
- Character tile: replace fixed 320x48 tile with per-character spec from
  footprint (char width at ground) via `lighting.shadow_ellipse_spec`.
- Regression: before/after frames measuring blob area; day luminance floor
  test stays green; existing render tests must pass unchanged in behavior
  except shadow geometry.

### W2. Environments (B item 1) — build_scene_ex dispatch
- When `shot.v1_location` trait block present: `build_environment(traits,
  period, time_of_day, style)` -> `to_box_dicts` -> Box3D list feeding
  Scene25D (same camera/projection path). Preserve bus injection, fg split,
  rainy lamp, ground color, sky from package light/palette.
- Map-type locations: route to `render_map` (never the environment builder).
  Map shot composition: map image as the background layer, characters
  composited on top (same layering as today: bg + characters + rain +
  prop + subtitles). Map-frontal rule stays (elevation clamp, requested
  angle recorded).
- Furniture staging contract (A item 6): environment emits per-scene
  chair/desk/paper anchors consumed by sit/write/sign params.
- Known follow-ups: map "Nga" label not visible in B proof frame (check
  label placement); palace pediment gap (roof attachment); trench smoke
  blobs read as balloons (consider dropping/reshaping smoke).

### W3. Camera accounting (B item 3) — plan_shots / render_product_video
- Call `plan_coverage(shot_directives, scene=real_staging)` at plan time;
  fill `frame_range` from the timeline; persist accounting JSON per job.
- `_render_shot` return dict carries the resolved camera pose (angle,
  azimuth, elevation, radius, target) for the P9 audit + independent audit.
- Reuse `sky_band_mad` / `frame_mad` / `head_width_stability` in the audit.
- Movement overrides stay documented (STATIC), repeated framing flagged,
  never counted as new angles.

### W4. Actions + props + expressions (A items 1, 3, 4) — _render_shot + flow
- Animation stage: call `compile_actions(package, timeline_spans)` after
  TTS measurement (real times); persist events + unsupported lists to the
  job dir; surface `unsupported` in the P9 audit, never drop.
- Pose dispatch: generic primitive dispatch from each event's
  `required_pose` (primitive + params) via PRIMITIVES, replacing/augmenting
  the cue if/elif chain; legacy cue path stays as fallback for non-V1
  packages. Events lay out sequentially per shot (documented A limit:
  trigger-based mid-line timing not modeled).
- Props: `PropStateMachine(props, events, staging, ground_y)` per shot;
  `transform_at` per frame replaces the cue-based prop position logic
  (ground default REMOVED — prop on ground only after explicit RELEASED).
  Staging supplies rest transforms, paper rects, ground_y. Pen drawn along
  returned angle from grip point; wallet with `detail_at()["open_u"]`.
- Expressions: V1 shot EXPRESSION labels through
  `expression_library.interpret` (negation-aware) + `params_at` with real
  TTS segments; `gaze_for_target` -> `draw_character_v4(gaze=)`;
  `hand_grips` for grasp poses. Fallback to `resolve_expression` behavior
  for non-V1 packages.
- Rig hardening (A finding): add `ik_2bone` too-close clamp beside the
  existing too-far clamp + regression test. Staging must keep targets in
  the reach annulus until then.

### W5. Audio recovery (P8) — ATLAS
- Find the TTS call path (stage 6) + voice engine/voice ID per line; verify
  what actually produced the delivered draft's audio (VieNeu vs the
  /opt/hatch/bin/tts abstraction); NO silent substitution — report exactly.
- Loudness normalization, speech-relative music mixing (BGM audible but
  below dialogue), audible-but-restrained Foley, action-synced SFX, separate
  stems, measured audio. No RMS-as-pronunciation-proof.
- TTS patch 02 (measure real voice, extend timeline) still unapplied to
  UPSTREAM code — out of scope for this integration (upstream is read-only);
  the V1 pipeline already measures real durations.

### W6. Motion Canvas proof (P7) — ATLAS
- VM blocker: Chrome/WebGL cannot launch (Hatch WebGL domain policy) — write
  the exact blocker report with the observed error.
- Refresh the Windows test package (motioncanvas25d/README_WINDOWS.md +
  spec emitter output) so Mai can run the smoke test + a real render from
  `world25d_spec.json`; emit EnvironmentPackage elements + light + camera
  pose into `motioncanvas_spec` (B item 5).
- Never claim Motion Canvas readiness without seen frames.

### W7. Coverage audit generator (P9) — ATLAS, new module
- Consume: action events + unsupported, prop state traces, camera
  accounting, expression mappings, SFX/location records. Output:
  machine-readable report, every source item -> IMPLEMENTED /
  PARTIALLY_IMPLEMENTED / UNSUPPORTED / FAILED + frame ranges + evidence
  refs. No silent omission.

### W8. Independent camera audit (P6, ATLAS)
- Fresh measurement on the integrated proof renders (NOT on B's proof
  staging): within-shot sky-band MAD, cut MAD, head-width stability,
  viewpoint-change verification per shot pair, directive accounting check.
- `acceptance_loop/camera_audit/` is still empty — the audit lands there.

### W9. Proof clips Tests 1-6 + regression + delivery
- Short clips first (Test 1 wallet/desk/write/handover; Test 2 Munich
  street; Test 3 Europe 1914 map — BLOCKED on Mai's dataset license
  decision: CShapes CC BY-NC-SA vs historical-basemaps GPL-3.0 draft;
  until decided, labeled modern mode only; Test 4 Zeus lightning;
  Test 5 Zeus+Cronus palace scale; Test 6 unrelated modern story).
- Full suite green before any render claims; :8788 restarted with new code
  only after wiring + tests pass (Zeus agent waits for recovery fixes).
- Deliver to Drive VISUAL_QUALITY_RECOVERY (1HtpdqxrCQRbZuGp4FuQQhMxDetpidIeR):
  before/after sheets, proof videos, coverage/prop/environment reports,
  camera audit, audio measurements, Motion Canvas evidence, regression
  results, updated Hitler draft when ready, Zeus proof clips.
- No Master. No GitHub push (Mai: push only when she says so).
