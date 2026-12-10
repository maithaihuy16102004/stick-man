---
name: vebay-v23-cinematic-director
description: Use when planning, preflighting, compiling, rendering, or QA-checking VEBAY V23.3 pure satellite documentaries (`vebay_signature`) — enforces the 4-tier contextual zoom protocol, purposeful camera movement (zero meaningless orbit), strict Vietnam/World coordinate isolation, owner voice lock (`Phất Bậy`), Wikimedia URL unwrapping, and Safe-Zone 20%-68% editorial graphics.
---

# VEBAY V23.3 Cinematic Satellite Director

Standard production playbook for VEBAY pure satellite/3D-globe documentaries (`vebay_signature`, Johnny Harris / RealLifeLore / Vox aesthetic).

## 1. Mandatory Production Flow (Never Bypass)

Always build episodes inside `episodes/<EPISODE_ID>/` through the standard pipeline — never swap in ad-hoc script-specific renderers:

1. **Preflight & Sanitize (`backend/script_preflight.py`):**
   - Run `sanitize_authored_script` + `validate_script_preflight`.
   - Accept pipe `|` or dash `—` shot headers (`SHOT 01 | 00:00–00:05`), unwrap Google redirect URLs (`https://www.google.com/search?q=...`) cleanly to direct `https://upload.wikimedia.org/...` images, and keep `[ZOOM: ...]` tags intact.
   - Strip source citations (`AUDIT NỘI BỘ`) from VO narration and `POPUP` text.
2. **Stage Config & Compile (`engine/universal_script_parser.py`):**
   - `episode_config.json`: `"preset": "vebay_signature"`, `"render_pipeline": "CINEMATIC_EARTH_MAP_ONLY"`, `"character_render_mode": "DISABLED"`, `"audio": {"auto_original_bgm": true}`.
   - `parse_script(folder)` parses VO, `HÌNH ẢNH`, `POPUP`, `SFX`, `MOTION RULE`, `CAMERA RULE`, `ZOOM` tier + `<LOCATION>`, resolves verified `IMAGE_URL`s into `assets/script_links/`, and stages Natural Earth / NASA datasets.
3. **Owner Voice Lock & Audio Timing (`engine/vieneu_provider.py`, `build_episode.py`):**
   - Enforce locked **Giọng chính chủ (`Phất Bậy`)** (`v23_2_multipref_presence_pause`) — fail-fast if owner weights are missing unless `--allow-preset-fallback` is explicitly set.
   - Measure actual WAV duration per shot and lock contiguous 60 fps shot frames (`voice_seconds + tail`), mix stereo 48 kHz BGM bed + SFX with dynamic ducking under VO (`-14 LUFS`, true peak `<= -1.0 dBTP`).
4. **Render & Inspect (`python build_episode.py --episode <ID> --preset vebay_signature --profile D`):**
   - Outputs `renders/<EPISODE_ID>_vebay_signature.mp4` (`1080x1920`, `60 fps`, `Full-HD sharpness lock min_texel_to_pixel_ratio >= 1.0`).
   - Verify with `ffprobe` (`video`, `audio`, duration) and inspect Hook (`0s`), Mid, and Finale frames against Safe-Zone (`20%–68%` Y, `>=16%` right margin, `>=6%` left margin).

## 2. Four-Tier Contextual Zoom Protocol (`[ZOOM: <TIER> | <LOCATION>]`)

Map every shot deterministically from `[ZOOM: <TIER> | <LOCATION>]` (preferring `<LOCATION>` after `|` as hero anchor):

| Tag / Tier | Target Canvas & Provider | Zoom / Range | Use Case |
|---|---|---|---|
| `[ZOOM: ĐỊA CẦU \| ...]` | `globe_3d` (NASA + regional drape) | `3800–4950 km` | Intercontinental corridors, summits, hemispheric arcs |
| `[ZOOM: CẤP KHU VỰC \| ...]` | `satellite_map` (`eox_s2`) | `Z5.4 – Z8.4` | Country overviews, straits, provincial mergers, seas |
| `[ZOOM: CẤP ĐÔ THỊ \| ...]` | `satellite_map` (`esri_world`) | `Z11.6 – Z13.2` | City hubs, bays, skylines, river ports, industrial zones |
| `[ZOOM: SÁT CÔNG TRÌNH \| ...]` | `satellite_map` (`esri_world`) | `Z14.5 – Z15.8` | Capitol roofs, power plants, dams, runways, piers, tiny islands |

When `SÁT CÔNG TRÌNH` is active, disable outer `focus_dimming` (`0.0`), clear distracting polygon tints/routes (`polygons=[]`, `routes=[]`), and keep only **one** crisp hero pin so fine satellite textures stay 100% legible.

## 3. Purposeful Camera Choreography (No Meaningless Orbit)

- **Never cycle camera bearings across shots with modulo math** (`-20° -> +22° -> -14°...`).
- **`overhead_locked` / `slow_push_in` / `SÁT CÔNG TRÌNH`:** Lock `tilt_deg = 0.0`, `bearing_deg = 0.0` (flat nadir hold or straight smooth push-in) unless `CAMERA RULE` explicitly says `gentle_orbit`.
- **`gentle_orbit`:** Reserve for mountain ranges, gorges, bays, or 3D relief showcases (`tilt_deg ~ 20°`, subtle sweep `<= 10°`).
- **Transitions:** Use **Hard Cut** (`transition_in: None`) between consecutive same-region / same-scale shots; use **Whip-Zoom** (`radial_zoom_blur`, 7 frames) strictly on country switches, distance leaps (`>= 4.5°`), major scale dives (`>= 2.6` zoom levels), or `globe_3d` ↔ `satellite_map` cuts.

## 4. Strict Country Lock & World/Vietnam Separation

- **World Episodes / Foreign Shots:** Strip comparative mentions of Vietnam (`"so với Việt Nam"`, `"gấp N lần..."`) and coastal collocations (`"Nam Trung Quốc"`). World episodes MUST NEVER pull camera back to `[110.2, 14.8]` or attach `VNM` polygons, Hoàng Sa, or Trường Sa markers/ovals.
- **Vietnam Urban / Facility Close-Ups (`Z >= 10.5`):** Do NOT clutter urban sites (Ba Đình, Ngọc Hồi, Gia Lâm, Cái Mép, Phước Dinh) with floating ocean ovals (`show_sovereign_archipelagos=False`, `polygons=[]`).
- **Vietnam & Biển Đông Regional Overviews (`Z < 9.5` / Southeast Asia Globe):** Always render full sovereign borders plus clean **Quần đảo Hoàng Sa (Việt Nam)** and **Quần đảo Trường Sa (Việt Nam)** zones with zero duplicate pin overlap.

## 5. Typography, Photos & QA Hygiene

- Zero karaoke subtitles at screen bottom; keep all Editorial Callouts, Big Stat `count_up` numbers, and `side_photo_card` (`IMAGE_URL`) widgets inside **Y `20%–68%`**, left `>=6%`, right `>=16%`.
- Stage Wikimedia images politely via thumbnail fallback (`thumb.wikimedia.org`) to avoid `429 Too Many Requests`, store SHA-256 provenance under `reports/script_link_assets.json`, and clean disposable temp intermediates via `tools/disk_guard.py` or `tools/qa_run_cleanup.py` after verifying final MP4s.
