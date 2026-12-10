# VEBAY 23 — Geospatial Cinematic 3D Entity Architecture & Malacca Vertical Slice Plan

> **Phase 2 Authorized Scope (Vertical Slice Only):** `Malacca 17.33s` (`1 Hero Container Ship GLB + max 2 Low-LOD background ships`). Do NOT expand to Nile, Suez, Point Nemo, aircraft, or full fleet before Malacca passes Blind A/B QA.
> **Zero-On-Screen-Credit Policy (`in_video_attribution: false`, Strict License-Verified Sources Only):** Internal provenance manifests (`reports/3d_asset_provenance.json`, `reports/map_data_provenance.json`) and description credits (`reports/attribution_description.txt`) are ALWAYS recorded. Setting `in_video_attribution: false` NEVER bypasses license requirements: any asset or data provider requiring visible in-video credit (`CC-BY`, `CC-BY-SA`, `ODbL`/OSM, Cesium ion Asset Depot / World Terrain, Google Photorealistic 3D Tiles) is hard-rejected when `in_video_attribution: false`.

---

## 1. Real Video, Frame & Code Audit (Verified Evidence)

### 1.1 Audited Media Inventory

| Artifact / Episode | Container Specs | Camera Pitch / Range | Audited Frames / Contact Sheets | Observed 3D / Cinematic Finding |
| :--- | :--- | :--- | :--- | :--- |
| `episodes/EP_V19_PREVIEW_A_POINT_NEMO/renders/animatic_540p30.mp4` | `540x960`, `30fps`, `532` frames (`17.733s`) | `pitch_deg`: `-89.0°` to `-70.0°`; `range_km`: `2,604.8–19,000.0` | `v22_nemo_sheet.png`, `nemo_f96_boat_3_20s.png` (`frame 96 @ 03.20s`), `nemo_f240_iss_8_00s.png` (`frame 240 @ 08.00s`) | `SHOT_01` globe push-in, `SHOT_02` `orbital_altitude_diagram`, `SHOT_03` `ocean_depth_profile`. At `03.20s` (`frame 96`), `POINT_NEMO_MARK` boat is a flat top-down 2D SVG (`icon_size=78`, `~2.5%` frame height). At `08.00s` (`frame 240`), `ISS_ORBIT_PASS` is a flat 2D billboard SVG (`~75px`) over pixelated ocean relief. |
| `episodes/EP_V19_PREVIEW_B_MALACCA/renders/animatic_540p30.mp4` | `540x960`, `30fps`, `520` frames (`17.333s`) | `pitch_deg`: `-79.0°` to `-62.0°`; `range_km`: `1,923.7–6,865.7` | `v22_malacca_sheet.png`, `malacca_f281_cutaway_9_37s.png` (`frame 281 @ 09.37s`), `malacca_f328_svgship_10_93s.png` (`frame 328 @ 10.93s`), `malacca_f422_photo_14_06s.png` (`frame 422 @ 14.06s`) | `SHOT_01` (`0.00–5.167s`), `SHOT_02` (`5.167–11.167s`), `SHOT_03` (`11.167–17.333s`). At `09.37s`, `strait_width_caliper` renders a flat 2D green/blue diagram with a block vector ship (`TÀU 400 M`). At `10.93s`, flat 2D `ship` SVG (`~56px`, `<6%` frame height) sits next to `Phillip Channel (2,8 km)` pill on a flag blanket. At `14.06s`, oval-feathered 2D photo shows `"YANG MING LINE"` branding + on-screen `"Emmarchcommons (CC BY-SA 4.0)"` credit pill. |
| `episodes/EP_V22_GENERALIZATION_SUEZ/renders/animatic_540p30.mp4` | `540x960`, `30fps`, `547` frames (`18.233s`) | `pitch_deg`: `-79.0°` to `-62.0°`; `range_km`: `2,182.4–6,525.4` | `v22_suez_sheet.png`, `suez_f444_photo_14_80s.png` (`frame 444 @ 14.80s`) | At `14.80s`, oval-feathered 2D photo displays `"ZIM [Z]"` logo + `"Gordon Leggett (CC BY 4.0)"` + `"ẢNH MINH HỌA"` pills floating over the canal map without perspective or water contact. |
| `EP_VIRAL_001_V2` (Drive `13qoTPG5_PPCT8I1tC6BOU19u5LIVWLgN`) | `720x1280`, `60fps`, `847` frames (`14.117s`) | Near-nadir top-down | `viral_001_malacca_sheet.png` | `0` `.glb` entities; flag blankets + floating rectangle/diagram cards. |
| `episodes/EP_VIRAL_002_V2_RIFT_261205_183632/renders/prototype_2shots_vebay_master.mp4` | `720x1280`, `60fps`, `840` frames (`14.000s`) | `pitch = -79.0°` locked; `range = 7,938–10,726.4 km` | `viral_002_rift_sheet.png` | `5` `arrowhead` connectors, `0` 3D entities, static near-nadir camera over flag fills. |
| `EP_VIRAL_003` (Drive `1KykzUp3eHqc4do34oJzyB0e96i6J585N`) | `720x1280`, `60fps`, `840` frames (`14.000s`) | Near-nadir top-down | `viral_003_nile_sheet.png` | `0` `.glb` entities; near-nadir map + rectangular overlays / meme cards. |

