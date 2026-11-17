# R1 — Code Inventory + Merge Plan (READ-ONLY research)

- **Date:** 2026-11-12. **Researcher:** R1 (code only; non-code assets/outputs = R4, frontend surface = R3, external-repo scene integration = R2).
- **Scope inspected (read-only, no edits):** `~/workspace/video-16x9-v2/` (158 `.py` files excl. `__pycache__`/`jobs/`), `~/workspace/video-16x9/`, code layout of `~/workspace/video-upstream/` (read-only reference, 2,122 files), `~/workspace/acceptance_loop/*.py`, code under `acceptance_loop/test_chiec_vi_trong_mua/` and `acceptance_loop/audit_animation*/`, and a path-only map of `~/workspace/custom-connectors/custom.gemini/`.
- **Method:** AST import-graph analysis over `ai_clip_studio/` + `youtube_16x9/` (relative imports resolved; `__init__.py` re-exports noted separately), `diff -r` for duplication claims, `grep` for dead-code/reference evidence, header reads for one-off scripts. Test counts cited from parent context (1492 ai_clip_studio + 11 youtube_16x9, green 2026-11-12); this report did not re-run the suite.
- **Locked rules respected in every recommendation:** 16:9 1920×1080 24fps, head ratio 0.34, Vietnamese default, fixed-camera-by-cut, no AI-generated video, no Creative PASS claims, no Master without approval. No GitHub push, no Drive upload, no credential access performed.

## 1. Executive summary

1. **The working code is already one tree.** Everything that runs the paste-script→video flow lives in `video-16x9-v2/`: package `ai_clip_studio` (engine + Affiliate Studio + Motion Canvas TS + tests) and standalone package `youtube_16x9` (evaluator/director). The consolidation is a **directory move** (`video-16x9-v2/` → `agent/`), **not** a package rename: every production import is package-relative, so a root move breaks zero imports. Only 3 files contain breaking absolute paths (see §7).
2. **`video-16x9/` is fully superseded — verified by diff** (§3.1). Its only unique file is a `.gitignore`, which should be merged into the target root (the target currently has no `.gitignore` and no root README).
3. **True dead code is small and well-evidenced:** 1 unreferenced engine module (`animation/environment_art.py`), 1 one-off mission script (`overnight_delivery.py`), 3 one-off `acceptance_loop` scripts (1 of which, `transcribe_check.py`, should be KEPT as a tool), the 7-file dead CV-renderer generation in `test_chiec_vi_trong_mua/`, and 18 frozen audit scripts. Total: 29 files recommended DELETE, 1 file recommended MERGE-to-tools (§5).
4. **Do NOT delete the "unwired but live" modules:** `frame_qa.py`, `synth_sfx.py`, `look_targets.py` (MIT ADOPT, Phase 2 wiring planned), `framing_9x16.py` (the 9:16 optional-export path), `orchestrator.py`/`pipeline.py` (legacy 19-stage path; `__init__.py` re-exports them and the CLI entry points use them), or `upstream.py` (the only bridge to the read-only V5.1 clone). Each has tests and a documented future; deleting any breaks the suite or a CLI.
5. **Two pipelines exist; only one serves the product.** `server.py` → `product_flow.run_product_job` is the live path (:8788). `orchestrator.UniversalProductionPipeline` + `pipeline.run_production` is the older 19-stage path, exercised only by `smoke_test.py` / `run_generalization.py` CLIs and their tests. Recommendation: KEEP both, mark the older path legacy in the new root README (see open question Q1, §8). Deleting it is a separate, deliberate decision — it is not dead code.
6. **Affiliate Studio is mapped, untouched:** `ai_clip_studio/affiliate/` (18 modules) + `affiliate/video/` (10 modules) are internally coherent, tested (341 tests per parent context), and **not mounted** in `server.py` (0 occurrences of "affiliate" in `server.py`). Move as-is; do not edit.
7. **Upstream must stay where it is.** `upstream.py` resolves `~/workspace/video-upstream/` home-relatively (safe under the move), 4 test files reference its fixture by absolute path (safe — upstream is not moving), and it holds the only copy of the Next.js frontend + the target of the 2 awaiting-review patches. It is outside the merged folder by design.

## 2. Import / reference graph

### 2.1 Live execution path (paste-script → video)

```
Mai pastes script (frontend :3000, upstream sites/ai-clip-studio — R3's lane)
  → POST :8788 /api/production/*  →  ai_clip_studio/server.py  (__main__ entry)
      ├─ studio_script_v1.py            (V1 parser, 3,233 lines; 11 test files)
      ├─ studio_script_v1_adapter.py    (V1 → scene package, 2,028 lines)
      ├─ gemini_planner.resolve_plan    (Gemini via connector helper → traits;
      │                                 falls back to planner_fallback, labelled)
      ├─ preflight.run_preflight        (12 checks)
      ├─ product_flow.run_product_job   (16 stages + 13b coverage audit)
      │    ├─ action_compiler, audio_events, chrome_detect, drive_uploader,
      │    │  gemini_planner, language_gate, motioncanvas_spec, qa_gates,
      │    │  subtitles, timeline, tts_cli_provider
      │    └─ product_renderer (4,986 lines; _render_shot per shot)
      │         ├─ animation/{rig, primitives, character_art, landmarks,
      │         │              scene_packages}
      │         ├─ renderer25d/{camera, scene, render}  (perspective 2.5D lib)
      │         ├─ camera_planner (incl. ShotDirector, viewpoint_for_shot)
      │         ├─ environment_v2, lighting, map_renderer, prop_system,
      │         │  expression_library, trait_derivation, planner_fallback
      │         └─ subtitles (burn-in)
      ├─ production_request (hash-chained request), timeline (real-TTS durations)
      ├─ qa_gates.script_hash, vi_script_parser.extract_action_cues (legacy path)
      └─ lazy: language_gate.resolve_voice, tts_cli_provider.voice_for
  → jobs/<req_id>/ under <repo-root>/jobs  (server.py:512, __file__-relative → move-safe)
  → Drive upload via drive_uploader (hatch_gws_cli) → QA reports → draft
```

### 2.2 Secondary / CLI paths

