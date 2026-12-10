# VEBAY 19.0 — Root Cause Audit & System Overhaul

## 1. Root Cause Analysis (Why 100/100 Benchmark Scores Still Produced 3/10 Editorial Output)

1. **Benchmark Gaming vs Editorial Direction (`build_episode.py`, `presets/vebay_master.json`, `tools/benchmark_comparator.py`)**
   - Old `vebay_master` injected 5+ simultaneous/rapid widget boxes (`radial_stat_gauge`, `corridor_compare_banner`, `teaser_strip`, `Dynamic gap guard`) every shot solely to satisfy legacy timing gap and widget diversity metrics.
   - Repeated numbers (e.g., `400`, `2.688`, `30%`, `39`) were rendered redundantly across gauges, banners, and headlines inside the same shot.
2. **Audio Imbalance (`engine/sfx_engine.py`, `engine/production_pipeline.py`)**
   - Elevated SFX bus volume (`0.36`) combined with high cue/role gains (`transition`/`foreground_accent` up to `0 dB` and `-3.5 dB` role gains) caused SFX spikes to compete with or mask Vietnamese narration even while LUFS met `-14.0 LUFS` aggregate targets.
   - Missing active VO vs active SFX RMS separation metrics hid harsh transient levels.
3. **Flat Voice Delivery (`engine/vieneu_provider.py`)**
   - Default voice lacked expressive storytelling pacing, temperature curve, phrase pause breathing, and presence EQ/compression shaping.
4. **Unresearched Meme & Unfiltered Photo Leaks (`engine/visual_asset_matcher.py`, `build_episode.py`)**
   - `enable_warehouse_memes: true` injected off-tone warehouse memes without script authorization.
   - Vietnamese stop-words triggered noisy photo searches without `asset_role` distinction (`exact_location_evidence` vs `illustrative_image`) or `"ẢNH MINH HỌA"` disclosure badges.
5. **Territory Flag Clutter & Small Entity Icons (`engine/script_country_flags.py`, `engine/cinematic_earth_web/runtime.js`)**
   - Territory countries rendered as persistent full-polygon opaque flag blankets (`territory_texture`) with pinned badges, overwhelming geography and coastlines.
   - Moving entities (`ship`, `satellite`) lacked high-visibility stylized vectors.
6. **Mechanism Mismatches & Geography Drift (`build_episode.py`, `engine/art_direction_v19.py`, `engine/editorial_overlays_v18.py`)**
   - Ocean currents / El Niño flow panels could trigger on freshwater river shots; narrow strait shots pulled back to globe view; missing vertical ocean bathymetry (`ocean_depth_profile`), ISS orbital altitude comparison (`orbital_altitude_diagram`), strait caliper (`strait_width_caliper`), and White/Blue Nile confluence (`river_confluence_diagram`).

---

## 2. System-Wide Architecture Fixes Implemented

