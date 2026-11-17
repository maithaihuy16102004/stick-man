# R3 — FRONTEND + PRODUCT SURFACE (consolidation research, read-only)

Date: 2026-11-12. Researcher: R3. Scope: the paste-script → video surface only.
Evidence is from files read and commands run on 2026-11-12; nothing was edited
outside this report. The upstream tree (`~/workspace/video-upstream/`, git HEAD
`c4832c8`) was never modified — patch checks ran with `git apply --check` and in
a `/tmp` scratch copy.

## 0. Executive summary

There are **two** product surfaces, and only one of them works today:

1. **The Next.js frontend** (`sites/ai-clip-studio/`, Mai runs it herself on
   Windows). UNPATCHED state: the preflight gate hardcodes Episode01 rules, so
   **every script except Episode01 fails preflight**; the legacy backend it
   proxies to (:8787) is DOWN on this VM, so Analyze/Render/Review all fail
   here. Four real patches in `ai_clip_studio/frontend_patches/` fix the gate
   and wire the unified pipeline — **verified 2026-11-12 to apply cleanly in
   sequence (01→02→03→04) against the pristine `c4832c8` tree** — but they have
   never run on a real machine (no `npm run build`, no browser test).
2. **The built-in :8788 UI** (`server.py` `UI_HTML`, zero-build, served at
   `GET /`). It implements the FULL standard flow — paste → V1 validate/review
   → configure (fixed 16:9 / 1920×1080 / vi-VN) → analyze → storyboard stills →
   preflight (gates the draft button) → TẠO DRAFT → poll → watch draft → QA →
   rerender loop → approve Master (confirm dialog). Verified live 2026-11-12:
   `/health` OK, `GET /` 200, `POST /api/production/validate` on the Ep1 script
   returns valid, 0 errors, 6 scenes / 17 shots / 9 lines / 0 narrator lines.

For "Mai only pastes scripts": the :8788 UI is the surface that works with
zero setup. The Next.js frontend is the polished surface, but it is one
unverified patch application away from working, and it needs node ≥22.13 +
two backends on her machine.

**Move safety headline:** moving the backend tree `video-16x9-v2/` →
`agent/` breaks **nothing in the frontend** (zero filesystem coupling; backend
URLs come only from env vars) and almost nothing in the backend (jobs dir and
affiliate store resolve relative to `__file__`). The breakage list (§4) is
short: one hardcoded `sys.path` in the paused affiliate CLI, stale docstrings,
the running :8788 process (must restart from the new path), and doc path
references. **Recommendation (§5): the frontend stays in the upstream layout
as a patch target — do NOT vendor a second copy into `agent/`.**

## 1. Surface map: paste script → video, end to end

### 1A. Next.js frontend, UNPATCHED (current upstream state)