> *Scope Note:* Full 84s Drive masters (`1S2yVw04Dr35aJDhIvLChfq8-UM82vdxp`, `1AZWTs-6cqBAoW9SbkxybdA07S1OnUrPZ`) remain on Drive and were not re-downloaded in scratch; prior Drive contact sheets confirm the same 0-GLB near-nadir pattern.

### 1.2 Verification Matrix of the 8 Core Problems

| # | Observed Problem | Verified Timecode / Frame Evidence | Confirmed Code Root Cause (`file:line`) |
| :--- | :--- | :--- | :--- |
| 1 | **Ships/satellites/aircraft are flat SVG icons** with zero perspective response to camera tilt | Point Nemo `03.20s` (`frame 96`, `POINT_NEMO_MARK`), `08.00s` (`frame 240`, `ISS_ORBIT_PASS`); Malacca `10.93s` (`frame 328`) | `engine/cinematic_earth_web/runtime.js:209-220` (`routeMarkerSvg` draws 2D SVG billboard sprites instead of `.glb` `Cesium.Model`) |
| 2 | **Photo callouts look like feathered 2D stickers** + burn credit pills onto frames | Malacca `14.06s` (`frame 422`, `"YANG MING LINE"` + `"Emmarchcommons (CC BY-SA 4.0)"`); Suez `14.80s` (`frame 444`, `"ZIM [Z]"` + `"Gordon Leggett (CC BY 4.0)"`) | `engine/editorial_overlays_v18.py:1720-1874` (`documentary_photo_callout` oval feather mask; `:1831-1872` burns `credit` pill directly onto video frame) |
| 3 | **Cutaway diagrams use flat 2D block ships**, failing to convey hull mass or scale | Malacca `09.37s` (`frame 281`, `strait_width_caliper` block ship labeled `TÀU 400 M`) | `engine/editorial_overlays_v18.py:1270-1419` (specifically `:1355` 2D vector ship block instead of 3D hero cutaway / ocean stage) |
| 4 | **Entities are too small in frame area and short on screen time** | Point Nemo `frame 96` (`~2.5%` height, `78px` icon on `960px`); `frame 240` (`~75px`); Malacca `frame 328` (`~56px`, `<6%` height) | Fixed `icon_size` billboards in `engine/cinematic_earth_web/runtime.js` + macro camera `range_km` `1,923.7–19,000.0 km` with no micro/hero staging tier |
| 5 | **Near-nadir top-down camera monopoly**; no low-oblique, follow, orbit, or parallax reveal | Point Nemo `-89.0°` to `-70.0°`; Malacca/Suez `-79.0°` to `-62.0°`; `EP_VIRAL_002` `-79.0°` locked | `engine/cinematic_earth_web/runtime.js:753,796` restricts globe to `-89..-80.5°` and regional to `-79..-62°` |
| 6 | **Flat satellite lighting & atmosphere**; zero contact shadows, sun glint, or depth cues | Point Nemo `frame 240` pixel ocean relief; Malacca `frame 328` flat matte blue sea | `engine/cinematic_earth_web/runtime.js:437` (`scene.globe.enableLighting = false`), default flat ambient shading without directional sun rig, fog, or wake |
| 7 | **2D RGB frame-blend transitions** instead of entity/terrain-driven spatial transitions | Shot cuts in `EP_V19_PREVIEW_A/B`, `EP_V22_SUEZ`, `EP_VIRAL_001..003` | `engine/editorial_engine.py:70-160` applies 2D post-render frame blends (`cross_dissolve`, `whip_pan`, `mask_wipe`) across detached RGB clips |
| 8 | **All labels and badges live in screen space** without 3D depth sorting or occlusion | `POINT_NEMO_MARK`, `Phillip Channel (2,8 km)` pill, flag blankets | `engine/cinematic_earth_web/runtime.js:525,559,561,609,611,637,669` sets `disableDepthTestDistance: Infinity` on billboards/labels |

