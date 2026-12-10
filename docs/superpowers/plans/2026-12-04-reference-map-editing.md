# Reference Map Editing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and prove a reusable reference-driven editing layer for VEBAY MAP-ONLY videos, ending with a regenerated `prototype_2shots.mp4`.

**Architecture:** Extend the existing editorial policy and director compiler to emit a deterministic edit plan from authored data. Add small overlay primitives and a standalone encoded-video audit; keep geography, facts, and assets episode-local.

**Tech Stack:** Python 3, Pillow, FFmpeg/ffprobe, unittest/pytest, existing VEBAY renderer.

**Spec:** `docs/superpowers/specs/2026-12-04-reference-map-editing-design.md`

## Global Constraints

- Preserve all pre-existing uncommitted changes; do not reset or overwrite unrelated hunks.
- Do not commit mixed user changes.
- Do not invent facts, route geometry, totals, dates, rankings, or evidence.
- MAP-ONLY final target remains 1080x1920 at 60 fps.
- A missing required geographic geometry remains a hard failure.

## Review Focus

- A hook with camera drift but no semantic event must fail pacing QA.
- A progress HUD without authored `current` and `total` must not render.
- Long Vietnamese captions must wrap inside safe zones without overlap.
- Route events must keep semantic type, direction, reveal window, and endpoint state.
- Encoded video duration/frame rate/resolution must match the requested delivery profile.

---

### Task 1: Policy and compiled edit plan

**Files:**
- Modify: `engine/editorial_policy.py`
- Modify: `engine/director_animation_compiler.py`
- Test: `tests/test_editorial_policy.py`
- Test: `tests/test_director_animation_compiler.py`

**Interfaces:**
- Produces: `compile_reference_edit_plan(timeline, overlays, map_layer) -> dict`
- Produces: `config["reference_edit_plan"]`

- [x] Add failing tests for hook/body cadence, camera-only rejection, authored progress preservation, and no invented progress.
- [x] Run focused tests and verify expected failures.
- [x] Implement the policy record and compiler output minimally.
- [x] Run focused tests and verify pass.

### Task 2: Reference overlay primitives

**Files:**
- Modify: `engine/overlay_engine.py`
- Test: `tests/test_overlay_engine.py`

**Interfaces:**
- Consumes: compiler overlay records.
- Produces: `semantic_caption`, `progress_hud`, `teaser_strip`, `location_data_label` renderers.

- [x] Add failing image-behavior tests for safe zones, authored progress, and caption wrapping.
- [x] Run focused tests and verify expected failures.
- [x] Implement the four generic overlay renderers and dispatch entries.
- [x] Run focused tests and verify pass.

### Task 3: Encoded visual and pacing audit

**Files:**
- Create: `tools/audit_reference_edit.py`
- Test: `tests/test_reference_edit_audit.py`

**Interfaces:**
- Consumes: MP4 path plus `reference_edit_plan` JSON.
- Produces: JSON report with pacing, layout, route, motion, and media gates.

- [x] Add failing tests for dead gaps, unsafe layout metadata, missing route semantics, and valid plans.
- [x] Run focused tests and verify expected failures.
- [x] Implement deterministic plan audit and ffprobe/frame-sampling integration.
- [x] Run focused tests and verify pass.

### Task 4: Three-mode fixtures and prototype render loop

**Files:**
- Modify: `tools/prepare_qa10_episodes.py` only if fixture data needs authored edit metadata.
- Modify: episode-local inputs/config for the selected prototype.
- Output: `C:/Users/Administrator/Downloads/prototype_2shots.mp4`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces: three compiled fixtures, rendered prototype, contact sheet, and final audit report.

- [x] Compile narrative-map, Vietnamese-local, and data-progress fixtures.
- [x] Run focused and full repository tests.
- [x] Render the two-shot prototype through the production CLI.
- [x] Extract frames every 0.5 seconds and run automated audit.
- [x] Apply bounded timing/layout fixes and rerender until all objective gates pass.
- [x] Inspect representative frames and run fresh ffprobe/audio verification.

