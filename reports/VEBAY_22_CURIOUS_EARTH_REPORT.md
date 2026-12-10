# VEBAY 22.0 ("Curious Earth") — Architecture, Country Flag Fix, Layout QA & Multi-Episode Verification Report

## 1. Executive Summary
VEBAY 22.0 transitions the engine from the dark TV-news documentary look (`noir_documentary`) to **"Curious Earth"**: sky-azure oceans (`#1769AA` / `#35B8E5`), sunlit emerald terrain (`#83C96A`), cream-card badges (`#FFFDF5`), Sentence-case `Baloo 2` display typography paired with `Be Vietnam Pro` body copy, modular 2x-supersampled toybook vector sprites and scientific diagrams, playful musical SFX v4, and mandatory expressive Vietnamese voice **Hải Đăng (`VieNeuAI v3turbo`)**.

Following inspection of the first V22 renders, two targeted post-render QA passes resolved missing national flags and layout collisions:
1. **Restored Dual Country Flag System (`territory_texture` + `72px` Round Medallions):**
   - Enabled sovereign flag texture fills inside Natural Earth country polygons (`flag_render_mode: "territory_texture"`, `show_polygon_flag_texture: true`, `flag_territory_alpha: 0.52–0.54`) paired with enlarged `72px` circular flag medallions (`show_round_flag_badge: true`, `#FFFDF5` cream pills, `SOFT_POP` spring scaling, `EllipsoidalOccluder` backface culling, `badgeCanvasScale >= 0.64`).
   - Added missing country entries and sourced flag assets (`CHL` & `NZL` in `EP_V19_PREVIEW_A_POINT_NEMO`; `IDN` alongside `MYS`/`SGP` in `EP_V19_PREVIEW_B_MALACCA`).
   - Prevented multi-island WebGL layer blowups (`flagOverlayBatches` capping each country to primary mainland + 1 combined distant-island cluster) and eliminated headless Chromium RAF shard stalls via conditional `35ms` backoff when `!scene.globe.tilesLoaded`.
2. **Post-Flag Visual Layout Fixes (`vebay_editorial_qa` -> `QA_SUBAGENT_APPROVED`):**
   - Extended marker cutaway suppression in `engine/cinematic_earth_web/runtime.js` to check both anchor coordinates (`pt`, `marginPx = 28`) and shifted pill coordinates (`labelPt`, `marginPx = 34`) against per-overlay `cutaway_windows` bounds, and confined Suez canal terminal markers (`PORT_SAID_MARK`, `SUEZ_BAY_MARK`) to `["SHOT_01", "SHOT_02"]` so neither `strait_width_caliper` nor the `MV ZIM KINGSTON` photo is overlapped.
   - Repositioned `COUNTRY_EGY` (`label_lon: 28.5, label_lat: 27.8, label_offset: [-44, 28]`) in `EP_V19_PREVIEW_C_NILE` below `6.650` and cleanly above the Shot 3 Aswan photo.
   - Repositioned `COUNTRY_CHL` (`label_offset: [24, 54]`) and `DUCIE_ISLAND_MARK` (`label_offset: [-14, 36]`) in `EP_V19_PREVIEW_A_POINT_NEMO` cleanly away from `Motu Nui`, `NEMO_TO_MOTU_NUI`, and `KM · Xa đất liền`.

All four `540x960@30` episodes — the three updated previews (`Point Nemo`, `Malacca`, `Nile`) and an **unseen generalization episode (`EP_V22_GENERALIZATION_SUEZ`)** — benchmarked at **`90.0/100`** (`20/20` on Pillars 1–4; `10/20` on Pillar 5 solely due to `540p` preview scale), passed `artistic_status: PASS` with `0` defects, `overzoom: false` across every shot, and strict geographic integrity.

## 2. Shared Engine Changes (Track B Scope)
- **Art Direction Tokens & Preset Config:**
  - `presets/art_direction/curious_earth.json` & `engine/curious_earth_tokens.py`
  - `presets/vebay_master.json` (`art_direction_profile: "curious_earth"`, `cinematic_grade: "curious_earth"`, `country_identity` with `territory_texture` & `72px` round badges, `sfx.event_map`)
  - `engine/editorial_policy.py` & `engine/art_direction_v19.py` (`flag_render_mode` defaulting to `"territory_texture"` at `0.52`, `max_auto_territory_alpha: 0.65`)
