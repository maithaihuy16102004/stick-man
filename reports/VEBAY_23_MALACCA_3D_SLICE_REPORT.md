# VEBAY 23 — Malacca 3D Vertical Slice Report (`EP_V23_SLICE_MALACCA_3D`)

**Active Run ID:** `V23_3D_MALACCA_VIS_20261206_152219` (`iter_01`)  
**Previous Run ID (Closed):** `V23_3D_MALACCA_20261206_102239` (`iter_01..iter_03`)  
**Episode Scope:** Phase 2 Vertical Slice Only — `EP_V23_SLICE_MALACCA_3D` (`17.333333s`, `520` frames @ `30fps` / `1039` frames @ `60fps`)  
**Terminal Loop Status:** `EDITORIAL_QA_UNAVAILABLE` (`decision: "stop_qa_unavailable"`, `iterations: 1`, `next_iteration: null`)

---

## 1. Executive Status & V23 Gate Summary (`V23_3D_MALACCA_VIS_20261206_152219` · `iter_01`)

Per `GEMINI.md` V23 Auto-Loop governance, `qa_loop_guard.py` stopped immediately at `iter_01` (`exit 3`, `stop_qa_unavailable`) because the independent Codex Technical Reviewer emitted duplicate `findings.id: ["T233"]` in `technical_verdict.json`, making the technical verdict `invalid` under `validate_qa_verdict.py` (in addition, `blind_ab_verdict.json` matched `3/4` vision canaries). Zero automated bypasses or retries were performed.

| Gate / Artifact | Iteration 1 Result | Key Metrics & Evidence |
|---|---|---|
| **Final Aggregate Status** ([final_qa_status.json](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/iter_01/final_qa_status.json)) | `development_candidate: false`, `publication_approved: false` | Candidate `540p30` SHA-256: `0db78e0273d8a92851c507bc4881e87ebb14d58fdf7c778590d453521e8314a6` |
| **Loop Guard** ([loop_state.json](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/loop_state.json)) | `stop_qa_unavailable` (`next_iteration: null`) | Reason: `gate states {'technical': 'invalid', 'artifact': 'rejected', 'editorial': 'rejected', 'human_review': 'pending'}` |
| **Schema Validation** ([validation_report.json](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/iter_01/validation_report.json)) | `technical: invalid`, `blind_ab: invalid` | `technical_verdict.json`: duplicate `findings.id` `['T233']`; `blind_ab_verdict.json`: `3/4` canary match (`blind_ab/A_hook_contact_sheet.jpg`) |
| **Technical QA** ([technical_verdict.json](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/iter_01/technical_verdict.json)) | `rejected` → `invalid` | Attested unittest: `48/48` passed (`119.248s`), `worktree_mutated: false`; `9/12` checks passed; 3 `P2` findings (two labeled `T233`, one `T234`) |
| **Artifact QA** ([artifact_verdict.json](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/iter_01/artifact_verdict.json)) | `rejected` | `11/12` checks passed (all 7 automated checks passed: `I=-13.8 LUFS`, `TP=-1.5 dBTP`, `vo_presence=83%`, `duration_sync` ok); `1` `P2` (`A002`: right pill visual proximity) + `1` `P3` (`A001`: dual-mono) |
| **Blind A/B vs Baseline B** ([blind_ab_verdict.json](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/iter_01/blind_ab_verdict.json)) | `completed` (`invalid` due to 3/4 canary) | Candidate `A` scored **82.8** vs Baseline `B` **77.5** (`+5.3` pts; `preferred: "A"`, winning `6/8` categories) |
| **Editorial QA** ([editorial_verdict.json](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/iter_01/editorial_verdict.json)) | `rejected` | `weighted_total: 65.72` (`hook=6.6`, `story_clarity=7.2`, `pacing=6.4`, `visual_hierarchy=6.5`, `motion_acting=5.5`, `visual_variety=7.4`, `av_sync=7.2`, `payoff=6.0`); `guardrail_flags=[]`, `hard_blockers=[]`, `6` `P2` storytelling notes |
| **Human Review** ([human_review.json](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/iter_01/human_review.json)) | `pending` | Placeholder untouched (`status: "pending"`) |

