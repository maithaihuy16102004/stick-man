# AI Affiliate Studio — Subagent A (CV & Video Editing) — Phase 1 Status

Date: 2026-11-12. Phase 1 = NEW FILES ONLY. Zero pre-existing files
modified (all edits were to files created by this agent in this
session; Subagent B's schema/package files, the pipeline server, and
the engine were not touched). No server restart, no Drive upload, no
GitHub push, no Douyin fetch. Awaiting ATLAS integration direction.

## Douyin test job — recorded standing facts (do not re-decide)

- Authorization: **SELLER_AUTHORIZED** (confirmed by Mai 2026-11-12
  09:34, "Người bán đã cho phép mình dùng"). Use this value for the
  test job at integration time. No download/processing/export was
  performed in Phase 1; the ingest gate refuses UNKNOWN/unconfirmed
  in code (see below).
- Default text handling (Mai 2026-11-12 09:37, "nhớ nhé"): **blur
  approved Chinese subtitle/promotional regions, then overlay
  Vietnamese subtitles on top.** Implemented as
  `DEFAULT_TEXT_HANDLING = "blur_and_subtitle"` + `SubtitleSlot`
  records (timing + region data for Subagent B's subtitle stage; no
  translated text carried). Product labels, branding, and creator
  attribution stay preserved unless the user authorized + explicitly
  approved their edit.

## Files created

Under `~/workspace/video-16x9-v2/ai_clip_studio/affiliate/video/`:

| Module | Contents |
|---|---|
| `__init__.py` | Docstring only, no eager imports |
| `models.py` | BBox, TextRegion, SourceInfo, AnalysisReport, MaskSpec, ReplacementSpec, SubtitleSlot, TransformOp, ExportProfileSpec + presets, QAReport, `export_gate_check`, schema-dict converters |
| `capabilities.py` | ffmpeg/ffprobe/filter/encoder probing, cv2 + OCR backend probes (no model downloads), font discovery |
| `probe.py` | ffprobe metadata, SHA-256, rotation, orientation/aspect |
| `analysis.py` | Scene cuts, silence, motion series, edge/text candidates, watermark persistence heuristic, Haar faces (cv2 only) |
| `ocr.py` | PaddleOCR adapter (2.x/3.x), RapidOCR adapter, stub engine, tracking + flicker audit, rule classifier, review queue, `approve_removal` gate |
| `text_replace.py` | SMART_OVERLAY / LOCAL_BLUR / CROP_AND_REFRAME / MANUAL_MASK / inpaint, filter-graph builder, mask previews, `replacement_subtitle_slots` |
| `transform.py` | 21 validated transforms, reframe math, reorder, stabilize pre-pass, flip-safety assessment |
| `export.py` | TIKTOK_REELS / FACEBOOK_REELS / HIGH_QUALITY_MASTER, single-pass encode, authorization gate first, measured ExportResult |
| `qa.py` | ffprobe + blackdetect + freezedetect + faststart + retention + sharpness/blockiness proxies; PASS/FAIL/PENDING, no invented scores |
| `ingest.py` | URL + authorization gate enforced in code BEFORE any network access; injectable downloader (none bundled — refuses without attempting download); immutable checksum-named store + manifest |

Tests: `ai_clip_studio/tests/test_affiliate_{probe,analysis,ocr,ingest,text_replace,transform,export,qa,slice}.py` (9 files).

Fixtures/proofs: `~/workspace/acceptance_loop/affiliate_fixtures/`
`generate_fixture.py`, `fixture.mp4` (1280x720, 30fps, 9.0s, 3 scenes,
burned-in Chinese subtitles + promo + label + watermark, tone/silence
audio), `fixture_manifest.json`, `preview_scene*.png`,
`proof_ocr_cv.py` + `proof_ocr_cv_result.json`,
`proof_blur_subtitle.py` + `proof_blur_subtitle_result.json` +
`proof_blur_subtitle_tiktok.mp4`, `proof_blur_frame.jpg`.

Venv (proof only, not a runtime dependency):
`~/workspace/.venvs/affiliate_cv` — opencv-python-headless 5.0.0,
rapidocr-onnxruntime 1.4.4, onnxruntime 1.31.1. Core modules run on
system python (stdlib + numpy + PIL + ffmpeg); cv2/OCR are optional
import-guarded backends.

## Test results — 121/121 pass (system python)

Full suite re-run green after all fixes (121 tests, ~92s). Note for
ATLAS: the "3 errors in A's tests" seen in B's mid-write sweep were
the boxblur chroma-radius failure (x2) and a test tmpdir-lifetime
bug — all fixed and re-verified; the suite is green.

Bugs found by testing on the real fixture and fixed:

1. Scene threshold 0.4 → 0.3: real cuts score 0.37–0.42, in-scene
   motion ≤ 0.03 (measured). 0.4 missed the 6.0s cut.
2. Per-scene motion excluded diffs straddling a cut (a cut diff had
   inflated the static scene before it from "low" to "medium").
3. boxblur chroma radius clamped per-plane (cr=20 rejected on a
   400x50 crop, limit < 12; power 2 keeps the blur effective).
4. freezedetect parsing: ffmpeg 8 logs three metadata lines, not one
   combined line; both formats now parsed.
5. Classifier rule order: promotional rule before label rule (a
   sliding promo fragment at the right edge misread as a label).

## Measured proof results

### Real OCR (RapidOCR, venv) — 8 tracks, 0 flicker dropped

