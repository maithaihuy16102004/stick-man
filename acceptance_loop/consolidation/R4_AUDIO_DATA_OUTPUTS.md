# R4 — AUDIO / DATA / OUTPUTS INVENTORY (read-only research)

Date: 2026-11-12. Researcher: R4 (non-code holdings only). No files were
modified, moved, or deleted. All sizes measured with `du`/`find` on this VM.
Workspace total in scope: `video-16x9-v2/jobs/` 2.1 GB +
`acceptance_loop/` 6.1 GB + `models/` 464 MB ≈ 8.7 GB.
`video-upstream/` (168 MB, read-only reference) is covered only where the
runtime references its data; R1 owns the code/reference-tree decision.
`external/` (36 MB) is R2's scope.

## 1. Verdict summary

- The pipeline needs **zero audio asset files** at runtime. Voice comes from
  an external TTS binary, music/SFX are synthesised from numbers, stems are
  generated per job. Every `.wav`/`.mp3` under `jobs/` is an output.
- The only ESSENTIAL runtime data file in the tree is
  `ai_clip_studio/data/natural_earth_110m_europe.json` (48 KB), loaded by
  `map_renderer.py`.
- ~7.9 GB is recoverable, almost all of it rendered frame PNGs (1.64 GB in
  `jobs/` alone) plus superseded/failed job dirs. ~940 MB of that is
  DELETE-CONFIRM (two local-only MP4s in superseded job dirs — see §6).
- Drive cross-check: 13/13 sampled key outputs confirmed on Drive (§5).

## 2. Runtime data holdings (small, mostly KEEP)

| Holding | Size | Produced by / refs | Class | Verdict |
|---|---|---|---|---|
| `ai_clip_studio/data/natural_earth_110m_europe.json` | 48 KB | Downloaded Natural Earth 110m (public domain), 51 features. Loaded by `map_renderer.py:347-348` (`load_dataset`); tested by `test_map_renderer.py` | ESSENTIAL | KEEP |
| `ai_clip_studio/data/MAP_DATASETS.md` | 4 KB | License/provenance record for map datasets; referenced by `map_renderer.py` docstring | ESSENTIAL (record) | KEEP |
| `ai_clip_studio/language_work/` (retake + eiffel_vi, 29 files) | 2.0 MB | TTS retake samples for the 2 suspect lines (line03 "hốt hoảng", line09 "May quá.") + Eiffel VI takes; `retake_wer.jsonl` | Evidence, Mai listen pending | KEEP |
| `models/whisper-small/` (model.bin 462 MB) | 464 MB | Manual Whisper small download. **No live code references it**: `grep -r "whisper-small"` over `video-16x9-v2/` + `acceptance_loop/*.py|*.md` = zero code hits. Only 4 historical `manifest.json` provenance records (Nov 11 `drive_review/v51_final/transcript_draft*`, `acceptance_loop/v3/transcript/`) name its path/bytes. Current transcription uses `~/.cache/huggingface` faster-whisper-small (see §4) | DEAD (orphaned; re-downloadable public model) | DELETE (464 MB). Provenance manifests stay valid as historical records |
| `~/.cache/huggingface/` (faster-whisper tiny/small/medium) | 1.6 GB | HF model cache used by `transcribe_check.py` (`WhisperModel("small")`) and `affiliate/asr.py` via `.venvs/whisper` | ESSENTIAL (QA/ASR runtime) | KEEP, no action. Outside workspace. Whether `medium` is ever used is unverified — open question, do not prune blindly |
| `video-upstream/assets/memes/` (189 files incl. `catalog.json`) | 16 MB | Upstream meme library. `audio_events.py` resolves memes ONLY when a catalog dict is passed in (`catalog=None` → "no meme catalog available", refused). `product_flow.py` never passes a catalog (only reads `blocked_memes`). So no production render inserts memes | DEAD for current runtime; lives in read-only reference tree | No action here — R1 decides with the reference tree. Do not copy into the merged folder |
| `video-upstream/assets/bgm/` (3 mp3s) | 6.9 MB | No references anywhere in `ai_clip_studio/*.py` (grep `assets/bgm|/bgm/|bgm_dir` = 0). Music is synthesised (§4) | DEAD for current runtime | Same as above — R1's call with the tree |
| `video-upstream/assets/scenes/` (jpgs + manifest), `assets/characters/` | 5.4 MB | Reference images for the V5.1 demo path; not loaded by the improved pipeline | Reference only | Same as above |
| `video-upstream/assets/*.mp3` (test voice clips) | ~0.3 MB | V5.1 test audio | DEAD | Same as above |
| `custom-connectors/custom.gemini/` (CONNECTOR.md, connector.yaml, `bin/gemini.py`) | 20 KB | Registered Gemini connection; `gemini_client.py:45-46` calls the helper by path. Credential lives ONLY in the registered connection — never read, never in files | ESSENTIAL (planner) | KEEP, never move without updating `gemini_client.py` path |
| `.venvs/whisper` (472 MB), `.venvs/affiliate_cv` (475 MB), `.venvs/ytdlp` (38 MB) | 985 MB | Runtime venvs: faster-whisper 1.2.1 (ASR + transcription QA), OpenCV (affiliate blur/OCR), yt-dlp (Douyin fetch, paused). `affiliate/asr.py:27` hard-codes the whisper venv python path | ESSENTIAL runtime env | KEEP all three. Out of outputs scope; documented here so the merge does not strand them |

