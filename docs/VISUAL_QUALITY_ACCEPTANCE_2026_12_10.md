# Visual Quality & Context Scale Acceptance — 2026-12-10

Status: **`EP_INFRA_VN_2026_PHU_QUOC_APEC_60FPS_V23_6_2` = `DEVELOPMENT_CANDIDATE` (`PASS`, `HUMAN_REVIEW_PENDING`); `Sông Mã` & `Suwalki` = `BLOCK` (honest Gate 3 evidence/model locks active).**

No files in `frontend/`, `backend/`, or `episodes/*/script.md` were edited. All engine code was frozen prior to rendering at shared `code_sha256`:

- `code_sha256`: `3e8fcc646eeea4151360ec77492e05e95753fe04b44ab14ee804dc01b16ec2c5`
- `delivery_policy_version`: `voice_led_fullhd60_context_scale_v3`
- `protocol`: `VEBAY_V23_5_PRODUCTION_LOCK` (`1080x1920 @ 60fps`)

---

## 1. Verified Engine & Gate Upgrades

- **MapEffect `.glb` Priority & Scale Measurement (`engine/editor_nhieuchuyen/mapeffect_engine/moving_objects_3d.py`):**
  - `_mapeffect_glb_ground_span_m(stem)` distinguishes world-meter cloned `assets/mapeffect/models/*.glb` files (`>= 2.2 m` ground span) from unit-normalized meshes (`may-bay-phan-luc.glb` `1.90` -> `37.0 m`, `tau-cho-hang.glb` `1.90` -> `56.01 m` via `assets/3d/registry.json`).
  - `_lookup_3d_spec` prioritizes all 35 cloned `assets/mapeffect/models/*.glb` stems (`nha-ga-san-bay.glb` `400.0 m`, `ga-metro-tren-cao.glb` `280.0 m`, `thap-van-phong-sieu-cao.glb` `104.0 m`, `xe-container.glb`, `mo-hinh-tau-cao-toc.glb`, `ben-du-thuyen.glb`, `dai-bac.glb`, etc.) while keeping military classes isolated (`tiem_kich_*` -> `vebay_mil_fighter_jet`).
  - Fixed `filter_non_human_assets` workspace root false positive (`d:\stick-man\` matching `-man\`) by validating fields individually instead of concatenating `asset_id + model_path`.
  - `_lift_dark_3d_sprite_contrast` boosts dark olive military sprites (`vebay_mil_battle_tank.glb` `luma=35.95` lifted `> 65.0`) while preserving bright MapEffect meshes (`>= 52.0`).
  - `clamp_asset_size_ratio` aligns continuity blend to `smoothstep(float(cur_zoom) - 11.5)` (`[11.5, 12.5]`).
  - `render_moving_objects_3d_layer` `_draw_one` honors explicit `entity.get("identity_label")` before catalog spec fallback.
- **Visual Context & Surface Validation (`engine/entity_3d/visual_context.py`, `engine/editor_nhieuchuyen/renderer.py`):**
  - `entity_context_errors` accepts explicitly bound local models (`illustrative_model=True`, `model_path`, `identity_label`) while continuing to block unbacked stationary objects (`unverified_building_location`).
  - Added cached Natural Earth 10m land/marine validation (`_natural_earth_land_rings`, `_point_in_ne_ring`, `_point_on_land_ne`, `_point_near_land_ne`) and coastline launcher snap (coastal battery launches lock cleanly to land coastline).
  - Hydrates `assets/mapeffect/objects` and `.glb` metadata with `illustrative_model` and `"MÔ HÌNH 3D MINH HỌA"` / `"MÔ HÌNH MINH HỌA"` captions.
- **Weather, Arrows, Widgets & Editorial Evidence (`geo_locked_weather.py`, `motion_fx_and_typo.py`, `canvases_and_widgets.py`, `editorial_evidence.py`, `qa_release_gate.py`):**
  - Narration-gated weather (`narration is not None`) caps `may_giong_set` at alpha `0.55` and `may_troi`/`suong_mu` at `0.30`.
  - `validate_route_context(arr)` enforced in `render_3d_directional_arrow`.
  - Archive disclosure pill (`#0B1220` / `#FACC15`, e.g., `"TƯ LIỆU APEC VN 2017"`) rendered on archive-tagged photo cards (`SHOT_09`) from `assets/script_links/source.json`.
  - **Regression Suite Verification:** Exact 9-suite run (`160` tests) passed (`Ran 160 tests in 158.001s — OK`) with zero changes to `frontend/` or `backend/`.

---

## 2. Targeted `1080x1920 @ 60fps` Preview Acceptance Matrix

All three targeted clips ran after freeze on identical `code_sha256 = 3e8fcc646eeea4151360ec77492e05e95753fe04b44ab14ee804dc01b16ec2c5`:

| Episode | Rendered Shots | Frames | Video Bytes | `video_sha256` | EBU R128 (`LUFS` / `LRA` / `TP` / Tail) | Gate 1–5 Summary | Release Status |
| :--- | :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| `EP_INFRA_VN_2026_PHU_QUOC_APEC_60FPS_V23_6_2` | `SHOT_04,05,06,08,09` | `2561` | `118,345,330` | `36d7c41d537b4969da43bc8e3a9af56e5884acec77ae7b3241d5f8d245eef663` | `-14.0` / `4.5` / `-2.0` / `-140.0 dBFS` | G1..G5 `PASS`; claims `13/13 VERIFIED`; thumb `475,732` B `PASS`; `blocked_reasons=[]` | **`PASS` (`DEVELOPMENT_CANDIDATE`, `HUMAN_REVIEW_PENDING`)** |
| `EP_DEF_VN_2026_SONG_MA_240KM_60FPS_V23_6_2` | `SHOT_03,04,05` | `1470` | `68,827,406` | `11442acb3a119beef4766ffd16174d2c327b47073ef859085966a2e535eb5985` | `-13.9` / `3.9` / `-1.6` / `-140.0 dBFS` | G1, G2, G4, G5 `PASS`; claims `6/6 VERIFIED`; `visual_context_errors=[]`; G3 `BLOCK` | **`BLOCK`** (`SHOT_03..05.jpg:subject_place_date_review_required`) |
| `EP_GEOPOL_SUWALKI_GAP_NATO_V23_6_2` | `SHOT_03,04,05` | `1486` | `69,077,288` | `61a772999a59df40be43129ebc4d99e9b3a26dcdf0767d8843388d186dc748fe` | `-14.1` / `3.8` / `-1.9` / `-140.0 dBFS` | G1, G2, G4, G5 `PASS`; claims `4/4 VERIFIED`; thumb `740,151` B `PASS`; G3 `BLOCK` | **`BLOCK`** (`sig_map_shot_05:entity[0]:appropriate_military_aircraft_model_required`) |

### Visual Inspection Notes (`contact_sheet_4x4.jpg` + `100%` Native Crops)

- **`Phú Quốc` (`SHOT_04, 05, 06, 08, 09`):** Cloned `may-bay-phan-luc.glb` jet renders over Runway 2 (`SHOT_04`), `nha-ga-san-bay.glb` (`SHOT_05`) and OSRM ĐT.975 orange-gold corridor with `ga-metro-tren-cao.glb` + `mo-hinh-tau-cao-toc.glb` (`SHOT_06`) show crisp lighting and `"PHÓNG ĐẠI HIỂN THỊ"` / `"MÔ HÌNH 3D MINH HỌA"` tags; `SHOT_08` shows Split-Flap Counter plus clean `song_bien` ripples and ocean beacon rings; `SHOT_09` displays `"ĐẶC KHU PHÚ QUỐC"` pin and explicit `"TƯ LIỆU APEC VN 2017"` archive disclosure badge on the press card.
- **`Sông Mã` (`SHOT_03, 04, 05`):** `SHOT_04` launches cleanly from the snapped Đà Nẵng coastline curve onto the naval target ship aligned tangent to trajectory; `SHOT_03` displays the 240 km coastal range ring; `SHOT_05` displays concentric `Tia Chớp 70 KM` / `S-125-VT 100 KM` rings around Gia Lâm. Minor label/card overlap remains visually present at `SHOT_03` (`"240 KM · SÔNG MÃ"` pill edge behind press card) and `SHOT_05` (`"KÝ HIỆU ĐỊNH VỊ"` near `"S-125-VT 100 KM"` badge). Gate 3 stays honestly blocked due to foreign-weapon Wikimedia Commons reference photos (`Kh-35UE`, `USAF Gia Lam`, `Belarusian Pechora-2BM`).
- **`Suwalki` (`SHOT_03, 04, 05`):** `SHOT_03` displays Lithuania overlay polygon, curved orange OSRM highway, and cloned `xe-container.glb` truck aligned tangent to route; `SHOT_04` displays converging red pincer vectors followed by lifted olive tanks (`"MÔ HÌNH 3D MINH HỌA"`) and `"MÔ PHỎNG GIẢ ĐỊNH"`; `SHOT_05` displays Kaliningrad cyan border, `"HẠM ĐỘI BALTIC"` pin, and 360-degree radar sweep with the civilian aircraft model cleanly blocked/omitted by Gate 3.

---

## 3. Google Drive Deliverables (`1GmVa_52UZaBdqisk8yjJ_5Pam4gf4xVn`)

Verified via `gdrive readonly ls 1GmVa_52UZaBdqisk8yjJ_5Pam4gf4xVn --max 200 --json`:

| Deliverable File | Drive File ID | Verified Bytes |
| :--- | :--- | :---: |
| `EP_INFRA_VN_2026_PHU_QUOC_APEC_60FPS_V23_6_2_context_1080p60.mp4` | `1jIMxrtuICNYZK6Arv0Vi7-ha57qmmG5F` | `118,345,330` |
| `EP_INFRA_VN_2026_PHU_QUOC_APEC_60FPS_V23_6_2_contact_sheet_4x4.jpg` | `12M7voU7q7KnARyShZXynRhgb6RxSuUBF` | `695,269` |
| `EP_INFRA_VN_2026_PHU_QUOC_APEC_60FPS_V23_6_2_context_thumbnail_v2.jpg` | `1LKi_VgJzaTG2GXc-lGtrv72dOWGh7_gl` | `475,732` |
| `EP_DEF_VN_2026_SONG_MA_240KM_60FPS_V23_6_2_context_1080p60.mp4` | `1_opYAoOAnkyv0OH14FcG6CpE0ax9-lFH` | `68,827,406` |
| `EP_DEF_VN_2026_SONG_MA_240KM_60FPS_V23_6_2_contact_sheet_4x4.jpg` | `1c_1fgJUMZuY-gA0XUuabF1xNOZrI9Dj2` | `772,749` |
| `EP_GEOPOL_SUWALKI_GAP_NATO_V23_6_2_context_1080p60.mp4` | `1oYvP6N6U8gVjcqzsvCIBRP90e1Wtg5Fq` | `69,077,288` |
| `EP_GEOPOL_SUWALKI_GAP_NATO_V23_6_2_contact_sheet_4x4.jpg` | `1NghUPO4rUnwqqAqBQ4Cy2JzaN6LCuxMG` | `985,543` |
| `mesh_quality_contact_4x4.jpg` | `1wEX1zb6dKrsj5NLd9cw_dBowGHHq_VbQ` | `140,021` |
| `frosted_glass_widgets_contact.jpg` | `1c44ff_7kAHqChbBiby2yaaJpm2mwLEVc` | `502,875` |

---

## 4. Remaining Human & Production Work

1. **Human Audio/Visual Review (`HUMAN_REVIEW_PENDING`):** Listen to real rendered tracks and inspect transition frames listed under `audit.voice_terms_for_human_review`, `audit.sfx_onsets_for_human_review`, and `audit.transition_frames_for_human_review` across `episodes/*/reports/context_acceptance.json` (`Phú Quốc` cannot be declared `PUBLICATION_APPROVED` without human sign-off).
2. **`Sông Mã` Photo Clearance & Minor Pill Spacing:** Replace `SHOT_03.jpg`, `SHOT_04.jpg`, and `SHOT_05.jpg` with verified Vietnamese defense photography (proper date/place/license), and adjust pill offsets on `SHOT_03`/`SHOT_05` to eliminate minor card/badge overlap.
3. **`Suwalki SHOT_05` Military Model:** Provide or register an appropriate military fighter `.glb` asset (distinct from civilian `may-bay-phan-luc.glb`) or remove the inappropriate entity reference in `SHOT_05`.
4. **Full-Episode `1080p60` Final Masters:** Render complete episodes after Gate 3 photo/model blockers are resolved and human review signs off on the targeted previews.
