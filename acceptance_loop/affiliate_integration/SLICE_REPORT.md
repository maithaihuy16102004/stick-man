# AI Affiliate Studio — Vertical Slice Report (Synthetic Fixture)

Date: 2026-11-12. Worker: vertical-slice agent (direct module calls, no server).
Glue: `ai_clip_studio/affiliate/pipeline_run.py` (new file, orchestration only).
Job dir: `~/workspace/acceptance_loop/affiliate_integration/slice_job/`
(full step inputs/outputs in `job_manifest.json` there).

## Verdict

**Slice: SUCCESS — all 12 steps executed end-to-end, export verified by
ffprobe.** A + B modules work together through direct calls: ingest →
analysis → OCR → ASR → translation → script → voice → timeline/mix →
blur + subtitles → export → QA → marketing.

**QA: NOT a pass.** Two findings must stay attached to this slice:

1. **B-side QA verdict FAIL — 1 of 26 checks failed: `smooth_fades`.**
   Root cause is a QA-check edge case, not an audio defect (see Step 11):
   both fade-out comparison windows sit at the digital-silence floor
   (−91.0 dB) because narration ends at 6.76 s on a 9.00 s timeline, so
   the strict `<` comparison fails on equal silence. The mix itself has
   real fades applied and the fade-in half of the check passed.
   The check should treat equal-silence tail windows as unmeasurable /
   PENDING. No QA code was modified (Stage 1, new files only).
2. **Visual defect (found by viewing real frames, not by QA): at t=4.5 s
   the sliding promo text is PARTIALLY READABLE** ("限时优" visible, 4th
   character blurred). The 1 fps OCR tracking splits the fast slide into
   static 1-second boxes, and mid-segment the promo slides out of its
   box. Static subtitles blur fully; moving text does not. This is a
   real gap for the Douyin job: denser OCR sampling and/or tracked
   (moving) blur boxes are needed, plus a QA check that re-OCRs the
   export to confirm the original text is unreadable. See "Visual
   verification" below.

**Creative QA: REVIEW_REQUIRED. Pronunciation ear-check: PENDING.**
No Creative PASS is claimed. No Master. Mirror OFF. No watermark /
attribution removal. No product facts, prices, claims, testimonials,
or links were invented — product info and affiliate link are MISSING
(awaiting Mai).

## Export (verified with ffprobe)

| Field | Measured |
|---|---|
| File | `affiliate_slice_tiktok.mp4` (436,543 bytes) |
| Resolution / aspect | 1080x1920, 9:16 |
| FPS | 30.000 (source fps preserved) |
| Codecs | H.264 + AAC 48 kHz ~124 kbps |
| Duration | 9.000 s |
| CRF / faststart | CRF 18, moov at byte 36 < mdat at byte 11212 |
| SHA-256 | `756114bc38e30c832d2a87a308582c12b5a3afce44cf65876452b7fd5dca0312` |
| Passes | 2 (see Step 10 — missing seam in `export_video`) |

Pass 1 (`pass1_blur_reframe.mp4`, 385,428 bytes, 23.16 s encode) is
byte-size-identical to Subagent A's proof export, as expected: same
source, same blur specs, same profile.

## Step-by-step evidence

### 1. Ingest

- `store_source_copy` + `probe_source` on the immutable copy.
- Source: 1280x720, 30 fps, 9.000 s, H.264 + AAC 48 kHz, 252,625 bytes.
- SHA-256 `711d40478673ad44eb49937355223acac3c4a30f7d16977a646b0a0e5b8edb89`
  — identical for the original fixture and the stored copy; the
  original was not modified (checksum re-verified after the run).
- Authorization: the schema enum has NO `SYNTHETIC_FIXTURE` value, so
  the documented mapping was used: engine label `SYNTHETIC_FIXTURE`
  (`video/models.py`) → schema `USER_OWNED` (`to_schema_authorization`),
  commercial rights confirmed, with a rights note stating the fixture
  is locally generated content. The gate (`export_gate_check`) passed;
  the schema gate (`export_allowed`) also passed at QA time.