---

## 2. Target Architecture (`V23` Feature-Flagged)

### 2.1 Feature Flag & Backward-Compatibility Contract
- **No modifications to legacy V19–V22 paths.** Top-level `presets/*.json` MUST remain untouched (`list_presets()` contract returns `['geoglobe', 'mapmath', 'varykhampha', 'vebay_master']`).
- New preset lives at **`presets/art_direction/vebay_v23_3d.json`** (additive only, ignored unless explicitly selected by episode/CLI flag):
```json
{
  "preset_id": "vebay_v23_3d",
  "entity_render_profile": "cinematic_3d_v23",
  "map_render_profile": "geospatial_cinematic_v23",
  "transition_profile": "spatial_transition_v23",
  "enable_3d_entities": true,
  "enable_cinematic_map": true,
  "in_video_attribution": false
}
```

### 2.2 Five-Module Dataflow & Strict Geospatial vs Entity Boundary

```mermaid
flowchart TD
    NBC["NarrativeBeatCompiler"] --> ED["EntityDirector"]
    ED --> AR3D["3DAssetRegistry + LicensePolicyEngine"]
    AR3D --> CER["CesiumEntityRenderer (entity3d_runtime.js)"]
    ED --> CC["CameraChoreographer (cinematic_camera.js)"]
    CC --> LA["Lighting / Atmosphere / Depth Labels (lighting_atmosphere.js)"]
    CER --> LA
    SD["SpatialTransitionDirector (spatial_transitions.js)"] --> LA
    LA --> DR["Deterministic Chromium WebGL Frame Loop (render_cinematic_earth.mjs)"]
```

- **Strict Layer Separation (`engine/entity_3d/` vs `engine/cinematic_earth_renderer.py`):**
  - **Geospatial Foundation** owns terrain/bathymetry, coastline, country borders, ocean/elevation shader, sky atmosphere, and directional sun rig. Rendered cleanly **without hardcoded ship/plane decals**.
  - **Story Entities (`EntityDirector` → `3DAssetRegistry`)** own standalone `.glb` models, `EntityCue` lifecycle, WGS84/ECEF/ENU transforms, procedural parts (propeller, wake, nav lights, beacon, contrail, solar panels), and articulated sub-meshes. Any episode without 3D entities falls back gracefully to clean map rendering.

---

## 3. Local Inventory, Licensing & Strict Source Provenance

### 3.1 Verified Local Readiness & Gap Analysis
- **Blender:** Portable **`Blender 5.3.0`** verified at `tools/blender-portable/blender-5.3.0-windows-x64/blender.exe` (build date `2026-11-10`). Must pass full **Blender → GLB → Re-Import → Headless CesiumJS WebGL round-trip** before vertical-slice production.
- **Cesium Runtime:** **`CesiumJS 1.148.0`** (`Apache-2.0` engine) verified in `node_modules/cesium/package.json`. Engine usage is permitted independently of Cesium ion Asset Depot data (`Cesium.Ion.defaultAccessToken = ''`). Headless WebGL pipeline `scripts/render_cinematic_earth.mjs:413-415` already serves `/episode/*` and `/web/*` with SHA-256 invalidation (`:331-358`) — **zero Track A edits needed**.
- **GLB Gap:** **`0` `.glb`/`.gltf` files** currently exist in the repository.
- **Local Vendor Assets (`assets/vendor/catalog.json`, `assets/vendor/quaternius_ships/`):**
  - `assets/vendor/quaternius_ships/License.txt`: CC0 1.0 Universal (`https://creativecommons.org/publicdomain/zero/1.0/`), 6 low-poly `.obj` ships — **all flagged `render_ready: false`, `documentary_fit: "low"`**:
    - `Boat.obj` (`88v / 86f`), `BoatWSail.obj` (`510v / 467f`), `CruiseShip.obj` (`432v / 421f`), `Lifeboat.obj` (`322v / 298f`), `Sail ship.obj` (`1821v / 1829f`), `Viking boat.obj` (`852v / 813f`).
  - `Quaternius` (`documentary_fit: "low"`) is restricted strictly to prototype/blockout tests and **never** promoted to hero final.
  - `assets/vendor/catalog.json` also lists 5 Kenney CC0 2D PNG tanks (`render_ready` only for flat 2D prototypes, unusable for hero 3D shots).