| Time | Class | Text | Conf |
|---|---|---|---|
| 0–3s | SUBTITLE | 这款收纳盒非常实用 | 1.00 |
| 0–9s | WATERMARK | SYNTHETIC样品 | 1.00 |
| 0–9s | WATERMARK | SYNTHETICFIXTURE-SCENE2 (scene tag; review-flagged) | 0.98 |
| 3–4s / 4–5s / 5–6s | PROMOTIONAL_OVERLAY (x3 fragments) | 限时优惠 | 1.00 |
| 6–9s | PRODUCT_LABEL | 净含量：500ml | 1.00 |
| 6–9s | SUBTITLE | 质量很好，值得购买 | 1.00 |

Detection text + boxes exact at every sample. Known limit: the fast
sliding promo splits into 3 fragment tracks at 1fps (boxes don't
overlap between samples); all fragments are review-flagged and carry
identical text. Static/slow text (subtitles, watermark, label)
tracks as single tracks.

### Blur-and-subtitle proof (real OCR tracks → blur → export → QA)

- 5 LOCAL_BLUR specs (2 subtitles + 3 promo fragments), 5 subtitle
  slots, 0 skipped; 3 tracks preserved (2 watermark, 1 label).
- Export: **1080x1920, 30.0fps, H.264 + AAC 48kHz ~129kbps, 9.00s,
  385,428 bytes, CRF 18, faststart (moov@36 < mdat@11236), fps
  preserved, not upscaled**, encode 10.7s. Frame viewed: subtitle
  text blurred out, watermark + scene tag + product intact.
- QA: 8 PASS (valid_mp4, resolution, aspect 9:16, fps, audio_specs,
  black_frames, faststart, content_retention diffs 0.003–0.012),
  3 PENDING (frozen_frames 1 segment 3.00s — static fixture scenes;
  sharpness 214.18; blockiness 0.073 — proxies, no thresholds
  claimed). 0 FAIL.

### Analysis vs ground truth (fixture)

Scene cuts [0.0, 3.0, 6.0] exact (±0.2s); silence [3.0, 6.0] exact
(±0.3s); moving scene motion > static scenes; top-right watermark
candidate persistence ≥ 0.5; subtitle-band text candidates found.

## Gates (all enforced in code, tested)

- Export refuses UNKNOWN authorization or unconfirmed rights
  (`export_gate_check`, `ExportRefusedError`); ingest refuses before
  any downloader call (fake-downloader call count asserted 0).
- Protected-class removal requires `approve_removal` + ownership-risk
  acknowledgement; review-flagged regions require an approval note.
- Mirror (hflip) requires approval + purpose; flip-safety warnings
  are data (OCR/edge heuristic flags text frames).
- Every transform requires an editorial purpose; no evasion features;
  no watermark/attribution removal path exists without explicit
  approval records.

## Blockers / limits (honest)

- **PaddleOCR not installed** (paddlepaddle heavy; not attempted).
  The PaddleOCR adapter is written (2.x `.ocr()` + 3.x `.predict()`)
  but UNTESTED here. **RapidOCR is proven working** and is the
  recommended default on this VM; capability probing reports
  PaddleOCR as "not installed" and falls through to RapidOCR.
- **Haar face detection unavailable**: opencv-python-headless 5.0.0
  ships `cv2/data/` with NO cascade XML files. Status honestly
  reported as unavailable; zero faces fabricated. Remedy: supply
  `haarcascade_frontalface_default.xml` where `cv2_info()` looks.
- Hands detection: unavailable in Phase 1 (no hand model wired);
  status reported, not faked. Product visibility is a labelled edge
  heuristic proxy, not recognition (Gemini/B fills real description).
- No GPU: CPU-only encodes (9s 1080x1920 ≈ 11s). No NVENC/QSV here.
- BACKGROUND_RECONSTRUCTION (inpaint) requires cv2; works only in
  the venv, guarded by a 30s timeout + explicit Unsupported error
  otherwise. Not exercised in the proofs (blur is the default).
- Gemini key absent (B's scope); VieNeu absent (B's scope, tts CLI
  replacement). No impact on this agent's modules.

## Integration handoff (for ATLAS / Subagent B)

- `export_video(source, out, profile, authorization_type, confirmed,
  transforms=?, replacements=?)` — single-pass render; B's API
  currently returns 501 for export until this is wired.
- `replacement_subtitle_slots(specs, authorization_type, confirmed,
  allow_protected=False)` → `(slots, skipped_audit)`; slot dicts
  carry `slot_id/text_id/track_id/start_time/end_time/bbox/
  bbox_normalized/frame_size/classification/original_text/handling`.
  B's subtitle stage renders Vietnamese text into these slots.
- `ingest_source(request, store_dir, downloader=None, ...)` — ATLAS
  injects the real downloader at integration time (browser/yt-dlp
  for the Douyin share link; plain fetch already failed). Gate runs
  first; `SELLER_AUTHORIZED` + confirmed passes.
- `analyze_source(path)` → `AnalysisReport` (schema-shaped via
  `.to_video_analysis_dict()`); `get_ocr_engine()` → engine + status
  (preference: PaddleOCR → RapidOCR → none + fallback report);
  `track_detections(...)` → `TrackingResult` (schema-shaped tracks
  via `.to_ocr_track_dict()`); `qa_export(...)` → `QAReport`.
- All schema-dict converters were validated against B's
  `validate_project` in tests (SourceVideo, VideoAnalysis, OcrTrack,
  EditOperation shapes pass with zero issues).