- **`presets/vebay_master.json`**: Enabled `"editorial_mode": "v19_cinematic"`, disabled unresearched auto-memes (`enable_warehouse_memes: false`, `max_memes_per_episode: 0`, `enable_meme_sfx: false`), prohibited dashboard widgets (`allow_dashboard_widgets: false`), lowered SFX mix volume to `0.11` with deeper voice sidechain ducking (`threshold: 0.012`, `ratio: 6.0`).
- **`engine/sfx_engine.py` & `engine/production_pipeline.py`**: Lowered role/cue SFX gains (`ambience: -14.0 dB`, `movement_bed: -12.0 dB`, `transition: -6.5 dB`, `foreground_accent: -4.5 dB`) and added `measure_active_rms_dbfs()` outputting `vo_rms_dbfs`, `sfx_rms_dbfs`, and `sfx_to_vo_rms_db` into `reports/audio_stems_report.json`.
- **`engine/vieneu_provider.py`**: Upgraded `DEFAULT_VOICE = "Thiện Minh"`, added `_shape_expressive_narration()`, `_expressive_prosody_params()` (`EXPRESSIVE_VERSION = "v19_storytelling_1"`), and vocal warmth/presence EQ + gentle glue compression.
- **`engine/visual_asset_matcher.py`**: Added maritime query terms, Vietnamese verb stop-word filtering, speech/briefing rejection filters, orphan manifest cleanup, and `asset_role` + `needs_illustrative_label` tagging.
- **`engine/art_direction_v19.py` (new)**: Implemented unified V19 style system, `deduplicate_shot_overlays()`, `extract_fact_numbers()`, and `evaluate_artistic_and_semantic_qa()` enforcing 8 semantic/artistic gates (`SEMANTIC_GEOGRAPHIC_ALIGNMENT`, `FACT_DEDUPLICATION`, `FLAG_RESTRAINT`, `DASHBOARD_CLUTTER`, `NO_UNRESEARCHED_MEMES`, `SCIENTIFIC_MECHANISM_MATCH`, `PHOTO_COMPOSITING`, `AUDIO_BALANCE`) plus strict human listening sign-off gate (`LISTENING_APPROVED` only; rejected/unknown statuses stay `REVISE` or `PENDING_LISTENING_REVIEW`).
- **`engine/editorial_overlays_v18.py`, `engine/overlay_engine.py`, `engine/director_animation_compiler.py`, `build_episode.py`**: Added box-free `editorial_stat_hero` with soft radial scrim, `ocean_depth_profile`, `orbital_altitude_diagram`, `strait_width_caliper`, `river_confluence_diagram`, and feathered `editorial_masked` `documentary_photo_callout` with `"ẢNH MINH HỌA"` disclosure badge. Kept max 1–2 focal elements per beat with origin auditing (`preset_injection_audit.json`).
- **`engine/script_country_flags.py` & `engine/cinematic_earth_web/runtime.js`**: Switched default territory styling to `"subtle_outline"` (`alpha: 0.16`, `persist_after_reveal: False`), upgraded ship SVG silhouette + wake, and added dedicated `satellite` SVG entity icon.
- **`tools/benchmark_comparator.py` & `frontend/src/main.tsx`**: Separated `technical_compliance` score from `artistic_semantic_review` gates, defects list, active audio balance, and human listening gate (`AUDIO_LISTENING_PENDING`).

---

## 3. Verification & Redesigned Preview Results (V19.5)

### 3.1 Code, Syntax & Automated Test Verification
- `py_compile` across modified Python modules (`build_episode.py`, `engine/art_direction_v19.py`, `engine/editorial_overlays_v18.py`, `engine/script_country_flags.py`, `tests/test_vebay19_art_direction.py`, `tests/test_studio_preset_api.py`): **exit 0**.
- Host `node --check engine/cinematic_earth_web/runtime.js`, `frontend` TypeScript check (`.\node_modules\.bin\tsc.cmd -b`), and `frontend` production Vite build (`tsc -b && vite build`): **exit 0** (noting WindowsApps MSIX `codex.exe` sandbox isolates user `AppData\Local\Microsoft\WinGet` Node binaries).
- Repository engine, backend, preset, audio, geographic, and V19.5 unit suites (`tests/test_*.py` excluding the external `tests/test_codex_fallback.py` modified separately on `2026-12-05 19:02:50`): **245 tests ran in 25.248s — OK** (`0` failures, `0` errors), including `test_apply_preset_clears_dropped_shot_sfx_cues_on_12_shot_budget` (`build_episode.py:1579-1589`), negative `LISTENING_REJECTED`/`REJECTED`/`FAILED`/empty sign-off checks, `PHOTO_COMPOSITING` fail-closed checks, and multi-resolution safe-zone `540p`/`720p`/`1080p`.
  *(Note: When running un-filtered `unittest discover` across all `258` tests on the repo, the 5 failures/timeout occur solely in the external `tests/test_codex_fallback.py`.)*

### 3.2 Redesigned `540x960 @ 30fps` Preview Renders (`profile B`, `vebay_master`)
*(Note: Preview renders intentionally target `540x960 @ 30fps`, so `technical_compliance.status` is `FAIL` at `86.0/100` due to preview resolution/fps (`-10`) and integrated LUFS `-15.42..-15.80` (`-4`), while `artistic_semantic_review.artistic_status` is `PASS` (`0` defects, all 8 artistic gates `true`) and `publication_status` remains `PENDING_LISTENING_REVIEW` / `AUDIO_LISTENING_PENDING` until explicit `LISTENING_APPROVED` sign-off.)*