### 3.2 `LicensePolicyEngine` & Strict Attribution Enforcement (`in_video_attribution: false`)

To satisfy both strict copyright/license compliance and the user's explicit rule (**"làm video biết nguồn là được không cần ghi nguồn vào short"**), `LicensePolicyEngine` enforces internal provenance logging (`reports/3d_asset_provenance.json`, `reports/map_data_provenance.json`, `reports/attribution_description.txt`) AND hard-rejects any asset or geographic dataset requiring on-screen video attribution when `in_video_attribution: false`:

1. **Geospatial Engine & Data Policy:**
   - **Permitted Without On-Screen Credit:** `CesiumJS 1.148.0` (`Apache-2.0` rendering engine only, Cesium ion Asset Depot disabled), `Cesium.EllipsoidTerrainProvider` (mathematical WGS84 ellipsoid), `Natural Earth 1:10m v5.1.2` (`Public domain` borders/coastlines/hydrography), `flag-icons` (`MIT`).
   - **Imagery (Checked Per Source):** `NASA Blue Marble Next Generation` & `NASA EOSDIS GIBS BlueMarble_ShadedRelief_Bathymetry` (`z0..z8`, NASA Open Data; follows NASA Media Usage Guidelines — no NASA insignia/endorsement implied, credit preserved in provenance/description).
   - **Hard-Rejected When `in_video_attribution: false`:** Google Photorealistic 3D Tiles (mandatory on-screen Google attribution + 30s promo limit), Cesium ion Asset Depot / Cesium World Terrain (ToS mandatory visible attribution), OpenStreetMap (`ODbL` visible `© OpenStreetMap contributors` credit).
2. **3D Entity Allowlist:**
   - **Tier 1 (Zero Visible In-Video Credit Required):** **VEBAY Self-Authored Blender 5.3 PBR `.glb`** (`CC0-1.0` / internal original procedural PBR, zero logos/liveries), verified **Poly Haven CC0** HDRIs/textures, verified **CC0** background props. **Future NASA 3D Resources** (out of Phase 2 scope) MUST be inspected per-asset against NASA Media Usage Guidelines (never treated as blanket PD; remove third-party materials/insignias and log exact source).
   - **Hard-Rejected When `in_video_attribution: false` or Failing Policy:** Any `CC-BY`, `CC-BY-SA`, Sketchfab Download API `CC-BY` asset when `in_video_attribution: false`; all `NC`, `ND`, or unknown licenses permanently blocked; editorial stock photos (`YANG MING LINE`, `ZIM`), and any asset carrying real corporate logos/liveries (`Airbus`, `A350`, `Maersk`, etc.) or `documentary_fit: "low"` used as hero.

### 3.3 `EntityAsset` Schema & `tools/asset_ingest/` Scoring Rubric

Every candidate in `assets/3d/registry.json` conforms to an `EntityAsset` contract (`asset_id`, `category`, `source_provider`, `source_url`, `license_id`, `commercial_allowed`, `attribution_required_in_video`, `attribution_text`, `mesh_stats {tris, materials, textures}`, `lod_variants {hero, low}`, `dimensions_meters {length, width, height}`, `forward_axis`, `up_axis`, `pivot_rule`, `quality_scores`, `checksum_sha256`, `quarantine_status`).

