# VEBAY 21.0 — Motion Continuity, Geographic Fidelity & Scientific Scale Audit Report

**Date:** 2026-12-05  
**Scope:** Preview V21 Re-renders (`540×960 @ 30fps`, preset `vebay_master`, profile `B`)  
**Episodes:**
- `EP_V19_PREVIEW_A_POINT_NEMO` (`episodes/EP_V19_PREVIEW_A_POINT_NEMO/renders/animatic_540p30.mp4`)
- `EP_V19_PREVIEW_B_MALACCA` (`episodes/EP_V19_PREVIEW_B_MALACCA/renders/animatic_540p30.mp4`)
- `EP_V19_PREVIEW_C_NILE` (`episodes/EP_V19_PREVIEW_C_NILE/renders/animatic_540p30.mp4`)

---

## 1. Root Causes Fixed from V20 (6.17/10 → V21 Upgrade)

| Defect Class in V20 Audit | Root Cause in Pipeline / Episode Data | V21 Fix Implemented |
|---|---|---|
| **P0 — Nile straight-line geometry deviation** | Manual 9-point polyline + Chaikin smoothing in runtime (`smooth=True`) + no river centerline audit | Downloaded & verified Natural Earth 10m `ne_10m_rivers_lake_centerlines.geojson` (`v5.1.2`); implemented `engine/hydrography_paths.py`, disabled Chaikin smoothing on `river` / `RIVER_PATH`, added `GEOGRAPHIC_PATH_FIDELITY` gate (`max_deviation_km <= 5.0 km`). |
| **P0 — Fabricated Nile photo pin & Planet Labs map-on-map** | Projected map coords heuristically onto non-geolocated photo & accepted vertical/map imagery | Added provenance `geolocation_class` classification (`EXACT_GEOLOCATED_EVIDENCE` vs `GENERAL_ILLUSTRATION`), rejected map/satellite cutouts & tall portraits (`width < 1.15 * height`), replaced Nile asset with landscape `Aswan_Nile_R01.jpg` (`Marc Ryckaert (MJJR) (CC BY 3.0)`), zero fabricated pin. |
| **P0/P1 — Hard shot-boundary jumps & vanishing closing frames** | 1-frame snap transitions (`0.5` cutoff) and early overlay fade-outs before `end = 1.0` | Cross-blended `whip_pan`/`impact_zoom` across `[0.36..0.64]`; preserved finale `primary_hero`/`supporting_proof`/`pin_label` via `transition_out: "hold"` through `progress <= 1.001` with `badge_reveal` heartbeats. |
| **P0/P1 — Non-linear Ocean Depth / Compressed Orbital Diagram** | Exaggerated Eiffel silhouette (~30% tank height vs `330 m / 4.000 m`) & ambiguous ISS orbit arc | Added linear scale mapper (`330 m / 4.000 m = 0.0825`) + `"330 M · EIFFEL"` + Mir/ISS wreck; added explicit disclosure `"TỶ LỆ NÉN MINH HỌA (400 KM VS 2.688 KM)"` and frosted backdrop (`0%` orbital route bleed). |
| **P1 — Point Nemo empty ocean & Malacca label collisions / box halo** | Missing `2.688 km` outer island geodesic measurements; overlapping `Singapore`/`Phillip Channel`; faint square box on ship photo | Added NOAA/Lukatela verified `point_nemo_anchors.json` + 3 geodesic dashed radials (`Ducie`, `Motu Nui`, `Maher`); separated `Singapore` & `Phillip Channel` labels; verified `0` post-Chaikin land hits on 11-pt Malacca lane; tightened feathered mask & frosted stage blur (`>= 0.032w`). |

---

## 2. Objective Per-Episode Metrics (Measured Directly from V21 Renders)

### A. `EP_V19_PREVIEW_A_POINT_NEMO`
- **Media (`ffprobe`):** `540×960`, `30/1 fps`, `484 frames`, `16.133 s`, `3,444,468 bytes` (`h264` video + `aac` `2 ch` `48000 Hz` audio)
- **Benchmark (`vebay_master`):** `90.0 / 100.0` (`20/20` visual density, `20/20` motion smoothness, `20/20` AV sync & SFX, `20/20` contrast & safe-zone; `10/20` delivery preview `540p30` resolution cap), `artistic_status: PASS`, `defect_count: 0`, `min_measured_contrast: 10.73`
- **Voice & Audio:** `provider="vieneu"`, `mode="v3turbo"`, `voice_id="Hải Đăng"` on all 3 shots (`SHOT_01: 4.392s hook_engaging`, `SHOT_02: 6.000s dramatic_reveal`, `SHOT_03: 4.278s finale_payoff`); `integrated_lufs: -14.0 LUFS`, `true_peak_dbtp: -1.8 dBTP`, `sfx_to_vo_rms_db: -11.36 dB`, `listening_status: AUDIO_LISTENING_PENDING`
- **Imagery & Geography:** `satellite.status: PASS`, `overzoom: [false, false, false]`, `loaded_tile_count: 3093`, `missing_tile_count: 0`, `geographic_integrity: PASS`, `geometry_records: 4` (Point Nemo, Đảo Ducie, Motu Nui, Đảo Maher + 3 `2.688 km` NOAA/Lukatela geodesic rays)
- **Frame-to-Frame Motion Stability (`grayscale MAE`):** `mean: 0.991`, `p95: 3.243`, `max: 25.045`; shot boundaries `[150: 3.212, 300: 0.472]`; `last_5_diffs: [0.315, 0.38, 0.347, 0.334, 0.324]`
- **Frame Visual Inspection:** Confirmed 3 geodesic dashed radials (`2.688 km`), `0%` yellow ISS orbit bleed behind `orbital_altitude_diagram`, linear `330 m / 4.000 m` Eiffel scale + Mir/ISS wreck, closing frame holds final depth graphic cleanly.

