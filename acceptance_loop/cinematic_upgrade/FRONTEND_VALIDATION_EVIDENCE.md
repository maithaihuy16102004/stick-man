# FRONTEND VALIDATION EVIDENCE — Sprint §21 (2026-11-13)

## API flow — verified live against server :8788 (PID 1855, restarted after VM restart)

Script: Ep1 v2 (`hitler_ep01_munich_1914.studio.md`, hash `709ef2f0…`), posted as the frontend would:

| Step | Endpoint | Result |
|---|---|---|
| Paste + validate | POST /api/production/validate | 200, `valid: true`, 0 errors, 0 warnings, snapshot hash matches |
| Analyse | POST /api/production/analyze | 200, `analysis_id: analysis-3600edd899`, planner v1 |
| Preflight | POST /api/production/preflight | 200, `passed: true` (script_hash + language + all checks) |
| Generate draft | POST /api/production/draft | 202, job req_2d272798ce5e (24 stages, CREATIVE_REVIEW_REQUIRED) |
| Job progress | GET /api/production/jobs/{id} | polled to terminal status; 24 stage records |
| Storyboard preview | job storyboard/ stills | render_storyboard_stills from the frozen plan (post-fix) |
| QA results + Drive artifacts | job.json / QA_REPORT.md / drive record | TECHNICAL_PASS 10/10, §19 PASSED, Drive file 1dLSEzLcah5DdxSrY7c3mbcG5DDIOCuGo |

## Frontend patches — apply cleanly in sequence (scratch copy, upstream untouched)

Scratch dir: `acceptance_loop/frontend_patch_check/` (9 files copied from the read-only clone; 6 are new files created by the patches).

- `git apply --check` patch 01 (universal preflight + production API): OK; applied.
- `git apply --check` patch 04 (STUDIO SCRIPT V1 validate/review): OK; applied.
- Upstream clone `~/workspace/video-upstream/` verified clean (`git status` empty) after the check.
- Patches 02/03 are paused-Affiliate and out of §21 scope by design.

## Honest limitation (unchanged)

The Next.js UI itself has NOT run in this environment (no `npm run dev` / build verification here). The API contract it calls is verified end-to-end above; running the UI remains a task for Mai's Windows machine with the documented setup (Gemini via connector pattern, `pip install pydantic vieneu`, backends 8787 + 8788, apply patches 01+04). Do not claim frontend readiness beyond this evidence.