## 3. jobs/ split — `video-16x9-v2/jobs/` (2.1 GB)

Measured by extension (apparent bytes, `find -printf` summed):
PNG 10,380 files / 1,644 MB; WAV 104+90 space-named / ~245 MB;
MP4 6 / 124 MB; JSON 94 / 3.2 MB; MP3 25+ / ~1 MB; rest negligible.
No `.srt` files exist anywhere under `jobs/` (subtitles live in
`subtitles.json` + burned into MP4s).

Per job dir (identity from `script.txt`/`snapshot.json`/`job.json`):

| Job dir | Size | Identity | Drive? | Verdict |
|---|---|---|---|---|
| `req_c4f037b79499/` | 444 MB | **Ep1 v2 DELIVERED** (hash 709ef2f0, 2000 frames, TECHNICAL_PASS). frames 329M, audio 70M (incl. synth 16M), voices 5.8M, flat_frames 7.9M, storyboard 3.9M, qa_frames 5.7M, draft.mp4 22M | MP4 + mix.wav + QA + manifest + spec all on Drive (sample §5) | TRIM: delete frames/audio/voices/flat_frames/storyboard/qa_frames → **422 MB**. Keep draft.mp4 + contact_sheet + JSONs + QA_REPORT.md |
| `req_2e1ce3f767ba/` | 473 MB | Ep1 v2 script, 2157 frames, draft.mp4 23M, **no job.json/manifest/QA**. mtime 05:34 UTC — 13 min BEFORE the delivered job. Superseded Stage 3 attempt | **NO — local-only MP4** | DELETE-CONFIRM whole dir (473 MB). Same script hash as delivered job; superseded, no QA record. Flagged §6 |
| `req_8faa5a8dd9e2/` | 355 MB | Old-fixture Ep1 (Stage 2, SUPERSEDED video), frames 307M, draft.mp4 20M | MP4 on Drive (§5) | TRIM: delete frames/audio/voices/flat_frames/storyboard → **334 MB**. Keep MP4 + JSONs as historical record |
| `req_01375ee123e9/` | 369 MB | Chiếc Ví Phase 2 re-render, frames 311M, draft.mp4 36M | MP4 on Drive (§5) | TRIM → **333 MB**. Keep MP4 + JSONs |
| `req_9019feeee23b/` | 140 MB | TEST C Phase 1 ("Chiếc Ô Đỏ"), frames 117M, draft.mp4 14M | MP4 on Drive (§5) | TRIM → **127 MB**. Keep MP4 + JSONs |
| `req_4ef86d16c0d4/` | 129 MB | TEST C Phase 2, frames 108M, draft.mp4 12M | MP4 on Drive (§5) | TRIM → **118 MB**. Keep MP4 + JSONs |
| `req_bceec192ddc7/` | 176 MB | Ep1 v2 script, 507 frames, **no draft.mp4, no manifest** — aborted render (05:38 UTC, between the two attempts above) | No | DELETE whole dir (176 MB) |
| `req_050a73f4a9fb/` | 6.9 MB | Ep1 v2 script, `job.json` status FAILED (gemini planner), no render outputs | No | DELETE whole dir |
| `req_99d4f31ea4d9/` | 16 KB | Early-stage only (parsed_script, production_request, status) | No | DELETE whole dir |
| `analysis-*` (7 dirs) | ~17 MB | Analyze-only jobs: `storyboard/` PNGs only. Regenerable via `/analyze` | No (previews) | DELETE all |
| `zeus_ep01/` | 952 KB | Zeus Phase 1 working state: Gemini prompts, trait JSONs, `backup_pre_scale_fix/`, phase logs. Active production state, side-chat owned | n/a | **KEEP — do not touch** |
| `affiliate/` | 0 | Empty dir | — | DELETE (trivial) |

