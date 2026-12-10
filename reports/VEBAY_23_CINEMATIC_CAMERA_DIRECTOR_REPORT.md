# VEBAY V23.2 Generalized Cinematic Camera Director Report

**Generated:** `2026-12-06`  
**Protocol:** `VEBAY_QA_PROTOCOL=v23` (`AGENTS.md`, `GEMINI.md`)  
**Release Gate:** Held at **Profile B (`540x960` @ `30fps`)** preview candidates (`human_review = pending`). **DO NOT promote to Profile D (`1080x1920` @ `60fps`) without Human Review & open technical/editorial remediation.**

---

## 1. Summary of Changes Implemented & Verified

### Core Camera Director & Runtime (`d:\stick-man`)
- **`engine/entity_3d/cinematic_camera_director.py`** (`87,398` B):
  - 16-rig cinematic camera grammar, 3-phase body shots (`setup -> accent -> settle`), C0 seam lock continuity vs `heading_match_cut`, `_coastal_relief_lat` framing guardrail, and beat hold cap (`<= 2.35s`).
  - Added `orbital_tectonic` Hook opening immediately at `00:00` on `low_oblique_reveal` (`target_mode="geo"`, country badge & glowing rift fault visible), followed by `map_to_model_match_cut` to `orbital_follow` (`close` 3D sensor hero) and `locked_oblique` settle.
  - **`T002` fail-closed validation:** `validate_compiled_camera_plan` now emits an explicit error when any beat with `not is_justified_evidence_hold` exceeds `MAX_UNJUSTIFIED_COMPOSITION_S` (`2.8s`).
- **`engine/entity_3d/generalized_3d_director.py`** (`72,503` B):
  - Generalized timeline polishing, soft country border treatment (`border_alpha=115`, `border_width=1.5`, `extrude=False`), space wake suppression (`domain == "space"`), `SHOT_01` early country & route reveal (`reveal_start=0.02`), `hook_route_trace` anchored inside Beat 1 when Beat 1 `target_mode == "geo"`, and `sfx_events` onset alignment to visual cuts / Phase B / V18 diagram `delay` / payoff banners.
  - **`T002` (staging) & `T004` security/provenance fixes:** Added `_resolve_contained_rel` (rejects `..`, absolute paths, null bytes, symlinks, and Windows reparse points `0x400`), enforced destination containment on `stage_episode_3d_assets` GLB cleanup/copy, and bound NASA imagery provenance checks in `validate_timeline_geospatial_policy` to verified `source.json` `owner` + `globe_asset` SHA-256 verification.