### B. `EP_V19_PREVIEW_B_MALACCA`
- **Media (`ffprobe`):** `540×960`, `30/1 fps`, `480 frames`, `16.000 s`, `4,964,451 bytes` (`h264` video + `aac` `2 ch` `48000 Hz` audio)
- **Benchmark (`vebay_master`):** `90.0 / 100.0` (`20/20` on 4 pillars, `10/20` preview cap), `artistic_status: PASS`, `defect_count: 0`, `min_measured_contrast: 4.5`
- **Voice & Audio:** `provider="vieneu"`, `mode="v3turbo"`, `voice_id="Hải Đăng"` on all 3 shots (`SHOT_01: 4.687s hook_engaging`, `SHOT_02: 5.648s urgent_climax`, `SHOT_03: 4.773s finale_payoff`); `integrated_lufs: -13.83 LUFS`, `true_peak_dbtp: -1.57 dBTP`, `sfx_to_vo_rms_db: -12.99 dB`, `listening_status: AUDIO_LISTENING_PENDING`
- **Imagery & Geography:** `satellite.status: PASS`, `overzoom: [false, false, false]`, `loaded_tile_count: 1949`, `missing_tile_count: 0`, `geographic_integrity: PASS`, `shipping_routes_checked: 1` (`0` post-Chaikin land hits across all smoothed vertices)
- **Frame-to-Frame Motion Stability (`grayscale MAE`):** `mean: 1.166`, `p95: 2.736`, `max: 4.485`; shot boundaries `[150: 3.968, 300: 1.423]`; `last_5_diffs: [0.362, 0.364, 0.48, 0.351, 0.326]`
- **Frame Visual Inspection:** Confirmed `~30% THƯƠNG MẠI BIỂN`, clean separation of `Singapore` and `Phillip Channel` markers, crisp container ship sprite & wake in Strait water, legible `PHILLIP CHANNEL · HẸP 2,8 KM` caliper diagram, clean oval/feather-masked container ship photo (`© Emmarchcommons (CC BY-SA 4.0)`) without gray box halo, held to final frame.

### C. `EP_V19_PREVIEW_C_NILE`
- **Media (`ffprobe`):** `540×960`, `30/1 fps`, `514 frames`, `17.133 s`, `8,804,134 bytes` (`h264` video + `aac` `2 ch` `48000 Hz` audio)
- **Benchmark (`vebay_master`):** `90.0 / 100.0` (`20/20` on 4 pillars, `10/20` preview cap), `artistic_status: PASS`, `defect_count: 0`, `min_measured_contrast: 7.97`
- **Voice & Audio:** `provider="vieneu"`, `mode="v3turbo"`, `voice_id="Hải Đăng"` on all 3 shots (`SHOT_01: 6.370s hook_engaging`, `SHOT_02: 5.440s dramatic_reveal`, `SHOT_03: 4.440s finale_payoff`); `integrated_lufs: -13.94 LUFS`, `true_peak_dbtp: -2.02 dBTP`, `sfx_to_vo_rms_db: -11.23 dB`, `listening_status: AUDIO_LISTENING_PENDING`
- **Imagery & Geography:** `satellite.status: PASS`, `overzoom: [false, false, false]`, `loaded_tile_count: 2122`, `missing_tile_count: 0`, `geographic_integrity: PASS`, `river_routes_checked: 4`
- **Natural Earth 10m River Centerline Fidelity (`max_deviation_km <= 5.0 km` gate):**
  - `NILE_FULL_TRACE`: `max_deviation_km = 1.585 km`, `rms_deviation_km = 0.379 km` (`894` samples)
  - `WHITE_NILE_BRANCH`: `max_deviation_km = 1.585 km`, `rms_deviation_km = 0.437 km` (`330` samples)
  - `BLUE_NILE_BRANCH`: `max_deviation_km = 1.580 km`, `rms_deviation_km = 0.419 km` (`269` samples)
  - `NILE_MAIN_NORTH`: `max_deviation_km = 1.219 km`, `rms_deviation_km = 0.339 km` (`565` samples)
- **Frame-to-Frame Motion Stability (`grayscale MAE`):** `mean: 3.202`, `p95: 10.414`, `max: 14.26`; shot boundaries `[150: 1.73, 300: 2.215]`; `last_5_diffs: [0.465, 0.49, 0.287, 0.346, 0.173]`
- **Frame Visual Inspection:** Confirmed Natural Earth meandering centerline across Sahara to Nile Delta without shortcut artifacts, Khartoum White+Blue Nile confluence schematic, clean Egypt label spacing, and landscape Aswan felucca river photo (`© Marc Ryckaert (MJJR) (CC BY 3.0)`) with zero fabricated map pin held cleanly to final frame.