jobs/ recoverable: **≈2.00 GB** (keep ≈108 MB: 5 MP4s + JSONs + zeus_ep01).
Trim rule for delivered jobs: keep `draft.mp4`, `contact_sheet.png`,
`*.json`, `QA_REPORT.md`; delete `frames/`, `flat_frames/`, `audio/`,
`voices/`, `storyboard/`, `qa_frames/`. Rationale: frames re-render from
`scene_package.json` + `timeline.json`; stems re-mix from `voices/` +
synth specs — but the delivered `mix.wav` is on Drive, and per-line voice
takes are reproducible via TTS (durations vary run to run, so exact takes
are NOT bit-reproducible — accepted: the Drive mix is the record).

## 4. Audio runtime dependencies (what breaks if removed)

| Dependency | Location / mechanism | If removed |
|---|---|---|
| TTS binary `/opt/hatch/bin/tts` (Meta Shortwave CLI) | `tts_cli_provider.py:37` (`TTS_BIN`), subprocess; writes `voices/lineNN_<speaker>.{mp3,wav}` per job, normalises to −20 dB mean | Stage 6 TTS fails loudly; no pipeline render on this VM. VieNeu-TTS is the production engine on Mai's Windows machine and is NOT present here — nothing in the workspace substitutes for it |
| ffmpeg + ffprobe (system binaries) | Used by 8 modules: `product_flow.py` (mix, synth, encode), `tts_cli_provider.py` (convert/normalise), `timeline.py`, `qa_gates.py`, `frame_qa.py`, `audio_events.py`, `orchestrator.py`, `run_generalization.py` | All audio mixing, synth rendering, loudness measurement, and MP4 assembly break |
| Music synthesis (no files) | `product_flow.py:_synth_for` / `_synth_segment`: ffmpeg `lavfi` sine pad (220/277.18/329.63 Hz) + `anoisesrc` rain bed. Spec strings in code, not assets | Nothing to delete; "real music assets" do not exist in this pipeline (known P8 limit) |
| SFX/Foley synthesis (no files) | `synth_sfx.py`: decaying sine modes + shaped noise computed in numpy; per-job `audio/synth/*.wav` are generated outputs (16 MB in the Ep1 job) | Nothing to delete; removing `synth_sfx.py` is R1's code scope |
| Meme library | Never loaded at runtime (§2). `audio_events.py` refuses meme insertion without a passed-in catalog | No impact — already effectively absent |
| Transcription QA | `acceptance_loop/transcribe_check.py` + `.venvs/whisper` + HF cache (§2). No pipeline stage calls it; it is the manual pronunciation-verification tool behind the "voice score >7 needs transcription" rule | Voice verification falls back to timing+RMS only (forbidden as pronunciation evidence by QA rules) |
| Affiliate ASR/voice | `affiliate/asr.py` → `.venvs/whisper` (faster-whisper, Mandarin); `affiliate/voice.py` → same TTS CLI. Paused with Affiliate | Resume needs both venvs + TTS binary |
| Gemini trait enrichment | `gemini_client.py` → helper subprocess `custom-connectors/custom.gemini/bin/gemini.py` (registered connection; key never in files/env) | Planner degrades to the labelled fallback planner; §15 trait enrichment stops. No audio impact |

## 5. Drive cross-check (read-only sample, 13/13 confirmed)

