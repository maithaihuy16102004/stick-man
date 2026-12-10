# VEBAY Signature (V23.1 Unified System) — 5-Episode Batch Audit Report

## 1. Unified Architecture & Verification Summary

- **Unified System:** Combined `3D Shaded-Relief NASA Earth` + `Multi-Scale Satellite Maps` + `@GeoGlobeTales`/`@VaryKhamPha`/`@MapMath` borders & Chaikin ocean splines + `@editornhieuchuyen` 4-step breadcrumbs, crawled archival photos, split-flap counters, comparison bars, checklists & horizontal timelines + `VieNeu-TTS` (`Hải Đăng`) + V23.1 dynamic SFX ducking + V23.1 Phase A/B/C Body-Shot Director under a single preset (`vebay_signature`, `--profile D`).
- **Core Engine Files Modified:**
  - `d:\stick-man\engine\editor_nhieuchuyen\tokens.py`: `wrap_text` unit-keep tokenization (`_NUM_UNIT_TOKENS`, `_tokenize_keep_units`) and 2-line tail balance.
  - `d:\stick-man\engine\editor_nhieuchuyen\map_tiles_and_osm.py`: `_draw_dashed_path` IEEE-754 infinite-loop guard, Phase A `camera_duration` ease + `auto_phase_a_push`, pin-to-pin collision avoidance (`placed_pin_boxes`), `occlude_box`/`occlude_alpha` backdrop scrim behind Phase B widgets, `t_sw` Phase C calming.
  - `d:\stick-man\engine\editor_nhieuchuyen\canvases_and_widgets.py`: `compute_widget_bounds`, staggered Phase B widget reveals, dark cards on dark canvas for split-flap counters and `_draw_timeline_nodes`, tightened `radial_zoom_blur_transition`.
  - `d:\stick-man\engine\editor_nhieuchuyen\renderer.py`: `body_director` (`v23_1`) `setup/accent/settle` phase compiler and `widget["delay"]` for `>3.8s` `SHOT_02+`, per-shot `visual_mode`, `occlude_box`/`occlude_alpha` wiring, and `radial_zoom_blur` 4..8 frame cap.
- **Automated Regression Suite (Post-Final-Edit):**
  - Command: `d:\stick-man\.venv\Scripts\python.exe -m unittest tests.test_editor_nhieuchuyen tests.test_studio_preset_api backend.test_local_studio_api -v`
  - Result: **`Ran 87 tests in 27.288s, OK`** (`0` failures, `0` errors).

---

## 2. Master MP4 Summary Table (`1080x1920 @ 60fps`, `vebay_signature --profile D`)

| Episode | V23 Run ID (`iter_02`) | Duration (s) | Size (Bytes) | Bitrate (bps) | Audio (LUFS / dBTP / Mod dB / Clip) | Hard Flags | Static Streak Max (s) | Events / Per 10s | SFX Masking VO (s) | Artifact Gate | Human Review |
| :--- | :--- | ---: | ---: | ---: | :--- | :--- | ---: | :--- | ---: | :--- | :--- |
| `EP_069_SUBSEA_CABLE_BLACKOUT` | `V23_EP069_SIG_20261208_015700` | `41.666708` | `94406586` | `18126046` | `-13.8 LUFS` / `-1.4 dBTP` / `7.554 dB` / `0` | `[]` | `4.0` | `28` / `6.72` (`hook=4`) | `0.25` | `approved` (`12/12`, `0` findings) | `pending` |
| `EP_068_AMOC_COLD_EUROPE` | `V23_EP068_SIG_20261208` | `33.800000` | `76490798` | `18104330` | `-13.8 LUFS` / `-1.2 dBTP` / `7.298 dB` / `0` | `[]` | `3.4` | `28` / `8.284` (`hook=3`) | `0.4` | `approved` (`12/12`, `0` findings) | `pending` |
| `EP_067_ARCTIC_SHORTCUT_2026` | `V23_EP067_SIG_20261208` | `36.066708` | `81952702` | `18178027` | `-13.8 LUFS` / `-1.4 dBTP` / `7.799 dB` / `0` | `[]` | `3.6` | `20` / `5.545` (`hook=1`) | `0.35` | `approved` (`12/12`, `0` findings) | `pending` |
| `EP_066_SOLAR_SUPERSTORM` | `V23_EP066_SIG_20261208` | `42.600000` | `96540969` | `18129759` | `-13.8 LUFS` / `-1.4 dBTP` / `7.876 dB` / `0` | `[]` | `3.6` | `25` / `5.869` (`hook=1`) | `0.15` | `approved` (`12/12`, `0` findings) | `pending` |
| `EP_064_TSUSHIMA_1905` | `V23_EP064_SIG_20261208` | `37.383333` | `84650774` | `18115190` | `-13.8 LUFS` / `-1.3 dBTP` / `8.274 dB` / `0` | `[]` | `3.2` (`passive=3.5`) | `28` / `7.49` (`hook=3`) | `0.6` | `approved` (`12/12`, `0` findings) | `pending` |