| # | UI step (file) | Frontend call | Next.js route | Backend | Status |
|---|---|---|---|---|---|
| 1 | Paste script (textarea, `app/page.tsx`, default = hardcoded `CANONICAL_EPISODE_01`) | — (local state + SHA-256 in browser) | — | — | HARDCODED default script (Episode01, ~400 lines embedded). Paste works; the default is one story. |
| 2 | Preflight gate (`components/PreflightPanel.tsx`, auto-runs on every script change) | `POST /api/preflight` | `app/api/preflight/route.ts` — pure local computation, no backend call | — | **HARDCODED — BLOCKS ALL OTHER SCRIPTS.** Rules: exactly 8 scenes, exactly 4 characters, memes "ối dồi ôi" (sc.1) + "Gòi gòi" (sc.2) + "Among Us" (sc.5), no memes in scenes 3/4/6/7/8, scene 08 camera variety + serious, EVERY location must mention Munich (Vienna/1908/1910/1911 forbidden). `overall_passed=false` → Master button disabled + "MASTER RENDERING BỊ CHẶN TUYỆT ĐỐI". |
| 3 | Analyze & storyboard (`analyze()`, `app/page.tsx`) | `POST /api/plan` | `app/api/plan/route.ts` → tries `POST {RENDER_BACKEND_URL}/api/story-world` (:8787), falls back to a **local in-browser planner** on failure | `pipeline/studio_api.py` :8787 (DOWN on this VM) | **DEAD (backend) / DEGRADED (fallback).** Fallback planner is regex heuristics: hardcoded role→voice map (narrator/hitler/soldier/officer/doctor/dap/haru/aiko/ong_chu/ban_ca/trump), hardcoded SFX keyword rules (pháo/Somme/Ypres/Pasewalk/quán bia/huân chương), hardcoded shot rules, estimated durations (words/2.15). It is NOT the real pipeline plan, has no Gemini, no V1 parse, no storyboard stills. |
| 4 | Configure video (voice/energy/quality/multi-voice selects) | Sent as fields in plan/render bodies | — | — | WIRED to the legacy flow only. Voice list is a hardcoded VieNeu menu (27 entries); "Một người kể" narrator option exists in UI — **conflicts with the first-person prerequisite rule** (no external narrator). The :8788 flow ignores these selects except `language`/`aspect_ratio` (defaults vi-VN/16:9). |
| 5 | Review content (Gemini) (`reviewContentNow()`) | `POST /api/plan` (if no plan) then `POST /api/review-content` | `app/api/review-content/route.ts` → `POST :8787/api/review-content` | :8787 | **DEAD** (:8787 down). Panel also shows hardcoded fallback scores (`val ?? 95` per category) when the backend omits them — a fabricated-looking default. Section labels hardcode Munich 1914 / 6 hồi / 7 giọng. |
| 6 | Gemini key save (`saveGeminiKey()`) | `POST /api/gemini` | → `POST :8787/api/settings/gemini` | :8787 | **DEAD** (:8787 down). Also STALE: the UI text says the key is read from `GEMINI_API_KEY` in backend `.env` — this predates and contradicts the connector KEY RULE (key lives only in the registered connection; never env/files). The :8788 path needs no key UI. |
| 7 | Generate Draft — legacy 3-variant (`render()`) | `POST /api/render` + poll `GET /api/status?id=` | → `:8787/api/render`, `:8787/api/status` | :8787 | **DEAD** (:8787 down). Expects `{id, variants[], video}` shape from the legacy worker. |
| 8 | Choose winner → Master (`chooseWinner()`) | `POST /api/review` + poll status | → `:8787/api/review` | :8787 | **DEAD** (:8787 down). Gated in-browser by `script.includes("STUDIO SCRIPT V1") && script.includes("SCENE 08")` — a string check, not a real verdict. Sends `score: 100, approved: true` unconditionally. |
| 9 | Video playback (`/api/video` route, `<video>` tags) | `GET /api/video?id=&file=` | → `:8787/videos/{id}/{file}` | :8787 | **DEAD** (:8787 down). `next.config.ts` also rewrites `/videos/:path*` → :8787. The :8788 video endpoint (`/api/production/jobs/{id}/video`) is NOT referenced anywhere in the unpatched frontend. |
| 10 | OpenRouter settings (`app/api/openrouter/route.ts`) | (no UI caller found) | → `:8787/api/settings/openrouter` | :8787 | **DEAD** — no caller in `page.tsx`; orphan route. |

Net unpatched state: the ONLY parts that function without :8787 are the
textarea, the hardcoded preflight gate (which rejects non-Episode01 scripts),
and the degraded local fallback planner. Nothing reaches the real pipeline.

### 1B. Next.js frontend, PATCHED (all 4 patches applied — verified to apply, never run)