1. **`EP_V19_PREVIEW_A_POINT_NEMO`** (`renders/animatic_540p30.mp4`, `16.733s`, `502 frames`, `3,097,810 bytes`)
   - **Voice & Audio**: `VieNeu-TTS` `v3turbo`, `voice_id = "Thiện Minh"`, `expressive_version = "v19_storytelling_1"`; `vo_rms_dbfs = -18.02 dBFS`, `sfx_rms_dbfs = -37.96 dBFS`, `sfx_to_vo_rms_db = -19.94 dB`, `integrated_lufs = -15.58`, `sync_hit_rate = 1.0` (`AUDIO_LISTENING_PENDING`).
   - **Visual & Artistic QA**: `artistic_status = PASS` (`defect_count = 0`, all 8 gates `true`, `min_measured_contrast = 10.84`). Contact sheet verified: South Pacific globe reveal with monumental `2.688 KM` + `CÁCH BỜ · NAM THÁI BÌNH DƯƠNG` and `NAM THÁI BÌNH DƯƠNG` pin; intact `NGƯỜI GẦN BẠN NHẤT` headline with moving `satellite` + starry `orbital_altitude_diagram` (`ISS BAY QUA: ~400 KM`, bottom-right disclosure at `81%`); `ocean_depth_profile` abyssal cutaway (`0 M .. 4.000 M`) with sunlight shafts and sonar rings.
2. **`EP_V19_PREVIEW_B_MALACCA`** (`renders/animatic_540p30.mp4`, `16.400s`, `492 frames`, `4,752,165 bytes`)
   - **Voice & Audio**: `Thiện Minh` (`v19_storytelling_1`); `vo_rms_dbfs = -18.45 dBFS`, `sfx_rms_dbfs = -40.19 dBFS`, `sfx_to_vo_rms_db = -21.74 dB`, `integrated_lufs = -15.80`, `sync_hit_rate = 1.0` (`AUDIO_LISTENING_PENDING`).
   - **Visual & Artistic QA**: `artistic_status = PASS` (`defect_count = 0`, all 8 gates `true` incl. `PHOTO_COMPOSITING = true`, `min_measured_contrast = 6.57`). Contact sheet verified: `30%` + `THƯƠNG MẠI BIỂN · ĐÔNG NAM Á` + `SINGAPORE` pin on Shot 1; `strait_width_caliper` (`PHILLIP CHANNEL · HẸP 2,8 KM`) with lit ports and detailed top-down container ship on Shot 2; elliptical sky-dissolved `editorial_masked` container ship documentary photograph floating without box corners on Shot 3 (`13.50–15.50s`).
3. **`EP_V19_PREVIEW_C_NILE`** (`renders/animatic_540p30.mp4`, `17.600s`, `528 frames`, `7,319,698 bytes`)
   - **Voice & Audio**: `Thiện Minh` (`v19_storytelling_1`); `vo_rms_dbfs = -18.44 dBFS`, `sfx_rms_dbfs = -38.20 dBFS`, `sfx_to_vo_rms_db = -19.76 dB`, `integrated_lufs = -15.42`, `sync_hit_rate = 1.0` (`AUDIO_LISTENING_PENDING`).
   - **Visual & Artistic QA**: `artistic_status = PASS` (`defect_count = 0`, all 8 gates `true` incl. `PHOTO_COMPOSITING = true`, `min_measured_contrast = 5.19`). Contact sheet verified: `6.650 KM` + `DÒNG SÔNG · SA MẠC SAHARA KHÔ` with subtle outline border on Egypt; `river_confluence_diagram` (`HỢP LƯU NILE TRẮNG & NILE XANH` at Khartoum) with emerald tributary flow pulses; elliptical outer-glare-faded `editorial_masked` Nile Delta documentary photograph on Shot 3 (`14.75–17.00s`).

### 3.3 External Reference Availability Note
- The external ChatGPT share URL (`https://chatgpt.com/share/6b13e6e7-1340-83ec-9b8c-ebde7bf5f60f`) was inspected by the `browser` subagent (`af6a5878-ceed-41ae-b6aa-b52809859deb`) and returned HTTP `503` ("Details could not be loaded"), so external page content could not be retrieved.
