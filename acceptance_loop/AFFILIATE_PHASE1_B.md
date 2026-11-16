# AI Affiliate Studio — Phase 1, Subagent B (Frontend, Language & Audio)

Date: 2026-11-12. Status: **Phase 1 complete, awaiting integration
go-ahead from ATLAS.** New files only; zero existing files modified;
upstream untouched (verified clean). No GitHub push (ATLAS decides;
Mai requires explicit approval for this module). No video was fetched
or downloaded — fixture inputs only.

## What was built

All under `~/workspace/video-16x9-v2/ai_clip_studio/affiliate/`
(+ tests, + docs, + 1 frontend patch):

| File | Contents |
|---|---|
| `schema.py` | AFFILIATE_PROJECT_V1 dataclasses, validator (AFF001–AFF024 + gate codes), `export_allowed` gate, snapshot hash, JSON Schema cross-check |
| `affiliate_project_v1.schema.json` | JSON Schema draft 2020-12 (mirrors the dataclasses) |
| `product.py` | User-facts-only rules, claim tripwire, disclosure, price display |
| `source_media.py` | sha256, ffprobe intake, immutable source store |
| `asr.py` | faster-whisper Mandarin ASR (VAD, word timestamps) + speaker labels |
| `translation.py` | Gemini translation, 3 modes × 2 styles, labelled fallback |
| `script_gen.py` | Script generator, 4 variants incl. `dubbed_translation`, approval lifecycle |
| `voice.py` | Voice presets, per-speaker resolution, real TTS via `tts_cli_provider` |
| `audio_timeline.py` | Measured-audio timeline, mix plans, ffmpeg mix |
| `captions.py` | ASS/SRT engine, safe zones, legibility, font coverage |
| `marketing.py` | Marketing package (facts from user input only) |
| `qa.py` | Translation/voice/subtitle/audio/commercial QA on real files |
| `store.py` | JSON project store, 16-stage status |
| `affiliate_api.py` | Mount-ready GET/POST handlers (2-line mount, documented) |
| `affiliate_ui.py` | Vietnamese single-page workspace + nav snippet |
| `tests/test_affiliate_b_*.py` | 6 test files, 147 tests |
| `docs/AFFILIATE_*.md` | Architecture, schema spec, user guide, export profiles, QA checklist |
| `frontend_patches/02-affiliate-studio-workspace.patch` | Next.js patch (3 files, 372 insertions) |

## Tests — real numbers

- **My files: 147/147 pass** (`test_affiliate_b_schema/language/audio/
  api/asr_qa/dubbing`), including real TTS synthesis, a real ffmpeg
  mix, and real faster-whisper transcription.
- **Full suite: 704 tests, 3 errors — all in Subagent A's files**
  (`test_affiliate_text_replace`, `test_affiliate_export`: boxblur
  chroma radius, overlay filter shape). Zero errors in B files, zero
  regressions in Story Studio / V1 / TEST C Phase 2 tests.
- **Next.js patch**: `git apply --check` passes on a fresh clone of
  `c4832c8`; all 3 touched files pass an esbuild TSX syntax check.
  Full `npm run build` needs Mai's Windows box (node_modules absent).

### Real measured evidence (not mocked)

- Chinese ASR (tiny model) on a real Chinese TTS fixture
  ("这个产品非常好用，大家可以看一下。"): language `zh` @ 1.0,
  transcribed `留產品非常好用,大家可以看一下` — first characters
  misheard, rest correct. Silence fixture → `has_speech=False`, zero
  segments, nothing fabricated.
- Real Vietnamese TTS: preview phrase + approved 2-segment script +
  2-speaker dub (female_review + male_review) all synthesize and
  measure successfully.
- Real ffmpeg mix: 10.5s timeline-exact output, voice 19.5 dB above
  music (effective levels), fades verified, no clipping.
- Fallback honesty: without a Gemini key, DIRECT/NATURAL translation
  returns zero translated segments + `needs_human_review=True`.

