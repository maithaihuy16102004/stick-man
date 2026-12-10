# Reference Map Editing Design

## Intent

Turn the measured editing grammar of GeoGlobeTales, Vary Khám Phá, and
MapMathUSA into reusable, data-driven VEBAY map-video behavior. The goal is a
rendered vertical prototype with meaningful visual turnover, Vietnamese hook
hierarchy, evidence synchronized to narration, and optional progress/timeline
graphics driven only by authored facts.

## Goals

- Compile a machine-readable edit plan for every map shot.
- Require meaningful visual events at 1.2–2.0 second hook intervals and
  1.8–3.0 second body intervals, with no principal-picture inactivity over
  2.5 seconds.
- Support semantic captions, progress HUDs, teaser strips, and location/data
  labels inside Shorts/TikTok safe zones.
- Keep routes, camera moves, typography, icon/evidence reveals, and SFX tied
  to authored script events.
- Provide automated pacing, layout, route, and motion audit evidence.

## Non-goals

- Do not copy or ship reference-channel footage, audio, logos, artwork, or
  branded templates.
- Do not invent geography, totals, dates, rankings, routes, or teaser claims.
- Do not encode episode-specific facts in renderer source.
- Do not replace the Motion Canvas / production renderer with a benchmark
  renderer.

## Constraints

- Preserve every pre-existing uncommitted workspace change.
- MAP-ONLY remains 1080x1920, 60 fps, one Vietnamese narrator, no stickmen.
- Script, map data, and verified assets remain authoritative.
- Missing sourced route/front/control-zone/spread geometry remains fatal.
- Final audio target is -14 LUFS with true peak at or below -1 dBTP.

## Approaches

1. **Compiler-owned edit plan with reusable overlays — selected.** Existing
   compiler already owns timing, geography, overlays, and SFX. Add generic
   edit-plan output and renderer primitives without hardcoding channel names.
2. Renderer hardcoding — rejected because it mixes episode facts into engine
   code and cannot validate authored evidence.
3. Post-render zoom/text pass — rejected because it cannot create causal map
   state, route geometry, or narration-linked evidence.

## Design

`editorial_policy.py` owns numeric cadence and safe-zone rules.
`director_animation_compiler.py` converts authored shot/beat events into a
`reference_edit_plan` containing meaningful event timestamps, caption copy,
optional authored progress data, and QA expectations. `overlay_engine.py`
renders generic semantic caption, progress HUD, teaser strip, and data label
overlays. A dedicated CLI audit samples encoded frames and the compiled plan,
then fails on pacing gaps, unsafe layout metadata, missing route semantics, or
camera-only progress. Three deterministic fixtures exercise narrative-map,
Vietnamese-local, and data-progress behavior.

## Acceptance

- New tests are observed RED before implementation and GREEN afterward.
- Focused tests and the repository test suite report zero new failures.
- Three reference-mode fixtures compile and render.
- `prototype_2shots.mp4` is regenerated and passes ffprobe plus automated
  visual/pacing audit.
- Representative 0.5-second frames are visually inspected before completion.