`drive files get` (id, name, size) on IDs named in BAO_CAO reports and
`job.json` drive records. All exist with matching sizes:

| Local output | Drive ID | Name / size on Drive |
|---|---|---|
| `jobs/req_c4f037b79499/draft.mp4` (Ep1 v2) | 1JP5pgDs3f3T9e-noDi-OKACnmLt-NUXJ | hitler_ep01_draft.mp4 / 22,202,968 ✓ |
| `product_proof/jobs/req_f4cfa36ada2d/draft.mp4` (Chiếc Ví v12) | 1XbauE6p8EAkJMu0rKFY9hPNSoGEERtSG | draft.mp4 / 34,706,058 ✓ |
| `jobs/req_9019feeee23b/draft.mp4` (TEST C P1) | 1D4io24d4jPMH04OKK8VJ2gLJJtUTxbon | draft.mp4 / 14,325,586 ✓ |
| `jobs/req_4ef86d16c0d4/draft.mp4` (TEST C P2) | 1YsgMqA6AblGtmj9MJbsIjwfGBxtWhIoG | draft.mp4 / 12,539,238 ✓ |
| `jobs/req_01375ee123e9/draft.mp4` (Chiếc Ví P2) | 1-yEKXLwAi8KuVwVlsmT6yF7jgkJBNok_ | draft.mp4 / 37,040,195 ✓ |
| `jobs/req_8faa5a8dd9e2/draft.mp4` (old-fixture Ep1) | 1IyFi3cgD2R2tCMyNENSlOehWss5UbI5v | draft.mp4 / 20,544,063 ✓ |
| `product_proof/jobs/req_814b755d8820/draft.mp4` | 1w9Oz4qlrJnOmIpTcKDWaA7LladrI9cT- | draft.mp4 / 34,486,399 ✓ |
| `product_proof/jobs/req_a9f1917a642f/draft.mp4` | 1UGEVBo2ZWxLAVXbwVDZtqzvo-7jQJ0qu | draft.mp4 / 57,105,992 ✓ |
| `product_proof/jobs/req_cedc064d2e8b/draft.mp4` | 1zF8XY5ZM7xRvxt15m-4nssCnPi7zoQ42 | draft.mp4 / 23,005,432 ✓ |
| Affiliate fixed export | 1GJlglllVcPC4g7U163RdG5Oeg3FEFzho | affiliate_slice_tiktok_s9fix.mp4 / 416,877 ✓ |
| Recovery report | 1cMKwjOL55yzpHtfEcY7JkUN13iBbGIvK | BAO_CAO_VISUAL_QUALITY_RECOVERY.md / 11,120 ✓ |
| Eiffel v5 | 15Xnx67AJ3UzXa8yNLtl8R0NhFUnFmb39 | eiffel_16x9_v5.mp4 / 18,662,105 ✓ |
| Chiếc Ví v4 | 1BJyUkGynCR61vIeveU_pysqmIRLm1j-f | chiec_vi_trong_mua_v4.mp4 / 31,584,775 ✓ |

Local outputs NOT found on Drive (no Drive record in their dirs):
`jobs/req_2e1ce3f767ba/draft.mp4`, `product_proof/jobs/req_b41aeb9f0315/draft.mp4`
(both superseded intermediates — §6); motion/camera/scene test MP4s
(no Drive records found — keep the MP4s, delete only their frames);
`round1–3` intermediates in `test_chiec_vi_trong_mua/`; affiliate
`pass1_*` intermediates (regenerable); all frame PNGs (regenerable).

## 6. acceptance_loop/ inventory (6.1 GB)

