# LINK-INPUT + PROVIDER-SEAMS — Report (AI Affiliate Studio, Shopee Edition)

Date: 2026-11-12. Worker: link-input + provider-seams (Stage 1, new
files only). Status: **all 4 deliverables complete, full affiliate
suite green (318/318)**. No existing file modified, no server
restart, no GitHub push, no Creative PASS, no real Douyin fetch
attempted, no Gemini key hunted or stored. Mirror default untouched;
no watermark/attribution removal path added.

## What was built (new files only)

All under `~/workspace/video-16x9-v2/`:

| File | Lines | Contents |
|---|---|---|
| `ai_clip_studio/affiliate/providers.py` | 940 | Provider seams + registry (Deliverable 1) |
| `ai_clip_studio/affiliate/link_input.py` | 487 | Link-paste HTML fragment + gated handler (Deliverable 2) |
| `ai_clip_studio/tests/test_affiliate_providers.py` | 365 | 25 seam/registry tests |
| `ai_clip_studio/tests/test_affiliate_link_input.py` | 368 | 25 link-input tests |
| `ai_clip_studio/frontend_patches/03-link-paste-input.patch` | 97 | Next.js patch 03 (Deliverable 4, stretch) |

Containment: zero existing files modified (verified by construction
— every edit in this session targeted only the new files above, plus
a scratch copy under `/tmp` for patch 03, since removed).
`video-upstream/` untouched (read-only; `git status` clean).
The slice worker's `affiliate/pipeline_run.py` appeared concurrently
and was not touched. The `:8788` server was not restarted.

## Deliverable 1 — Provider seams (`affiliate/providers.py`)

Four seams, each a `typing.Protocol` with a docstring stating the
contract (inputs, outputs, error behaviour), a thin adapter, a
registry entry, and a test-only fake:

- **Downloader** — `fetch(url, dest_dir) -> DownloadResult` or a
  structured `DownloadFailure` with reason codes `UNSUPPORTED_URL`,
  `COOKIES_REQUIRED`, `AUTH_REQUIRED`, `NETWORK_ERROR`, `NOT_FOUND`,
  `NOT_AVAILABLE`, `DOWNLOAD_FAILED`. Concrete impl `YtDlpDownloader`
  (subprocess, fixed command `yt-dlp --no-playlist --no-warnings -o
  <dest>/download.%(ext)s <url>`). Binary resolution: explicit path
  > `PATH` > `/home/hatch/workspace/.venvs/ytdlp/bin/yt-dlp` when
  present. A missing binary is an honest `NOT_AVAILABLE` status from
  `status()` and a `DownloadFailure(NOT_AVAILABLE)` from `fetch()` —
  never a crash. **No cookies/credentials support exists in the
  interface, by design** (proven by a test asserting the fake-binary
  argv contains no cookie/password flags). `YtDlpDownloader` also
  implements the `ingest_source` callable shape `__call__(url,
  target)`, and `as_ingest_downloader()` adapts any fetch-style
  provider to it (plain callables pass through unchanged).
  Stderr classification covers the two measured Douyin outcomes
  verbatim (`Unsupported URL`, `Fresh cookies ... are needed`).
- **OCREngine** — `DelegatingOCREngine` is a thin adapter over A's
  `video/ocr.py`: lazy `get_ocr_engine()` (never at import time, so
  no model downloads on construction) + direct delegation to
  `track_detections`. Zero OCR logic duplicated.
- **TTSProvider** — `VoiceTTSProvider` delegates to B's `voice.py`
  (`VOICE_PRESETS`, `preset_config`, `synthesize_script`,
  `preview_voice`), which owns the `tts_cli_provider` / VieNeu seam.
  Zero TTS logic duplicated.
- **GeminiClient** — `translate(segments, product, mode, style,
  visible_demonstration) -> TranslationRecord`. Default is
  `UnavailableGeminiClient`: no API call, no credential read,
  `needs_human_review=True`, zero translated/rewritten segments,
  originals preserved. `TranslationGeminiClient` delegates to
  `translation.translate_segments` for use once a key is wired; ALL
  key handling stays in `translation.py` (its existing `api_key`
  parameter / `GEMINI_API_KEY` read) — this module adds no key
  parameter, no env-var read, and no new secret path. When Mai
  stores the key via the connector flow, the connector doc wires
  the backend and Stage 2 swaps the registry default from
  `labelled_unavailable` to `translation_adapter`; no pipeline code
  changes.

Registry: `REGISTRY` / `get_provider(seam, name=None)` /
`register_provider` / `list_providers`. Defaults: `downloader` →
`yt-dlp`, `ocr` → `default`, `tts` → `voice`, `gemini` →
`labelled_unavailable`. Unknown seams/names raise `KeyError`
listing what is registered. Fakes: `FakeDownloader` (fixture copy),
`FailingDownloader` (one fixed reason), `FakeOCREngine`,
`FakeTTSProvider`, `FakeGeminiClient` — all test-only and labelled.