Candidate acceptance uses the 7-metric weighted rubric (minimum pass **`>= 75/100`** for hero entities, zero P0 license/logo violations):
- Silhouette readability in `9:16` at hero & mid distances: **`25%`**
- Clean geometry / manifold normals / vertex shading (no faceted toy look): **`20%`**
- PBR Material Realism (roughness/metallic/normal variation, zero flat plastic): **`15%`**
- Scale & Proportions fidelity (`1.0 unit = 1.0 m`): **`15%`**
- Triangle & Draw-call budget efficiency (`<= 25k` tris hero, `<= 3` draw calls): **`10%`**
- Axis / Origin / Pivot compliance (`+X` or `+Y` consistent forward via verified runtime adapter, `+Z` up, waterline pivot `Z=0.0m`): **`10%`**
- Branding Cleanliness (zero unscripted corporate logos/watermarks): **`5%`**

`reports/3d_asset_provenance.json`, `reports/map_data_provenance.json`, and `reports/attribution_description.txt` are generated automatically per build for full internal traceability without violating Short license rules.

---

## 4. Blender 5.3 Authoring, EntityDirector, Camera, Lighting & Spatial Transitions

### 4.1 Phase 2 Generic Malacca Ship Spec (Later-Phase Templates Generic Only)
Phase 2 authors **only the Malacca container ship pair** (`.blend` + `.glb` hero + `.glb` low-LOD):
1. **`vebay_container_ship_generic_400m` (`400m × 59m × 48m`, generic twin-island container vessel):** Flared bulbous bow, submerged draft hull (`Z = -6m..0m`), crisp boot-top waterline (`Z = 0.0m`), tiered generic bridge house + twin funnel casing, 16–20 multi-bay ribbed container stacks in muted documentary palette — **zero logos, zero liveries, zero YANG MING/ZIM copying**, rotating `radar_mast` node.
2. **`vebay_container_ship_generic_lod_low` (`400m × 59m × 48m` low-LOD):** Shared PBR atlas and exact waterline pivot for up to 2 background ships in the Malacca strait queue.

*(Deferred beyond Phase 2 — NOT built in Phase 2 until Malacca passes Blind A/B: `vebay_passenger_twinjet_widebody` generic twin-engine widebody aircraft & modular orbital station.)*

### 4.2 `EntityDirector` (`engine/entity_3d/entity_director.py` + `entity3d_runtime.js`)
- **Geospatial Coordinate Rig:** Computes `WGS84 (lon, lat, alt_m)` → `ECEF` → local `ENU (East-North-Up)` matrix (`Cesium.Transforms.headingPitchRollQuaternion` / `eastNorthUpToFixedFrame`), eliminating floating gaps and gimbal lock.
- **Sea/Terrain Clamping & Dual Scale Mode:**
  - `scale_mode: "physical"` for true cutaway/width demonstrations (Malacca 2.8 km Phillip Channel vs 400m ship).
  - `scale_mode: "editorial_exaggerated"` (`1.2×..12×` curve conditioned on camera altitude so entities maintain **`8%–42%` screen height** in regional reveals rather than shrinking to 20px dots).
  - `scale_mode: "hero_stage"` for tight low-oblique (`-18°..-35°`) flybys.
- **8 Motion Profiles & Procedural Secondary Motion:** `vessel_wake_glide`, `vessel_lane_follow`, `aircraft_banked_turn`, `aircraft_climb_reveal`, `satellite_orbital_pass`, `congested_convoy_stagger`, `cutaway_turntable_inspect`, `anchor_bob_idle`. Secondary motion drives rudder/roll bank into turns, gentle sea pitch/heave (`±1.2°`), rotating radar mast, and velocity-scaled shader wake ribbon / contrail ribbon / beacon pulse.