All 5 renders are below `59.5s`, encode stereo AAC `48000 Hz`, and pass `validate_qa_verdict.py` with `claimed=approved effective=approved`.

---

## 3. Per-Episode Artifact, Canary & Provenance Audit

### 3.1 `EP_069_SUBSEA_CABLE_BLACKOUT`
- **Master MP4:** `D:\stick-man\episodes\EP_069_SUBSEA_CABLE_BLACKOUT\renders\VEBAY_EP069_Subsea_Cable_Blackout_Signature_1080p60.mp4`
- **SHA-256:** `e0a091ce913cf7cd45052fc23b690ac707329bc0d6e31a5d7e6fb4aadbc7c01f`
- **QA Run:** `reports/qa_runs/V23_EP069_SIG_20261208_015700/iter_02`
- **Vision Canaries (5/5 Verified):**
  - `safezone_pages/safezone_hook.jpg`: `MFCNGHR3`
  - `safezone_pages/safezone_01.jpg`: `JKF4VYFH`
  - `safezone_pages/safezone_02.jpg`: `JCG7AFYJ`
  - `safezone_pages/safezone_03.jpg`: `UHQF4U9Y`
  - `safezone_pages/safezone_04.jpg`: `CKN3UQY9`
- **Open-Licensed Provenance:** `ISS-66_Atmospheric_plume_from_2022_Hunga_Tonga_eruption_-_edited.jpg` (Public domain, NASA ISS); `20140311_Cable-Layer_SUBARU_at_Port_of_Keelung.jpg` (CC BY-SA 4.0, Wikimedia Commons); NASA Blue Marble Shaded Relief Bathymetry. Zero `RIGHTS_PENDING` assets.

### 3.2 `EP_068_AMOC_COLD_EUROPE`
- **Master MP4:** `D:\stick-man\episodes\EP_068_AMOC_COLD_EUROPE\renders\VEBAY_EP068_AMOC_Cold_Europe_Signature_1080p60.mp4`
- **SHA-256:** `84f669f15e71de718246318e9a969ae2235fa1110cfbdd24e056536ef78191ef`
- **QA Run:** `reports/qa_runs/V23_EP068_SIG_20261208/iter_02`
- **Vision Canaries (5/5 Verified):**
  - `safezone_pages/safezone_hook.jpg`: `DT9MQTWK`
  - `safezone_pages/safezone_01.jpg`: `QKD9MUK7`
  - `safezone_pages/safezone_02.jpg`: `MEKMR9AT`
  - `safezone_pages/safezone_03.jpg`: `DVXW4HKG`
  - `safezone_pages/safezone_04.jpg`: `FCUMNRYG`
- **Open-Licensed Provenance:** `Early_Melt_on_the_Greenland_Ice_Sheet_(33354485670).jpg` (Public domain, NASA Goddard); `Snow-Snjór_in_Reykjavik_(6756402353).jpg` (CC BY-SA 2.0, Wikimedia Commons); NASA Blue Marble + Natural Earth `GRL`. Zero `RIGHTS_PENDING` assets.

