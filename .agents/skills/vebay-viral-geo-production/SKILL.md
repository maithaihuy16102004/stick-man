---
name: vebay-viral-geo-production
description: Use when staging, validating, or rendering VEBAY V23 viral geography and mega-engineering satellite documentaries (river deltas, cross-border enclaves, water bridges, polders, hydroelectric dams, reclaimed airports, antimeridian/Date-Line islands) to guarantee regional ISO3 polygons, non-rail metric Big Stats, Wikimedia rate-limit safety, and mixed-border Vietnam/World separation.
---

# VEBAY Viral Geography & Mega-Engineering Production Playbook

Supplement to `vebay-v23-cinematic-director` for pure-satellite viral geography, hydrological anomaly, border-enclave, and civil-mega-engineering documentaries (`vebay_signature`).

## 1. Country & Coordinate Checklist Before Batch Rendering

Verify every foreign or trans-border episode against `library/maps/natural_earth/ne_10m_admin_0_countries.geojson` and `engine/editor_nhieuchuyen/renderer.py` BEFORE launching `build_episode.py`:

| Domain | Required ISO3 & Flag (`_ISO3_TO_ISO2`) | Coordinates & Framing Rules |
|---|---|---|
| River Deltas & Cross-Border Basins (e.g. Tonle Sap -> ĐBSCL) | `KHM` (`kh`), `VNM` (`vn`) | Keep upstream Cambodia shots (`Phnom Penh`, `Tonle Sap`, `Siem Reap`) locked strictly to `KHM`; strip `"ngay sát Việt Nam"` comparison text via `_COMPARISON_CLAUSE_RE`. Activate `VNM` + Hoàng Sa/Trường Sa ONLY on downstream ĐBSCL/Vietnam overview shots. |
| Border Enclaves (e.g. Baarle-Hertog / Baarle-Nassau) | `BEL` (`be`), `NLD` (`nl`) | Zoom tight (`Z14.5–Z15.2`) over rooftop blocks `(4.9317, 51.4436)` for `SÁT CÔNG TRÌNH`; show provincial border at `Z8.2` (`Antwerp – Bắc Brabant`). Disable transport 3D routes. |
| Continental Relief & Arid Interiors (Australia) | `AUS` (`au`) | Include `AUS` in `_SIG_COUNTRY_GAZETTEER`, `_COUNTRY_FALLBACK_CENTERS`, and `script_preflight.py`. Support Southern Hemisphere (`lat < 0`: Uluru `-25.34`, Lake Eyre `-28.60`, Sydney `-33.86`, Canberra `-35.30`). |
| Civil Water Mega-Structures (Magdeburg, Afsluitdijk, Itaipu) | `DEU` (`de`), `NLD` (`nl`), `BRA` (`br`), `PRY` (`py`) | Ensure `DEU`, `BRA`, `PRY` exist in `_SIG_COUNTRY_GAZETTEER`, `_COUNTRY_FALLBACK_CENTERS`, and `_ISO3_TO_ISO2`. Zoom `Z15` onto exact bridge/spillway/sluice axis (`tilt_deg = 0.0`). |
| Antimeridian / Date-Line Polar Islands (Diomede) | `RUS` (`ru`), `USA` (`us`) | Separate West Big Diomede `(-169.062, 65.785)` vs East Little Diomede `(-168.952, 65.758)`; label clearly as international Bering Strait rather than solely Russian territory. |
| Reclaimed Sea Airports (Kansai / Osaka Bay) | `JPN` (`jp`) | Frame double artificial islands `(135.2328, 34.4342)` at `Z12.8` (`CẤP ĐÔ THỊ`) and terminal/seawall at `Z15.2` (`SÁT CÔNG TRÌNH`), never pulling to Tokyo. |

## 2. Mega-Engineering Metric & Calendar Guards (`_extract_big_stat_spec`)

1. Support domain units beyond rail/maritime metrics:
   - Land reclamation & islands: `HA` (`ha`), `TR. KM²` (`triệu km²`), `KM²` (`km vuông`)
   - Structural volume/mass/depth: `TẤN`, `M³` (`mét khối`), `MM` (`milimet`), `M` (`mét`)
   - Power & grid: `MW` (`megawatt`), `GW`, `HZ` (`hertz`)
   - Climate & currency: `°C` (`độ C`), `TR. EUR` (`triệu euro`), `TỶ EUR`, `TỶ USD`
2. Never treat historical years (`1788`, `1843`, `1930`, `1984`, `1994`, `2003`, `2029`, `2050`), date slashes (`6/2029`, `19/4`), or time qualifiers (`9 tháng` when `%` exists) as Big Stat metrics.

## 3. Wikimedia Rate-Limit & Preflight Discipline

- Stage all episode `IMAGE_URL`s sequentially through `engine/script_link_assets.py` (which uses 1280px Commons thumbnails and honors HTTP `Retry-After` backoff) rather than firing unthrottled parallel Commons API bursts that trigger `HTTP 429`.
- Verify every new batch of scripts in two dry passes before GPU render:
  1. `validate_script_preflight` -> 100% `valid = True`.
  2. Dry-run `_default_signature_nc_plan` -> verify every shot center, zoom tier, pin non-overlap, World `VNM` absence, and extracted Big Stat unit/caption.