- **Dual Country Flags, Cutaway Hygiene & Bright WebGL Globe Runtime:**
  - `engine/cinematic_earth_web/runtime.js` (`flagOverlayBatches` 2-cluster cap per country, `buildRoundFlagGroupCanvas` at `72px`, `badgeCanvasScale >= 0.64`, tight `cutawaySuppression` & `inCutawayZone` covering both country `badgeOffsetPx` and marker `labelOffset`, conditional `35ms` tile-decode backoff)
  - `engine/cinematic_earth_web/index.html` & `engine/cinematic_earth_renderer.py` (embedded SIL OFL `Baloo 2` webfonts, per-overlay `cutaway_windows` bounds for diagrams and documentary photo callouts)
  - `engine/script_country_flags.py` (`iso_a3` lookup by `name`/`display_name`, expanded Vietnamese flag/emblem detection, `territory_texture` + `show_round_flag_badge: True` defaults)
  - `assets/fonts/baloo_2/` (SIL OFL `Baloo2-Regular.ttf`, `Baloo2-Bold.ttf`, `Baloo2-ExtraBold.ttf`, `OFL.txt`, `source.json`)
- **Typography, Bright Grade & Playful Motion:**
  - `engine/overlay_engine.py` (`font(..., display=True)` preferring `Baloo 2`, `"curious_earth"` bright ocean/land color grade, Sentence-case `kinetic_headline` with `ink_navy` contrast halo, `"soft_pop"` easing, `"preserve_case"`)
- **Modular 2x Toybook Vector Sprites & Scientific Diagrams:**
  - `engine/curious_earth_vectors.py` & `engine/editorial_overlays_v18.py` (Curious Earth styling, `ink_navy` radial scrim, pictogram grids in `editorial_stat_hero`, astronaut + ISS in `orbital_altitude_diagram`, ocean life in `ocean_depth_profile`, vertical cargo ship + oasis in `strait_width_caliper`, oasis + droplets in `river_confluence_diagram`)
  - `build_episode.py` (`apply_preset_to_timeline`, `key_phrases_cased`, Sentence-case compact headlines narrowed to the 4 tall `_TALL_CUTAWAY_DIAGRAMS`)
- **Playful Musical SFX v4 & Mandatory Voice:**
  - `engine/sfx_engine.py` (`SFX_SYNTH_VERSION = 4` with `soft_pop`, `marimba_accent`, `water_plop`, `tiny_chime`, `soft_swoosh`, stereo `48000 Hz`)
  - Enforced voice across all 12 shots: **`Hải Đăng` (`VieNeuAI v3turbo`)**, stereo `48000 Hz`, `-13.83..-13.89 LUFS`, `listening_status: AUDIO_LISTENING_PENDING` (automated audio checks verified; human ear check pending).

## 3. Multi-Episode Verification Telemetry (`540p30` Post-Flag & Overlap Fixes)