- `ingest.py` was NOT used: it is the URL-download path (injectable
  downloader, none bundled). The local fixture goes through
  `store_source_copy`. The URL-paste intake seam is still open (see
  "Remains for the Douyin job").

### 2. Analysis (`analyze_source`, system python, engine `ffmpeg+numpy`)

Ground-truth agreement with `fixture_manifest.json` is exact:

| Check | Detected | Expected | Agreement |
|---|---|---|---|
| Scene bounds | [0.0, 3.0, 6.0, 9.0] | [0.0, 3.0, 6.0, 9.0] | exact (±0.2 s tolerance) |
| Silence | [3.0, 6.0] | [3.0, 6.0] | exact |
| Motion | scene-01 low 0.0, scene-02 medium 0.0392, scene-03 low 0.0 | scene 2 moves | moving > static, confirmed |
| Watermark candidate | top_right, box (1060,12,208,48), persistence 0.944, confidence 0.661 | watermark at (1064,16,200,36) | matches |

- Faces: status `unavailable` — "cv2 Haar cascade not available in this
  environment" (opencv-headless 5.0.0 ships no cascade XMLs). Zero faces
  fabricated. Hands: `unavailable` (no hand model). Product visibility
  is the labelled edge-activity heuristic proxy, not recognition.
- Note: analysis ran on system python without cv2, so text candidates
  used the edge-density heuristic and MSER was skipped. OCR (Step 3)
  ran separately in the CV venv.

### 3. OCR (RapidOCR in `~/workspace/.venvs/affiliate_cv`)

- Engine status: `paddleocr` not installed → fell through to
  `rapidocr_onnxruntime`, OK. **PaddleOCR was not used** (not installed;
  its adapter remains untested). 1 fps sampling, t = 0–8 s.
- **8 tracks, 0 flicker dropped**, all expected texts found:

| Track | Time | Class | Text | Conf |
|---|---|---|---|---|
| txt-001 | 0–3 s | SUBTITLE | 这款收纳盒非常实用 | 0.9968 |
| txt-002 | 0–9 s | WATERMARK | SYNTHETICFIXTURE-SCENE2 (scene tag) | 0.9836 |
| txt-003 | 0–9 s | WATERMARK | SYNTHETIC样品 | 0.9954 |
| txt-004/005/006 | 3–4 / 4–5 / 5–6 s | PROMOTIONAL_OVERLAY ×3 | 限时优惠 (fragments) | 0.9966 / 0.9965 / 0.9956 |
| txt-007 | 6–9 s | PRODUCT_LABEL | 净含量：500ml | 0.9969 |
| txt-008 | 6–9 s | SUBTITLE | 质量很好，值得购买 | 0.9973 |