---

## 2. Resolved Regressions Since Run `V23_3D_MALACCA_20261206_102239`

1. **`T301` Audio Stems & SFX Scheduling (`technical` check `audio_stems`: PASSED):**
   - `schedule_preset_compliant_sfx` in `engine/entity_3d/camera_choreographer.py` now strictly enforces `max_foreground_sfx_per_shot=1`, `min_sfx_gap_seconds=2.6`, `boundary_gap_seconds=1.1`, and `max_total_sfx=12` (verified in `test_16` including negative spam test and `AV sync = 1.00`, `stem_corr = 0.956`, `I = -13.85 LUFS`, `TP = -1.51 dBTP`).
2. **`T302` Double Spatial Transition (`cinematic_camera.js` / `runtime.js`: PASSED):**
   - Removed the duplicate 4th `applySpatialTransition` callback in `runtime.js` and guarded `evaluatePose` in `cinematic_camera.js` (regression-tested in `test_15`). `F0006` (`00:04.500`) frames the full `400m` vessel uncropped.
3. **Zero OpenCV Guardrail Flags (`scene_metrics.json`):**
   - `guardrail_flags: []`, `hard_flag_codes: []`, `duplicate_visual_numbers: []`, `hook_meaningful_events: 3`, `longest_passive_streak_s: 1.7s`, `longest_static_streak_s: 1.7s`, and 3 balanced stage modes (`map_only: 5.167s`, `entity3d_cutaway_stage: 6.0s`, `entity3d_cascade_stage: 6.167s`, `map_only_share: 0.2981`).
4. **Verified Positive Editorial Beats (`editorial_verdict.json`):**
   - `00:01.400` (`hook` escalation to `23,7%`), `00:06.733` (`story_clarity`: Phillip Channel `2,8 km` vs `400 m` ship), `00:09.733` (`visual_variety`: enlarged `0.73*W x 0.40*H` `MẶT CẮT ĐÁY BIỂN PHILLIP` cutaway card), and `00:11.233` (`av_sync`: quiet window + SFX onset aligned to cut).

---

## 3. Verification of the 6 Mandatory Conditions & Telemetry