| # | Change (patch) | New link | Status |
|---|---|---|---|
| P1 | Generic preflight (01) | `app/api/preflight/route.ts` rewritten: generic checks for ANY script (scenes complete, ≥1 character/speaker, memes reported not required, no metadata leak into TTS, final scene has camera, location period/year consistency) + best-effort merge of `:8788 /api/production/preflight` (2 s timeout; unreachable = warning, never fabricated PASS) | WIRED-BY-DESIGN, UNVERIFIED at runtime. `PreflightPanel` gets generic labels + `onReport(passed)` callback. |
| P2 | Unified Pipeline draft (01) | New section in `page.tsx`: `POST /api/production/draft` → proxy → `:8788 /api/production/draft` (202 `{job_id}`); poll `GET /api/production/jobs/{id}` (proxy flattens Drive links); Approve Master button → `POST /api/production/approve-master` (backend 409s unless draft ready) | WIRED-BY-DESIGN, UNVERIFIED at runtime. Gaps: draft button is gated on V1-validation state (`v1Blocked`) but NOT on preflight (unlike the built-in UI); section label says "19 stage" but the flow is 16 stages (stale label). Legacy 3-variant flow untouched. |
| P3 | Master-winner gate (01) | `page.tsx` winner gate now uses real `preflightPassed` state instead of `script.includes("SCENE 08")` | WIRED-BY-DESIGN, UNVERIFIED. |
| P4 | V1 validate/review (04) | New `ScriptReviewPanel` + `POST /api/production/validate` proxy → `:8788 /api/production/validate` (422 + line-numbered errors pass through); V1-invalid scripts block the Unified draft button | WIRED-BY-DESIGN, UNVERIFIED at runtime. |
| P5 | Affiliate workspace (02 + 03) | New `/affiliate` page + catch-all `/api/affiliate/*` proxy → `:8788/api/affiliate/*`; 03 adds the Douyin link-paste input | **DEAD — backend not mounted.** `server.py` contains ZERO `affiliate` references; `affiliate/affiliate_api.py` is mount-ready but the two dispatch lines were never added (Stage 2 mount paused with Affiliate). The proxy would get 404 from :8788 today. Do not treat as working. |
| P6 | Retry upload (01) | `POST /api/production/retry-upload` proxy | WIRED (backend implements it now — the patch README's "501 not implemented" note is STALE; current `server.py` uploads via `GwsCliDriveClient` and verifies size). Unverified from the browser. |

Patch-chain verification (2026-11-12, `/tmp` scratch copy of the pristine
tree): `git apply --check` + apply, in order 01→02→03→04, all succeed; 7 new
files created (5 production routes, affiliate page, ScriptReviewPanel). No
`npm run build` / browser test has ever run — node_modules are not in the repo
and the VM has no node toolchain set up for this app.

### 1C. Built-in :8788 UI (works today, zero build)

| Step | UI element | Endpoint | Pipeline stage | Status |
|---|---|---|---|---|
| [1] Paste | textarea | — | snapshot on submit | WIRED (live) |
| V1 check | "Kiểm tra kịch bản V1" | `POST /api/production/validate` | parser + adapter review (characters/locations/props/scenes/shots/lines/cues, line-numbered errors, narrator check, snapshot hash) | WIRED (live, verified 2026-11-12: Ep1 valid, 0 errors) |
| [3] Configure | fixed selects | sent in draft body | config (16:9 / 1920×1080 / vi-VN only — no other options exist) | WIRED (by construction) |
| [2] Analyze | "Phân tích script" | `POST /api/production/analyze` → `GET /api/production/analyze/{id}/storyboard` | `resolve_plan` (real Gemini via connector helper, or labelled fallback) + storyboard stills | WIRED (live; preflight 12/12 re-run by ATLAS 2026-11-12) |
| [5] Preflight | "Kiểm tra Preflight" | `POST /api/production/preflight` | `run_preflight` on the REAL plan + generic plan checks (scenes/characters/shots/hook+twist); voice resolution raises instead of English fallback | WIRED (live; gates the draft button) |
| TẠO DRAFT | button (disabled until preflight passes + V1 valid) | `POST /api/production/draft` → 202 `{job_id}`; poll `GET /api/production/jobs/{id}` | `product_flow.run_product_job` (16 stages incl. coverage audit 13b), background thread | WIRED (live; Ep1 v2 job `req_c4f037b79499` ran through it) |
| [6] Watch draft | `<video>` + Drive link + QA verdict + artifacts list | `GET /api/production/jobs/{id}/video` (Range), `.../artifacts` | — | WIRED (live) |
| QA FAILED loop | "Sửa và render lại" | `POST /api/production/jobs/{id}/rerender` (409 unless QA_FAILED/FAILED) | new job, `loop_of` link | WIRED (code + endpoint; loop exercised only via API, not browser-observed) |
| Approve Master | "Duyệt — Render Master" (confirm dialog) | `POST /api/production/jobs/{id}/approve-master` (409 unless draft ready + MP4 exists) | `approve_master` in background thread | WIRED (code + endpoint; no Master has ever been approved — correct, none qualifies) |
| Retry upload | (no button in built-in UI) | `POST /api/production/jobs/{id}/retry-upload` | Drive re-upload + size verification | WIRED (endpoint only; reachable via the patched Next.js route) |

Also live: `GET /health` → `{"status":"ok","service":"ai_clip_studio","flow":"luong_chuan"}`.
No CORS headers anywhere in `server.py` — not needed: the built-in UI is
same-origin and the Next.js routes proxy server-side.

## 2. File classification

### 2A. Frontend tree (`video-upstream/sites/ai-clip-studio/`, 1.3 MB)

ESSENTIAL for the standard flow (unpatched baseline; patched versions in §1B):
- `app/page.tsx` (1154 lines) — the whole Story Studio UI. Contains the
  hardcoded `CANONICAL_EPISODE_01` default + the dead `sample` const (defined
  line 61, never referenced — dead). Voice/energy/quality selects, analyze,
  review, render, winner-pick, video playback. ESSENTIAL but needs patches
  01+04 to be universal.
- `app/layout.tsx` — shell + metadata. ESSENTIAL (note: description says
  "Shorts và TikTok" — stale vs the 16:9 YouTube positioning).
- `components/PreflightPanel.tsx` (350 lines) — the gate UI. ESSENTIAL but
  hardcoded until patch 01 (labels "/ 8 cảnh", "/ 4 nhân vật", "3/3 MP3",
  "Munich 1914"; calls the hardcoded route).
- `app/api/plan/route.ts` — ESSENTIAL as the analyze entry; degraded fallback
  planner inside is HARDCODED heuristics (see §1A row 3). After patching, the
  Unified flow bypasses it for draft creation but Analyze still uses it.
- `app/api/preflight/route.ts` — ESSENTIAL, HARDCODED (see §1A row 2).
- `app/api/render/route.ts`, `app/api/status/route.ts`, `app/api/video/route.ts`
  — legacy proxies to :8787. ESSENTIAL only for the legacy flow; DEAD while
  :8787 is down. The Unified flow does not use them.
- `app/api/review-content/route.ts`, `app/api/review/route.ts`,
  `app/api/gemini/route.ts` — legacy proxies to :8787. DEAD while :8787 is
  down; review-content panel has the `?? 95` fabricated-default issue.
- `package.json`, `tsconfig.json`, `next.config.ts`, `vite.config.ts`,
  `postcss.config.mjs`, `components.json`, `app/globals.css`,
  `public/favicon.svg`, `.gitignore`, `.npmrc` — scaffold/config. ESSENTIAL
  for build/run (vinext/Next 16, node ≥22.13). `next.config.ts` rewrites
  `/videos/*` → :8787 (legacy-only).
- `scripts/run-framework.mjs` + `scripts/*.mjs` + `scripts/vite/*` — the
  vinext runtime harness (`npm run dev` → vite on 5173, or 4173 via
  `start-studio.ps1`). ESSENTIAL for running the app as-is; do not delete
  without replacing the runner.
- `worker/index.ts`, `lib/connector-*.mts`, `lib/connector-context.ts`,
  `lib/connectors.ts`, `lib/connector-preview.d.ts` — vinext/Cloudflare
  connector scaffolding. NOT imported by any product page; required only by
  the vinext worker runtime. Classification: SCAFFOLD (keep with the harness,
  not product code).
- `start-studio.ps1` — Mai's one-command launcher. ESSENTIAL for her Windows
  run, but INCOMPLETE: starts only :8787 + frontend on 4173; does NOT start
  :8788. Path logic is relative (`..\..\pipeline\studio_api.py`), so it
  assumes the frontend lives at `<repo>/sites/ai-clip-studio/`.
- `README.md` — run docs. ESSENTIAL-ish; contains a stale `D:\Agent` example
  path and the `RENDER_BACKEND_URL` contract (still true).

DEAD / DEMO / UNUSED (evidence: zero imports from product code):
- `components/ui/*` (~60 shadcn files) — ZERO imports from `app/` or
  `components/*.tsx`. The product pages use raw Tailwind classes + lucide.
  Dead weight; harmless (never bundled) but not needed.
- `components/connector-error.tsx` — no imports found from product code.
- `db/index.ts`, `db/schema.ts` (intentionally empty), `drizzle.config.ts`,
  `drizzle/meta/_journal.json`, `examples/d1/*` — D1 database scaffold, unused
  (schema file says so explicitly).
- `app/chatgpt-auth.ts` — ChatGPT-auth scaffold; no product usage.
- `app/api/openrouter/route.ts` — orphan proxy, no UI caller.
- `cloudflare-env.d.ts`, `.openai/hosting.json`, `.studio-processes.json`
  (runtime state file, rewritten by the launcher) — scaffold/state.
- `app/page.tsx` `sample` const — dead (see above).
- `app/page.tsx` initial `jobId` state `"52d57a1cf6"` — stale hardcoded job id;
  cleared on render. Harmless but sloppy; the patched flow uses `prodJobId`.

HARDCODED per-story (must change for universality — patches 01+04 address the
blocking ones):
- `CANONICAL_EPISODE_01` default script + Episode01 preflight rules + meme
  names + Munich 1914 fidelity + `SCENE 08` string gate + review-panel labels
  + fallback planner role/voice/SFX tables (see §1A).

### 2B. Patches (`ai_clip_studio/frontend_patches/`)

- `01-universal-preflight-and-production-api.patch` (48 KB) — ESSENTIAL.
  Touches 7 files (preflight route, PreflightPanel, page.tsx + 4 new
  production proxy routes). Verified applicable + syntax-checked 2026-11-11;
  re-verified applicable in sequence 2026-11-12.
- `04-studio-script-v1-validate-review.patch` (29 KB) — ESSENTIAL for the
  standard flow (paste → validate → review step). Touches 3 files (validate
  proxy, page.tsx, new ScriptReviewPanel). Verified applicable in sequence.
- `02-affiliate-studio-workspace.patch` (20 KB) + `03-link-paste-input.patch`
  (5 KB) — PAUSED module. Verified applicable in sequence, but the backend
  mount is missing (§1B row P5), so applying them alone produces a dead UI.
  Keep, do not apply until Affiliate resumes AND the mount lands.
- `README.md` (3.5 KB) — ESSENTIAL apply/run doc. Two stale bits: retry-upload
  "501" note (backend implements it now) and the `D:\Agent` + `c4832c8`
  anchoring (still true for Mai's checkout; re-verify after the consolidation
  if the repo layout changes).

### 2C. Backend surface files (`ai_clip_studio/`)

- `server.py` (958 lines) — ESSENTIAL. The whole :8788 API + built-in UI.
  Stale docstring: run line cites `~/workspace/video-16x9-v2/` and
  `GEMINI_API_KEY=...` (predates the connector KEY RULE — the server must NOT
  be run with a key env var; the Gemini helper uses the registered
  connection). No affiliate routes (see §1B P5). `_jobs_root()` resolves
  relative to `__file__` (move-safe). `--jobs-dir` override exists.
- `preflight.py`, `product_flow.py`, `production_request.py`,
  `studio_script_v1.py`, `studio_script_v1_adapter.py`, `gemini_planner.py`,
  `timeline.py`, `language_gate.py`, `tts_cli_provider.py`, `qa_gates.py`,
  `drive_uploader.py`, `product_renderer.py` — ESSENTIAL pipeline behind the
  API (owned by R1's inventory; listed here only as the API's backing).
- `affiliate/affiliate_api.py` — mount-ready, UNMOUNTED. ESSENTIAL only when
  Affiliate resumes.
- `FRONTEND_WIRING.md` — ESSENTIAL, accurate mapping doc (verified against
  current files 2026-11-12; line numbers in its table match the unpatched
  tree). One stale claim: "port 9000 in vite.config.ts at repo root is Motion
  Canvas" — unverified here, out of scope.
- `STATUS.md`, `AUDIT.md`, `MASTER_PROMPT.md` — status docs. `MASTER_PROMPT.md`
  still says "Frontend: http://127.0.0.1:5173" (the vinext dev default;
  true only for `npm run dev` without the launcher, which uses 4173). Minor
  doc drift; not a runtime break.

### 2D. Legacy backend (`video-upstream/pipeline/studio_api.py`, :8787)

- ESSENTIAL only for the legacy 3-variant flow + review/gemini/settings
  endpoints. DOWN on this VM (no process; `/health` unreachable). The
  standard flow does not need it. Keep as reference; do not delete (it is
  upstream code and the frontend's default `RENDER_BACKEND_URL` target).

## 3. What the standard flow needs (per-step backend truth)

| Standard-flow step | Real backend | Frontend state |
|---|---|---|
| [1] Paste script | snapshot + SHA-256 (browser + server agree; validate returns `snapshot_hash`) | Both UIs: WIRED |
| [2] Analyse script | `POST /api/production/analyze` (real Gemini, labelled planner) | Built-in UI: WIRED. Next.js: uses legacy `/api/plan` (fallback heuristics) unless patched flow is used; patched flow has NO analyze button in the Unified section (it goes straight to draft) — the analyze/storyboard step in the Next.js UI still runs through the legacy route. GAP: patched Next.js never shows the real plan/storyboard before draft. |
| [3] Configure video | draft body `{language, aspect_ratio}` (defaults vi-VN/16:9) | Built-in UI: fixed selects. Next.js: selects feed the legacy flow; Unified draft sends only script (+analysis_id/v1 state) — config selects are ignored by the Unified path. Minor gap, defaults are correct. |
| [4] Storyboard preview | `GET /api/production/analyze/{id}/storyboard` (real stills) | Built-in UI: WIRED. Next.js: storyboard panel shows the legacy plan's text scenes, NOT real stills. GAP (same as [2]). |
| [5] Preflight validation | `POST /api/production/preflight` (real plan) | Built-in UI: WIRED + gates draft. Next.js patched: generic local gate + best-effort backend merge; gates the Master-winner button but NOT the Unified draft button. PARTIAL. |
| NHẤN TẠO DRAFT | `POST /api/production/draft` (202, background thread; V1-invalid refused synchronously with 422) | Built-in UI: WIRED + gated. Next.js patched: WIRED, gated only on V1 validity. |
| Pipeline → [6] view draft | `GET /api/production/jobs/{id}`, `.../video`, `.../artifacts` | Built-in UI: WIRED. Next.js patched: WIRED via proxies (Drive link shown; in-browser `<video>` for the Unified draft is NOT wired — only the Drive link; the legacy variants grid has the video players). PARTIAL. |
| QA FAILED → fix loop | `POST .../rerender` | Built-in UI: WIRED (button). Next.js: NO rerender control in either flow. GAP. |
| QA PASSED → approve → Master | `POST .../approve-master` (409 unless ready; background Master render) | Built-in UI: WIRED (confirm dialog). Next.js patched: WIRED (button in Unified section). Legacy winner-pick is a different, :8787-bound path. |

## 4. Move-breakage list: `video-16x9-v2/` → `agent/`

Checked: server startup, API URLs, patch paths, asset paths, CORS/ports, docs,
and every `__file__`/path computation on the surface. Result: **no frontend
breakage; 1 real backend break (paused module); the rest is docs/process.**

| # | Item | Breaks? | Evidence / fix |
|---|---|---|---|
| B1 | `:8788` server startup (`python -m ai_clip_studio.server`) | NO (path-agnostic) | Run from the new root; module import is package-relative. `_jobs_root()` = `Path(__file__).parent.parent / "jobs"` — jobs move with the tree automatically. |
| B2 | Running :8788 process (PID 26161, started from `video-16x9-v2`) | PROCESS, not code | It keeps serving OLD code from the old path after a move. MUST restart from `agent/` after the move; verify `/health` + validate before declaring the move done. Job records survive restart (`_job_or_404` reloads `jobs/<id>/job.json`); in-memory `ANALYSES`/storyboard state does NOT (re-analyze fixes). |
| B3 | Frontend → backend URLs | NO | All proxy routes use `RENDER_BACKEND_URL` (default :8787) / `PRODUCTION_BACKEND_URL` (default :8788) env vars. Zero filesystem coupling. No URL contains a folder path. |
| B4 | Patch application paths | NO | All 4 patches touch ONLY `sites/ai-clip-studio/**` paths (repo-root-relative). The backend folder rename cannot break them, as long as the repo-root layout (`sites/` at root) is preserved on Mai's machine. The patches README apply command references `ai_clip_studio/frontend_patches/` — valid wherever the repo root is. |
| B5 | `affiliate/pipeline_run.py:159` | **YES — real break** | `sys.path.insert(0, str(Path.home() / "workspace" / "video-16x9-v2"))` — hardcoded old tree. Breaks the affiliate standalone CLI after the move. Fix: derive from `__file__`. Paused module; fix when Affiliate resumes (or as part of the move). |
| B6 | `affiliate/store.py` jobs path | NO | `Path(__file__).parent.parent.parent / "jobs" / "affiliate"` — relative, move-safe. (Docstring mentions `<video-16x9-v2>` — cosmetic.) |
| B7 | `affiliate/providers.py` yt-dlp path | NO (already VM-specific) | `/home/hatch/workspace/.venvs/ytdlp/bin/yt-dlp` — hardcoded VM venv; already broken on Windows. Not move-caused; provider-seam issue for R4. |
| B8 | CORS / ports | NO | No CORS headers exist (proxy + same-origin architecture). Ports 8787/8788/4173/5173 are process-level, unaffected by folder names. |
| B9 | `start-studio.ps1` | NO (if layout preserved) | Relative `..\..\pipeline\studio_api.py` — works iff the frontend stays at `<root>/sites/ai-clip-studio/`. BREAKS if the frontend is vendored at a different depth inside `agent/`. Does not start :8788 (pre-existing gap, not a break). |
| B10 | Docstrings/docs naming the old path | COSMETIC | `server.py` docstring (`~/workspace/video-16x9-v2/`, `GEMINI_API_KEY=...` — also KEY-RULE-stale), `FRONTEND_WIRING.md`, `STATUS.md`, `frontend_patches/README.md`, `affiliate/*` docstrings. Update strings as part of the move; the `GEMINI_API_KEY` docstring line should be removed regardless. |
| B11 | GitHub push sync record | PROCESS | `video-16x9-v2.muse-github-snapshot-sync.json` + the push `--source-dir` must point at `agent/` after the move. (R1's scope; flagged here because the frontend patches ship via the same push.) |
| B12 | Asset paths (meme mp3s, fonts, data files) | NO (surface scope) | No frontend file references a meme/data path on disk; the preflight route's `localAssets` list is hardcoded metadata (`exists: true` — asserted, not checked; the patched route keeps the same shape generically). Backend asset resolution is R1/R4 scope. |
| B13 | `jobs/` contents (2.1 GB of frames + job records) | NO (moves with tree) | `_jobs_root()` follows the tree. If R1's plan EXCLUDES `jobs/` from the move, old job URLs (`/api/production/jobs/{id}/video`) 404 after restart — keep `jobs/` or accept the loss deliberately. |

## 5. Frontend placement recommendation

**RECOMMENDATION: Option (a) — the frontend stays in the upstream repo layout
(`sites/ai-clip-studio/`) as a patch target. Do NOT vendor a working copy
into `agent/`.**

Reasons:

1. **Mai already owns the frontend's home.** She runs it herself from her
   `D:\Agent` checkout of repo `video`, where `sites/ai-clip-studio/` already
   exists at exactly the path the patches target. A vendored copy in `agent/`
   would create TWO frontends with no mechanism to keep them in sync — the
   exact duplication the consolidation is meant to eliminate.
2. **The patch mechanism is the control point.** The patches exist because
   upstream code is not edited without review and because Mai applies them
   herself. Vendoring pre-applied code bypasses that control, and ships the
   paused Affiliate UI (patches 02/03) into a tree whose backend mount does
   not exist — a dead UI that looks live.
3. **Zero coupling means zero benefit from vendoring.** The frontend reaches
   the backend only through env-var URLs (§4 B3). Moving it next to the
   backend buys nothing at runtime and costs the drift risk in (1).
4. **The patches are verified.** All four apply cleanly in sequence against
   the pristine tree (verified 2026-11-12). The remaining risk is runtime
   verification on Windows (build + browser), which vendoring would not
   reduce — it would only move the unverified code.
5. **The fallback surface already lives in the backend tree.** The :8788
   built-in UI (§1C) is the always-working, zero-setup surface and moves with
   `agent/` automatically. If the Next.js app is ever down, Mai can still
   paste scripts and get videos from `:8788/` alone.

Trade-offs of (a), stated honestly:
- Mai must run `git apply` (4 patches, documented, verified) once on Windows,
  plus `npm install` (node ≥22.13) and two backends (:8787 legacy + :8788).
  That is manual work for a user who "only pastes scripts" — mitigate with a
  single Windows setup script (see below), not by vendoring.
- If the repo layout ever changes (e.g. `sites/` moves), the patches'
  repo-root-relative paths must be regenerated. The consolidation must
  therefore PRESERVE `sites/ai-clip-studio/` at repo root (constraint for R1).
- `start-studio.ps1` must be extended (or a second script added) to start
  :8788 alongside :8787; today it only starts the legacy backend.

What option (b) would require to be safe (NOT recommended): vendor the
PATCHED tree as the single copy, delete the patch files, delete/ignore the
upstream copy, rewrite `start-studio.ps1` paths, and accept shipping the
paused Affiliate UI + unverified-on-Windows code as canonical. The drift and
control costs outweigh the single-tree tidiness.

**Companion actions for the merge (single writer, after R1–R4):**
- Keep `ai_clip_studio/frontend_patches/` + README in `agent/`; update the
  stale retry-upload note and any `video-16x9-v2` path strings.
- Add a Windows setup script (or extend `start-studio.ps1` via a NEW patch
  file, `05-...`, kept unapplied like the others) that starts :8788 and
  prints the :8788 built-in UI URL as the fallback.
- Preserve `sites/ai-clip-studio/` at repo root in the unified layout.
- Do NOT apply patches 02/03 (Affiliate paused) and do NOT mount the affiliate
  API until Mai resumes Affiliate.

## 6. "Mai only pastes scripts" — post-consolidation verification checklist

Minimal set that must keep working. Verify in this order; each check names
its command or UI state. (Read-only checks were run live 2026-11-12 where
marked ✓; the rest are the post-move acceptance procedure.)

**Backend :8788 (the surface that must never regress):**
- [ ] `GET /health` → 200 `{"status":"ok",...}` ✓ (live 2026-11-12)
- [ ] `GET /` → 200, page shows steps [1]–[6] in Vietnamese ✓ (live)
- [ ] `POST /api/production/validate` with `examples/hitler_ep01_munich_1914.studio.md`
      → 200, `valid: true`, 0 errors, summary 4 chars / 6 locations / 4 props /
      6 scenes / 17 shots / 9 lines / 0 narrator lines ✓ (live 2026-11-12)
- [ ] `POST /api/production/validate` with an invalid V1 script → 422 with
      line-numbered errors (no job created, no state change)
- [ ] `POST /api/production/preflight` (same script) → 12/12 checks pass
      (ATLAS re-ran live 2026-11-12; re-run after the move from the new path)
- [ ] `POST /api/production/analyze` → 200 with `planner` label + package;
      `GET /api/production/analyze/{id}/storyboard` → stills with URLs
- [ ] `POST /api/production/draft` → 202 `{job_id}`; `GET
      /api/production/jobs/{id}` shows stage progress; `.../video` streams the
      MP4; `.../artifacts` lists files (submit a job ONLY as a deliberate
      post-move smoke test, not as a routine check)
- [ ] `POST /api/production/jobs/{id}/approve-master` on a non-ready job →
      409 (gate holds); never auto-approves
- [ ] Server started from the NEW path: `ps` shows cwd/`__file__` under
      `agent/`; `jobs/` resolves under `agent/jobs/` (create no jobs to test
      this — check the startup log + `_jobs_root` behavior via an existing
      job id: `GET /api/production/jobs/req_c4f037b79499` → 200 from disk
      reload, if `jobs/` moved with the tree)

**Built-in UI (browser, no build):**
- [ ] Paste Ep1 script → "Kiểm tra kịch bản V1" shows the review (characters,
      locations, props, scenes, narrator check 0) and snapshot hash
- [ ] "Phân tích script" → plan summary + storyboard stills appear
- [ ] "Kiểm tra Preflight" → passed; TẠO DRAFT button enables
- [ ] Edit the script → stale warning appears; draft button re-gates
- [ ] TẠO DRAFT → job polls to completion; video plays; QA verdict shown;
      rerender button enabled only on QA_FAILED/FAILED; Master button asks
      for confirmation

**Next.js frontend (after Mai applies patches on Windows — NOT verifiable
from this VM):**
- [ ] `git apply --check` 01→02→03→04 in order: clean (verified on VM
      2026-11-12; re-verify on her checkout before applying)
- [ ] `npm run build` succeeds (never run anywhere — first-run risk)
- [ ] Paste a NON-Episode01 script (e.g. Zeus) → preflight does NOT demand
      8 scenes / 4 characters / Munich; generic checks render
- [ ] "Tạo Draft qua Unified Pipeline" → job id, polling, Drive link appears
- [ ] Master-winner button gated on the real preflight verdict, not on
      `SCENE 08` substring
- [ ] Legacy Analyze/Render still work ONLY if :8787 is running (expected:
      they fail clearly with 503 when it is not — no silent fallback claims)
- [ ] Affiliate page (`/affiliate`) is NOT expected to work until the backend
      mount lands + Affiliate resumes — verify it fails LOUDLY (proxy 503/404
      message), not silently

**Negative checks (must stay true):**
- [ ] No English voice fallback anywhere in the flow; `vi-VN` is the only
      language offered by the built-in UI
- [ ] No Master without the human approve click (409 gate + confirm dialog)
- [ ] No `GEMINI_API_KEY` env var needed to run the server (connector helper)
- [ ] No video is AI-generated (all rendering is code: product renderer /
      Motion Canvas spec — unchanged by the move)

## 7. Open questions (for ATLAS / Mai — R3 does not decide these)

1. **Which surface is canonical for Mai day-to-day?** The :8788 built-in UI
   works today with zero setup; the Next.js app is prettier but needs patches
   + node + two backends. If Mai prefers the Next.js app, the Windows
   patch-apply + build + browser smoke test is the critical path — it has
   never happened.
2. **Does Mai still want the legacy :8787 flow at all?** The unpatched
   frontend's Analyze/Render/Review all depend on it, and it is down on this
   VM. If the answer is no, the legacy proxies + `start-studio.ps1`'s :8787
   half + the 3-variant UI can be retired in a follow-up (a deletion decision
   for Mai, not for this research).
3. **Should the patched Next.js Unified section show the real plan +
   storyboard before draft (steps [2]/[4])?** Today it jumps from paste to
   draft; the analyze/storyboard calls exist only in the built-in UI and the
   legacy route. Closing this gap is new frontend work (post-consolidation).
4. **Affiliate mount timing.** The `/api/affiliate/*` proxy + page are dead
   until the two dispatch lines land in `server.py`. That is Stage 2 mount
   work, gated on Mai resuming Affiliate — not a consolidation task.
5. **First-person rule vs the "Một người kể" UI option.** The unpatched voice
   select offers a single-narrator mode, contradicting the prerequisite rule.
   The patched flow ignores it; the option should be removed or relabelled in
   a follow-up patch (Mai's call).
6. **The `?? 95` review-score default and the `score: 100, approved: true`
   winner payload** in the legacy flow are honest-reporting defects. They die
   with the legacy flow if Q2 is "no"; otherwise they need a fix patch.

## Appendix — evidence index

- Frontend tree: `~/workspace/video-upstream/sites/ai-clip-studio/` (git
  `c4832c8`, pristine; `git status` clean after all checks).
- Patch chain: `/tmp/patchcheck/` scratch copy (ephemeral; 01→02→03→04 all
  `CHECK-OK` + applied, 2026-11-12).
- Server: `~/workspace/video-16x9-v2/ai_clip_studio/server.py` (958 lines);
  live process PID 26161, started from `video-16x9-v2`, port 8788.
- Live checks 2026-11-12: `/health`, `GET /`, `POST /api/production/validate`
  (Ep1, valid, 0 errors); :8787 unreachable.
- Docs read: `FRONTEND_WIRING.md`, `STATUS.md`, `AUDIT.md` (excerpts),
  `frontend_patches/README.md`, frontend `README.md`, `start-studio.ps1`,
  `scripts/run-framework.mjs`, `next.config.ts`, `vite.config.ts` (head).
