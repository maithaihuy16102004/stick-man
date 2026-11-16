# AI Clip Studio — `agent/`

The single merged working tree for AI Clip Studio: paste a script, get a
rendered animated video. One universal pipeline, no per-story code.

> **Locked rules (Mai's standing directives).** 16:9, 1920×1080, 24 fps.
> Vietnamese (`vi-VN`) narration, dialogue and subtitles by default — never
> silently fall back to English. Head ratio 0.34. Camera fixed within a shot;
> angle changes by cut only. First-person storytelling, never an external
> narrator. No AI-generated video: all frames are rendered by this code
> (2D product renderer, or Motion Canvas + Three.js). No Master without
> human approval. No GitHub push without Mai's explicit per-push instruction.

## Quickstart

```bash
# from ~/workspace/agent/
python3 -m ai_clip_studio.server --port 8788
# open http://127.0.0.1:8788/ — paste a script, validate, analyze,
# storyboard, preflight, TẠO DRAFT, watch the draft, approve Master.
```

Gemini planning goes through the registered `custom.gemini` connector
helper (`~/workspace/custom-connectors/custom.gemini/bin/gemini.py`).
No `GEMINI_API_KEY` env var is used or needed; the key lives only in the
registered connection.

## Layout

| Path | What it is |
|---|---|
| `ai_clip_studio/` | The product package: server (:8788), product flow, renderer, V1 parser/adapter, camera, environment, actions/props/expressions, audio, QA gates, coverage audit, Motion Canvas spec emitter |
| `ai_clip_studio/affiliate/` | Affiliate Studio module (PAUSED — do not touch until Mai resumes it; unmounted from the server) |
| `ai_clip_studio/animation/` | 12-joint rig, 33 primitives, approved character art (v8 identity, `STYLE_LOCK`) |
| `ai_clip_studio/renderer25d/` | Perspective 2.5D library used by the product renderer |
| `ai_clip_studio/motioncanvas25d/` | Motion Canvas + Three.js render path (Windows; see `README_WINDOWS.md`) |
| `ai_clip_studio/data/` | Runtime data: Natural Earth 110m Europe dataset + map provenance |
| `ai_clip_studio/frontend_patches/` | Unapplied Next.js patches 01–04 for the upstream frontend (see below) |
| `ai_clip_studio/tests/` | Full test suite (dotted + discover) |
| `youtube_16x9/` | Standalone 16:9 acceptance evaluator + story director (stdlib-only) |
| `docs/` | STUDIO SCRIPT V1 spec, schema, template, directives, recovery interfaces |
| `examples/` | Mai-supplied scripts (Hitler Ep1 v2, Zeus Ep1, old-fixture example) |
| `patches/` | Two upstream patches awaiting Mai's review (headRatio lock, TTS duration fit) |
| `tools/` | Standalone QA CLIs (`transcribe_check.py` — faster-whisper pronunciation check) |
| `jobs/` | Runtime output (excluded from GitHub pushes) |
| `THIRD_PARTY_NOTICES.md` | MIT attribution for adopted external-repo modules (must stay at root) |

## Tests

```bash
# from ~/workspace/agent/
python3 -m unittest discover -s ai_clip_studio/tests   # no -t flag
python3 -m unittest ai_clip_studio.tests.<module> -v   # dotted, per module
python3 -m unittest discover -s youtube_16x9/tests     # 11 tests
```

## Two pipelines (read before deleting anything)

- **Live path:** `server.py` → `product_flow.run_product_job` (16 stages +
  coverage audit). This is what :8788 serves.
- **Legacy path:** `orchestrator.UniversalProductionPipeline` +
  `pipeline.run_production` (19 stages), exercised only by the
  `smoke_test.py` / `run_generalization.py` CLIs and their tests.
  Kept deliberately; `pipeline.segment_script` is still imported by the
  live `gemini_planner`. Retiring it is a separate decision — do not
  delete it as "dead code".

## Frontend

The Next.js frontend lives in the upstream repo layout at
`sites/ai-clip-studio/` (Mai runs it herself from her checkout). This tree
holds only the **patches** (`ai_clip_studio/frontend_patches/`): 01
(universal preflight + production API) and 04 (V1 validate/review) are
required for the standard flow; 02/03 (Affiliate) stay unapplied while
Affiliate is paused. The built-in :8788 UI in `server.py` is the
always-working, zero-build fallback surface.

## Neighbours (outside this folder, do not move)

- `~/workspace/video-upstream/` — read-only V5.1 reference clone + frontend
  + patch target. Never edit.
- `~/workspace/custom-connectors/custom.gemini/` — registered Gemini
  connection (credential lives here only).
- `~/workspace/acceptance_loop/` — evidence: reports, proof clips, QA
  measurements, audit trail. Code there is frozen history, not imports.
- `~/workspace/external/claude-animated-shorts/` — read-only reference
  clone for scene integration (MIT code; frames/sheets study-only).

## History

Consolidated 2026-11-12 from `video-16x9-v2/` (directory move; package
names and relative imports unchanged) per Mai's consolidation directive.
Research reports: `~/workspace/acceptance_loop/consolidation/R1–R4`.
Delete manifest: `~/workspace/acceptance_loop/consolidation/DELETE_MANIFEST.json`
(recoverable via trash, 30 days).