- **`engine/cinematic_earth_web/runtime.js`** (`91,062` B):
  - **`T001` fix:** Updated `hasCameraPlan` to check `config.entity3d?.camera_plan` alongside `config.camera_plan` / `config.entity3d_plan?.camera_plan`, activating ground-hugging altitudes (`80m`–`480m`, `<=900m` routes) and steady route glow.
  - **`V001` fix:** Added `fitBadgeInSafeZone(pt, item)` with `_badgeMeta` & dynamic `flag._dynShift` inside billboard `pixelOffset` keeping round flag badges and Vietnamese country pills strictly inside `[0.112..0.888]W x [0.158..0.790]H` (inside the QA pack's cyan box `[0.10..0.90]W x [0.15..0.80]H`), plus `routeMacroWeight` keeping `geo` fault/corridor lines crisp.
- **`engine/cinematic_earth_web/entity3d_runtime.js`** (`78,195` B):
  - **`T004` XSS fix:** Added `escHtml` escaping all interpolated `cw.*` fields (`title`, `ship_note`, `left_label`, `right_label`, `mid_label`) inside `cutawayEl.innerHTML`. Suppressed background GLBs at orbital ranges (`>95km` / `space`) and hero-following `focal_accent` rings when `hasCameraPlan` is active.
- **`engine/cinematic_earth_web/lighting_atmosphere.js`** (`11,986` B):
  - **`T005` overzoom fix:** Filtered `activeRegional` layers in `updateFrame` by `Number(rl.alpha ?? 1) > 0.05` and `Cesium.Rectangle.contains(rect, camCarto)` before computing `detectedZoom`.
- **`engine/cinematic_earth_web/cinematic_camera_runtime.js`** (`15,794` B):
  - Smooth `1 - (1 - rawU)^1.55` easing curve and halved `locked_oblique` breathing amplitude.
- **`engine/editorial_overlays_v18.py`** (`103,397` B):
  - **`T003` containment fix:** Enforced strict episode-folder containment (`is_relative_to`, no `..`, absolute paths, symlinks, or reparse points `0x400`) on `equal_area_comparison` `boundary_dataset`.
  - **Tectonic Cross-Section (`tectonic_divergence`):** Upgraded to an upper-zone (`y~0.30`) semi-translucent card showing anticipation pinch -> physically separating left/right lithospheric crust slabs -> upwelling orange-gold magma plume and clean separated plate pills.
- **`tests/test_cinematic_camera_director.py`**:
  - Added `test_06_v23_technical_contracts_containment_escape_and_stems` (validating `T001`–`T004`, fail-closed `validate_timeline_geospatial_policy`, `orbital_tectonic` Hook structure, `tectonic_divergence`, SFX sync, and fail-closed `EP_LAB_01`/`06`/`09` audio stems & LUFS/true-peak bounds) and `test_07_deterministic_generalized_camera_milestone_hashes` (solo 2-pass Cesium WebGL pixel determinism: `mean_diff <= 0.005`, `nonzero_frac <= 0.002`, `max_diff <= 6`).

---

## 2. Automated Test Verification (All Run After Final Code Edit `22:50:52`)

| Suite / Check | Command / Scope | Result | Timing |
|---|---|---|---|
| V23 Acceptance + Disk Guard + Camera Director + Body Director (`SYS_PY`) | `unittest tests.test_qa_v23_acceptance tests.test_disk_guard tests.test_cinematic_camera_director tests.test_body_shot_director_v23_1 -v` (executed & hashed in `run_qa_v23.py`) | **43/43 OK** (`0` failed, `0` skipped) | `112.194s` |
| Malacca Slice Non-Audio Contracts (`SYS_PY`) | `unittest ...test_14_js_html_syntax_build ...test_15_multires_hud_and_hero_target_collision ...test_17_mandatory_visual_variety_and_fast_tile_cache -v` | **3/3 OK** | `5.154s` |
| Studio API & Blender-Cesium Roundtrip (`VENV_PY`) | `unittest tests.test_studio_preset_api tests.test_blender_cesium_roundtrip -v` | **22/22 OK** | `19.219s` |
| JS Runtime Syntax (`node --check`) | `lighting_atmosphere.js`, `runtime.js`, `entity3d_runtime.js`, `cinematic_camera_runtime.js` | **4/4 EXIT 0** | `<1s` |
| Schema Sync (`qa_v23_schemas.py --check`) | Executed inside `run_qa_v23.py` | **EXIT 0** | `<1s` |
| Frontend TypeScript + Vite Build | `npm --prefix frontend run build` (`tsc -b && vite build`; frontend unchanged afterwards) | **PASSED** (`2625` modules) | `11.73s` |

*Note on sibling `tests.test_v23_3d_malacca_slice.test_13_deterministic_milestone_frame_hashes`:* Concurrent `"Âm thanh"` workflow re-rendered `EP_V23_SLICE_MALACCA_3D` with trimmed VO silence (`507` total frames vs hardcoded milestone `515` in sibling-owned `tests/test_v23_3d_malacca_slice.py:498`). Per workspace coordination rules, sibling-owned files were not edited; WebGL determinism for the generalized pipeline is attested cleanly by `test_07_deterministic_generalized_camera_milestone_hashes`.

---

## 3. Rendered `540p30` Previews & `20/20` `cinematic_camera_qa.py` Metrics

| Episode | Preset | Frames / Dur | Video SHA-256 | Camera QA | `same_comp` | `top_down` | `rigs` / `scales` | `hero_peak` | `max_jerk` | `sfx_sync` / `sfx_mask` |
|---|---|---|---|---|---|---|---|---|---|---|
| **Iceland** (`EP_LAB_06...`) | `varykhampha` | `533` / `17.77s` | `70e6d41b112bdba05df5e432ebd2e4430ccffc055de9de08166e9ae6d2990ec0` *(overwritten at `22:42:41` by sibling render -> `a0cb826d...`)* | **20/20 PASS** (`0` flags) | `2.567s` | `0.075` | `8` / `3` | `0.1724` | `0.319` | `0.5714` / `0.2s` |
| **Greenland** (`EP_LAB_09...`) | `mapmath` | `520` / `17.33s` | `bfbe70a09760f37fd4294fe57d03c4049f9879fecf5216cc35a8c54ab1af5ba6` | **20/20 PASS** (`0` flags) | `2.133s` | `0.0923` | `7` / `3` | `0.1721` | `0.320` | `0.5714` / `0.05s` |
| **Arctic Jet** (`EP_LAB_01...`) | `vebay_master` | `497` / `16.57s` | `dfffbe88961f678326c7ee022618733ae651a28776ee37d3af8fcccf2e0b6712` | **20/20 PASS** (`0` flags) | `1.933s` | `0.0865` | `8` / `3` | `0.1780` | `0.461` | `1.0000` / `0.0s` |

Visual sheet inspections (`contact_sheet.jpg`, `hook_contact_sheet.jpg`, `safezone_pages/safezone_01.jpg`, `safezone_pages/safezone_02.jpg`) verified that all country badges (including `"Iceland"` and `"Vương quốc Liên hiệp Anh và Bắc Ireland"`), split-plate `tectonic_divergence`, `equal_area_comparison`, and `scientific_flow_field` cards render cleanly inside the QA cyan safe-zone box (`0.10..0.90` x `0.15..0.80`) with zero tile errors or clipping.

---

## 4. V23 4-Gate QA & Blind A/B Verdicts

| Episode / Run ID (Latest Iter) | Technical | Artifact | Editorial (85.0 threshold) | Blind A/B vs Pre-Upgrade Baseline | Human Review | Loop State |
|---|---|---|---|---|---|---|
| **Iceland** `V23_CAM_ICELAND_20261206_214300/iter_02` | `rejected` (`T001`–`T007`, plus concurrent sibling MP4 SHA drift at `22:42:41`) | **approved** (`7/7` auto, `5/5` vision) | `rejected` (`56.7`, up from `51.1` in `iter_01`) | **Candidate B Preferred (`80.16` vs `70.7`, WON 8/8 categories)** | `pending` | `stop_repeated_root_cause` (`iterations: 2`) |
| **Greenland** `V23_CAM_GREENLAND_20261206_214300/iter_01` | `rejected` (`reproducibility=passed`, `no_worktree_mutation=passed`; `T001`–`T004` open) | `rejected` (`provenance` failed on `'nasa'`; `5/5` vision + `6/7` auto passed) | `rejected` (`56.9`) | **Baseline A Preferred (`81.26` vs `74.52`)** — Candidate opened at `00:00` over bright desert shelf before Greenland reveal | `pending` | `continue` (`next_iteration: 2`) |
| **Arctic Jet** `V23_CAM_ARCTICJET_20261206_214300/iter_01` | `rejected` (`audio_stems=passed`, `no_worktree_mutation=passed`; `T001`–`T005` open) | `rejected` (`provenance` failed on `'nasa'`; `5/5` vision + `6/7` auto passed) | `rejected` (`53.9`) | **Candidate B Preferred (`79.06` vs `66.34`, WON 8/8 categories)** | `pending` | `continue` (`next_iteration: 2`) |

### Key Open Findings Remaining Before Candidate Promotion
1. **Artifact Provenance (`EP_LAB_09`, `EP_LAB_01`):** `tools/artifact_qa_gate.py` flagged `['nasa']` (`provenance_missing`) while `EP_LAB_06` passed. Align `assets/nasa/` provenance schema across staged lab episodes and update `validate_timeline_geospatial_policy` so explicit provider metadata cannot bypass asset hash binding (`Greenland T001` / `Arctic Jet T003`).
2. **Greenland Hook Anchor & Acting Depth:** Fix `Greenland` Beat 1 satellite ocean contrast (avoid light desert background at `00:00`) and elevate single-video Editorial acting/payoff storytelling (`satellite measuring beams`, simultaneous route endpoints, physical mesh separation on payoff).
3. **Remaining Technical Items Reported in Greenland/Arctic Jet:**
   - `entity3d_runtime.js` `solveHudLayout` `minYFrac` clamping inside `[0.165H, 0.785H]` at `540x960` / `720x1280` / `1080x1920`.
   - `cinematic_camera_director.py` raising on invalid `camera_plan_summary`.
   - `cinematic_earth_renderer.py` contained cleanup path + tracking `/route_motion.js` in runtime dependency fingerprints.
   - `cinematic_camera_qa.py` minimum-covering-arc heading span formula + explicit stem duration sync assertion in `test_06`.
   - Clean-worktree / full-closure build manifest (`orchestrator` hashed `frontend_build` & multi-res check), and separating episode gazetteer data (`CORRIDOR_GAZETTEER`) out of `generalized_3d_director.py`.

---

## 5. Safe Cleanup & Disk Status
Executed `tools/qa_run_cleanup.py plan` + `execute` across all 3 run roots (`refused: []`):
- `V23_CAM_ICELAND_20261206_214300`: freed `13,760,184` B
- `V23_CAM_GREENLAND_20261206_214300`: freed `6,630,492` B
- `V23_CAM_ARCTICJET_20261206_214300`: freed `6,348,892` B
- Total freed: `26,739,568` B (`~25.50 MB`).
- Disk free space after cleanup: **`C:\` = `80.57 GB`**, **`D:\` = `116.65 GB`**.

---

## 6. Next Actions & Interactive Human Review Commands
Do **not** render `Profile D 1080x1920 60fps` until the remaining technical/editorial gates pass and a human reviewer watches/listens to the renders and signs off interactively:

```powershell
python tools/record_human_review.py --run-dir "reports/qa_runs/V23_CAM_ICELAND_20261206_214300/iter_02"
python tools/record_human_review.py --run-dir "reports/qa_runs/V23_CAM_GREENLAND_20261206_214300/iter_01"
python tools/record_human_review.py --run-dir "reports/qa_runs/V23_CAM_ARCTICJET_20261206_214300/iter_01"
```