## Deliverable 2 — Link-paste input (`affiliate/link_input.py`)

- `render_link_paste_section()` returns the prominent HTML fragment
  (Vietnamese, same inline classes as `affiliate_ui.py`): large URL
  input (`#linkPasteUrl`, Douyin placeholder), authorization
  selector (all 4 values), commercial-rights checkbox, rights note,
  optional project name, **"Dán link và tải video"** button, status
  area, and the clearly secondary note *"Hoặc tải file lên..."*.
  The fragment's JS is self-contained (`linkPost`, same fetch/JSON
  shape as the page's `post()`): it creates a link-only project via
  the existing `POST /api/affiliate/projects` when no project exists
  yet, then calls the new endpoint. A `STAGE-2 INSERTION POINT`
  comment documents the exact anchor. No existing element id is
  reused or changed.
- `handle_link_submit(project_id, body, store_dir=None,
  downloader=None, store=None, downloader_name="") -> (status,
  payload)`, returning the same shapes `affiliate_api` uses
  (`{"error": ...}` / `{"error": ..., "reasons": [...]}` / success
  payload; 400/403/404/422/500/502/503 as appropriate). Ordering,
  enforced and tested: (1) URL validation (400); (2) project lookup
  (404, same message shape as `_project_or_404`); (3) AUTHORIZATION
  GATE FIRST via the existing `video/ingest.py`
  `validate_ingest_request` (403 `GATE_REFUSED`) — the downloader is
  not even resolved until the gate passes; (4) `ingest_source` with
  the injected downloader (fetch-style providers adapted via
  `as_ingest_downloader`, plain callables as-is); (5) on success the
  project's `SourceVideo` is built from the measured ingest record
  (checksum + ffprobe) and the `upload` stage is marked done, so the
  existing pipeline (slice worker's `pipeline_run.py` + A/B modules)
  consumes it exactly like an uploaded file. The downstream flow
  (translate → dub → export) is NOT rebuilt; the success payload
  carries a `handoff` note naming it.
- `handle_link_post(handler, project_id, body, ...)` is the thin
  `affiliate_api`-shaped wrapper (`handler._send(payload, status)`,
  returns `True`). `match_link_fetch_path(path)` owns the route
  regex so Stage 2 keeps it in one place.
- Endpoint: `POST /api/affiliate/projects/{id}/link-fetch`.

### Bug found by testing (fixed in my own new code)

`probe_source` records the container from the file suffix of the
file it probed — ingest probes the temp file `download.bin`, so the
record's probe container is `"bin"`, which fails schema validation
(AFF022) when the project is reloaded. `_source_video_from_record`
now takes the container from the STORED file's suffix (built by
`ingest.store_filename`, which maps to supported extensions), with
a regression test asserting `container == "mp4"` and a reload via
`store.get()`.

## Stage 2 mount (exact lines — NOT applied)

1. `affiliate/affiliate_api.py` — add the import with the other
   `from .` imports:

   ```python
   from .link_input import handle_link_post, match_link_fetch_path
   ```

   and add this route inside `handle_affiliate_post`, before the
   final `return False` (after the `/export` block):

   ```python
   match = match_link_fetch_path(path)
   if match is not None:
       return handle_link_post(handler, match, body)
   ```

2. `server.py` — NO new lines if the affiliate mount from
   `affiliate_api.py`'s docstring is already in place
   (`handle_affiliate_post` dispatch + `_send_html`); the link-fetch
   route rides on the same dispatch. If not mounted yet, add exactly
   the two dispatch lines documented there.

3. `affiliate/affiliate_ui.py` — NO edit to the file: Stage 2
   injects the fragment at request time in the `GET /affiliate`
   handler with one `str.replace` (count 1) on the stable anchor
   `<h2>1. Tạo dự án + tải video lên</h2>`, prepending
   `render_link_paste_section()`. (Same pattern as the documented
   mount in the `link_input.py` module docstring.)

4. Next.js: apply patch 03 after patch 02 (see Deliverable 4). No
   proxy-route change is needed — the catch-all proxy forwards
   `/api/affiliate/projects/{id}/link-fetch` to `:8788` verbatim.

## Test results

- New tests: **50/50 pass** (25 providers + 25 link-input, system
  python3, ~2s). Coverage includes: gate refuses UNKNOWN/unconfirmed
  with **0 downloader calls** (403 shape, incl. submitted-vs-stored
  authorization and missing authorization record);
  SELLER_AUTHORIZED + confirmed passes and calls the downloader
  (both ingest-callable and fetch-style fakes); URL validation
  rejects empty/non-http/credential-embedded URLs; every
  `DownloadFailure` reason maps to its honest status with no file
  claimed (`source_video: null`, `file_claimed: false`, project
  source untouched, `upload` stage failed); `YtDlpDownloader`
  reports `NOT_AVAILABLE` cleanly on a bogus binary path; HTML
  fragment contains input/selector/checkbox/button/secondary note;
  all four seams registered with usable fakes; default-downloader
  registry resolution (mocked `get_provider`, no network).
