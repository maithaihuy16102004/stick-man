# S9 + S8 Fix Report — Affiliate Studio

Date: 2026-11-12. Fix agent for the two defects found in the Stage 1 vertical
slice (`SLICE_REPORT.md` / `BAO_CAO_AFFILIATE_STUDIO.md`). Work tree:
`~/workspace/video-16x9-v2`. No GitHub push (per scope). The :8788 server was
not touched or restarted.

## Verdict

- **S9 (moving-text blur): FIXED and visually verified.** The sliding promo is
  blurred at every sampled instant, including mid-slide at full speed.
- **S8 (`smooth_fades` silence-floor edge case): FIXED.** The slice's B QA
  verdict is now PASS with the identical mix; a genuinely abrupt ending still
  FAILs (regression-tested).
- Regression: full affiliate suite **341/341 OK** (318 baseline + 23 new).

## S9 — what was wrong

At t=4.5s of the original slice export, `限时优` was legible: 1 fps OCR split
the fast slide into 3 fragment tracks, and `build_replacement_filters`
applied one static box per spec, so the text slid out of its blur box.

## S9 — what changed

Design (measured before coding): dense OCR at 8 fps (0.125 s) links the
~850 px/s promo into ONE track (consecutive-box IoU 0.38–0.64 during the
slide, 1.0 after settling; 4 fps would give IoU ~0.09 and still fragment).
A probe on ffmpeg 8.1.2 proved `crop` x/y expressions are evaluated per
frame. The fix therefore uses ONE split/crop/overlay triple per chunk whose
crop + overlay positions are per-frame ffmpeg expressions (piecewise-linear
interpolation of OCR sample centres), with fixed crop size = largest sample
box + 2×10 px pad. Static tracks keep the exact old single-box path
(byte-identical filter shape). The approval gate is unchanged: protected
classes are refused before any blur is built.

- `ai_clip_studio/affiliate/video/models.py` — new `TrackSample` dataclass
  (`time`, `bbox`, `to_dict`/`from_dict`); `TextRegion.track_samples`
  (default `[]`, appended last; `to_ocr_track_dict()` unchanged).
- `ai_clip_studio/affiliate/video/ocr.py` — `track_detections` records one
  `TrackSample` per detection that joined a track. No signature or
  matching-semantics change.
- `ai_clip_studio/affiliate/video/text_replace.py` — constants
  `TRACKED_BLUR_PAD_PX=10`, `TRACKED_BLUR_STATIC_PX=2`,
  `TRACKED_BLUR_MAX_SAMPLES_PER_CHUNK=32`; helpers `interpolate_box_at`,
  `track_displacement_px`, `tracked_blur_chunks` (chunks share boundary
  samples), `_pwl_expression`, `build_tracked_position_expressions`
  (endpoint holds + `clip()` frame clamps); `FilterGraph.blur_region_tracked`
  (one triple per chunk, enable window per chunk, last chunk extends to
  region `end`); the `LOCAL_BLUR` branch routes to the tracked path only
  when ≥2 samples AND centre displacement > 2 px.
- `ai_clip_studio/affiliate/pipeline_run.py` — OCR sampling 1 fps → 0.125 s
  (`OCR_SAMPLE_INTERVAL_SEC`), worker passes `sample_interval_sec` to
  `track_detections` (region `end_time` = last sample + interval), OCR
  timeout 600→1200 s, `regions_from_ocr_payload` restores `track_samples`
  (missing key → `[]`, backward compatible with old payloads).

## S8 — what changed

- `ai_clip_studio/affiliate/qa.py` — `SILENCE_FLOOR_DB = -90.0` (ffmpeg
  volumedetect reports pure digital silence at −91 dB) and `_fade_half_ok`:
  fade-in and fade-out are judged independently; a half is unmeasurable
  (passes with a note) when a window is missing OR both windows sit at/below
  the floor; measurable halves still require strict `<`. This also fixes the
  old all-or-nothing `None` handling (a silent head no longer hides an
  abrupt tail). Evidence dict keys unchanged.

## Tests

New file `ai_clip_studio/tests/test_affiliate_s8_s9.py` — **23 tests, all
pass**: sample recording + dict/payload round-trips (4), interpolation (3),
tracked expressions (5), chunking (2), tracked-blur filters incl. protected
WATERMARK refusal + approved-removal build (3), real-render tests (2: a
640×360 3 s video with text sliding 120 px/s — tracked blur covers the text
box at t=0.5/1.5/2.5 while the far corner is untouched; a static-box CONTROL
reproduces the original S9 defect), `smooth_fades` silence floor (4:
silent-tail PASS, abrupt-ending FAIL, all-silence PASS, proper fades PASS).

Full suite: `python3 -m unittest discover -s ai_clip_studio/tests -p
"test_affiliate*.py"` → **Ran 341 tests, OK** (112 s).

## Slice re-run proof (fixture)

Fresh job dir: `~/workspace/acceptance_loop/affiliate_integration/slice_job_s9fix/`
(the runner refuses to overwrite a differing immutable source copy).

- OCR: 72 samples (0–8.875 s @ 0.125 s), RapidOCR, 0 flicker dropped.
  **6 tracks** (was 8): promo is now ONE track `txt-004 '限时优惠'
  PROMOTIONAL_OVERLAY 3.0–6.0 s, 24 samples` (was 3 fragments). All other
  texts/classes/windows identical. Blur specs 3 (was 5); preserved:
  2 watermarks + 1 product label (unchanged).