### 4.3 `CinematicMapDirector`, Lighting Rig & 4-Tier Depth-Aware Labels
- **10 Camera Intents (`cinematic_camera.js`):** `globe_establish`, `dive_transition`, `low_oblique_reveal` (`pitch -22°..-35°`), `entity_chase_follow`, `orbit_around_hero`, `parallel_tracking_pass`, `bottleneck_axis_look` (down the axis of Phillip Channel), `foreground_parallax_pass`, `cutaway_macro_lock`, `altitude_pullback_payoff`.
- **Lighting & Atmosphere (`lighting_atmosphere.js`):** Replaces `enableLighting = false` with warm low-angle key sun directional rig (`elevation 18°..32°`, crisp terminator shadow), cool sky ambient hemisphere fill, atmospheric Mie/Rayleigh horizon haze, height-based sea/valley depth fog, specular water sun-glint channel, and subtle ground/water contact shadow disc beneath nearby hero vessels.
- **4-Tier Depth-Aware Label System:** (T1) Hero region title pill (<= 5 words), (T2) World-anchored callouts using horizon/terrain depth occlusion (**never** `disableDepthTestDistance: Infinity` behind hills/models), (T3) Scale comparison caliper lines anchored to real 3D hull/strait coordinates, (T4) Micro distance ticks hidden automatically when projecting near focal bounding boxes.

### 4.4 `SpatialTransitionDirector` (`spatial_transitions.js`)
Replaces 2D RGB cross-dissolves with **8 spatial/camera-coupled transitions** + **`entity_pass_wipe`**:
1. `entity_pass_wipe` (foreground ship bridge or aircraft wing sweeps tightly across lens to reveal the next camera pose cleanly)
2. `dive_through_clouds`
3. `horizon_pitch_tilt`
4. `orbital_terminator_sweep`
5. `route_spline_whip`
6. `bottleneck_portal_push`
7. `turntable_scale_morph` (3D ship scales seamlessly from channel flyby to 2.8 km caliper stage)
8. `terrain_occlusion_reveal`

---

## 5. File-Level Implementation Plan (Post-Approval Phase 2+)

| Target File (`[NEW]` / `[MODIFY]`) | Responsibility | Notes / Ownership Guard |
| :--- | :--- | :--- |
| `[NEW] presets/art_direction/vebay_v23_3d.json` | Feature-flagged `V23 3D` preset (`in_video_attribution: false`) | Stored in `presets/art_direction/` to preserve `list_presets()` contract |
| `[NEW] engine/entity_3d/schemas.py` | `EntityAsset`, `EntityCue`, `CameraIntent`, `SpatialTransitionSpec` dataclasses | Pure schema + serialization |
| `[NEW] engine/entity_3d/license_policy.py` | Allowlist enforcement, `in_video_attribution` quarantine, provenance writer | Fails closed on NC/unknown/uncredited BY when in-video OFF |
| `[NEW] engine/entity_3d/entity_director.py` | Beat-to-`EntityCue` compilation, scale curves, convoy spacing, motion splines | Data-driven from episode `script.md`/`map_data.json` |
| `[NEW] engine/entity_3d/camera_choreographer.py` | 10-intent keyframe solver (low-oblique, chase, axis look, collision avoidance) | Enforces `pitch` & screen-occupancy targets |
| `[NEW] engine/cinematic_earth_web/entity3d_runtime.js` | Cesium `Model.fromGltfAsync`, ENU transforms, procedural wake/contrail/radar | Loaded lazily when `enable_3d_entities: true` |
| `[NEW] engine/cinematic_earth_web/cinematic_camera.js` | Smooth Hermite spline camera solver for chase, orbit, and axis-look rigs | Replaces `-89..-62°` clamp under `V23 3D` |
| `[NEW] engine/cinematic_earth_web/lighting_atmosphere.js` | Directional sun rig, ocean glint, fog gradient, horizon depth occlusion | Fixes `enableLighting=false` & `disableDepthTestDistance: Infinity` |
| `[NEW] engine/cinematic_earth_web/spatial_transitions.js` | Deterministic shader/camera transitions (`entity_pass_wipe`, `turntable_scale_morph`) | Eliminates detached 2D RGB blends |
| `[MODIFY] engine/cinematic_earth_renderer.py` | Emit `entity3d_cues`, `lighting_rig`, `camera_intents` when `enable_3d_entities=true` | Preserves V19–V22 path verbatim when flag OFF |
| `[MODIFY] engine/cinematic_earth_web/runtime.js` | Conditional hook into V23 3D runtime + depth-aware labels behind flag | Zero behavior change when `V23 3D` flag OFF |
| `[MODIFY] engine/editorial_overlays_v18.py` | Reject CC-BY photo callouts requiring visible credit when `in_video_attribution=false` | Replaces photo sticker (`:1720-1874`) in 3D episodes |
| `[NEW] tools/blender_build_malacca_ship.py` | Blender 5.3 headless generator (`vebay_container_ship_generic_400m` + `lod_low`) | Outputs `assets/3d/models/*.glb` + `assets/3d/source/*.blend` + turntable PNG |
| `[NEW] tools/validate_3d_assets.py` | Automated GLB/scale/axis/re-import/provenance/zero-logo validator | Integrates with Step 1 round-trip & V23 QA gates |
| `[UNTOUCHED]` | `scripts/render_cinematic_earth.mjs`, `tools/run_qa_v23.py`, `backend/*`, `frontend/*`, `GEMINI.md` | Track A & QA-v23 governance strictly untouched |