| Holding | Size | What / evidence | Class | Verdict |
|---|---|---|---|---|
| `product_proof/jobs/` (12 req dirs + 14 analysis dirs) | 4.0 GB | Pre-V1 product-proof runs, all Chiếc Ví script except `req_df70e45947ba` (Chiếc Ô Đỏ, 42M, no MP4). 4 MP4s Drive-backed (§5); 2 FAILED (`req_00bf8c5042c4`, `req_85484d6b5c1a`, 424M each, no MP4); 5 no-manifest/no-MP4; `req_b41aeb9f0315` 468M has a local-only draft.mp4, no manifest | Mixed | TRIM the 4 Drive-backed (keep MP4+JSONs, ≈1.33 GB); DELETE the 7 failed/abandoned + 14 analysis dirs (≈2.08 GB); DELETE-CONFIRM `req_b41aeb9f0315` (468 MB, local-only MP4, superseded by v12). Total ≈3.8 GB |
| `product_proof/` root (scripts, logs, result JSONs, 2 test scripts) | <1 MB | `run_flow.py`, `test_c*.log`, `*_result.json`, `script_a/b` test scripts, BAO_CAO report | Evidence | KEEP |
| `test_chiec_vi_trong_mua/` | 1.4 GB | Old CV-renderer loop (`render_cv.py` etc. — R1's code scope). `jobs/`: 3 render jobs with `drive_uploads.json` records + 1 tiny; `render/` 560M total (frames + 3 MP4s ≈19M each); `round1–3` 159M; `round4` 473M (frames 399M, v4 MP4 31M on Drive §5, testclip 7.4M, wavs 14M); `frames/` 132M; `out/` 26M (v4 deliverables incl. SRT + master mix) | Superseded engine outputs | Delete all frame PNGs + intermediate wavs (≈1.15 GB). Keep `out/`, the 3 render MP4s + `drive_uploads.json`, `BAO_CAO.md`, package JSONs. `round1–3`: delete frames/wavs, keep any .mp4/.json |
| `v1/`, `v2/`, `v3/` (Eiffel loop) | 32/35/44 MB | Keyframe images + `out/*.mp4` + `package_*.json` + narration/transcript. v1/v2/v3 MP4s uploaded per memory notes (IDs 11xdWc…, 17cjr56…, 1qfKSv6…) | Superseded loop | Delete keyframes/narration wavs, keep MP4 + package + eval JSONs (≈55 MB, estimate) |
| `v4/` (Eiffel v4 + nested `v5/`) | 244 MB | `frames/` 32M, `audio_tmp/` 29M, `v5/frames/` 148M, `v5/out/` 20M, `out/` 16M. v5 MP4 on Drive (§5) | Superseded loop | Delete `frames/`, `audio_tmp/`, `v5/frames/` (209 MB). Keep `out/`, `v5/out/`, scripts/JSONs |
| `motion_test/`, `motion_test_v4–v9` | 145 MB | Motion-test iterations v3–v9: `frames/` + MP4 + `motion_report.json` + sheets. No Drive records found in dirs | Superseded iterations | Delete `frames/` only (≈120 MB est.). KEEP all MP4s + reports (Drive status unverified — local-only until proven otherwise) |
| `camera_test_v9/`, `scene_test_v9/` | 75 + 53 MB | Camera/scene test clips: `frames/` + MP4 + measurement JSONs | Evidence | Delete `frames/` (≈110 MB est.). KEEP MP4s + JSONs |
| `camera_audit/` | 32 MB | W8 audit: `CAMERA_AUDIT_W8.md` + measurements + `anomaly_sheet.png` + `sequences/` 30M (re-renderable audit frames) + `headscan_*` (discarded method, kept as record) | Evidence | Delete `sequences/` + `headscan_tmp/` (30 MB). KEEP report + JSONs + sheets |
| `visual_recovery/` | 113 MB | W1–W9 evidence: `proof_clips/frames` 82M + `frames_zeus` 20M (behind the 5 delivered MP4s, all on Drive); `proofs_A/B/W*` sheets ~7M; `probe_job_ep1_p9/` 3.8M (P9 probe incl. frames 3.4M); reports + `INTEGRATION_PLAN.md` + coverage files | Current evidence | Delete `proof_clips/frames/`, `proof_clips/frames_zeus/` (102 MB). KEEP MP4s + manifests + all reports/proofs/probe job |
| `affiliate_integration/` | 17 MB | Slice jobs + S9/S8 fix evidence + reports + `drive_folders.json`; MP4s incl. local s9fix copies; fixed export on Drive (§5). Affiliate PAUSED | Paused-work evidence | **KEEP all** — resume needs the verification evidence; tiny |
| `affiliate_fixtures/` | 5.0 MB | Synthetic fixtures (`synthetic_product_demo.mp4`, `fixture.mp4`, `silence_5s.wav`, `chinese_demo.mp3`, previews) + `generate_fixture.py` (regenerable) + proof scripts/results | Paused-work fixtures | **KEEP all** — flagged §7; regenerable but resume-ready as-is |
| `audit_animation*`, `character_sheet*`, `head_ratio_comparison/`, `stickman_v4/`, `shot_test_v7/`, `stage3_qa/`, `engine_stage3/`, `test_c_diag/`, `v1_phase_b/` | ~30 MB combined | Audit scripts + measurement JSONs + evidence sheets/PDFs from v4–v9 animation work and Stage 3 | Evidence, small | KEEP all (delete `__pycache__/` only, negligible) |
| Root: 15 `*.md` reports, 3 `.py` QA tools, 3 `.json`, 1 log | <0.5 MB | The BAO_CAO audit trail + `transcribe_check.py`, `evaluate_qa2.py`, `build_comparison.py` | Evidence/tools | KEEP all |
| `drive_review/` (outside acceptance_loop) | 12 MB | V5.1 Drive review: `tong_hop_video_ai.md` + `episode01/` + `root_rig_v50/` + `v51_final/` (transcripts + summaries; source of the TTS cut-off diagnosis) | Evidence | KEEP |
| `drive_drafts/`, `overnight/` | 76 KB | Drive manifest + V50 docs + overnight verification notes | Evidence | KEEP |

## 7. KEEP / DELETE table + recoverable total

| Action | Items | Recoverable |
|---|---|---|
| DELETE (safe: Drive-backed or regenerable) | jobs/ trims (frames/audio/voices/storyboards) + aborted/failed/analysis dirs; product_proof trims + failed/abandoned/analysis dirs; test_chiec_vi frames/wavs; v1–v4 frames/audio_tmp; motion/camera/scene frames; camera_audit sequences; visual_recovery proof frames; models/whisper-small | ≈6.9 GB |
| DELETE-CONFIRM (local-only MP4, superseded, no QA/manifest) | `jobs/req_2e1ce3f767ba/` (473 MB), `product_proof/jobs/req_b41aeb9f0315/` (468 MB) | ≈0.94 GB |
| KEEP | All MP4s + JSONs + QA reports in trimmed jobs; zeus_ep01; affiliate dirs (22 MB, paused); all evidence reports/sheets/measurements; drive_review; language_work; data/; venvs; HF cache; upstream reference tree (R1) | — |
| **TOTAL recoverable** | | **≈7.9 GB** (measured per-item; ±0.2 GB rounding). Workspace in scope drops from ≈8.7 GB to ≈0.7 GB + code |

## 8. Flags needing a decision (not mine to make)

1. **DELETE-CONFIRM items (§7):** the two local-only MP4s are superseded
   intermediates with no manifest/QA/Drive record. Evidence says delete;
   the single writer should confirm with the parent before removing the
   only copies.
2. **Affiliate holdings (22 MB):** kept in full because Affiliate is
   PAUSED, not cancelled. If Mai cancels Affiliate outright, the fixtures
   are regenerable and the slice jobs are re-runnable — all 22 MB could go.
3. **`models/whisper-small` deletion** leaves 4 historical manifest.json
   files pointing at a removed path. Harmless (provenance only), but the
   writer should know.
4. **Motion/camera/scene test MP4s:** Drive status unverified (no records
   in their dirs). This report keeps them; a Drive search by filename
   could confirm upload and free a further ~60 MB.
5. **HF cache `medium` model:** usage unverified; do not prune (outside
   workspace, re-download is slow).

## 9. Open questions for R1 / parent

- Does the merged single folder keep `jobs/` inside the repo root (current
  server behaviour writes `jobs/` relative to root), or move job outputs
  to a sibling `outputs/` dir? Either way the trim rule in §3 applies.
- Should trimmed job dirs keep `voices/` (exact TTS takes, 3–7 MB each)
  for the delivered jobs? This report says no (Drive mix is the record),
  at a saving of ~30 MB.
- `video-upstream/assets/*` (28.7 MB): unreferenced by the runtime, but
  part of the read-only reference tree — R1's tree-level decision.