### 3.3 `EP_067_ARCTIC_SHORTCUT_2026`
- **Master MP4:** `D:\stick-man\episodes\EP_067_ARCTIC_SHORTCUT_2026\renders\VEBAY_EP067_Arctic_Shortcut_2026_Signature_1080p60.mp4`
- **SHA-256:** `82f08553b23d94890ce684d68f3d9c43dc4bf63031333c9788fc23d0b90fcba4`
- **QA Run:** `reports/qa_runs/V23_EP067_SIG_20261208/iter_02`
- **Key Fixes Applied:** Continuous `+191.2/+187.5` Bering Strait antimeridian waypoints, lowered `globe_cy`, separated `FELIXSTOWE` and `ROTTERDAM · GDANSK` pins, shortened `quote_lead`.
- **Vision Canaries (5/5 Verified):**
  - `safezone_pages/safezone_hook.jpg`: `3PNDWAHA`
  - `safezone_pages/safezone_01.jpg`: `E9AEF9CN`
  - `safezone_pages/safezone_02.jpg`: `393W9EQW`
  - `safezone_pages/safezone_03.jpg`: `KQVACYDF`
  - `safezone_pages/safezone_04.jpg`: `7TMKTKRN`
- **Open-Licensed Provenance:** `Busan_Container_Terminal_2006.jpg` (CC BY-SA 4.0, Wikimedia Commons); `Icebreaker_Krasin._Ледокол_"Красин".jpg` (CC BY-SA 2.0, Wikimedia Commons); NASA Blue Marble + Natural Earth `KOR`. Zero `RIGHTS_PENDING` assets.

### 3.4 `EP_066_SOLAR_SUPERSTORM`
- **Master MP4:** `D:\stick-man\episodes\EP_066_SOLAR_SUPERSTORM\renders\VEBAY_EP066_Solar_Superstorm_Signature_1080p60.mp4`
- **SHA-256:** `e4eb20388f19182188ee342d612d7d887f009e91d4c13e344b84eaeba65eef83`
- **QA Run:** `reports/qa_runs/V23_EP066_SIG_20261208/iter_02`
- **Key Fixes Applied:** Breadcrumb chapters `["SAI SỐ GPS", "BỨC XẠ", "BÃO CME", "LƯỚI ĐIỆN"]`, `globe_cy=0.56` placing headlines cleanly over dark space, per-shot satellite/grid Phase A arcs and unique camera pushes.
- **Vision Canaries (5/5 Verified):**
  - `safezone_pages/safezone_hook.jpg`: `YKMEMTMY`
  - `safezone_pages/safezone_01.jpg`: `AX4AXFYR`
  - `safezone_pages/safezone_02.jpg`: `UWFEYVDA`
  - `safezone_pages/safezone_03.jpg`: `WVC4MTV3`
  - `safezone_pages/safezone_04.jpg`: `YXCK9KAW`
- **Open-Licensed Provenance:** `NASA's_SDO_Captures_a_February_Solar_Flare_Triple_Play_(SVS14536_-_February_Triple_Play_Still).jpg` (Public domain, NASA SDO/SVS); `Aurora_Australis_From_ISS.JPG` (Public domain, NASA ISS); NASA Blue Marble. Zero `RIGHTS_PENDING` assets.

### 3.5 `EP_064_TSUSHIMA_1905`
- **Master MP4:** `D:\stick-man\episodes\EP_064_TSUSHIMA_1905\renders\VEBAY_EP064_Tsushima_1905_Signature_1080p60.mp4`
- **SHA-256:** `f42be02ddbda453796007fde666914da4713829460894bda6b0ce1a62aef25cf`
- **QA Run:** `reports/qa_runs/V23_EP064_SIG_20261208/iter_02`
- **Key Fixes Applied & Border/Geography Integrity:** 21 hydrographic ocean waypoints avoiding Denmark, Madagascar, and Indonesia land; breadcrumbs `["XUẤT PHÁT", "CAM RANH", "HẢI CHIẾN", "KẾT CỤC"]`; shortened `SHOT_07` `quote_lead`; `SHOT_06` `inset_map` (`box=[0.11, 0.40, 0.35, 0.185]`) separated cleanly above `horizontal_node_timeline` (`y=0.635`); 1905 `RUS`/`JPN` borders only, zero Vietnam country borders, using point pin `"CAM RANH (VIỆT NAM NGÀY NAY)"` + borderless bay inset.
- **Vision Canaries (5/5 Verified):**
  - `safezone_pages/safezone_hook.jpg`: `NGWVNU4N`
  - `safezone_pages/safezone_01.jpg`: `AQRFAFQ4`
  - `safezone_pages/safezone_02.jpg`: `FNDWKWG3`
  - `safezone_pages/safezone_03.jpg`: `GHAYVFNM`
  - `safezone_pages/safezone_04.jpg`: `WTUKHFXH`