---

## 6. Mandatory Malacca (`17.33s`) 8-Beat 3D Vertical Slice Storyboard

Episode source: `episodes/EP_V19_PREVIEW_B_MALACCA/` (`17.333s` total, `520` frames `@30fps`; final hero acceptance also tested at `1080x1920@60`).
Verified Malacca route: `[[99.45,3.85],[100.35,3.10],[101.18,2.50],[101.98,1.98],[102.75,1.52],[103.32,1.21],[103.62,1.13],[103.75,1.14],[104.02,1.20],[104.38,1.38],[104.85,1.85]]`, anchoring **`PHILLIP_CHANNEL_MARK` (`103.75°E, 1.14°N`)**.

| Beat | Timecode (`17.33s`) | Camera Intent & Angles (`pitch`, `range`) | 3D Entity Staging & Scale Mode | Visual & Spatial Transition Goal |
| :--- | :--- | :--- | :--- | :--- |
| **B1** | `0.00–2.20s` | `globe_establish` → `dive_transition` (`pitch -52° -> -26°`, `range 1,450km -> 180km`) | Lead `400m` container vessel (`editorial_exaggerated`) already moving SE along `[99.45,3.85] -> [101.18,2.50]` | Instant funnel recognition: golden afternoon sun glint guides eye into Malacca throat within `0–2.2s` hook. |
| **B2** | `2.20–4.30s` | `low_oblique_reveal` (`pitch -22°`, `heading +128°`, `range 18km -> 4.2km`) | `3`-ship staggered convoy (`vebay_container_ship_400m`), velocity-driven wake ribbons, zero corporate logos | Establishes 3D vessel mass (`~18–26%` frame height), directional shadows on deck containers, horizon haze. |
| **B3** | `4.30–6.20s` | `entity_chase_follow` + `entity_pass_wipe` (`pitch -16°`, `range 1.6km -> 0.55km`) | Camera swoops past starboard bridge superstructure of Hero Ship #1 (`hero_stage`) | **`entity_pass_wipe`**: bridge silhouette fills foreground edge (`~38%` frame) and wipes cleanly to Singapore throat. |
| **B4** | `6.20–8.50s` | `bottleneck_axis_look` down Phillip Channel (`103.75°E, 1.14°N`, `pitch -24°`, `range 3.8km`) | Dual opposing 3D container ships passing in `2.8 km` Phillip Channel (`physical` scale lock!) | True physical proportion (`400m` hull vs `2.8 km` gap = `1:7`) replaces flat SVG/blanket guessing. |
| **B5** | `8.50–10.80s` | `turntable_scale_morph` → `cutaway_macro_lock` (`pitch -28°`, `range 1.4km`) | Hero Ship #1 holds water contact while world-anchored 3D **Caliper Beam** (`2,800 m` vs `400 m` hull) locks to bow/stern | Replaces flat `strait_width_caliper` block ship (`V22 frame 281`) with sunlit 3D hull & ocean depth occlusion. |
| **B6** | `10.80–12.90s` | `parallel_tracking_pass` (`pitch -19°`, `range 0.95km`) | Side-by-side tracking along hull stack; subtle rotating radar + animated bow wave | Replaces branded feathered photo sticker (`V22 frame 422 "YANG MING LINE" + CC pill`) with genuine 3D craft. |
| **B7** | `12.90–15.10s` | `foreground_parallax_pass` (`pitch -25° -> -34°`, `range 2.2km -> 14km`) | Foreground cargo barge drifts across lower-right while 4-vessel choke queue extends behind towards Singapore | Creates cinematic multi-plane parallax and visceral bottleneck density across vertical `9:16` frame. |
| **B8** | `15.10–17.33s` | `altitude_pullback_payoff` (`pitch -34° -> -48°`, `range 14km -> 320km`) | Illuminated shipping lane wake trails stretch across SE Asia night/dusk terminator | Delivers cohesive macro payoff without resetting to flat top-down sticker map. |