| Episode | Dur / Frames | Size (bytes) | Video / Audio | Score (`max 100`) | Pillars (`P1..P5`) | Min WCAG | LUFS / Peak / SFX-VO | Tiles (`loaded / missing / overzoom`) | Geo / Hydrography / Disputed |
|---|---:|---:|---|---:|---|---:|---|---|---|
| `EP_V19_PREVIEW_A_POINT_NEMO` | `17.733s` / `532` | `5,373,156` | `540x960@30` H264 / `2ch 48kHz` AAC | **`90.0`** (`PASS` artistic, `0` defects) | `20,20,20,20,10` | `4.82` | `-13.87 LUFS` / `-1.51 dBTP` / `-14.12 dB` | `3,093` / `0` / `[false,false,false]` | `PASS` (`4` records; `CHL`, `NZL`; WGS84 only) |
| `EP_V19_PREVIEW_B_MALACCA` | `17.333s` / `520` | `11,030,240` | `540x960@30` H264 / `2ch 48kHz` AAC | **`90.0`** (`PASS` artistic, `0` defects) | `20,20,20,20,10` | `5.02` | `-13.83 LUFS` / `-1.49 dBTP` / `-13.78 dB` | `1,949` / `0` / `[false,false,false]` | `PASS` (`SGP`, `MYS`, `IDN`; `North Borneo` excl.) |
| `EP_V19_PREVIEW_C_NILE` | `16.600s` / `498` | `10,294,317` | `540x960@30` H264 / `2ch 48kHz` AAC | **`90.0`** (`PASS` artistic, `0` defects) | `20,20,20,20,10` | `4.57` | `-13.89 LUFS` / `-2.57 dBTP` / `-14.02 dB` | `1,748` / `0` / `[false,false,false]` | `PASS` (`EGY`,`SDN`,`ETH`; Nile `<= 1.585 km`; `Halayib`, `Tiran`, `Abyei` excl.) |
| `EP_V22_GENERALIZATION_SUEZ` | `18.233s` / `547` | `8,958,151` | `540x960@30` H264 / `2ch 48kHz` AAC | **`90.0`** (`PASS` artistic, `0` defects) | `20,20,20,20,10` | `4.85` | `-13.87 LUFS` / `-2.19 dBTP` / `-13.79 dB` | `2,375` / `0` / `[false,false,false]` | `PASS` (`EGY` + `suez_canal`; `Halayib`, `Tiran` excl.) |

- **TTS Voice Provenance (all 12 shots across 4 episodes):** `provider: "vieneu"`, `mode: "v3turbo"`, `voice_id: "Hải Đăng"`.
- **Unit Test Suite (`python -m unittest discover -s tests`):** **`293` tests passed, `0` failures** (full suite covering Track B + shared tests, including `tests/test_vebay22_curious_earth.py`, `tests/test_script_country_flags.py`, `tests/test_vebay19_art_direction.py`, and `tests/test_studio_preset_api.py`).

## 4. Google Drive Deliverables & QA Status
- **Google Drive Folder:** `https://drive.google.com/drive/folders/1__WSlg21KsTiq3ELrXcSWGm3cYRyqsag`
  - `EP_V22_CURIOUS_EARTH_A_POINT_NEMO_540p.mp4`: **`1nIF_w7SqIq9oE6Tba9D4nZItBfo3w-Dy`** (updated in-place post-fix)
  - `EP_V22_CURIOUS_EARTH_B_MALACCA_540p.mp4`: **`1C5jgYVTD1v33wFetELrHsoYwgmdWQzZT`** (updated in-place)
  - `EP_V22_CURIOUS_EARTH_C_NILE_540p.mp4`: **`19pe2KAK2uovC7QFcba_OerpyiQtigfoV`** (updated in-place post-fix)
  - `EP_V22_CURIOUS_EARTH_D_SUEZ_540p.mp4`: **`1hJu0T7VfsjpuMB4dxdJtDv-z0xXfgC_N`** (updated in-place post-fix)
  - `VEBAY_22_CURIOUS_EARTH_REPORT.md`: **`1iQKTODIfocGKwk8dEd5mR_sJiPfuk2mF`** (updated in-place in `1__WSlg21KsTiq3ELrXcSWGm3cYRyqsag`)
- **`vebay_editorial_qa` Blind 4-Lens Audit (Post-Flag + Overlap Fix):** **`QA_SUBAGENT_APPROVED`** (0 P0/P1/P2 defects remaining across all 4 episodes; Point Nemo, Malacca, Nile, Suez all verified visually clean).
- **Independent Codex CLI QA (`GEMINI.md`):** Logged-in account responded (`OpenAI Codex v0.174.0`, `model: gpt-5.6-sol`, active credits verified via `Pong. Sẵn sàng.`), but shell/tool router failed on this Windows host because `codex-code-mode-host` is missing (`ERROR codex_core::tools::router: error=gRPC code-mode session opening failed: code: 'The service is currently unavailable', message: "The system cannot find the path specified. (os error 3)"`).