- Review queue: 6 regions (2 watermark high priority, 3 promo + 1 label
  normal). The fast sliding promo splits into 3 fragment tracks at 1 fps
  (boxes don't overlap between samples) — known behaviour, and the
  direct cause of the t=4.5 s partial-visibility defect.

### 4. ASR (`transcribe_chinese`, faster-whisper `tiny`, whisper venv)

- **Fixture audio (tones/silence): `has_speech=False`, zero segments.**
  Language reported `zh` @ 1.0, duration 9.003 s, no words fabricated.
  This is the honest result for tone/silence audio.
- **Chinese demo (`chinese_demo.mp3`, 2.16 s): speech path proven.**
  Language `zh` @ 1.0, one segment 0.0–1.64 s:
  `留產品非常好用,大家可以看一下` (avg_logprob −0.8197,
  no_speech_prob 0.0125). First characters misheard vs the intended
  `这个产品非常好用，大家可以看一下。` — same mishearing B measured in
  Phase 1; the rest is correct. Single speaker `SPEAKER_00`,
  `speaker_method=single`. No diarization (pyannote absent); no
  speakers invented.

### 5. Translation

- **Fallback probed first (honest):** `translate_segments` with no
  Gemini key returned engine `fallback`, ZERO translated segments,
  `needs_human_review=True`. That output was NOT used as translation.
- **Human-review record used instead** (no dedicated manual-entry
  function exists in `translation.py`; the record was constructed as a
  `TranslationRecord` directly — see seam note S6). Engine
  `human_review`, mode `NATURAL_LOCALIZATION`, style
  `humorous_viral_review` (the Douyin target voice; a review note on
  the record states the wording is the faithful translation with NO
  humorous embellishment added and no facts changed):
  - 这款收纳盒非常实用 → "Chiếc hộp đựng đồ này rất tiện dụng" (0–3 s)
  - 限时优惠 → "Ưu đãi có thời hạn" (3–6 s, fragments merged)
  - 质量很好，值得购买 → "Chất lượng rất tốt, đáng mua" (6–9 s)
- The 3 promo fragments were merged into one 3–6 s line for dubbing so
  the narration does not repeat the same line three times. The product
  label (净含量：500ml) was NOT translated for dubbing — it is a
  preserved track, and no display translation was supplied for it.
- `needs_human_review=False` on the human record (a human supplied it).

### 6. Script (`script_from_translation` → `dubbed_translation`)

- 3 segments, 1:1 from the translated lines: SEG01 HOOK, SEG02
  DEMONSTRATION, SEG03 CALL_TO_ACTION. Speaker IDs empty (= default
  narrator; no character speakers invented). Original timing windows
  preserved on the segments by `script_from_translation` (but see seam
  note S4: the timeline builder ignores them).
- **Approved explicitly in code** by "slice human reviewer
  (vertical-slice job)" with an approval note; `approved=True` recorded
  with timestamp. Snapshot hash at approval:
  `640d078cb17a0df9420889d413a60ec9317d2c08df6083ed678cd82e64db8774`.
  The final hash differs (see seam note S5).

### 7. Voice (`synthesize_script`, preset `female_review`)

- Single narrator voice, provider voice id `avocado_v2:paloma`, via
  `tts_cli_provider` (VieNeu absent on this VM). Real Vietnamese TTS,
  measured durations:

| Segment | Text | Measured |
|---|---|---|
| SEG01 | Chiếc hộp đựng đồ này rất tiện dụng | 2.232 s |
| SEG02 | Ưu đãi có thời hạn | 1.440 s |
| SEG03 | Chất lượng rất tốt, đáng mua | 2.088 s |

- No clipping, no missing narration (voice QA all PASS). Pronunciation
  ear-check PENDING — nobody listened and scored it.

### 8. Audio timeline + mix

- `build_affiliate_timeline`: footage 9.0 s, narration 6.76 s
  (segments at 0.0–2.232, 2.732–4.172, 4.672–6.76 with 0.5 s pauses),
  total 9.0 s, **no conflict** (narration fits the footage; nothing
  truncated or accelerated). `audio_tail_sec=0.0` was passed so the mix
  length equals the footage length for a clean mux; fades still apply
  inside the 9 s.
- Mix mode `REPLACE_ALL` (the source audio is synthetic tones, not
  product sounds — dropping it is correct here). Voice-only mix, no
  music (no authorized music file exists for this slice), no SFX.
- `concatenate_voice` → voice stem 9.0 s; `render_mix` → mix 9.0 s.
  **Mix length equals timeline length: verified** (9.0 s measured).
  Mix max volume −10.7 dB (no clipping). The voice-above-music QA check
  does not apply (no music stem) — recorded as not-applicable, not
  passed.

### 9. Text handling + captions (blur_and_subtitle)

- 5 `LOCAL_BLUR` specs (txt-001, txt-004/005/006, txt-008), each
  approved with an approval note; `approve_removal` recorded per
  region. **3 tracks preserved, zero specs: txt-002/txt-003 WATERMARK,
  txt-007 PRODUCT_LABEL.** No protected-class removal was approved or
  attempted.
- `replacement_subtitle_slots`: 5 slots, 0 skipped.
- Captions from the real narration timing: 3 cues matching the timeline
  segments. ASS + SRT written. Checks: font coverage OK (34 chars, 0
  missing — Vietnamese diacritics render), legibility 64 px = 3.3% of
  frame height (min 3%, PASS), safe zone `TIKTOK_VERTICAL` clear, no
  violations.
- Limitation: ASS captions use the safe-zone caption area, NOT the
  per-slot `SubtitleSlot` boxes (see seam note S7).

### 10. Export

- Pass 1: `export_video(..., "TIKTOK_REELS", SYNTHETIC_FIXTURE,
  confirmed, replacements=5 blur specs)` — single-pass blur + blur-fill
  reframe, CRF 18, faststart, 23.16 s encode, no warnings.
- Pass 2 (workaround, missing seam S1): ffmpeg burn of the ASS
  subtitles (filter text from `captions.burn_filter_args`) + replace
  audio with the mix WAV, same profile settings (CRF 18, AAC 192k /
  48 kHz, faststart, bt709). Required because `export_video` accepts
  neither an ASS path nor an external mix WAV.
- Final verified by `probe_source` + independent ffprobe (see Export
  table). No upscaling warning was raised by pass 1 (blur-fill reframe
  from 1280x720: scale factor ≤ 1 on the fitted dimension — the
  reframe letterboxes into 1080x1920 rather than upscaling the picture).

### 11. QA

- Schema validation: **0 issues** (`validate_project`). Export gate:
  allowed, no reasons.
- **Video QA (`video/qa.py`, status PENDING — 0 FAIL):** 8 PASS
  (valid_mp4, resolution, aspect, fps, audio_specs, black_frames,
  faststart, content_retention diffs 0.003–0.012), 3 PENDING
  (frozen_frames: 3 segments / 3.77 s — static fixture scenes, human
  review; sharpness 663.40; blockiness 0.096 — proxies, no thresholds
  claimed).
- **B QA (`qa.run_affiliate_qa`, verdict FAIL):** 25/26 checks pass.
  Translation 5/5, voice 5/5, subtitle 8/8, commercial 6/6, audio 2/3.
  The single failure is `smooth_fades`: fade-in −28.2 dB < −24.1 dB
  (pass), fade-out −91.0 dB < −91.0 dB (fail — equal silence). Both
  tail windows (8.4–8.7 s and 8.7–9.0 s) are pure silence because
  narration ends at 6.76 s; the check's strict inequality cannot pass
  on two silent windows. The mix does contain the fade-out (applied by
  `render_mix`); there is no audible hard cut to fix. Recommended fix
  is in the check, not the audio (see seam note S8).
- B QA sections video/ocr/export are NOT_RUN in B's report by design
  (A's sections, merged here by presenting both reports together).

### 12. Marketing package (`marketing.py`, `facts_source=user_input_only`)

- Product info status: **MISSING — awaiting Mai.** No product name,
  category, price, features, benefits, brand, or link was supplied, so
  the package carries the explicit placeholder
  `[THÔNG TIN SẢN PHẨM CHƯA CUNG CẤP]` as the product name (the schema
  requires a non-empty name; the placeholder states the gap instead of
  inventing a product), `affiliate_link: null`,
  `affiliate_link_provided: false`, generic hashtags only
  (#shopee, #shopeehaul, #review, #tiktokmademebuyit, #affiliate,
  #giohang), neutral CTA, no disclosure (no link present), zero claim
  findings, zero promise problems, `auto_publish: false`.
- The captions quote the hook (the translated line) plus the
  placeholder title — this package must NOT be published as-is; it
  becomes usable only after Mai supplies the real product info/link.

## Visual verification (frames viewed by the worker)

Three frames from the final export were viewed:

- **t=1.0 s (scene 1): GOOD.** Vietnamese subtitle renders with correct
  diacritics in the lower safe-zone area; the Chinese subtitle band is
  blurred unreadable; watermark `SYNTHETIC 样品` and the scene tag are
  preserved and sharp; product box intact.
- **t=4.5 s (scene 2): DEFECT — promo partially readable.** The red
  promo box shows `限时优` legibly with only the last character blurred:
  the promo slid left out of its static 1-second blur box mid-segment.
  No Vietnamese subtitle is visible at this instant, which is CORRECT
  (cue 2 ends at 4.172 s; the 4.172–4.672 s gap is the inter-segment
  pause). The blur-fill background also shows the promo heavily blurred
  (expected reframe behaviour).
- **t=7.5 s (scene 3): GOOD.** Product label `净含量：500ml` preserved
  and readable (correct — protected track); subtitle band blurred;
  watermark preserved. No subtitle visible, correct (narration ended
  6.76 s).

## Duplication / missing-seam findings (for the quality pass)

Stage 1 forbids refactoring A/B code; each finding below names the
exact location. Nothing here was "fixed" in the glue beyond thin
workarounds, which are marked as such.

- **D1 — `sha256_file` duplicated.** `affiliate/source_media.py:20` and
  `affiliate/video/probe.py:30` implement the same streaming hash
  (different signatures: `Path` vs `str | Path` + chunk size). One
  shared helper should exist; the glue had to call both and assert
  equality.
- **D2 — ffprobe probing duplicated.** `source_media.probe_video`
  (returns dict) vs `video/probe.run_ffprobe` + `probe_source`
  (returns `SourceInfo`). Overlapping stream parsing, different shapes.
- **D3 — authorization vocabulary + gate duplicated.**
  `schema.AUTHORIZATION_TYPES` + `export_allowed` vs
  `video/models.AUTHORIZATION_TYPES` (+ `SYNTHETIC_FIXTURE`) +
  `export_gate_check` + `to_schema_authorization`. Two sources of truth
  with a manual mapping in between.
- **S1 — Export has no subtitle/mix inputs (MISSING SEAM, forced the
  2nd pass).** `video/export.export_video` accepts `audio_filter` (a
  filter on the SOURCE audio) but no ASS path and no external mix WAV.
  `captions.burn_filter_args` exists but no export parameter consumes
  it. The glue's `mux_final` re-encodes to burn subtitles + mux the
  mix. Recommended: `export_video(..., ass_path=..., mix_wav=...)` or a
  filter-graph composition seam so the final encode stays single-pass.
- **S2 — No cross-venv OCR seam.** RapidOCR/cv2 live only in the
  `affiliate_cv` venv; the glue generates `ocr_worker.py` into the job
  dir and exchanges JSON via subprocess. `asr.py` already owns this
  pattern for the whisper venv (`_python_with_whisper` + worker
  script) — OCR needs the same owned seam inside `video/ocr.py`.
- **S3 — Gemini client seam is a private import.** `translation.py:41`
  and `script_gen.py:32` import `MODELS, _gemini_generate` from
  `..gemini_planner`. A public client function (with the key supplied
  via the connector, never hunted/stored by workers) should replace
  the private-function import.
- **S4 — Timeline ignores dub timing windows.**
  `script_gen.script_from_translation` preserves each line's original
  start/end on the `ScriptSegment`, but
  `audio_timeline.build_affiliate_timeline` re-places segments
  sequentially from 0 and never reads those windows. For per-character
  dubbing the source timing is silently lost. Needs a timeline mode
  that honours original windows (or an explicit conflict when measured
  speech exceeds its window).
- **S5 — Snapshot hash invalidated by TTS.** `schema.project_snapshot_hash`
  excludes stages/qa/output, but `synthesize_script` fills
  `voice_wav`/`measured_sec` on script segments AFTER approval, so the
  hash changes post-approval (measured here:
  `640d078c…` at approval → `96f7a888…` final). The approved-text
  snapshot should hash separately from measured artifacts.
- **S6 — No manual/human translation entry point.**
  `translation.py` offers only Gemini-or-fallback; there is no
  human/manual record constructor, so the glue built a
  `TranslationRecord` dataclass directly with `engine="human_review"`.
  A `human_translation_record(...)` constructor (validating the same
  fidelity rules) would make the human-review path a first-class seam.
- **S7 — `SubtitleSlot` boxes are unused by captions.**
  `text_replace.replacement_subtitle_slots` emits source-frame boxes,
  but `captions.build_ass` places all captions in the safe-zone area
  only. Either captions should accept slot-derived positions (mapped
  through the reframe), or slots should be documented as timing-only.
- **S8 — Fade QA fails on equal silence.**
  `qa.audio_qa` (`smooth_fades`) requires strict `<` between adjacent
  windows; when both tail windows are at the silence floor it FAILs
  although no hard cut exists. Its own code already anticipates
  unmeasurable silent windows — the equal-silence case should resolve
  to PENDING/unmeasurable instead of FAIL.
- **S9 — Moving-text blur is static per segment.**
  `text_replace.build_replacement_filters` applies one static box per
  `ReplacementSpec` over its window; `segment_track` (piecewise median
  boxes) exists but is not wired into the export path. Combined with
  1 fps OCR sampling, fast-moving text escapes its box (measured at
  t=4.5 s). Needs denser sampling + tracked boxes, and a QA check that
  re-OCRs the export to confirm blurred text is unreadable.
- **S10 — Two intake paths.** `video/ingest.ingest_source` (URL +
  injectable downloader) vs `source_media.store_source_copy` (local
  file), with separate manifests. Mai's confirmed primary input is a
  pasted Douyin link (URL → gate → fetch → pipeline); one intake seam
  should serve both paths. (No Douyin fetch was attempted in this
  slice; the coordinator reported the yt-dlp fetch failed — share URL
  unsupported, canonical URL needs forbidden cookies.)
- **Minor — TTS dual paths.** `voice.synthesize_script` has a
  shared-provider fast path and a per-segment path with duplicated
  decode/measure steps, selected by a `voice_for()` agreement check.
  Works, but the seam is fragile; noted, not urgent.

## Limitations / honest PENDINGs

- No Gemini key: fallback only; Vietnamese lines are the human-review
  record, never Gemini output. The humorous/viral dubbing voice for the
  Douyin job needs the key (via the connector) + Gemini translation.
- No VieNeu: TTS via `tts_cli_provider` (`female_review` preset). Real
  VieNeu voices apply on Mai's machine through the preset seam.
- PaddleOCR not installed: RapidOCR used (proven default). Haar faces
  unavailable; hands unavailable; product visibility is a heuristic.
- No authorized music: voice-only mix. No SFX in this slice.
- 2-pass export (S1). ASS placement ignores slot boxes (S7).
- Moving-text blur gap (S9) — visible defect at t=4.5 s.
- `smooth_fades` QA FAIL is a check edge case (S8), reported as FAIL
  as measured; not re-run or tuned to pass.
- Creative REVIEW_REQUIRED; pronunciation PENDING (no ear check).
- Product info + affiliate link MISSING. The marketing package is a
  placeholder until Mai supplies them.
- The fixture has no speech, no faces, no multi-speaker content: the
  dub path was proven with on-screen-text lines, not with real dubbed
  characters. Per-character dubbing (ASR speakers → voices) is
  code-complete per Phase 1 B but NOT exercised by this fixture.

## What remains for the Douyin job

1. A working fetch for the seller-authorized Douyin link (coordinator
   owns; yt-dlp share-URL path failed). Intake must run the
   authorization gate BEFORE any network call (`SELLER_AUTHORIZED` +
   confirmed, per Mai 09:34).
2. Gemini key via the connector → real `translate_segments` /
   `generate_script` with `humorous_viral_review` style, close to the
   original meaning, per speaking character; human review of the
   translation before TTS.
3. Real ASR speech → translation → dub script with speaker labels →
   per-speaker VieNeu voices (the fixture exercised none of this with
   real speech).
4. Fix or mitigate S9 (moving-text blur) before trusting blur coverage
   on real Douyin videos, which commonly have animated text.
5. Wire S1 (single-pass export with subtitles + mix) or accept the
   documented 2-pass flow.
6. Mai supplies product info + affiliate link; marketing package is
   regenerated from real facts; disclosure included with the link.
7. Server mount (Stage 2, after ATLAS go-ahead): `affiliate_api.py`
   handlers + A's render in the export endpoint, keeping the 403 gate
   first. This slice deliberately did not touch `server.py`.
8. Human review: watch the export, ear-check pronunciation, confirm
   creative quality. No Master without Mai's approval.

## Drive uploads (all verified)

Root folder: AI_AFFILIATE_STUDIO `1UwhjOZZ6tiZdNmeHmRKjbVIUa5tnY750`.
Each file was verified with `drive files get` (id, name, mimeType,
size, parents); all parents and sizes match the local files.

| Folder | File | Drive ID |
|---|---|---|
| 01_SOURCE | intake_manifest.json | 1ZRrAHql-nqwoRMKQmuJhajeOIkp9uyMU |
| 01_SOURCE | fixture.mp4 (immutable copy) | 1qWsied67lndrHkcli-gZ8qvLx4_y_L6e |
| 02_ANALYSIS | analysis_report.json | 1oJ55wa54-q7oUs1KMBZY5b2M71lcdUm9 |
| 02_ANALYSIS | ocr_result.json | 1jCWA7gongTiA3SsqVDaJ8c7f6CotvDXK |
| 03_SCRIPT | translation_records.json | 1iQ4BXjNESjBFlIBepZ8rfEgV9wRbpRWG |
| 03_SCRIPT | approved_script.json | 1JU2AorRRkZWdM34lgkEZ2PfWV5wtNP9E |
| 03_SCRIPT | captions.ass | 1CKlkIkdqR8aLBlFbo4cK9X5Kz3feh34c |
| 03_SCRIPT | captions.srt | 1QvdRWbA7bt_UIqePazoXjI3oIaDK1GI5 |
| 04_AUDIO | voice_stem.wav (narration, 9.0 s) | 1iARD6vVJLUzdfCcDcOabB4yDYYPkZnSp |
| 04_AUDIO | mix.wav (9.0 s) | 1llzDECAJUBM4QuG4Atl6zzlqDOG3q10H |
| 05_PREVIEW | preview_frame.jpg (t=1.0 s) | 1d7g5RtKF_11G89wKgweHcUxwhAvMEPDf |
| 06_DRAFT | affiliate_slice_tiktok.mp4 | 1acVmkhUA6yKcVSO2RwtaJ_P25ifDiXJ- |
| 07_QA_REPORTS | qa_report.json | 1P_rnfq1u42dGk7LxeIbU2QTpc-zF9Fqi |
| 08_EXPORT | affiliate_slice_tiktok.mp4 | 1Y0s03IdgsXAZWz0nS-tNBrA95OX-VUPy |
| 09_MARKETING_PACKAGE | marketing_package.json | 17d7_8YYZ0oDBXbdpjYlioUSk6k2QW6d8 |

06_DRAFT and 08_EXPORT hold the same local file (identical SHA-256),
uploaded twice with distinct Drive IDs — the draft IS the final export
for this slice; there is no separate "final" render.

## Containment

- **New files only.** Created: `ai_clip_studio/affiliate/pipeline_run.py`,
  the `slice_job/` tree, and this report. Zero existing files modified
  (no edits to `server.py`, `product_flow.py`, pipeline, animation,
  renderer, camera, V1, or any A/B module). No server restart. No
  GitHub push. No package installs. No Douyin fetch attempted. No
  Gemini key hunted, used, or stored. The original fixture files were
  not modified (checksum re-verified).
- Reproduction: `PYTHONPATH=~/workspace/video-16x9-v2 python3 -m
  ai_clip_studio.affiliate.pipeline_run --job-dir <dir> --fixture
  <fixture.mp4> --demo-mp3 <chinese_demo.mp3> --manifest
  <fixture_manifest.json>` (a fresh job dir is required — the run
  refuses to overwrite a differing immutable source copy).

## Drive copies of this report (local-copy-only footer)

This report was also uploaded to 07_QA_REPORTS as `SLICE_REPORT.md`
(Drive ID 1qTypnm5NfAWKUp6iW_6UeojunOwMEFSS, verified) and the job
manifest as `job_manifest.json` (Drive ID
1uuUNZS7sH_3i0t0wWA_3uT6vHjPyIrdh, verified). This footer exists only in
the local copy; the uploaded report is otherwise identical.