## ATLAS follow-ups implemented (2026-11-12)

1. **Douyin test video / authorization**: schema carries `source_url`
   (provenance only — never fetched; AFF004 format check), the
   `SOURCE_AUTHORIZATION` field, and the commercial-rights flag; the
   export endpoint enforces the gate with **403** before the honest
   **501**. `SELLER_AUTHORIZED` + confirmed (Mai, 09:34) passes the
   authorization portion of the gate — locked in by tests. A
   link-only record (no file/checksum) cannot export.
2. **Marketing provenance**: package carries
   `facts_source = "user_input_only"` and a `source_warning` when
   authorization is unconfirmed; no analysis input exists, so no
   facts can leak from an unconfirmed source.
3. **Douyin edit style ("nhớ nhé")**:
   - Translation `style="humorous_viral_review"`: Gemini prompt
     requires close-to-original meaning with humorous/viral/review
     wording; fidelity rules apply in full (humour in wording, never
     in facts). Recorded on `TranslationRecord.style`.
   - Per-character dubbing: speaker labels flow ASR → translation →
     dub script → voice. `TranscriptSegment.speaker_id`,
     `ScriptSegment.speaker_id`, `VoiceConfig.speaker_voices`
     (speaker_id → preset, data-driven). Same speaker → same voice,
     verified by test. Manual speaker ranges via `POST /speakers`;
     pyannote diarization seam raises an honest error (not installed).
   - VieNeu voices: `VOICE_PRESETS` is the single seam binding preset
     names to provider voice ids (tts CLI here, real VieNeu on Mai's
     machine); assignment is data, never hardcoded.
   - Blur-then-overlay: `text_blur` on SUBTITLE/PROMOTIONAL_OVERLAY
     tracks (Subagent A executes; protected classes keep the approval
     gate); overlay via `captions.burn_filter_args`. Recorded in docs.

## Bugs found & fixed during Phase 1 (in my own new code)

- Schema validator `KeyError` on dangling OCR-track references.
- `parse_project` raised on gate-level codes (AFF008/AFF009/AFF020/
  AFF021), making UNKNOWN-authorization projects unloadable — gate
  codes now block actions, not parsing.
- Voice stem truncated to narration end (`-t` cannot extend); mix
  truncated by the sidechain filter — fixed with `apad` + `-t` so
  the mix is exactly the timeline length.
- FFmpeg 8.1.2 lacks `sidechaincompressor` — the mix builder probes
  for `sidechaincompress`/`sidechaincompressor`.
- Fade QA compared against the middle (wrong for sparse narration) —
  now compares each fade against its adjacent full-level window.
- faster-whisper 1.2.1 + PyAV 19.0.2 file-path API is broken — ASR
  passes a numpy array (established workaround).
- Safe-zone check missed off-frame boxes — now flags `outside_frame`.

## Blockers / limits (for ATLAS)

- **Gemini key absent**: translation/script run the labelled fallback.
- **VieNeu absent**: TTS via `tts_cli_provider` (4 real voices).
- **PaddleOCR absent**: Subagent A's blocker, not B's.
- **pyannote.audio absent**: no automatic diarization; manual ranges only.
- **Export 501**: render stage is Subagent A's; wired at integration.
- **3 errors in A's tests** (see above) — A's scope; I did not touch
  `affiliate/video/`.
- Creative QA always `REVIEW_REQUIRED`; pronunciation ear-check
  `PENDING`. No Creative PASS fabrication anywhere.

## Integration handoff (ATLAS)

Mount `handle_affiliate_get`/`handle_affiliate_post` in `server.py`
(2-line mount + `_send_html`, documented in `affiliate_api.py`),
add two-mode nav, wire A's render/export into the export endpoint
(keep the 403 gate first), merge A's QA sections, then run the
SELLER_AUTHORIZED Douyin test job end-to-end. B's modules are
standalone-tested and import-only with respect to shared code.