| Entry point | What it runs | Used by |
|---|---|---|
| `ai_clip_studio/smoke_test.py` (`__main__`) | `orchestrator.UniversalProductionPipeline` (19 stages) | Manual CLI; docstring claim "exactly as the API does" is STALE (server now uses `product_flow`) — doc fix needed, not a code change |
| `ai_clip_studio/run_generalization.py` (`__main__`) | Orchestrator on 3 unseen scripts, modes A/B | `GENERALIZATION_TESTS.md` evidence; `sys.path` inserts are `__file__`-relative except upstream meme catalog (home-relative, safe) |
| `ai_clip_studio/affiliate/pipeline_run.py` (`__main__`) | Affiliate vertical slice | Tests + manual CLI; **contains the one breaking absolute path** (§7 #1) |
| `youtube_16x9/pipeline/evaluate_16x9.py` (`__main__`) | Standalone acceptance evaluator (rubric JSON) | Manual CLI; stdlib-only |
| `youtube_16x9/pipeline/ricks_story_director.py` (`__main__`) | Ricks-style story director | Manual CLI; stdlib-only |

### 2.3 Module coupling notes (from AST graph)

- **Eager `__init__.py` coupling:** `ai_clip_studio/__init__.py` eagerly imports `production_request`, `timeline`, `preflight`, `audio_events`, `drive_uploader`, `pipeline`, `orchestrator`, `upstream`. Consequence: every one of those 8 modules must import cleanly or `import ai_clip_studio` fails. This is the only reason `orchestrator`/`pipeline`/`upstream` cannot be deleted casually. `animation/__init__.py` re-exports rig/primitives/character_art (no `environment_art`, no `landmarks`, no `scene_packages` — those are imported directly by `product_renderer`).
- **Most-imported production modules:** `timeline` (10 code importers), `product_renderer` (3 code + 14 test), `camera_planner` (1 code + 16 test), `animation.character_art` (2 + 12), `animation.primitives` (3 + 13), `trait_derivation` (5 + 2), `vi_script_parser` (5 + 1), `studio_script_v1` (3 + 11), `studio_script_v1_adapter` (2 + 10).
- **Affiliate internal coherence:** `affiliate/schema.py` has 14 code importers (the whole affiliate package converges on the AFFILIATE_PROJECT_V1 schema); `affiliate/video/probe.py` 8, `video/models.py` 9, `video/capabilities.py` 7. Entry modules with 0 code importers are surfaces, not dead code: `affiliate_api` (mount-ready handlers, unmounted), `link_input`, `pipeline_run`.
- **Test coverage mapping:** every production module except `overnight_delivery`, `run_generalization`, `smoke_test` has ≥1 importing test file (see per-module test counts in §5 tables, derived from the AST graph). `youtube_16x9` tests use `sys.path` + bare imports (`test_16x9.py:11-19`), not dotted imports — that mechanism survives a root move unchanged.
- **No runtime dependency on `acceptance_loop/`:** all `acceptance_loop` mentions in non-test package code are docstring/comment provenance notes (e.g. `upstream.py:164`, `animation/__init__.py:4`, `rig.py:6`, `qa_gates.py:73`), plus one docstring example in `affiliate/pipeline_run.py:39`. Deleting `acceptance_loop` code cannot break the package.

### 2.4 External seams (mapped, not moved)

| Seam | Location | Resolution | Move-safe? |
|---|---|---|---|
| Gemini connector helper | `~/workspace/custom-connectors/custom.gemini/{CONNECTOR.md, connector.yaml, bin/gemini.py}` | `gemini_client.py:44-46` `DEFAULT_HELPER_PATH = Path.home()/"workspace"/"custom-connectors"/"custom.gemini"/"bin"/"gemini.py"`; subprocess only; key lives in registered connection only | Yes (home-relative). `gemini_client.py:117,139` also honors `GEMINI_API_KEY` env (Windows path) — pre-existing, out of scope. |
| Upstream V5.1 clone | `~/workspace/video-upstream/` (2,122 files, head `c4832c8`) | `upstream.py:33` home-relative; `run_generalization.py:53` home-relative; 4 test FIXTURE absolute paths | Yes — upstream does not move. |
| TTS binary | `/opt/hatch/bin/tts` | `tts_cli_provider.py` (`TTS_BIN`); VM stand-in, NOT VieNeu | Yes (absolute system path). |
| yt-dlp venv | `/home/hatch/workspace/.venvs/ytdlp/bin/yt-dlp` | `affiliate/providers.py:100,174,244` | Yes (independent of repo root). |
| Drive root | Folder `1HFOuxsP6ir_vLiMFX0o7VMyuersAYVSm` | `drive_uploader.DRIVE_ROOT_FOLDER_ID` | Yes (ID, not path). |
| Whisper model | `~/workspace/models/whisper-small` (+ `~/.cache/huggingface`) | `transcribe_check.py` (tool) | Yes. |
| Server port | `:8788` (`server.py:73` `DEFAULT_PORT`); upstream `studio_api.py` on `:8787` | — | Yes (port, not path). |

## 3. Duplicates / overlaps (with diff evidence)

### 3.1 VERIFIED: `video-16x9/` is fully superseded by `video-16x9-v2/youtube_16x9/`

`diff -r --exclude=__pycache__ video-16x9 video-16x9-v2/youtube_16x9` returns exactly:

```
Only in video-16x9: .gitignore
Only in video-16x9-v2/youtube_16x9/config: acceptance_rubric.json
pipeline/__init__.py: 0a1 > """Ricks-style 16:9 YouTube pipeline — additive layer on top of V5.1."""
Only in video-16x9-v2/youtube_16x9/pipeline: evaluate_16x9.py
```

All other files byte-identical, including `config/youtube_16x9.json`, `motioncanvas/contract/VisualStyleBible16x9.ts`, `tests/test_16x9.py`, both example files, `README.md`, `requirements.txt`. The new tree is a strict superset (adds the acceptance rubric + the evaluator; the `__init__` diff is one added docstring line). **Verdict: DELETE `video-16x9/` entirely; MERGE its `.gitignore` content into the target root `.gitignore`** (the target tree currently has none).

### 3.2 Renderer generations (5 — only 2 live)

| Renderer | Location | Status | Evidence |
|---|---|---|---|
| `product_renderer.py` (4,986 lines) | `ai_clip_studio/` | **LIVE** — the product 2D renderer | Imported by `product_flow`, `server`, `coverage_audit`; 14 test files |
| `renderer25d/{camera,scene,render,lighting}.py` | `ai_clip_studio/renderer25d/` | **LIVE library** used by `product_renderer` | Imported by `product_renderer`, `camera_planner`, `environment_v2`, `framing_9x16` |
| `motioncanvas25d/*.ts/*.tsx/*.mjs` | `ai_clip_studio/motioncanvas25d/` | **KEPT, UNPROVEN** — designated Windows render path; zero frames rendered anywhere (VM Chrome blocked, exit 13) | Self-contained `package.json`; no absolute paths; spec emitted by `motioncanvas_spec.py` (stage 7b) |
| `render_cv.py` + `audio_cv.py`, `backgrounds_cv.py`, `encode_cv.py`, `evaluate_cv.py` | `acceptance_loop/test_chiec_vi_trong_mua/` | **DEAD** — Chiếc Ví loop generation, superseded by `product_renderer` | 0 importers outside its own dir; only mention in package code is a comment (`subtitles.py:4`); `audio_cv.py:35` hardcodes the old repo path |
| `render_v4.py` + `rig.py`, `backgrounds.py`, `audio_v4.py`, `encode_v4/v5.py`, `score_v4.py` | `acceptance_loop/v4/` | **DEAD, frozen evidence** (observed; adjacent to scope — executor/R4 to confirm) | `animation/__init__.py` docstring says the rig was copied FROM `v4/rig.py`; `diff` confirms `v4/rig.py` ≠ live `animation/rig.py` (rig evolved in-package) |
| Upstream `premium_remotion_renderer.py`, `motion_canvas_bridge.py`, `ricks_dynamic_pipeline.py` | `video-upstream/pipeline/` | **REFERENCE ONLY** (read-only clone) | Never imported by the live path; `upstream.py` does not wrap them |

### 3.3 Other overlaps

| Area | Items | Verdict |
|---|---|---|
| QA gates | `qa_gates.py` (LIVE, in-pipeline split gates) / `youtube_16x9/pipeline/evaluate_16x9.py` (standalone rubric evaluator, LIVE tool) / `acceptance_loop/evaluate_qa2.py` (one-off QA-v2 run → DELETE) / `acceptance_loop/test_chiec_vi_trong_mua/evaluate_cv.py` (old-loop evaluator → DELETE) / `frame_qa.py` (unwired ADOPT → KEEP) | 4 generations; keep the 2 live + 1 ADOPT, delete the 2 one-offs |
| Planners | `gemini_planner.py` (LIVE; imports `pipeline.segment_script`, falls back to `planner_fallback`) / `planner_fallback.py` (LIVE fallback, labelled) / upstream `director_v2/` + `V5UniversalStoryDirector` (reference; broken on VM — needs `pydantic` + key, per `upstream.py` docstring) | Keep both live modules; fallback is a designed seam, not a duplicate |
| Parsers | `studio_script_v1.py` (LIVE rewrite of the upstream parser; `HEAD_RATIO_DEFAULT = 0.34`) / upstream `pipeline/studio_script_v1_parser.py` (frozen original; default 0.42 — never inherit) / `vi_script_parser.py` (LIVE legacy free-text path; 5 code importers incl. `server`, `pipeline`, `gemini_planner`, `planner_fallback`, adapter) | Keep all three roles distinct; do not merge |
| Pipelines | `product_flow.py` (LIVE, server path) / `orchestrator.py` + `pipeline.py` (legacy 19-stage path, CLI + `__init__`) | Keep both; mark legacy (Q1) |
| Cameras | `camera_planner.py` incl. `ShotDirector` (:1280) (LIVE) / upstream `scene_director.py` (reference) | No in-tree duplicate; `test_shot_director.py` imports from `camera_planner` |
| Environments | `environment_v2.py` (LIVE, W2) / `animation/environment_art.py` (DEAD → DELETE, §4) / `animation/landmarks.py` + `animation/scene_packages.py` (LIVE, imported by `product_renderer`) | `environment_art` is the only dead one |
| Lighting | `lighting.py` (LIVE, W2 shadow cap; imports `renderer25d.lighting`) / `renderer25d/lighting.py` (LIVE lib) | Layered, not duplicated — keep both |
| Audio/meme | `audio_events.py` incl. its own `resolve_meme` (:133) (LIVE) / upstream `meme_resolver.py` (0 callers via `upstream.py`; `upstream.resolve_meme` has no callers) / `synth_sfx.py` (unwired ADOPT → KEEP) | Keep; upstream resolver is reference-only |
| Subtitles | `subtitles.py` (LIVE; imported by `product_flow`, `product_renderer`, `affiliate/captions`) / `affiliate/captions.py` (affiliate layer, imports `subtitles`) | Layered, not duplicated |
| Drive | `drive_uploader.py` (LIVE; `PROJECT_FOLDERS`, `GwsCliDriveClient`) / `overnight_delivery.py` (DEAD one-off → DELETE) / upstream `drive_sync.py` (reference) | Delete the one-off |
| Stale copy | `jobs/zeus_ep01/backup_pre_scale_fix/product_renderer.py` | **LIST ONLY** (Zeus dir — do not touch): stale pre-W4 copy, `diff` shows missing `EXPRESSIONS` import + missing W4 primitives. Recommend executor delete; not imported by anything. |
| Character art | `animation/character_art.py` (LIVE, approved v8 identity, `STYLE_LOCK`) / `acceptance_loop/character_sheet*/make_character_sheet*.py` (frozen proof scripts, adjacent scope) | Keep module; proof scripts are executor/R4's call |

## 4. Dead-code findings (grep/AST evidence)

| # | File | Evidence of non-use | Verdict |
|---|---|---|---|
| D1 | `ai_clip_studio/animation/environment_art.py` (369 lines) | AST: 0 code importers. `grep draw_layered_background`: only `tests/test_animation_v5.py` (+ `qa_gates.py` string keys `"environment_art"`, which are criterion names, not imports). Live path uses `environment_v2`. Not re-exported by `animation/__init__.py`. | **DELETE** + prune its 3 test usages in `test_animation_v5.py` (:17-18, :471, :483, :494) atomically; re-run suite. |
| D2 | `ai_clip_studio/overnight_delivery.py` | AST: 0 code importers, 0 test importers, no `__main__`, no CLI. One-off Drive-folder script for the completed overnight mission; folder structure now lives in `drive_uploader.PROJECT_FOLDERS`. | **DELETE**. |
| D3 | `acceptance_loop/build_comparison.py` | Standalone PIL script; hardcoded v3-vs-v4 / Eiffel frame paths; 0 importers; outputs already delivered. | **DELETE**. |
| D4 | `acceptance_loop/evaluate_qa2.py` | One-off QA-v2 run for 2 specific videos (2026-11-11); imports live `qa_gates` but is itself unreferenced; verdicts preserved in `BAO_CAO_QA2.md`; pipeline QA stages + `coverage_audit` supersede it. | **DELETE**. |
| D5 | `acceptance_loop/test_chiec_vi_trong_mua/*.py` (7 files: `render_cv`, `audio_cv`, `backgrounds_cv`, `encode_cv`, `evaluate_cv`, `run_e2e`, `run_round4`) | Self-contained dead renderer generation (§3.2); 0 external importers; `audio_cv.py:35` hardcodes old repo path; `run_e2e`/`run_round4` target the completed loop. Evidence (frames/MP4s/reports) is R4's lane. | **DELETE code files** (outputs per R4). |
| D6 | `acceptance_loop/audit_animation*/**.py` (18 files: `audit_animation/` 5, `_v6/` 3, `_v7/` 2, `_v8/` 4, `_v9/` 4) | Frozen measurement scripts for completed audits v4–v9; findings preserved in `BAO_CAO_AUDIT_ANIMATION*.md` + the `reference_animation_audit` skill; hardcode old repo + `v4`/`test_chiec_vi` paths (e.g. `framing_audit.py:20-22`) so they break on move anyway. | **DELETE**. |
| D7 | `jobs/zeus_ep01/backup_pre_scale_fix/product_renderer.py` | Stale pre-W4 copy (§3.3). | **LIST ONLY** — executor decides; do not touch Zeus files. |
| — | `__pycache__/` dirs (8 in-tree excl. `jobs/`, more under `acceptance_loop/`, `custom.gemini/bin/`) | Regenerable bytecode. | **DELETE** (routine cleanup; exclude from any push manifest as before). |

### 4.1 Investigated and CLEARED (not dead — do not delete)

| Module | Why it looks dead | Why it is alive / must stay |
|---|---|---|
| `frame_qa.py`, `synth_sfx.py`, `look_targets.py` | 0 code importers | MIT ADOPT modules from the audited external repo (attribution headers + `THIRD_PARTY_NOTICES.md`); Phase 2 wiring planned; each has a green test file. Deleting loses the audit's ADOPT outcome. |
| `framing_9x16.py` | 0 code importers; 0 hits for `9x16`/`1080x1920` in `server`/`product_flow`/`product_renderer` | The 9:16 optional-export path (Mai-approved: own framing, not cropping). Unwired ≠ dead. Has `test_language_and_framing.py`. |
| `orchestrator.py`, `pipeline.py` | Not on the server path | `__init__.py` re-exports both; `smoke_test` + `run_generalization` CLIs run them; `pipeline.segment_script` is imported by live `gemini_planner.py:54`; tested (`test_orchestrator`, `test_ai_clip_studio`, `test_product_flow`). Legacy, not dead (Q1). |
| `upstream.py` | 1 code importer (`orchestrator`) | Only bridge to the V5.1 clone; `orchestrator` stages call `parse_studio_script_v1`/`gemini_story_plan`/`check_vieneu_available`/`check_render_available` through it. Home-relative path, move-safe. |
| `chrome_detect.py` | Looked unwired in a naive AST pass | Imported by live `product_flow.py:63` and `upstream.py:148`; tested. |
| `tts_cli_provider.py` | Same naive-pass artifact | Imported by `product_flow.py:80`, `server.py:768` (lazy), `affiliate/voice.py:41,235`; tested (`test_p8_audio`). |
| `planner_fallback.py` | "Fallback" name suggests dead | Imported by live `gemini_planner`, `product_renderer`, `studio_script_v1_adapter`; the labelled fallback planner. |
| `vi_script_parser.py` | Legacy free-text parser | 5 live code importers; the non-V1 script route. |
| `run_generalization.py`, `smoke_test.py` | 0 importers, 0 tests | `__main__` CLI entry points (the generalization proof + the orchestrator smoke test). Keep; see §6 on placement. |
| `server.py` | 0 code importers | The product server entry point (`__main__`, :8788). |
| `affiliate/{affiliate_api,link_input,pipeline_run}.py` | 0 code importers | Entry surfaces (mount-ready handlers / CLI). Affiliate is mapped-only; paused, unmounted. |
| `youtube_16x9/pipeline/*.py` | 0 AST importers | Standalone stdlib-only layer; `test_16x9.py` imports via `sys.path` + bare names. `evaluate_16x9` + `ricks_story_director` are `__main__` CLIs. |
| `animation/{landmarks,scene_packages}.py` | Looked unwired in a narrow grep | Imported by live `product_renderer` (AST-confirmed). |
| `language_work/eiffel_vi_script.json` | Orphaned data; only referenced by `BAO_CAO_RENDERER25D.md` | Tiny evidence file; recommend MERGE to `docs/` (Q3 / R4 confirms) rather than delete. |
| `motioncanvas_spec.py`, `coverage_audit.py`, `map_renderer.py`, `prop_system.py`, `expression_library.py`, `action_compiler.py`, `environment_v2.py`, `lighting.py` | Single code importer each | All on the live path via `product_flow`/`product_renderer` (W1–W9 wiring). Single importer = normal for pipeline stages. |

## 5. Classification of EVERY in-scope code file/dir

Legend: **KEEP** = move as-is to the same relative path under `agent/` · **MERGE** = move to a different path (destination given) · **DELETE** = remove with evidence in §4 · **MAP** = affiliate/upstream — listed, not touched.

### 5.1 `video-16x9-v2/ai_clip_studio/` — package root modules

| File | Class | Reason / user |
|---|---|---|
| `__init__.py` | KEEP | Package doc + eager re-exports (see §2.3 coupling note) |
| `server.py` (958 lines) | KEEP | Product server, :8788, `__main__` entry; jobs dir `__file__`-relative |
| `product_flow.py` (1,604) | KEEP | Live 16-stage flow; imported by `server` only; 5 test files |
| `product_renderer.py` (4,986) | KEEP | Live renderer; 3 code + 14 test importers |
| `studio_script_v1.py` (3,233) | KEEP | V1 parser; 3 code + 11 test importers |
| `studio_script_v1_adapter.py` (2,028) | KEEP | V1→package adapter; 2 code + 10 test importers |
| `camera_planner.py` (1,765) | KEEP | Viewpoints, accounting, `ShotDirector`; 1 code + 16 test importers |
| `environment_v2.py` (1,738) | KEEP | Environment Engine V2; imported by `product_renderer`, `motioncanvas_spec` |
| `action_compiler.py` (1,216) | KEEP | P1 semantic actions; imported by `product_flow` |
| `gemini_planner.py` (571) | KEEP | Gemini trait planning + fallback; 4 code importers incl. `server`, `product_flow` |
| `planner_fallback.py` | KEEP | Labelled fallback planner; 3 code importers |
| `trait_derivation.py` | KEEP | Trait derivation; 5 code importers |
| `timeline.py` | KEEP | Real-TTS timeline; 10 code importers |
| `production_request.py` | KEEP | Hash-chained request; 4 code importers |
| `preflight.py` | KEEP | Preflight; imported by `server`, `pipeline`, `orchestrator` |
| `audio_events.py` | KEEP | Event SFX/stems; 4 code importers |
| `qa_gates.py` | KEEP | Split QA gates; imported by `server`, `product_flow` |
| `language_gate.py` | KEEP | vi-VN gate + voice resolution; 4 code importers |
| `subtitles.py` | KEEP | Subtitle splitting/burn-in; 3 code importers |
| `tts_cli_provider.py` | KEEP | VM TTS stand-in; 3 code importers (§4.1) |
| `drive_uploader.py` | KEEP | Drive client; 4 code importers |
| `chrome_detect.py` | KEEP | Chrome auto-detect; imported by `product_flow`, `upstream` |
| `upstream.py` | KEEP | V5.1-clone adapter; home-relative; only `orchestrator` calls it |
| `orchestrator.py` (493) | KEEP | Legacy 19-stage path; `__init__` + CLIs (Q1) |
| `pipeline.py` (249) | KEEP | `run_production` + live `segment_script`; `__init__` + CLIs (Q1) |
| `vi_script_parser.py` | KEEP | Legacy free-text parser; 5 code importers |
| `gemini_client.py` | KEEP | Connector-helper client; home-relative helper path |
| `motioncanvas_spec.py` | KEEP | Motion Canvas spec emitter (stage 7b); imported by `product_flow` |
| `coverage_audit.py` | KEEP | P9 audit (stage 13b); imported by `product_flow` |
| `map_renderer.py` | KEEP | Map renderer + loud 1914 failure; imported by `product_renderer`; data path `__file__`-relative |
| `lighting.py` | KEEP | Shadow cap / lighting; 4 code importers |
| `prop_system.py` | KEEP | P2 prop state machine; imported by `product_renderer` |
| `expression_library.py` | KEEP | P5 expressions; 3 code importers |
| `frame_qa.py` | KEEP | MIT ADOPT, unwired, Phase 2 (§4.1); header refs `../../THIRD_PARTY_NOTICES.md` — keep package depth |
| `synth_sfx.py` | KEEP | MIT ADOPT, unwired, Phase 2 (§4.1) |
| `look_targets.py` | KEEP | MIT ADOPT, unwired, Phase 2 (§4.1) |
| `framing_9x16.py` | KEEP | 9:16 export path, unwired (§4.1) |
| `smoke_test.py` | KEEP | CLI entry point (§4.1); keep at package root (see §6 note) |
| `run_generalization.py` | KEEP | CLI entry point (§4.1); keep at package root (see §6 note) |
| `overnight_delivery.py` | **DELETE** | D2 (§4) |
| `AUDIT.md`, `STATUS.md`, `README.md`, `FRONTEND_WIRING.md`, `GENERALIZATION_TESTS.md`, `MASTER_PROMPT.md`, `BAO_CAO_RENDERER25D.md` | KEEP in place | Package docs; moving them is optional hygiene with link-rot risk (Q4). `FRONTEND_WIRING.md` is R3's surface doc — coordinate with R3, do not move unilaterally. |

### 5.2 `video-16x9-v2/ai_clip_studio/` — subpackages

| Dir / file | Class | Reason / user |
|---|---|---|
| `animation/__init__.py` | KEEP | Re-exports rig/primitives/character_art |
| `animation/rig.py` | KEEP | 12-joint rig, `HEAD_RATIO = 0.34` lock; 4 code + 8 test importers |
| `animation/primitives.py` | KEEP | 33 primitives; 3 code + 13 test importers |
| `animation/character_art.py` | KEEP | Approved v8 identity (`STYLE_LOCK`); 2 code + 12 test importers |
| `animation/landmarks.py` | KEEP | Imported by `product_renderer`; 2 test files |
| `animation/scene_packages.py` | KEEP | Imported by `product_renderer`; 1 test file |
| `animation/environment_art.py` | **DELETE** | D1 (§4) + prune `test_animation_v5.py` usages |
| `renderer25d/{__init__,camera,scene,render,lighting}.py` + `README.md` | KEEP | Live 2.5D lib (§3.2); all imported by `product_renderer`/peers |
| `affiliate/` (18 modules + schema JSON) + `affiliate/video/` (10 modules) | **MAP** | Coherent, tested, paused, unmounted; move as-is, do not edit. Entry surfaces: `affiliate_api`, `link_input`, `pipeline_run`. |
| `motioncanvas25d/` (7 files: `World25D.ts`, `ThreeWorld25DNode.ts`, `scene25d.tsx`, `render25d.mjs`, `package.json`, `example_spec.json`, `README_WINDOWS.md`) | KEEP | Windows render path; self-contained; no absolute paths |
| `data/natural_earth_110m_europe.json` | KEEP | Public-domain map data; read by `map_renderer` via `__file__`-relative path |
| `data/MAP_DATASETS.md` | KEEP | Dataset provenance + pending license decision record |
| `frontend_patches/` (4 `.patch` + `README.md`) | KEEP | Unapplied Next.js patches (01 universal preflight/API, 02 affiliate workspace, 03 link-paste, 04 V1 validate/review); R3's lane for application status |
| `language_work/eiffel_vi_script.json` | MERGE → `docs/eiffel_vi_script.json` (or R4's call, Q3) | Orphaned evidence JSON; only referenced by `BAO_CAO_RENDERER25D.md` |
| `tests/` (70 files) | KEEP | Full suite; 2 files need path updates on move (§7 #2–3); `test_animation_v5.py` needs D1 pruning |
| `__pycache__/` | **DELETE** | Regenerable |

### 5.3 `video-16x9-v2/` — root, docs, examples, patches, youtube_16x9

| File / dir | Class | Reason |
|---|---|---|
| `THIRD_PARTY_NOTICES.md` | KEEP | MIT attribution; ADOPT module headers reference it relatively (`../../THIRD_PARTY_NOTICES.md`) — must stay at repo root |
| `PATCHES.md` | KEEP | Documents the 2 awaiting-review upstream patches |
| `RECONCILIATION.md` | KEEP | Historical 16:9 reconciliation record |
| `docs/` (9 `.md` + `studio_script_v1.schema.json`) | KEEP | V1 spec/template/schema, directive, recovery interfaces, 5 affiliate docs |
| `examples/hitler_ep01_munich_1914.studio.md` | KEEP | Authoritative Ep1 v2 script; referenced repo-relatively by tests |
| `examples/zeus_ep01_fall_of_cronus.studio.md` | KEEP | Mai-supplied Zeus script; referenced repo-relatively by tests |
| `examples/hitler_ep01.studio.md` | KEEP | Old-fixture example; used by `test_studio_script_v1.py:30` (absolute path — update on move, §7 #3) |
| `patches/01-headratio-schema.patch`, `patches/02-tts-duration-fit.patch` | KEEP | Awaiting Mai's review; apply-checked, unapplied |
| `youtube_16x9/pipeline/{__init__,evaluate_16x9,quality_gate_16x9,render_16x9,ricks_story_director}.py` | KEEP | Standalone stdlib-only 16:9 layer; CLIs + tests; not imported by `ai_clip_studio` by design |
| `youtube_16x9/{config/*, examples/*, motioncanvas/contract/VisualStyleBible16x9.ts, tests/test_16x9.py, README.md, requirements.txt}` | KEEP | Config/rubric/fixtures/contract/tests for the layer above |
| `jobs/` | KEEP dir, contents = R4 | Runtime output; `server.py:512` + `affiliate/store.py:68` resolve it `__file__`-relatively → follows the move. Contains the stale backup .py (D7, list-only). Excluded from GitHub pushes (UTF-8/binary rule). |
| (missing) root `README.md`, `.gitignore` | **CREATE** in target | Adopt `video-16x9/.gitignore` content + `jobs/`/`node_modules/`/`.venv/`; root README indexes the tree + the legacy-path note + server command |

### 5.4 `video-16x9/` (whole dir) — DELETE

Diff-verified superset in §3.1. Only unique file (`.gitignore`) is merged into the target root (see §5.3). No code in any folder imports from `video-16x9/` (its package dir is named `pipeline/`, unresolvable from the v2 tree; the live code imports `youtube_16x9.pipeline` or `ai_clip_studio.*`).

### 5.5 `video-upstream/` (whole dir) — KEEP IN PLACE, outside the merged folder

Read-only reference clone (2,122 files). Layout for the record:

- `pipeline/` (46 `.py`): `studio_api.py` (:8787), `studio_script_v1_parser.py` (frozen original), `ricks_dynamic_pipeline.py`, `meme_resolver.py`, `motion_canvas_bridge.py`, `premium_remotion_renderer.py`, `director_v2/` (V5 director, pydantic-based), `pipeline.py`, `composer.py`, `generator.py`, `drive_sync.py`, `env_secrets.py` (do not open — secrets-adjacent), + studios/bridges.
- `sites/ai-clip-studio/` — the Next.js frontend (R3's lane): `app/`, `components/`, `db/`, `drizzle/`, `examples/`.
- `motioncanvas/` (scenes/three/contract), `remotion-engine/`, `tts/` (`tts.py`, VieNeu), `assets/` (incl. `assets/memes/catalog.json`, 188 memes — read by `upstream.resolve_meme` path and `audio_events`), `fixtures/episode01_hitler_1914_munich/script.txt` (test fixture), `charmotion/`, `ai-engine/`, `ai-video-editor/`, `OpenMontage/`, `context-optimizer/`, `scripts/`, `projects/`, `references/`, `docs/`, V5 `*.md` bibles/reports.
- Nothing in the live path imports upstream code except through `upstream.py` (orchestrator-only callers, §2.4). The 2 `patches/` apply against this tree. **Do not move, merge, or edit.**

### 5.6 `acceptance_loop/` code — in scope

| File(s) | Class | Reason |
|---|---|---|
| `build_comparison.py` | **DELETE** | D3 |
| `evaluate_qa2.py` | **DELETE** | D4 |
| `transcribe_check.py` | MERGE → `agent/tools/transcribe_check.py` | Still-useful faster-whisper WER voice check (required by `qa_gates` rule (c) for voice scores > 7.0); standalone CLI; model path is cache-relative |
| `test_chiec_vi_trong_mua/*.py` (7) | **DELETE** | D5 |
| `audit_animation*/**.py` (18) | **DELETE** | D6 |

### 5.7 Adjacent code observed (outside R1 scope — for executor/R4, not decided here)

Frozen proof-script generations under `acceptance_loop/`: `v1/render_v1.py`, `v2/render_v2.py`, `v3/build_v3.py`, `v4/*.py` (7 files incl. `render_v4.py`, frozen `rig.py`), `motion_test*/render_*.py` + `build_contact_sheet*.py` (v4–v9), `camera_test_v9/*.py`, `scene_test_v9/*.py`, `character_sheet*/make_character_sheet*.py`, `test_c_diag/measure_*.py`, `engine_stage3/`, `stage3_qa/`, `camera_audit/*.py` (W8 audit scripts + measurements), `visual_recovery/*.py` (W9 render/probe scripts), `affiliate_integration/` + `affiliate_fixtures/` (test jobs; affiliate code itself lives in-package). Pattern matches D5/D6 (frozen, path-hardcoded, findings preserved in reports). R1 recommends the executor apply the same DELETE-code/KEEP-evidence treatment, except `camera_audit/` + `visual_recovery/` scripts, which are the most recent (2026-11-12) reproducibility evidence — keep or archive per R4.

### 5.8 `custom-connectors/custom.gemini/` — MAP ONLY (do not move, do not touch)

`CONNECTOR.md`, `connector.yaml`, `bin/gemini.py` (+ `__pycache__`, `.write-lock`). Registered-connection credential lives here; the key must never move into the repo. `gemini_client.py` resolves it home-relatively (§2.4). Out of the merged folder by design.

## 6. Proposed target tree + file-level move list

**Principle:** move the directory, not the packages. Package names (`ai_clip_studio`, `youtube_16x9`), relative depth, and all relative imports stay identical, so the suite and the server survive the move with only the §7 path updates.

```
~/workspace/agent/
├── README.md                      # NEW — index, quickstart, server command, legacy-path note
├── .gitignore                     # NEW — from video-16x9/.gitignore + jobs/ + node_modules/ + .venv/
├── THIRD_PARTY_NOTICES.md         # from v2 root
├── PATCHES.md                     # from v2 root
├── RECONCILIATION.md              # from v2 root
├── ai_clip_studio/                # whole package, minus DELETEs in §5.1–5.2
│   ├── __init__.py, server.py, product_flow.py, product_renderer.py, ...
│   ├── affiliate/                 # as-is (MAP)
│   ├── animation/                 # minus environment_art.py
│   ├── renderer25d/               # as-is
│   ├── motioncanvas25d/           # as-is
│   ├── data/                      # as-is
│   ├── frontend_patches/          # as-is
│   ├── tests/                     # as-is + §7 path updates + D1 pruning
│   └── *.md                       # as-is (Q4)
├── youtube_16x9/                  # as-is
├── docs/                          # as-is (+ eiffel_vi_script.json if Q3 says move it)
├── examples/                      # as-is (3 scripts)
├── patches/                       # as-is (2 patches)
├── tools/                         # NEW dir: transcribe_check.py (from acceptance_loop/)
└── jobs/                          # runtime output dir (moves with tree; contents per R4)
```

### Move list (source → destination)

| # | Source | Destination | Notes |
|---|---|---|---|
| M1 | `video-16x9-v2/ai_clip_studio/` (all except §5 DELETEs) | `agent/ai_clip_studio/` | Single directory move; no import changes |
| M2 | `video-16x9-v2/youtube_16x9/` | `agent/youtube_16x9/` | As-is |
| M3 | `video-16x9-v2/docs/` | `agent/docs/` | As-is |
| M4 | `video-16x9-v2/examples/` | `agent/examples/` | As-is |
| M5 | `video-16x9-v2/patches/` | `agent/patches/` | As-is |
| M6 | `video-16x9-v2/{THIRD_PARTY_NOTICES,PATCHES,RECONCILIATION}.md` | `agent/` root | As-is; MIT header relative paths preserved |
| M7 | `video-16x9-v2/jobs/` | `agent/jobs/` | Runtime dir; contents per R4; server/store resolve it relatively |
| M8 | `acceptance_loop/transcribe_check.py` | `agent/tools/transcribe_check.py` | Only cross-folder code move; standalone CLI, no package imports |
| M9 | `video-16x9/.gitignore` (content) | `agent/.gitignore` | Adapted: add `jobs/`, `node_modules/`, `.venv/` |
| M10 | (new) root `README.md` | `agent/README.md` | Executor writes: tree index, `python3 -m ai_clip_studio.server --port 8788`, test commands, legacy-path note, upstream/connector pointers |
| — | `video-16x9-v2/ai_clip_studio/language_work/eiffel_vi_script.json` | `agent/docs/eiffel_vi_script.json` (pending Q3) | Or leave for R4 |
| — | `video-16x9/` (all else), §4 DELETEs, `__pycache__/` | (deleted, recoverable via trash per parent directive) | Executor only, after reading all 4 reports |

### What must NOT move / must NOT change depth

- `video-upstream/` stays at `~/workspace/video-upstream/` (home-relative resolution + frontend + patch target).
- `custom-connectors/custom.gemini/` stays put (registered connection).
- Package depth: `agent/ai_clip_studio/*.py` + `agent/THIRD_PARTY_NOTICES.md` preserves the `../../THIRD_PARTY_NOTICES.md` MIT header references. Do not introduce an extra level (e.g. `agent/src/ai_clip_studio/`) without fixing those headers.
- Do NOT rename the packages: `ai_clip_studio` appears in 1492 tests, server docs, the connector-adjacent docs, and every import. Renaming is pure churn.
- Do NOT move `smoke_test.py` / `run_generalization.py` into a `tools/` subpackage without fixing their `sys.path` inserts and `python -m ai_clip_studio.*` invocations; keep at package root (they are entry points, and the package root already hosts `server.py`).

### Import/test breakage flags on move

- **None from the move itself** (relative imports + `__file__`-relative runtime paths: `server.py:512` jobs dir, `affiliate/store.py:68`, `map_renderer.py:61` data dir, `motioncanvas25d` self-contained, `upstream.py`/`gemini_client.py` home-relative).
- **Breakage comes only from §7 items** (3 code/test files + docs + sync record) and from the D1 test pruning, which must land atomically with the `environment_art.py` deletion. Post-move verification: full dotted suite + discover suite + `youtube_16x9` 11/11 + a live `:8788` validate/analyze/preflight probe (executor runs these; R1 did not).

## 7. Old-path references that must update on move

### 7.1 BREAKING (code/test failure if not updated)

| # | Location | Reference | Fix |
|---|---|---|---|
| 1 | `ai_clip_studio/affiliate/pipeline_run.py:159` | `sys.path.insert(0, str(Path.home() / "workspace" / "video-16x9-v2"))` | Change to `... / "agent"` (or derive from `__file__`: `Path(__file__).resolve().parent.parent.parent`). Affiliate code — executor edits, R1 maps only. |
| 2 | `ai_clip_studio/tests/test_planner_fallback.py:28,33` | Absolute paths opening `.../video-16x9-v2/ai_clip_studio/tests/test_vi_script_parser.py` | Derive from `Path(__file__).parent` (repo-relative, matching the other tests' `REPO_ROOT` pattern). |
| 3 | `ai_clip_studio/tests/test_studio_script_v1.py:30` | `EXAMPLE = "/home/hatch/workspace/video-16x9-v2/examples/hitler_ep01.studio.md"` | Derive from `Path(__file__)` / `REPO_ROOT`. |
| 4 | `~/workspace/video-16x9-v2.muse-github-snapshot-sync.json` | `"source_dir": "/home/hatch/workspace/video-16x9-v2"` (+ the filename itself) | Update `source_dir` to `.../agent`; rename the sync file to match (executor + next push procedure). 189 paths, HEAD `64dd2df`, last push 2026-11-12 13:27. No push without Mai's explicit instruction. |
| 5 | Server startup + push procedure (operational, not code) | `cd ~/workspace/video-16x9-v2 && nohup python3 -m ai_clip_studio.server --port 8788`; `github push-files --source-dir .../video-16x9-v2` | New cwd `~/workspace/agent`; restart :8788 from the new root after the move; update the push `--source-dir` + manifest build path. |
| 6 | DELETE-candidate scripts' `sys.path` inserts (moot if deleted) | `acceptance_loop/audit_animation_v6/framing_audit.py:20`, `test_chiec_vi_trong_mua/audio_cv.py:35`, others | No fix needed if §4 DELETEs are executed; if any are kept, update paths. |

### 7.2 DOC-ONLY (stale text; fix with the move, no breakage)

| Location | Reference |
|---|---|
| `ai_clip_studio/server.py:3-4` docstring | `Run: GEMINI_API_KEY=...` (stale + violates the connector KEY RULE in documentation) `from ~/workspace/video-16x9-v2/` — rewrite docstring: no env key, new cwd, helper-based Gemini. |
| `ai_clip_studio/affiliate/store.py:4` docstring | ``<video-16x9-v2>/jobs/affiliate/`` |
| `ai_clip_studio/affiliate/pipeline_run.py:37` docstring | `PYTHONPATH=~/workspace/video-16x9-v2` example |
| Test docstrings (~9 files: `test_ai_clip_studio`, `test_camera_planner`, `test_subtitles`, `test_character_art`, `test_qa_gates`, `test_renderer25d`, `test_shot_director`, `test_character_v3`, + others) | `from ~/workspace/video-16x9-v2/` run instructions |
| `docs/STUDIO_SCRIPT_V1_SPEC.md`, `ai_clip_studio/{BAO_CAO_RENDERER25D,FRONTEND_WIRING,README,STATUS}.md`, `PATCHES.md` | `video-16x9-v2` path mentions |
| `THIRD_PARTY_NOTICES.md` | References `../acceptance_loop/EXTERNAL_REPO_AUDIT_...md` (relative — safe if `acceptance_loop/` stays put) and `~/workspace/external/claude-animated-shorts/` (safe) |
| `smoke_test.py` docstring | Stale "exactly as the API does" claim (server uses `product_flow` now) — doc fix, unrelated to paths |
| Goal/workspace docs (`~/workspace/goals/.../GOAL.md`, `~/MEMORY.md`, daily notes) | Historical path mentions — executor greps; historical notes need no rewrite, only the live run-book bits |

### 7.3 Verified SAFE (no change needed)

- `upstream.py:33`, `run_generalization.py:53`, `gemini_client.py:44-46` (home-relative).
- Test FIXTURE paths to `video-upstream/fixtures/...` (4 files; upstream not moving).
- `server.py:512` jobs dir, `affiliate/store.py:68`, `map_renderer.py:61` (`__file__`-relative).
- `affiliate/providers.py` yt-dlp venv path (independent of repo root).
- Cron files: `grep -rln "video-16x9-v2|8788" cron.d/` returned nothing; the only daily cron is the feature tour. (Token-watch safety-push cron already disabled 2026-11-12 13:36.)
- `motioncanvas25d/*`: no absolute paths, no `video-16x9` strings.
- `youtube_16x9`: `sys.path` + bare imports are `__file__`-relative (`test_16x9.py:11`); pipeline modules are stdlib-only with no inter-imports.

## 8. Open questions (for ATLAS / Mai — R1 does not decide these)

- **Q1 — Legacy pipeline fate.** Keep `orchestrator.py` + `pipeline.py` as the documented secondary path (R1 recommendation), or retire them (requires: remove `__init__.py` re-exports, rewrite `smoke_test`/`run_generalization` onto `product_flow`, update `test_orchestrator`/`test_ai_clip_studio`, decide the `upstream.py` caller question)? Do not delete without this decision.
- **Q2 — `environment_art.py` deletion.** Confirm DELETE + atomic `test_animation_v5.py` pruning, or keep as a frozen reference module? R1 recommends DELETE (role fully superseded by `environment_v2`).
- **Q3 — `language_work/eiffel_vi_script.json`.** Move to `docs/`, or leave disposition to R4 (data lane)? R1 leans move-to-`docs/` (evidence preservation, 1 file).
- **Q4 — Package-doc placement.** Keep the 7 `.md` files inside `ai_clip_studio/` (R1 recommendation — zero link-rot risk, indexed from the new root README), or move them to `docs/` with link fixes? `FRONTEND_WIRING.md` needs R3 coordination either way.
- **Q5 — Adjacent frozen proof scripts (§5.7).** Executor/R4 to confirm DELETE-code/KEEP-evidence for `v1/`–`v4/`, `motion_test*`, `camera/scene_test`, `character_sheet*`, `test_c_diag`, and whether `camera_audit/` + `visual_recovery/` scripts stay as reproducibility evidence.
- **Q6 — Zeus job-dir backup `.py` (D7).** Executor decision only; R1 lists it and does not touch Zeus files.
- **Q7 — `jobs/` contents.** R4's lane. R1 notes only that the dir must exist at `agent/jobs/` (server/store create/resolve it relatively) and that the GitHub push manifest must keep excluding it.
- **Q8 — The 6 FLAG-FOR-MAI external-audit items** remain unanswered and are untouched by this plan (R2's lane for scene integration; no silent adoption of conflicting values — vertical 9:16, English-only, gliding camera, bean-head proportions — into the 16:9 Vietnamese fixed-camera-by-cut engine).

## 9. Verification checklist for the executor (after the move)

1. `diff -r` the moved tree against a manifest of §6 M1–M7 (no file lost, no extra file).
2. Full dotted suite + `unittest discover -s ai_clip_studio/tests` (no `-t` flag) + `youtube_16x9` 11/11 — expect 1492 + 11 minus/plus only the D1 pruning delta, 0 failures.
3. `python3 -c "import ai_clip_studio"` from `agent/` (exercises the eager `__init__.py` coupling).
4. Restart :8788 from `agent/`; live probe: validate + analyze + preflight 12/12 on the Ep1 v2 script.
5. `grep -rn "video-16x9-v2" agent/` returns only intentional historical mentions (list them in the merge report).
6. Confirm `video-upstream/` untouched (read-only), `custom.gemini/` untouched, no secrets in the tree, no push performed.
7. Deletions via recoverable trash (per parent directive), with the delete list from §4/§5.4/§5.6 recorded in the merge report.

---
*End of R1 report. No files were modified during this research except this report. All other findings are read-only observations with paths + evidence as cited.*