### 6.1 Malacca Blind A/B Acceptance Criteria (`V22 animatic_540p30.mp4` vs `V23 3D Vertical Slice`)
Evaluated via `tools/run_qa_v23.py` + `--baseline episodes/EP_V19_PREVIEW_B_MALACCA/renders/animatic_540p30.mp4`:
1. Candidate MUST win **`>= 5/8`** Blind A/B rubric criteria (`hook`, `story_clarity`, `pacing`, `visual_hierarchy`, `motion_acting`, `visual_variety`, `av_sync`, `payoff`) with **zero regressions** on `hook` or `story_clarity`.
2. Weighted Editorial score **`>= 85.0`**, with four core scores (`hook`, `story_clarity`, `pacing`, `motion_acting`) each **`>= 7.5`**.
3. Artifact Gate: `blank_frames == 0`, `focal_overlap == 0`, `entity_min_screen_height >= 12%` in hero beats, **zero** burned-in credit pills or corporate logos (`YANG MING`, `ZIM`, `CC BY` overlay), deterministic checksum repeatability across consecutive runs.

---

## 7. Deterministic Performance, Risks & Verification Plan

### 7.1 Frame Render & Hardware Budget
- **Draft Preview (`540x960@30fps`):** `<= 65k` active scene triangles, `<= 12` simultaneous `.glb` LOD instances, target **`<= 0.18s/frame`** (~95s per 520-frame Malacca preview in Playwright Chromium `--use-angle=d3d11`).
- **Master Delivery (`1080x1920@60fps`):** `lod_hero` active only inside `range < 3km`, `lod_mid` `3–25km`, `lod_micro` `>25km`; MSAA `4x` + shadow map `2048px`; deterministic frame stepping driven via fixed episode time `frameIndex / fps` (no `performance.now()` drift).

### 7.2 Risks & Immediate Rollback
- **Cesium `Model.fromGltfAsync` async frame stall in Playwright:** Mitigate by pre-resolving `model.readyEvent` / texture upload fence before capturing `frameIndex = 0` and locking animation timestamps.
- **Unplanned 2D fallback mask:** Any failure loading `.glb` under `enable_3d_entities: true` MUST raise an explicit missing-asset error rather than silently reverting to 2D SVG sprites.
- **Instant Rollback:** Unset `vebay_v23_3d` preset (or set `enable_3d_entities: false`, `enable_cinematic_map: false`) to return byte-identical V22 rendering across all existing episodes.

### 7.3 Section 11 Verification Plan (Post-Approval Execution Gates)
1. **Unit & Contract Tests:** Schema validation, `LicensePolicyEngine` quarantine (`in_video_attribution=false` blocking CC-BY/Google/OSM overlays), ENU orientation/clamping math, camera collision avoidance, preset isolation (`list_presets()` untouched).
2. **Asset Validator + Turntable QA:** `tools/validate_3d_assets.py` verifies polycount, zero corporate logos, axis normalization, SHA-256 checksums, and exports 4-angle + scale calibration contact sheets inspected via `read_file`.
3. **Real MP4 Render + `V23` 4-Gate QA:** Render Malacca Vertical Slice MP4 → `tools/run_qa_v23.py --baseline episodes/EP_V19_PREVIEW_B_MALACCA/renders/animatic_540p30.mp4` → extract contact sheets & hero frames → inspect visually via `read_file` before any episode-wide rollout.

---

> **PHASE 1 APPROVED CONDITIONALLY (`APPROVE 3D VERTICAL SLICE — CÓ ĐIỀU KIỆN`)**
> Phase 2 execution strictly targets **Malacca 17.33s (`vebay_container_ship_generic_400m` + `lod_low`)**, gated by Blender → GLB → CesiumJS round-trip validation before rendering & Blind A/B QA.