- B QA verdict **PASS, 28/28 checks, 0 failed** (original: FAIL, 27/28, only
  `smooth_fades` failing — same 28-check set). `smooth_fades` detail:
  "fade-in -28.2 dB < -24.1 dB; fade-out unmeasurable (both windows at the
  silence floor: -91.0/-91.0 dB); no hard-cut evidence". The mix is
  unchanged (same TTS/timeline); only the check changed.
- Video QA: PENDING, 0 hard fails — unchanged vs the original slice
  (8 PASS / 3 PENDING: frozen_frames, sharpness, blockiness). Export gate
  allowed, schema issues 0.
- Export: 1080×1920, 30 fps, 9.000 s, H.264 + AAC, 416,877 bytes,
  SHA-256 `086155b5017835535c7418deeab803e578a2310bbb9a85cf5cf6e6ec903fe5c5`
  (size/SHA differ from the original export as expected — blur coverage
  changed). Translation/script/timeline unchanged (3 lines, human-review
  record; Gemini key absent at run time, same as the original slice).

### Frame evidence (viewed by the fix agent)

Fix job dir: `~/workspace/acceptance_loop/affiliate_integration/s9s8_fix/`

| Frame | What was seen |
|---|---|
| `slice_before_4.5.jpg` (original export) | Defect reproduced: `限时优` legible, only the 4th character blurred. |
| `slice_after_4.5.jpg` (fixed export) | Promo panel is a uniform red-pink blur; NO characters legible. Watermark + scene tag sharp. |
| `slice_after_3.5.jpg` | Mid-slide at full speed: promo at mid-frame, fully blurred, no characters legible. Vietnamese subtitle `Ưu đãi có thời hạn` renders correctly. |
| `slice_after_1.0.jpg` | Scene 1 static path unchanged: subtitle band blurred, Vietnamese subtitle with correct diacritics, watermark/product preserved. |
| `slice_after_7.5.jpg` | Scene 3: label `净含量：500ml` sharp and preserved, subtitle band blurred, watermark preserved. |

## New moving-text case (different speed/direction)

Script: `s9s8_fix/new_moving_text_case.py`. Text `新品上市` on a teal panel,
diagonal LEFT→RIGHT at 240 px/s + DOWN 20 px/s, continuous 0–3.5 s with NO
hold phase (fixture: right→left ~850 px/s, slide then hold), plus a static
subtitle and a static protected label. Real RapidOCR at 8 fps, real
`track_detections`, real `export_video` (TIKTOK_REELS).

- Result: ONE track `txt-001 PROMOTIONAL_OVERLAY 0.0–3.5 s, 28 samples`;
  label classified PRODUCT_LABEL and preserved; 2 blur specs; export
  1080×1920/30 fps/6.0 s (`moving_case_export.mp4`, SHA-256
  `514e29b089e7c231a7c21929b2c55ceeb39b2f9e3030eff73023faa181324b0a`).
- Frames viewed (`nc_after_0.8/1.8/3.0.jpg` vs `nc_before_*.jpg`): the blur
  smear follows the text left → centre → right; the text is unreadable at
  all three times; the label stays sharp; the static subtitle is blurred.

Observed classifier-rule interaction (pre-existing, OUT of scope, flagged
for the backlog): the first run of this case used a 6 s moving track, which
the existing rules classified PRODUCT_LABEL (mid-frame, long-lived — the
PROMOTIONAL_OVERLAY rule requires duration < 4.0 s), so the gate correctly
preserved it and no blur ran. The case was adjusted to 3.5 s to exercise the
tracked-blur path. Long-lived moving overlays that are not labels may need
a classifier-rule review before real Douyin runs with such content.

## Drive upload

Fixed slice export uploaded as a NEW file to 08_EXPORT
(`1B9ZDCqwmCyep6i4jGFFCmcgo8hN7hscg`), history untouched:

- Name: `affiliate_slice_tiktok_s9fix.mp4`
- **Drive ID: `1GJlglllVcPC4g7U163RdG5Oeg3FEFzho`**
- Verified via `drive files get`: size 416877 bytes (matches local), parent
  = 08_EXPORT, mimeType video/mp4.

## Limits

- Tracking still requires consecutive-box IoU ≥ 0.3, so the 0.125 s sampling
  density bounds the fastest trackable motion (~850 px/s proven at the
  fixture's box size; smaller/faster text may fragment — each fragment then
  gets its own tracked blur, which degrades gracefully rather than leaking
  legible text, but coverage between fragments is not guaranteed).
- Interpolation is linear between samples; strongly accelerating or curved
  motion is approximated by the 0.125 s segments (max deviation ~1 sample
  step).
- Expressions are chunked at 32 samples (chunks share boundary samples, so
  tracking stays continuous); very long tracks produce many filter triples.
- OCR cost ≈ 2.7 s/frame at 8 fps on this VM (~3 min for a 9 s clip);
  longer videos scale linearly.
- The −90 dB silence floor is a volumedetect convention; a mix whose tail
  sits just above the floor with no real fade still fails, as intended.
- Blur covers the OCR text box + 10 px pad, not the whole coloured panel;
  panel edges may remain visible (text itself is unreadable).
- Verification used synthetic fixtures only; the real Douyin video fetch
  failed upstream (no file obtained), so no real-video run was possible.