- **Open-Licensed Provenance:** `Battleship_Orel.jpg`, `Japanese_battleship_Mikasa.jpg`, `OryolDamaged03.jpg` (all Public domain, Wikimedia Commons); NASA Blue Marble + EOX Sentinel-2 Cloudless (`CC BY 4.0`) + Natural Earth `RUS`/`JPN`. Zero `RIGHTS_PENDING` assets.

---

## 4. Human Review Gate Commands (`HUMAN_REVIEW_PENDING`)

Per V23 protocol, Human Review remains `pending` (`tools/record_human_review.py --pending`) until a human watcher reviews video + audio on real speakers/headphones and runs the interactive recorder:

```powershell
python tools/record_human_review.py --run-dir "reports/qa_runs/V23_EP069_SIG_20261208_015700/iter_02"
python tools/record_human_review.py --run-dir "reports/qa_runs/V23_EP068_SIG_20261208/iter_02"
python tools/record_human_review.py --run-dir "reports/qa_runs/V23_EP067_SIG_20261208/iter_02"
python tools/record_human_review.py --run-dir "reports/qa_runs/V23_EP066_SIG_20261208/iter_02"
python tools/record_human_review.py --run-dir "reports/qa_runs/V23_EP064_SIG_20261208/iter_02"
```

---

## 5. Google Drive Uploads (`1__WSlg21KsTiq3ELrXcSWGm3cYRyqsag`)

Destination folder: `https://drive.google.com/drive/folders/1__WSlg21KsTiq3ELrXcSWGm3cYRyqsag`

| Artifact | Drive File ID | Drive Size | Type | Verified Drive URL |
| :--- | :--- | ---: | :--- | :--- |
| `VEBAY_EP069_Subsea_Cable_Blackout_Signature_1080p60.mp4` | `1A-FYuJPk7cvT4Hi3N5zJLmm6jLHLSGr-` | `90.0 MB` | `video/mp4` | https://drive.google.com/file/d/1A-FYuJPk7cvT4Hi3N5zJLmm6jLHLSGr-/view?usp=drivesdk |
| `VEBAY_EP068_AMOC_Cold_Europe_Signature_1080p60.mp4` | `1RIx2mGprwqe7R0xDMeZpn02dMlpuIcG0` | `72.9 MB` | `video/mp4` | https://drive.google.com/file/d/1RIx2mGprwqe7R0xDMeZpn02dMlpuIcG0/view?usp=drivesdk |
| `VEBAY_EP067_Arctic_Shortcut_2026_Signature_1080p60.mp4` | `1u-gKVXv_vKNhfq92GwBB5lLo6RltiH2Q` | `78.2 MB` | `video/mp4` | https://drive.google.com/file/d/1u-gKVXv_vKNhfq92GwBB5lLo6RltiH2Q/view?usp=drivesdk |
| `VEBAY_EP066_Solar_Superstorm_Signature_1080p60.mp4` | `1PQVp3TgKbq5IylJTnsJ_um7QZeizDrMa` | `92.1 MB` | `video/mp4` | https://drive.google.com/file/d/1PQVp3TgKbq5IylJTnsJ_um7QZeizDrMa/view?usp=drivesdk |
| `VEBAY_EP064_Tsushima_1905_Signature_1080p60.mp4` | `1ppioaYyefkgBTNnC8iFZ2IJspi12seZA` | `80.7 MB` | `video/mp4` | https://drive.google.com/file/d/1ppioaYyefkgBTNnC8iFZ2IJspi12seZA/view?usp=drivesdk |
| `VEBAY_Signature_5_Episodes_Batch_Audit_Report.md` | `1jG1HUX0qc6es7XaLmt_yZvdvgTOa5vUk` | `text/markdown` | `text/markdown` | https://docs.google.com/document/d/1jG1HUX0qc6es7XaLmt_yZvdvgTOa5vUk/edit?usp=drivesdk&ouid=105265785706870172934&rtpof=true&sd=true |

Owner verified via `gdrive readonly info`: `minhdzvcl752011@gmail.com`.