- Full affiliate suite after adding: **318/318 pass** (268 existing
  + 50 new), 157s. Zero regressions. (One pre-existing
  `ResourceWarning` about an unclosed file in A's tests; not from
  this work.)
- No test touches the network. The real Douyin video was NOT
  fetched (per task; already proven blocked — see below).

## Honest fetch-limitation behaviour

Failure mapping (downloader reason → user-facing status, HTTP 502
unless noted; every failure carries a plain Vietnamese explanation
+ the file-upload fallback, and never claims a file):

| Reason | Status | HTTP |
|---|---|---|
| `UNSUPPORTED_URL` | `FETCH_UNSUPPORTED` | 502 |
| `COOKIES_REQUIRED` / `AUTH_REQUIRED` | `FETCH_BLOCKED` | 502 |
| `NETWORK_ERROR` / `DOWNLOAD_FAILED` | `FETCH_FAILED` | 502 |
| `NOT_FOUND` | `FETCH_NOT_FOUND` | 502 |
| `NOT_AVAILABLE` | `DOWNLOADER_UNAVAILABLE` | 503 |
| Unreadable download (probe fails) | `FETCH_INVALID` | 422 |

Measured ground truth (2026-11-12,
`acceptance_loop/affiliate_integration/douyin_fetch_result.md`):
yt-dlp 2026.10.26 rejects the Douyin share URL (`Unsupported URL`)
and the canonical URL requires fresh cookies, which are forbidden.
This module reports both outcomes through the table above, never
retries with cookies/mirrors/credentials, and never fabricates a
success. Remaining routes: a live-browser fetch arranged by ATLAS,
or Mai supplying the video file directly (the upload fallback the
UI already offers).

## Deliverable 4 (stretch) — Next.js patch 03 — DONE

`ai_clip_studio/frontend_patches/03-link-paste-input.patch` (1 file,
62 insertions, 3 deletions): adds the prominent link-paste section
to `sites/ai-clip-studio/app/affiliate/page.tsx` (large link input,
shared authorization selector + rights checkbox + rights note,
"Dán link và tải video" button, honest-limitation + secondary-upload
notes), a `submitLinkFetch` handler following the page's existing
`run()`/`post()` patterns (creates the project first when needed,
then `POST /api/affiliate/projects/{id}/link-fetch` through the
existing catch-all proxy), and corrects the stale header comment
that said a source URL "is never fetched". Built against a scratch
copy of upstream `c4832c8` (upstream itself read-only, untouched).
Verified: `git apply --check` passes on a FRESH clone of `c4832c8`
with patch 02 applied first; the patched file passes an esbuild
TSX syntax check. Full `npm run build` still needs Mai's Windows
box (node_modules absent here), same caveat as patch 02.

## Seam / duplication notes (for the architecture-doc pass)

- Thin-adapter rule held: OCR tracking/classification, TTS
  synthesis, Gemini prompting/retry/fallback, and the ingest gate
  all remain owned by their Phase-1 modules; `providers.py` and
  `link_input.py` only orchestrate, adapt signatures, and map
  errors. The two deliberate near-duplications, both documented in
  code: (a) `validate_link_url` mirrors the URL-shape checks in
  `validate_ingest_request` because the handler needs 400-level
  input validation before the 403-level gate — ingest re-validates
  everything anyway; (b) `UnavailableGeminiClient` normalizes
  segment dicts into the same shape `translate_segments` uses
  (shape-only, 4 lines) so the unavailable path never depends on
  key state.
- `link_input` creates its own default `AffiliateStore()` at the
  default root (same root as `affiliate_api.STORE`) instead of
  importing `affiliate_api`, to avoid a circular import at Stage 2
  (the mount makes `affiliate_api` import `link_input`). Both store
  instances read/write the same JSON files; tests pass isolated
  stores. The architecture doc should note the two-instance
  arrangement (same pattern risk as the existing background workers,
  each with their own store handle via the module singleton).
- `FakeDownloader` cannot be resolved through the registry without
  a fixture path; its registry entry raises a clear error telling
  tests to construct it directly. This is intentional (a registry
  that silently invents fixture data would be worse).
- The `container: "bin"` probe quirk (see bug note above) is an
  upstream-A behaviour worth noting in the architecture doc:
  `ingest_source` probes the temp download file, so
  `record.probe["container"]` is not schema vocabulary. Any future
  consumer of ingest records must derive the container from the
  stored path, as `link_input` now does.
- The Gemini seam's swap procedure (registry default
  `labelled_unavailable` → `translation_adapter` once the connector
  doc wires the key) should be recorded in the architecture doc as
  the single change needed to enable real Gemini translation; no
  pipeline, UI, or handler code changes.