1. **Blender 5.3 -> GLB -> CesiumJS Round-Trip:** Hero model `vebay_container_ship_generic_400m.glb` (`59.0m x 400.0m x 60.0m`, `z_min = -6.0m`, `VERIFIED_HEADING_OFFSET_DEG = 90.0`, `missing_uris = []`) + LOD variant `vebay_container_ship_generic_lod_low.glb` verified in `test_03` & headless Chromium (`scripts/verify_cesium_3d_occlusion_and_errors.mjs`).
2. **Zero-Visible-Credit & License / Containment Policy:** `in_video_attribution: false` backed strictly by NASA Blue Marble + NASA GIBS `z0..z8`, Natural Earth `1:10m`, MIT `flag-icons`, and CC0-1.0 procedural Blender 5.3 GLBs (`test_10`–`test_12`).
3. **Generic Assets Only:** Non-branded IDs only; commercial names and `quaternius` hero usage blocked fail-closed (`test_11`).
4. **Preset & Feature Flag OFF Default:** `enable_3d_entities` gated exclusively to `presets/art_direction/vebay_v23_3d.json`; `list_presets()` unchanged (`['geoglobe', 'mapmath', 'varykhampha', 'vebay_master']`) and V22 parity preserved (`test_09`).
5. **Telemetry & Rendered Outputs ([performance_report.json](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/performance_report.json)):**
   - `resource_leak_after_render: false`
   - **`540x960_30fps`** ([animatic_540p30.mp4](file:///d:/stick-man/episodes/EP_V23_SLICE_MALACCA_3D/renders/animatic_540p30.mp4)): `status=PASS`, `trace_frames=520`, `p50=0.7ms`, `p95=1.4ms`, `max=5.8ms`, `model_preload_decode_ms=1110`, `triangles_peak=3084`, `draw_calls_peak=3`, `tiles_missing=0`, `unloaded_frame_count=0`, `hud_collision_frames=0`, `hero_waterline_max_error_m=0.0`, `hero_screen_height_max_frac=0.3608`, `js_heap_used_mb_peak=89.7`, `browser_errors=[]`, `bytes=7,498,461`, `duration=17.333333s`, SHA-256 `0db78e0273d8a92851c507bc4881e87ebb14d58fdf7c778590d453521e8314a6`.
   - **`1080x1920_60fps`** ([production_1080p60.mp4](file:///d:/stick-man/episodes/EP_V23_SLICE_MALACCA_3D/renders/production_1080p60.mp4)): `status=PASS`, `trace_frames=1039`, `p50=0.7ms`, `p95=1.3ms`, `max=6.3ms`, `model_preload_decode_ms=1094.2`, `triangles_peak=3084`, `draw_calls_peak=3`, `tiles_missing=0`, `unloaded_frame_count=0`, `hud_collision_frames=0`, `hero_waterline_max_error_m=0.0`, `hero_screen_height_max_frac=0.3608`, `js_heap_used_mb_peak=85.92`, `browser_errors=[]`, `bytes=39,155,006`, `duration=17.316667s`, SHA-256 `f44d972c3309fadab6ca166c6dd200a956b205ee76b9061e603fd8697b62d5f4`.
   - **Baseline (untouched)** ([animatic_540p30.mp4](file:///d:/stick-man/episodes/EP_V19_PREVIEW_B_MALACCA/renders/animatic_540p30.mp4)): `11,030,240` bytes, SHA-256 `06a65b282b43c7e03023621276c5a82fe80169aea7f527556ef4b6d2bb29d776`.
6. **Preserved QA Evidence & Unit Suite:** Preserved [audit_3d/manifest.json](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/audit_3d/manifest.json), `hero_frames_540p30/` (8 PNGs), `hero_frames_1080p60/` (8 PNGs), and `iter_01/` artifacts; full `62/62` unit/acceptance suite passing (`0` fail, `0` skip).

---

## 4. `iter_01` Blind A/B & Exact Open Findings

### 4.1 Blind A/B Result (`blind_ab_verdict.json` — Candidate `A` 82.8 vs Baseline `B` 77.5; marked `invalid` on `3/4` canary)

| Category | Candidate `A` | Baseline `B` | Delta |
|---|---:|---:|---:|
| `hook` | **8.6** | 7.7 | +0.9 |
| `story_clarity` | 7.5 | **8.7** | -1.2 |
| `pacing` | **8.2** | 7.7 | +0.5 |
| `visual_hierarchy` | 7.7 | **8.4** | -0.7 |
| `motion_acting` | **8.6** | 7.2 | +1.4 |
| `visual_variety` | **9.2** | 6.9 | +2.3 |
| `av_sync` | **7.8** | 7.6 | +0.2 |
| `payoff` | **8.6** | 7.7 | +0.9 |
| **Weighted Total** | **82.8** | **77.5** | **+5.3** |

*(Validator noted `blind_ab/A_hook_contact_sheet.jpg` canary code mismatch — `3/4` sheets verified.)*

### 4.2 Exact Remaining Findings to Fix Before Next Authorized Run

1. **Technical QA (`technical_verdict.json` — 3 real `P2` code defects + reviewer duplicate `T233` ID):**
   - `pack:changed_files_hashes_not_verified` ([stage_malacca_3d_slice.py](file:///d:/stick-man/tools/stage_malacca_3d_slice.py#L149-L176)): `verify_source_closure_manifest` verifies only `external_dirty_runtime_dependencies` and must also enforce exact normalized `changed_files` set, per-file `sha256` & `size_bytes` in `changed_files_sha256`, containment, and `git_head` (plus negative tests).
   - `layout:custom_horizontal_offsets_ignored` ([entity3d_runtime.js](file:///d:/stick-man/engine/cinematic_earth_web/entity3d_runtime.js#L40-L60)): `solveHudLayout` uses hardcoded `defaultShiftsX = [0, -48, 48]` instead of consuming finite bounded `c.shiftOffsetsX` supplied by shockwave pill candidates and `test_15`.
   - `cesium:overzoom_predicate_unreachable` ([lighting_atmosphere.js](file:///d:/stick-man/engine/cinematic_earth_web/lighting_atmosphere.js#L152-L188)): `Boolean(range < 80000 && closeFactor < 0.55)` is mathematically unreachable (`0` frames for `0 <= range < 80000` because `smooth((115000 - r) / 55000) >= 0.699`). Must derive `effective_raster_overzoom` from requested camera/viewport ground resolution vs loaded provider tile level/native resolution (with positive & negative unit tests).
2. **Artifact QA (`A002`, `P2`, `safe_zone_text` @ `00:16.500` `F0022`):**
   - Pixel inspection on `frame_0022_0016500ms.jpg` measures the East Asia pill (`ĐÔNG Á · DỒN TÀU TẮC CẢNG`) at `x = [292..457]` (`457 < safe_x = 486`), leaving a `29px` canvas margin (`~14.5px` on `270px`-wide thumbnail [safezone_02.jpg](file:///d:/stick-man/reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/iter_01/artifact_pack/safezone_pages/safezone_02.jpg)). Because the red outer stroke visually hugs near the cyan edge at thumbnail scale, pulling right-side shockwave callouts inward to `<= 0.78*W` (`<= 420px`) and spotlighting one global label per beat removes both thumbnail safe-zone ambiguity and label clutter.
3. **Editorial QA (`weighted_total: 65.72`, `6` `P2` notes):**
   - `00:00.000` `hook:question_too_small`: Enlarge Frame-0 question headline inside safe zone and clarify two-ship strait pinch threat immediately at `00:00.000`.
   - `00:02.400` `pacing:hook_map_hold`: Animate shipping flow / strait squeeze motion after `23,7%` locks so `2.2–3.5s` advances story meaning.
   - `00:08.233` `visual_hierarchy:competing_measurements`: Separate caliper `2,8 KM` / `400 M` emphasis beat cleanly before highlighting vessel motion prior to cutaway.
   - `00:12.733` `motion_acting:no_chain_reaction`: Upgrade `SHOT_03` swerve into unmistakable anticipation → broadside channel blockage → visible trailing emergency braking, wake drop, and queue congestion.
   - `00:15.733` `visual_hierarchy:route_label_clutter`: Reveal/spotlight one global trade corridor pill per beat (dimming inactive labels/routes) instead of stacking 3 simultaneous red pills.
   - `00:17.233` `payoff:consequence_not_visualized`: Visualize causal chain from stalled ships & red chokepoint lock to congested trade terminals settling into one clean payoff frame.

---

## 5. Safe Disk Cleanup Ledger (`V23_3D_MALACCA_VIS_20261206_152219`)

- `tools/qa_run_cleanup.py`: freed `6,630,492` bytes (`status: "done"`, `refused: []`).
- `tools.disk_guard.cleanup_episode_temp` (`EP_V23_SLICE_MALACCA_3D`, preserving `animatic_540p30.mp4` & `production_1080p60.mp4`): freed `1,308,831,997` bytes (`1.309 GB` across `renders\cinematic_earth_frames` & `renders\cinematic_earth_frames_b_animatic`).
- `tools.disk_guard.cleanup_system_temp`: freed `0` bytes (`removed_count: 0`).
- **Total freed:** `1,315,462,489` bytes (`~1.315 GB`).
- **Disk Free After Cleanup:** `C:` `86.76 GB` free (`142.73 / 229.49 GB`), `D:` `128.58 GB` free (`152.84 / 281.42 GB`) (`disk_guard.py` decimal GB; `80.8 GiB` / `118.53 GiB` per `qa_run_cleanup.py`).

**Interactive Human Review Command (only valid once machine gates reach `DEVELOPMENT_CANDIDATE`):**
```powershell
python tools/record_human_review.py --run-dir "reports/qa_runs/V23_3D_MALACCA_VIS_20261206_152219/iter_01"
```
