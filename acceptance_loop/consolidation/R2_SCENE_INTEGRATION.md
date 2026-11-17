# R2 — External Repo Scene Integration: Verification, Scene-Pipeline Map & Integration Plan

- **Task:** Consolidation research R2 — can `mromidev/claude-animated-shorts` be integrated to make SCENES?
- **Date:** 2026-11-12. **Author:** R2 research subagent (read-only).
- **Repo under study:** `~/workspace/external/claude-animated-shorts/`, commit `e3b817b` (single commit), read-only clone. Independent Claude skill `cartoon-3d-short` by Mr omi — **not** affiliated with RicksClips. Three.js inside Remotion, vertical shorts, proven on one short ("The Bridge That Fell for a Song").
- **Prior audit:** `~/workspace/acceptance_loop/EXTERNAL_REPO_AUDIT_CLAUDE_ANIMATED_SHORTS.md` (50 verdicts: ADOPT 3 landed but unwired, ADAPT 26, REJECT 15, FLAG-FOR-MAI 6). The audit admitted no repo code was executed; this report is likewise **static analysis only**, per task rules (no npm install, no builds, no render execution). Every claim below was checked by reading code.
- **Current engine (verified against this tree, 2026-11-12):** `~/workspace/video-16x9-v2/ai_clip_studio/` — post-W1–W9 visual-recovery integration. Test counts quoted from the parent handoff (1492/1492 + 11/11) were **not** re-run by this read-only task.
- **Locked rules applied throughout:** 16:9 1920×1080 24fps · fixed camera within a shot, angle changes by cut only · head ratio 0.34 · Vietnamese · no AI-generated video · original characters only · reference frames/sheets STUDY-ONLY (zero copies made by this task) · no Creative PASS claims · the 6 FLAG-FOR-MAI items are **not** decided here.
- **Target paths** below are relative to the current tree (`video-16x9-v2/`). If the consolidation rename lands, paths move with the tree; the file mapping stays valid by relative path.

---

## 1. Verification of the audit's scene-relevant claims

Method: full read of `templates/bridge/` scene code (`world.ts`, `story.ts`, `build.ts`, `paint.ts`, `lights.ts`, `shade.ts`, `cardshade.ts`, `ink.ts`, `lensblur.ts`, `grade.ts`, `Bridge.tsx`, `cast.ts`), `SKILL.md`, and the `references/reports/*.md` measurement reports; targeted reads of the current engine's scene systems. Line numbers verified by grep on 2026-11-12.

### 1.1 Confirmed claims (audit stands)

| # | Claim | Evidence |
|---|---|---|
| C1 | Vertical 1080×1920 @ 30fps, 2025 frames (67.5s) | `templates/sandbox_index_example.tsx:6` (1080×1920); `story.ts:5-6` (`FPS = 30`, `TOTAL = 2025`) |
| C2 | "No captions or labels", "English only" | `SKILL.md:19-20` |
| C3 | Bean-head proportions, adult median 3.5 head-heights; outline ratio 2.9–3.5 | `references/reports/characters.md:15,107` (3.5 HH); `:59` (outline ratio) |
| C4 | Stack: Remotion 4.0.290 + three 0.175 + @react-three/fiber 9.1.2 + @react-three/postprocessing 3.0.4 + postprocessing 6.37.2 | `references/reports/CONTEXT.md:29`; `depth.md:285`; `grade.md:295`; `lighting.md:357`. Versions appear **only** in reports — the repo has **no `package.json`** (confirmed by file listing) |
| C5 | No `.glb`/`.gltf`/`.fbx`/`.obj` assets, no `voice/` directory in the repo | Confirmed by file listing. The 26 Kenney names exist only as strings (`world.ts:17`) |
| C6 | Kenney kit loads with silent drop on failure | `world.ts:21` `loadKit()` — `.catch(() => [n, null])`. See refinement R3 below for scope |
| C7 | Camera grammar is glide + perpetual push-in; every hold drifts | `story.ts:89-99` (grammar comment + `glide()` smootherstep); `story.ts:117` `pushK()`; applied in **every** shot-key function, e.g. `story.ts:141-155` (`S1a`–`S5a` all wrap `dolly(...)`/`zoom(...)` with `pushK`) |
| C8 | Impact kicks: 5 entries, 7-frame sign-flip decay, ~3px @720p + roll ±0.004 rad/unit | `story.ts:266-276` (`KICKS`, `kickAt`, `camAt`) |
| C9 | DOF table: 21 entries, cInf 0–16, focus functions `eyes()`/`boots()` | `story.ts:299-322` (`DOF`, `dofAt`); focus helpers referenced at `:300-310` |
| C10 | Crossfades on shots 9, 11–15 (6–8f) + white flash at frame 130 | `story.ts:64-65` (`XFADE`, `FLASH_AT = 130`); `story.ts:69` `layersAt()` |
| C11 | Sun is camera-relative and frozen per shot; per-shot overrides exist | `world.ts:67` (`SUN_SHOT` overrides for shots 2, 11, 12); `world.ts:329` `shotSun()`; `references/reports/lighting.md:294,303,479,592`; `SKILL.md:59` |
| C12 | Two-tone shading via `lights_fragment_begin` string replacement; throws if the three chunk changed | `shade.ts:21-26` (`LFB = THREE.ShaderChunk.lights_fragment_begin` + throw guard); `shade.ts:47` `twoTone()`. **Version-fragile by design** — see §3 P-S6 |
| C13 | Ink widths: header comment says 3.4→2.2px but the live defaults are 5.1→3.3px @1080×1920 | `ink.ts:49` (`DEF`); header comment is stale. The audit reported both — correct; implementers must use `DEF`, not the comment |
| C14 | InkPass re-renders world-only (layer 0); NOINK layer 3 holds cards/sky/clouds/smoke | `ink.ts:29` (`NOINK = 3`); `ink.ts:221` (`InkPass`) |
| C15 | Grade presets fitted by script; round-2 gentle presets actually in use; source warns of over-correction after relight | `grade.ts:94-104` (`GRADE_DAY`/`GRADE_GOLDEN`, fitted); `grade.ts:157-169` (`GRADE_DAY2`/`GRADE_GOLDEN2`, `GRADES`); `grade.ts:2` (re-fit note) |
| C16 | Framing measurements: camera height 0.79×, 82% eye-level; headroom CU 0.28 / MS 0.35 / FS 0.38 / WS 0.50; horizon 0.45 | `references/reports/depth.md:19-20` |
| C17 | Texel targets M≤6 closest / M≤3 working; deck 1024 texels/m | `references/reports/textures.md:266,465`; `paint.ts:269` (`planksHD`, 2048px canvas) |
| C18 | 1.3GB bundle / disk warning; ~4fps render at 2K | `SKILL.md:148,153` |
| C19 | Static batch: one mesh per material, merged geometries, `matrixAutoUpdate = false` | `build.ts:88` (`Batch`) |
| C20 | Foreground occlusion objects exist but are minimal | `story.ts` `FOREGROUND` record — **only 2 entries** (cart in shot 14, bush in shot 12). The audit's V17 (foreground staging) is real but small; the *placement rules* (0.3–0.5× focus distance, 10–25% of one frame edge) are the transferable part, not the content |
| C21 | Line count 12,522 (12,507 code+md + 15-line LICENSE) | Re-counted exactly. Audit's line count verified |

### 1.2 Corrections and refinements to the audit

| # | Audit statement | Correction / refinement | Evidence |
|---|---|---|---|
| R1 | "127 files" | **98 working-tree files + 29 files under `.git`** = 127 total. The audit's count includes git internals. Content inventory is 98 files, 36M (size confirmed). Minor; no verdict changes | File listing of the clone |
| R2 | Audit §7 file hashes (product_renderer, camera_planner, World25D.ts, audio_events) | **All four changed again after the audit** (Stage 3 + W1–W9 integration). Current sha256 (first 16): `product_renderer.py` `565da14ff62549ca` (was `aacd3b72…` → `ceb9f24b…`); `camera_planner.py` `f2cb8c51fae23949` (was `1347c653…` → `3e2b3d6e…`); `World25D.ts` `d307748303d7452e` (was `7bcfc2a4…`); `audio_events.py` `ee850c346c702c67` (was `f767da64…`). Only `qa_gates.py` is unchanged (`a624f22c34cdef1e`). **Audit content claims about those four files stand on pre-Stage-3 code; this report re-verified against current code and supersedes them for scene purposes** | `sha256sum`, 2026-11-12; audit §7 table |
| R3 | "Kenney silent-drop loses 26 props" (implied scope) | **Refined: the silent drop affects only the props that still go through `addObject`.** `build.ts` `prop()` (lines ~429–435) dispatches `banner*` → procedural `bannerProp()` (`build.ts:411`) and VEG kinds → procedural `addVeg()` (`build.ts:327`), so **trees, bushes, hedges and banners render with zero GLB files**. Only lantern, stalls, cart, windmill, canoe, flowers, grass tufts and lily depend on the absent GLBs. The repo therefore renders its town substantially *without* the Kenney kit — the kit is garnish, not structure | `build.ts:262` (`VEG`), `:327` (`addVeg`), `:411` (`bannerProp`), `:429-435` (`prop` dispatch), `:449` (`kitClone`) |
| R4 | Cut keys (V13) presented as usable key geometry | **Real but narrow:** `story.ts:110` (`run()` honours `k.cut`), and shots 4, 6, 7, 8, 13, 14, 15 have cut keys. But a cut key only selects the next keyframe's pose *at* the cut — **every resulting hold still drifts** via `pushK()` (C7). The repo is never fixed-camera within a shot. P2-5's use of V13 is valid **only** with `pushK` stripped, which the audit already requires ("Không lấy V14 glide") — this report confirms the strip is load-bearing, not cosmetic | `story.ts:110,117,141-155` |
| R5 | Sight-line culling (V6/V7/V8 context) | **New finding: the aspect ratio is hardcoded vertical.** `world.ts:74-86` (`sightLines()`): `tx = ty * (9 / 16)`, 5 rays per sample (centre, ±0.6 sides, +0.6 top, −0.4 bottom), sampled every 2 frames ±8f padding from *moving* cameras. Any port must use 16:9 **and** can simplify drastically: Mai's cameras are fixed per shot, so one ray set per shot replaces the whole sampling loop | `world.ts:74-86` |
| R6 | Three-version pin (P2-6 note) | **Strengthened:** the repo's reports pin three **0.175** (C4), while Mai's `motioncanvas25d/package.json` pins three **^0.170.0**. `shade.ts:21-26` throws if `lights_fragment_begin` differs from the expected r175 text. The LFB hack **cannot be copied** — it must be re-verified against the three version actually installed on Mai's Windows machine, or rewritten. See P-S6 | `shade.ts:21-26`; `motioncanvas25d/package.json` |
| R7 | `cardshade.ts` values | **Not portable as constants:** `cardshade.ts:64` (`CARD_K`, `uPx = render height / 1920`, set per draw in `cast.ts`) and the card-zone UV constants are specific to the repo's 600×1000 design card and its vertical render height. The *pattern* (tint + bright floor + sun-side gradient) is general; the numbers are not | `cardshade.ts:12-15,19,61-67` |

### 1.3 What the audit did not cover (scene-relevant, found by this task)

- **Water shader:** the river is a custom `onBeforeCompile` patch with R/G/B mark data textures (`world.ts:543-548` `WATER_DECL`/`WATER_COL`; `paint.ts` `waterMarks`/`waterNear`/`waterFar`). Story-specific (one river); technique documented for future use only. See P-S13.
- **Chain/Strand system:** `build.ts:140` (`Strand`) rebuilds a box-section tube per frame and can emit up to 440 interlocking chain links along a polyline. Entirely bridge-specific. See P-S14.
- **Dynamic bridge:** `world.ts:461` `poseBridge()` rebuilds deck BufferGeometries per frame from `deckY()` (`story.ts:40`), waves 47 tower flags by vertex manipulation, flies bolt halves ballistically. Story-specific mechanics; only the "pure function of (shot, frame)" pattern transfers. See §2 stage 4.
- **Smoke/cloud billboards:** chimney smoke planes + 9 cloud planes, billboarded per frame via `lookAt` (`world.ts:68`, `:149`). Small, generalisable ambient system. See P-S15.
- **Shadow-camera fit:** `world.ts:364-366` fits the shadow camera per frame (`Rr = clamp(dist*1.15+7, 12, 95)`, min 30 in golden) and scales `normalBias` by `Rr/12`. Small, safe, portable. See P-S8.
- **No map system exists in the repo.** Nothing in it helps `map_renderer.py` (historical maps, Natural Earth data, loud failure on missing 1914 dataset). The map decision pending with Mai is unaffected by this integration.

---

## 2. Scene-pipeline map: how the repo builds a scene end to end

Data flow (all paths under `templates/bridge/` unless noted):

```
story.ts constants (SHOTS / CAMS / LIGHTS / crowd tables)
        │  "the script" — hardcoded TypeScript, no parser, no schema
        ▼
loadKit() ──► 26 Kenney GLB names, silent-drop on failure (world.ts:21)
        │
        ▼
World constructor ──► buildTown(R, kit, sightLines()) (world.ts:219)
        │   Batch-merged static meshes: houses, church, mill, hills,
        │   quay, park, vegetation, banners, props (build.ts)
        ▼
Sky / lights / fog ──► 5-stop sky shader, sun disc+halo, clouds,
        │   HemisphereLight + 4096-shadow DirectionalLight (world.ts:98-149)
        │   Presets: LIGHTS / LOOK (lights.ts:15,45)
        ▼
update(id, f, cam, scene) ──► per-frame pose, pure function of (shot, frame)
        │   camera ← camAt() (glide+push+kick) · shadow fit · shotSun()
        │   TONE/CHAR uniforms · water uniforms · foreground visibility
        │   poseBridge() · smoke · stage() cast + frustum culling · pool flush
        │   (world.ts:349; cast.ts:429)
        ▼
Bridge.tsx post chain ──► InkPass → LensBlur (pre+main) → Bloom →
        │   NEUTRAL tone mapping → GradeEffect (grain OFF)
        ▼
Remotion render ──► 1080×1920 @ 30fps, 2025 frames
```

### 2.1 Stage-by-stage mapping to Mai's engine

| Stage | Repo mechanism | Mai's equivalent | Gap / note |
|---|---|---|---|
| **0. Story data in** | Hardcoded TS constants: `SHOTS` (15 shots, `story.ts:46`), `CAMS` keyframes, `LIGHTS`/`LOOK`, crowd choreography tables in `cast.ts`. No parser, no validation, no snapshot. The "script" *is* the code. | **Superior and general:** STUDIO SCRIPT V1 parser (`studio_script_v1.py`, errors V1E001–V1E024), immutable snapshot + SHA-256, adapter, Gemini trait blocks (§15.3 LOCATION/CHARACTER). Any script drives the same engine. | **No gap — do not regress.** The repo's hardcoded-data pattern must never be copied; every integrated piece must consume script/trait data. This is the single most important structural difference. |
| **1. Static world build** | `buildTown()` — seeded `rng(11)` town: gabled houses with painted facades + 3D relief, church, mill, 8 hills, ~200 trees, quay furniture, park. All coordinates are Broughton-layout-specific. Merged into one mesh per material via `Batch`. Sight-line culling drops anything blocking a shot's view. | `environment_v2.build_environment()` (`environment_v2.py:1227`) → `EnvironmentPackage` `{archetype, layers FG/MG/BG, elements, palette, light, ground, provenance, validation, period_errors}`. 10 archetypes (8 + `INTERIOR_GENERIC` + `COUNTRYSIDE_ROAD` + `GENERIC_NEUTRAL` fallback), keyword selection (`select_archetype`, `:360`), seeded RNG, attachment + period validation. Elements are boxes / gable prisms / blobs with flat colours. `to_box_dicts()` (`:1335`) feeds the legacy 3D path; `render_environment()` (`:1603`) draws the 2D projection. | **Largest scene-quality gap.** Mai's elements have no surface detail (no windows/shutters/brick/cobble texture), no relief (sills, cornices, chimneys are flat), vegetation is blob/box approximations, and there is no sight-line culling (T2's floating facades + character exiting frame right are this gap showing). P-S1/P-S2/P-S3/P-S5 close it. |
| **2. Sky / light / fog** | 5-stop gradient sky shader on a BackSide sphere r=1100 (`world.ts:119-132`); sun disc + additive halo sprites (golden only); 9 billboarded cloud planes; fog per preset; sun direction frozen per shot from mean view direction (`shotSun`, `world.ts:329`); two-tone shading on all world materials (`shade.ts:47`). | `lighting.light_for()` (`lighting.py:184`) — 12 palettes (day/dusk/night/interior × warm/cold/neutral) with sky_top/sky_bottom, sun colour, ambient, key intensity, light direction, shadow strength; rain forces cold, never darkens day into night. 2D path: flat sky gradient + `shadow_ellipse_spec()` ratio-capped contact shadows (`lighting.py:220`). 3D path: `World25D` flat `scene.background` colour + `THREE.Fog(30, 80)` + fixed 2048 shadow camera (−20..20, far 80) + ACES tone mapping. | **Gap in both paths.** No gradient sky dome, no per-shot sun placement, no two-tone look, fixed shadow frustum. P-S6/P-S7/P-S8 close the 3D-path gap; the 2D path needs painted-sky + per-shot light direction only (P-S7, partial). |
| **3. Per-frame environment pose** | `update()` (`world.ts:349`): camera, shadow fit, sun, sky/fog uniforms, water, foreground visibility, `poseBridge()` dynamics, smoke, cast staging, frustum culling. Pure function of (shot id, frame). | 2D path: `_render_shot()` (`product_renderer.py:3476`) renders the static background **once per shot** (camera fixed within a shot) and re-composites only characters/rain/props per frame — correct under the fixed-camera rule and much cheaper. 3D path: `World25D.updateCamera(t)` with `cut` keyframes (hold-then-jump, no interpolation across cuts) + `characterScreenBoxes()` projection. | **No dynamics gap that matters:** Mai's environments are correctly static within a shot. The repo's dynamics (bridge bounce/drop, flags, bolt flight) are story mechanics with no analogue. The transferable pattern is only "pose = pure function of (shot, frame)" — already the shape of `_render_shot`. Ambient motion (smoke/cloud drift) is optional garnish (P-S15). |
| **4. Character staging** | `stage()` (`cast.ts:429`) assembles `places[]` + `fx[]` per shot from crowd kind (column/sitters/townsfolk/tourists/officer/park): 74 soldiers in files, expression tables keyed to word times, blink tables, march physics. Billboard cards with distance tiers (`tier`, `cast.ts:130`: 4 canvas sizes), view/mirror selection (`viewOf`, `:162`), contact blob shadows + day-only sun tails (`blob`). | `STAGING_X` slots (`product_renderer.py:109`) + `char_metrics()` projection + 12-joint rig + action compiler + prop state machine + expression library; OTS foreground fit + SRS alternation in `_render_shot`; `shadow_ellipse_spec` ratio-capped shadows. Staging is slot-based and data-driven from the script. | **Content gap is intentional and must stay:** the repo's staging is choreography for one story (74 marching soldiers). Only patterns transfer: per-shot stage function (already implicit in `_render_shot`), frustum culling (minor perf add), blob-shadow tails (already superseded by `shadow_ellipse_spec`). Distance tiers have **no analogue** — Mai's characters are vector-drawn, not canvas textures. P-S17. |
| **5. Post chain** | `Bridge.tsx`: InkPass (world outlines) → LensBlur two-stage DOF → Bloom (emissive-only, threshold 1.0) → NEUTRAL tone mapping → GradeEffect → (grain OFF). MSAA 4. Crossfade stacking via `layersAt()` + 4-frame white flash. | **No post chain in either path.** 2D path: PIL composite → FFmpeg. 3D path: `World25D.render()` — ACES tone mapping only, no outline/DOF/grade pass. | **Entire post stack is a gap for the 3D path only.** The 2D path's flat look is intrinsic to PIL drawing; outlines/DOF/grade cannot be bolted onto it without a GPU post stage. P-S9/P-S10/P-S11 — all gated on the 3D path proving frames, and P-S11 gated on Mai's V49 decision. |
| **6. Output** | Remotion: 1080×1920 @ 30fps. 1.3GB bundle warning; ~4fps at 2K. | FFmpeg MP4 1920×1080 @ 24fps (2D path, proven); Motion Canvas + `render25d.mjs` (3D path, **zero frames proven anywhere** — VM Chrome/WebGL block; Windows smoke test still awaited). | Format conflict is total (see §4). The 3D path's viability is the gating question for all 3D-only pieces. |

### 2.2 What the repo does that Mai's engine has no analogue for — and does not need

- **Story physics** (`story.ts:28-40`: `front()`, `marchPhase()`, `deckY()`, `shapeZ()`, `dropW()`): a bespoke simulation of one bridge under one marching column. No general engine needs this; the *idea* of story-time mapping (`tau`, flash-forward shot 1) is already covered by Mai's audio-driven timeline.
- **Shot-time remapping** (`SHOTS[].tau`, `story.ts:46`): flash-forward/flashback time warps. Mai's timeline is linear per script; a future flashback feature would be a script-format extension, not an integration.
- **Card/pool texture system** (`cast.ts:29` `Pool`, canvas-texture dedup, sun-angle-quantised lighting): an optimisation for billboard-card characters. Inapplicable to vector-drawn rig characters.

---

## 3. Per-piece integration plan for SCENES

Verdict key: **ADOPT** = port the mechanism (near-verbatim logic, new code, MIT attribution); **ADAPT** = take the mechanism/pattern, rewrite to fit Mai's data model and locked rules; **REJECT** = do not integrate (reasons + evidence in §4 where rule-breaking).

Every ADOPT/ADAPT piece must: (a) consume script/trait data, never hardcoded story content; (b) add an MIT attribution entry to `THIRD_PARTY_NOTICES.md` (which already exists and already cites this repo for `look_targets.py`); (c) ship with tests before wiring, following the audit's landed-but-unwired precedent (`frame_qa.py` / `synth_sfx.py` / `look_targets.py`, 63/63 tests, nothing wired). Audit P2 references are to the audit's §8 plan.

### 3.1 P-S1 — ADAPT — painted HD texture painters (highest scene-quality gain, 2D path)

| | |
|---|---|
| **Repo source** | `paint.ts`: `ctex()` (`:10`, cached seeded canvas textures), `jit()` (`:33`, per-tile HSL jitter), HD painters `planksHD` (`:269`), `beamHD` (`:320`), `stoneHD` (`:358`, per-key palettes `STONE_PAL`), `cobbleHD` (`:420`), `roofHD` (`:469`), `grassHD` (`:498`), `facadeHD` (`:525`, 72 px/m, louvred shutters, blue-violet glass, glints, curtains ~35%, door with arch); legacy painters `grass`/`cobble`/`stone`/`planks`/`brick` (`:40-158`); tiling helpers `wrapX`/`wrap2` (`:214-220`) |
| **Target** | NEW `ai_clip_studio/paint_textures.py` (PIL painters producing texture images for element faces) → consumed by `render_environment()` (`environment_v2.py:1603`, `_draw_box_element` `:1437`, `_draw_gable_prism` `:1452`); LATER a second consumer exporting the same paintings as canvas textures for `World25D.ts` materials. Audit P2-7 (V6/V7/V8) |
| **Realistic gain** | **Largest single gain for the 2D path.** Facades stop reading as flat colour blocks: windows, shutters, brick courses, cobble setts, plank gaps, roof courses. Directly addresses Mai's "scene thì đơn giản quá" verdict and the T2 "real facades" partial. Does not fix composition or depth — it fixes surface richness only. |
| **Must be REWRITTEN** | Everything: the painters are TypeScript Canvas2D code; the 2D path needs PIL equivalents (same algorithms, new code). Facade window-layout math must be shared with the relief generator (P-S2) so sills/lintels align with painted windows — the repo pairs `facadeHD` with `houseDetail` this way. Palette must come from the archetype/trait palette, not the repo's Broughton colours. **Must NOT port:** `flagTex` (St George's cross, `build.ts:577` — story content), chapel/clock textures, any text/signage painting (Mai's signage comes from `sign_text` traits via `_draw_label_on_face`, `environment_v2.py:1381`). Texel-density targets from `textures.md` (M≤6/M≤3) transfer as *measurement* guidance only. |

### 3.2 P-S2 — ADAPT — gabled house generator + 3D relief

| | |
|---|---|
| **Repo source** | `build.ts`: `house()` (`:492`, gabled house — front facade, gable triangles, roof planes with overhang, chimney; omitted if it blocks a sight line), `houseDetail()` (`:523`, "round 4: real 3D relief on every house (was a flat window-textured box)": stone plinth, cornice, window sills + lintel hoods matched to `facadeHD`'s window math, door step + hood, chimney cap + pot), `STYLES` palettes (8, saturation-reduced across rounds) |
| **Target** | `environment_v2.py`: extend `_facade()` (`:394`) with relief element kinds (plinth / cornice / sill / lintel / chimney / door-step) emitted as `elements` with `geometry: "box"` + a `relief_of` link; `render_environment()` draws them as face offsets; `motioncanvas_spec._env_boxes()` (`motioncanvas_spec.py:375`) + a NEW prism mesh in `World25D.ts` (currently boxes-only; gables are approximated as boxes with a recorded note). Audit P2-7 |
| **Realistic gain** | Medium-high. Facades gain readable depth at medium/wide shots; the "flat box with a painted face" failure mode disappears. Relief only reads at ≥ ~200px facade height — no gain in tight shots. |
| **Must be REWRITTEN** | The generator logic (gable geometry, relief placement from facade parameters) is general; the *placement* (Broughton rows, exclusion zones `inPark`/`inMill`/`inChurch`) is story layout and must be replaced by archetype-builder placement driven by trait data. Roof profile needs a real prism in `World25D.ts` — the current box approximation (recorded in `_env_boxes` notes) would waste the relief work in the 3D path. |

### 3.3 P-S3 — ADAPT — procedural vegetation (clustered lobes + painted canopy)

| | |
|---|---|
| **Repo source** | `build.ts`: `VEG` kinds (`:262`: round/fat/tall/cone/bush/hedge), `addVeg()` (`:327`, clustered smooth spheres + tapered trunks + rounded-box hedges with exact rounding math), `lobeGeo()` (`:285`, detail tiers q 0/1/2 by distance), `leafTex()` (`:269`, 5 LEAF greens, crown/belly gradient, dabs), `leafMat`/`barkMat` (`:282-283`), seeded `rng()` for determinism |
| **Target** | `environment_v2.py`: replace/extend `_tree()` (`:477`, currently a blob approximation) with lobe-cluster elements (`geometry: "blob_cluster"` or multi-blob elements) + a canopy painter in the P-S1 module; `World25D.ts`: sphere-cluster meshes (shared geometry, per-instance scale) + `leafTex`-equivalent canvas texture. Audit P2-7 |
| **Realistic gain** | Medium. Trees/bushes/hedges stop being single blobs; canopy reads as foliage at mid distance. The T5 "green trench tree" and T2 vegetation complaints are partly this gap. Low gain in interiors (no vegetation). |
| **Must be REWRITTEN** | Geometry → Mai's element model (no three.js in the 2D path); canopy painter → PIL (P-S1) + TS canvas texture (3D path). Distance-tier detail (q 0/1/2) transfers only to the 3D path; the 2D path draws one detail level. Deterministic seeding must use the environment seed (`_seed_for`, `environment_v2.py:1219`), not the repo's coordinate hash (`x * 92.7 + z * 31.3`). |

### 3.4 P-S5 — ADAPT — sight-line culling (prevents environment blocking the subject)

| | |
|---|---|
| **Repo source** | `world.ts:74-86` (`sightLines()` — 5 rays per camera sample, see R5); `build.ts:239-244` (`sight` ray list, `inTheWay()` ray-AABB slab test; houses use the full test, props/vegetation use `coreOnly`, centre lines only, "so they can still frame a shot") |
| **Target** | NEW post-pass in `environment_v2.py` (after builders, before `validate_attachments`): drop or shift elements whose AABB intersects any shot's sight lines, using cameras from `camera_planner.viewpoint_for_shot()` (`camera_planner.py:993`); generalise `fit_foreground_to_frustum()` (`environment_v2.py:1548`, currently foreground-only, widest-camera fit) to share the ray test. Audit P2-7 (V8) |
| **Realistic gain** | Medium, defect-preventing rather than beautifying. Directly addresses the class of defect seen in T2 (floating facades, character exits frame right) and the Ep1 v2 limit (map occluded by character in scene 5 — same family: untested element/subject overlap). Also gives the W8 head-tracking-crop decision a cleaner input: fewer occluders means fewer framing rescues. |
| **Must be REWRITTEN** | Aspect 9:16 → 16:9 (R5); sampling loop collapses to one ray set per shot (cameras fixed per shot — no per-frame sampling, no ±8f padding); ray origins/directions from `viewpoint_for_shot` poses, not `camAt()` glides. The `coreOnly` distinction (small props may frame, houses may not block) transfers as-is. The cull must be *reported* (which elements moved/dropped, per shot) in the environment provenance — never silent, per the no-silent-substitution rule. |

### 3.5 P-S6 — ADAPT — two-tone shading (3D path only; highest 3D-look gain; highest risk)

| | |
|---|---|
| **Repo source** | `shade.ts`: `LFB` chunk capture + throw guard (`:21-26`), `TWO_TONE` GLSL (`:27`: sunTerm = sunVis × smoothstep terminator, skyK up-facing brightening, lambert modelling, bounce, shade lift, saturation around luma, indirect zeroed), `twoTone()` (`:47`), `TONE`/`CHAR` uniforms (`:7,14`), `untone()` (`:71`, 60-iteration tone-map inversion for on-screen colour targets under PBR-Neutral); `lights.ts:15` (`LIGHTS` presets: lit/shade/lift/lambert/sideK/term) |
| **Target** | `World25D.ts` materials (`buildBoxes`/`buildGround`): apply the two-tone patch to `MeshStandardMaterial`/`MeshLambertMaterial` via `onBeforeCompile`; preset values via the spec (new `World25DSpec` shading block) fed by `lighting.light_for()` palettes. Audit P2-6 (V4) |
| **Realistic gain** | High **if** the 3D path becomes primary: the flat lit/shade cartoon look is the core of the reference look for 3D geometry. **Zero gain** for the current 2D path (PIL cannot run GLSL). Gain is entirely gated on the 3D path proving frames (see §6 Q1). |
| **Must be REWRITTEN** | The LFB string-replace **cannot be copied**: it is pinned to three r175 chunk text and throws on mismatch, while the engine pins three 0.170.0 (R6). The implementer must EITHER verify `lights_fragment_begin` text on the Windows machine's installed three and pin that exact version, OR reimplement the two-tone as a custom `ShaderMaterial` / `onBeforeCompile` patch written against 0.170's chunks. `untone()` must be re-run for **ACES** tone mapping (`World25D` uses `ACESFilmicToneMapping`; the repo uses PBR-Neutral) — colour targets differ, and copying `TONE`/`CHAR` values verbatim would mis-light. `look_targets.py` already freezes the LIGHT values as measurement constants — re-fit, don't copy. |

### 3.6 P-S7 — ADAPT — gradient sky shader + per-shot frozen sun (3D path; partial 2D)

| | |
|---|---|
| **Repo source** | `world.ts:119-132` (`skyMat` 5-stop ShaderMaterial, BackSide sphere r=1100, `NOINK` layer); `world.ts:329` (`shotSun()` — mean view direction over the shot sampled every 3f, rotated by preset az, lifted by el, cached per shot; `SUN_SHOT` overrides `:67`; `ShotDef` sunAz/sunEl win if present); `lights.ts:45` (`LOOK`: 5-stop skies day `#b8d0ec→#3373cc` at 0/3/8/16/40°, golden `#ffc47c→#8a6f8a`; water colours, bounce, sat, cloud palettes); `world.ts:135-136` (sun disc + halo sprites, golden only) |
| **Target** | 3D: NEW sky dome in `World25D.ts` (ShaderMaterial, stops from the spec) + per-shot key-light placement in `updateCamera`/`applyKeyframe` (compute once per shot from the fixed camera pose — simpler than the repo's sampling). 2D: enrich `lighting.light_for()` palettes with az/el + sky-stop data so `render_environment()` can paint a multi-stop sky and place shadows consistently per shot. |
| **Realistic gain** | Medium. Gradient skies + consistent sun direction per shot; the current flat `scene.background` colour + fixed light is visibly poorer in wides. The "frozen per shot" rule fits Mai's fixed-camera grammar perfectly — the repo's sampling loop collapses to one computation per shot. |
| **Must be REWRITTEN** | Shader code is three-version-stable API (ShaderMaterial) but must be written for 16:9 1080p and the spec-driven `World25D` (no `ShotDef` overrides; overrides come from script trait data if ever needed). Sky-stop **values** are measurement targets in `look_targets.py` — adopt the day stops as a starting point, but the golden palette direction touches V49 (grade direction) and must not become a default without Mai's call. Sun disc/halo: golden-only garnish, lowest priority. |

### 3.7 P-S8 — ADOPT (pattern) — shadow-camera fit + normalBias scaling

| | |
|---|---|
| **Repo source** | `world.ts:364-366` (`Rr = clamp(dist*1.15+7, 12, 95)`, min 30 in golden; `normalBias = L.normalBias * (Rr/12)`; 4096 shadow map) |
| **Target** | `World25D.ts` `buildLights()` (currently fixed shadow camera −20..20, far 80, 2048 map, fixed bias −0.0005): fit the shadow frustum to camera distance per shot; scale normalBias with fit radius |
| **Realistic gain** | Small but safe: crisper, correctly-sized shadows at varying shot distances; removes the fixed-frustum waste/aliasing. No art-direction risk. |
| **Must be REWRITTEN** | Minimal — the formula ports directly; verify against three 0.170's shadow API (stable across 0.170→0.175 for these properties). Keep the 2048 map (4096 is a perf cost with no proven need at 1080p). |

### 3.8 P-S4 — ADAPT — static batch merge (3D path only; performance, not looks)

| | |
|---|---|
| **Repo source** | `build.ts:88` (`Batch`: collect geometries by material, `mergeGeometries` into one static mesh per material, `castShadow`/`receiveShadow`, `matrixAutoUpdate = false`) |
| **Target** | `World25D.ts` `buildBoxes()`: group box geometries by material (colour/roughness) and merge via `BufferGeometryUtils.mergeGeometries` |
| **Realistic gain** | **Zero visual gain.** Fewer draw calls; matters only if the 3D path is slow on Mai's machine. Lowest priority of the ADAPT set; do first only if profiling shows draw-call pressure. |
| **Must be REWRITTEN** | Trivial port; keep per-box `name` metadata out of the merged mesh (names are currently set on meshes — move to a side table if picking/debugging needs them). |

### 3.9 P-S12 — ADAPT — foreground occlusion placement rules (refinement of an existing system)

| | |
|---|---|
| **Repo source** | `story.ts` `FOREGROUND` (2 entries only — C20) + `world.ts` foreground visibility (built once, toggled per frame by frame range + own shot, never sight-line filtered); placement rules in comments/reports: 0.3–0.5× focus distance, 10–25% of one frame edge |
| **Target** | `environment_v2.py` FG layer + `fit_foreground_to_frustum()` (`:1548`): add the placement rules (focus-distance fraction, frame-edge fraction) and per-shot visibility; `product_renderer.py` `_render_shot` FG compositing (`:3901`) already supports the layer — no renderer change needed. Audit P2-5 (V17) |
| **Realistic gain** | Small-medium: foreground occluders add depth layering that the current FG layer provides only incidentally. The gain is in *deliberate* placement (rule-driven, per shot) vs today's frustum-fit-only placement. |
| **Must be REWRITTEN** | The repo's 2 entries are story props (cart, bush) — content is not portable. Only the placement *rules* transfer, applied to trait-driven FG elements. Must respect the F2 standing-box rule: an FG occluder must never cover the subject's standing box — add that as a validation in the FG fit (open question Q4). |

### 3.10 P-S9 — ADAPT — ink outlines (3D path only; high effort; last in sequence)

| | |
|---|---|
| **Repo source** | `ink.ts`: `InkPass` (`:221`) — re-renders world-only into normal+depth target; edge mask via 2nd difference of 1/z (depth jumps, near side only) + normal-angle creases (35–50°, concaveGain 0.7); `DEF` widths 5.1→3.3px @1080×1920 over 6→90m (log), depthLo 0.01/depthHi 0.03, farOpacity 0.95, fade 150→450m, fog-tinted ink; 3×3 tent composite in display gamma; `pxScale = height/1920`; `noInkFallback()` (`:382`) |
| **Target** | NEW post pass in the 3D render path (`render25d.mjs` frame loop and/or `scene25d.tsx` via a `ThreeWorld25DNode` post hook) — the current `World25D.render()` has no post stage at all, so the pass plumbing is new work, not a port |
| **Realistic gain** | Medium-high **for the 3D path**: outlines are what make 3D geometry read as cartoon rather than CG. Zero gain for the 2D path (characters already outlined; PIL environment has no depth/normal buffers to derive edges from). |
| **Must be REWRITTEN** | Layer scheme: the repo's `NOINK` layer 3 holds billboard cards/sky/clouds/smoke; Mai's characters are 2D overlays composited *after* the 3D render, so the layering problem is different and simpler (outline the world, composite characters over it). `pxScale` must be re-based to height/1080; widths re-fit for 16:9 1080p (the repo's 5.1→3.3px @1920-high does not transfer by scaling alone — re-measure on real frames). Audit P2-6 (V1). **Do after** the 3D path proves frames and after P-S6/P-S7 (outlines over unshaded flat boxes still look flat). |

### 3.11 P-S10 — REJECT (for now) — lens-blur DOF

| | |
|---|---|
| **Repo source** | `lensblur.ts`: two-stage thin-lens DOF (`PRE` 16-tap @0.287, `MAIN` 64-tap Vogel disc @0.958 + 32 near-field taps, `:71-72`); CoC = cInf×\|1−focus/depth\|, nearScale 1.2, maxCoC 24; deterministic, no noise; `story.ts:299-322` DOF table |
| **Target** | None. `look_targets.py` already freezes the DOF table as measurement constants |
| **Why reject (for now)** | The DOF table is tuned for vertical close-ups and a moving camera; Mai's fixed-camera-by-cut grammar + F2 standing-box rule keeps subjects sharp by construction, and softening the crisp stickman line risks the exact "méo mó khó hiểu" complaint. Cost is high (two-stage blur in a post chain that does not exist yet). **Revisit only if Mai asks for cinematic depth** — then ADAPT with a 16:9 table re-fit on real frames. Audit P2-6 (V2) |

### 3.12 P-S11 — REJECT (blocked) — applied grade

| | |
|---|---|
| **Repo source** | `grade.ts`: 7-knot monotone cubic Hermite (Fritsch-Carlson tangents) + zone saturation + 3-way tint (Cb/Cr basis) + vignette; `GradeEffect` (`:114`); `GRADES` (`:169`); `gradeFor()` per-shot switch (`:175`) |
| **Target** | None as an applied grade. Curve math already ported to `look_targets.py` for measurement |
| **Why reject** | **Blocked by FLAG-FOR-MAI V49** (grade direction is Mai's creative call) and by the source's own warning (presets fitted to a different renderer, over-correct after relight — `grade.ts:2`). Applying `GRADE_DAY2`/`GRADE_GOLDEN2` to Mai's renderer without re-fitting would be exactly the error the source warns about. Audit P2-6 (V3) |

### 3.13 P-S13/P-S14/P-S15 — REJECT — water shader, bridge dynamics, Strand/chain, smoke/clouds-as-system

| Piece | Repo source | Why reject |
|---|---|---|
| Water shader | `world.ts:543-548` (WATER_DECL/WATER_COL), `paint.ts` water-mark data textures | One river, one story. No water body exists in any of Mai's 10 archetypes. If a river/lake archetype is ever added, the *technique* (onBeforeCompile + data textures) is documented here for a fresh implementation — not a port |
| Bridge dynamics | `world.ts:461` `poseBridge()`, `story.ts:40` `deckY()` | Bespoke simulation of one bridge under one column. No analogue, no need |
| Strand / chain links | `build.ts:140` (`Strand`, up to 440 links) | Bridge rails/chains only. No analogue |
| Smoke / clouds | `world.ts:68,149` (billboarded planes) | **Small exception:** the *ambient* pattern (time-parameterised billboard sprites) is cheap and general. ADAPT-later as P-S15 if a scene needs chimney smoke or drifting clouds — lowest priority, trait-driven, never by default. Not a system to build now |

### 3.14 P-S18 — REJECT — Kenney GLB kit (blocked by V48; nothing to integrate)

| | |
|---|---|
| **Repo source** | `world.ts:17-28` (`KENNEY` 26 names, `loadKit()` silent-drop); `build.ts:449` (`kitClone()`); `build.ts:37` (`toLambert()` + `RECOLOR`/`GREENS`) |
| **Why reject** | The assets **are not in the repo** (C5) — there is nothing to integrate. The silent-drop pattern is a footgun the audit already condemns and Mai's no-silent-substitution rule forbids. **Blocked by FLAG-FOR-MAI V48:** if Mai approves CC0 props for the 25D path, sourcing is from kenney.nl directly, with explicit download, licence record, and fail-loud on missing assets (audit P2-9) — a separate procurement decision, not an integration of this repo. Note R3: the repo's town renders substantially without the kit, so V48 blocks garnish, not structure |

### 3.15 P-S16/P-S17/P-S19/P-S20 — REJECT — character-card shading, cast choreography, camera grammar, crossfades

Covered with code evidence in §4 (rule-breaking). Summary: `cardshade.ts` (card-specific constants, inapplicable to rig characters); `cast.ts` `stage()` content (one story's choreography — patterns only, P-S17 note in §2.1 stage 4); `story.ts` camera grammar (glide/push/dolly/zoom/roll/crane — violates fixed-camera-by-cut); `XFADE`/`layersAt()`/`FLASH_AT` (crossfades violate the hard-cut rhythm; flash is a story beat, implementable as an SFX-driven effect if ever needed, not as a post feature).

---

## 4. Must NOT be integrated — reject list with code evidence

| # | What | Why (locked rule) | Code evidence |
|---|---|---|---|
| X1 | Vertical 9:16 format | Format locked to 16:9 1920×1080 | `templates/sandbox_index_example.tsx:6` (1080×1920); `story.ts:5-6`; `world.ts:81` (`tx = ty * (9/16)`, hardcoded vertical aspect in sight lines); `cardshade.ts:64` (`uPx = height/1920`); `ink.ts` `pxScale = height/1920` |
| X2 | 30fps timeline | 24fps locked; all timing math (glide durations 18–40f, kick decay 7f, blink 4f, march 1Hz) is frame-counted at 30fps | `story.ts:5` (`FPS = 30`); `story.ts:99,117,267`; `cast.ts:175` (`lidAt` 4-frame blink) |
| X3 | English-only + no captions | Vietnamese default; subtitles mandatory (short phrases, ≤2 lines, one font size) | `SKILL.md:19-20` ("No captions or labels in the video", "English only") |
| X4 | Glide / push / dolly / zoom / roll / crane camera | Fixed camera within a shot; angle changes by cut only (Mai verdict 2026-11-12; channel study R9). The repo's grammar *never* holds still | `story.ts:89-99` (grammar comment: "every move is a symmetric smootherstep glide", "Holds push in"); `story.ts:117` `pushK()`; `story.ts:124,130` (`dolly`, `rolled`); every `S-key` function `story.ts:141-155+` applies `pushK`. Mai's `plan_shot()` already encodes the opposite rule: any requested movement resolves to `executed: "STATIC"` with a documented reason (`camera_planner.py:1431`, movement_decision block) |
| X5 | Bean-head characters (3.5 HH) + card-based faces | Head ratio locked 0.34; character art approved as-is (v8); stop iterating characters | `references/reports/characters.md:15,107` (3.5 HH); `cast.ts` card system (`person()`, `:190`, front/side view cards on 600×1000 design cards). Mai's rig: 12-joint, `HEAD_RATIO = 0.34` |
| X6 | Narrator voice | First-person prerequisite rule: ALL scripts first-person by the character(s); EXTERNAL_NARRATOR NONE, 0 narrator lines | `SKILL.md:3` ("voice narration" in the skill description); repo has no dialogue system — narration is the only voice mode, and no voice files ship with it (C5) |
| X7 | Crossfades + white flash as post features | Hard-cut rhythm (~2–5s, channel study R9/R10); transitions are cuts | `story.ts:64-65,69` (`XFADE`, `FLASH_AT`, `layersAt`); `Bridge.tsx` crossfade stacking |
| X8 | Broughton town layout + story content | Universal-code boundary: no hardcoded story layout; locations come from trait data. Also: never copy its premise/art | `build.ts` `buildTown()` coordinates (riverfront rows, main street, church, mill, park — all story-specific); `build.ts:577` `flagTex` (St George's cross; comment notes the old diamond "read as Vietnam's flag"); `story.ts:7-12` (`D0`, `HALF`, `FILES`, `COUNT = 74` soldiers) |
| X9 | Reference frames / sheets (38 frames + 20 sheets) | STUDY-ONLY by audit ruling and task rules; never integrate, push, or upload. They depict the repo's characters/premise | `references/frames/`, `references/sheets/` — not opened for copying by this task; zero copies made |
| X10 | Kenney silent-drop pattern | No silent substitution (loud failure required); assets absent anyway | `world.ts:21` (`.catch(() => [n, null])`); `build.ts` `prop()` silent return on missing kit entry. Contrast Mai's `MissingHistoricalMapData` loud failure (`map_renderer.py:108`) |
| X11 | Card-shading constants | Specific to the repo's design cards; inapplicable to rig-drawn characters | `cardshade.ts:12-15,19,61-67` (R7). Blob-shadow *pattern* already superseded by ratio-capped `shadow_ellipse_spec` (`lighting.py:220`) |
| X12 | Grade presets as applied look | Blocked by V49 + source's own over-correction warning | `grade.ts:2,94-104,157-169` (C15, §3.12) |
| X13 | March physics / bridge simulation as engine features | Story-specific simulation; no general need | `story.ts:28-40`; `world.ts:461` |
| X14 | The repo's lighting *values* as defaults (golden palette) | Golden/warm-rose direction touches V49; day values are measurement targets only | `lights.ts:15,45`; `look_targets.py` header (measurement only, re-fit before applied use) |

## 5. Flagged-decision status — the 6 FLAG-FOR-MAI items (undecided; this report decides none)

All six remain **unanswered** as of this report. Status and what each blocks:

| Item | Subject | Status | What it blocks (scene scope) |
|---|---|---|---|
| **V16** | Impact kicks (7f shake, `story.ts:266-276`) | Unanswered | Any within-shot camera shake. Blocks only the kick portion of audit P2-5. **Nothing in the §3 scene plan needs it** — all scene pieces assume a shake-free fixed camera. If Mai later approves kicks, they arrive as a camera-effect feature, not a scene feature |
| **V24** | Walk cadence reference (studied channel 2–3.3 steps/s vs RicksClips 70–90/min) | Unanswered | Adopting the repo's walk numbers. **Blocks nothing in the scene plan** — march choreography is rejected regardless (§3.15); the rig keeps its locked RicksClips estimates |
| **V33** | Music approach (synthesised vs library vs Gemini traits) | Unanswered | Any score-generator build (audit P2-8). **Blocks nothing in the scene plan** — music is out of scene scope; BGM traits continue to come from Gemini §15 data |
| **V36** | Synthesised non-verbal vocalisations as SFX | Unanswered | Synth human-voice SFX (audit P2-3 extension). **Blocks nothing in the scene plan** |
| **V48** | Kenney CC0 props for the 25D path | Unanswered | **Blocks P-S18 only** (GLB prop sourcing). Does not block P-S1–P-S13: the repo's town renders substantially without the kit (R3), and all procedural pieces (painters, houses, vegetation, culling) are kit-independent. If approved, sourcing is from kenney.nl with explicit download + licence record + fail-loud (audit P2-9) |
| **V49** | Grade direction as creative target (warm-rose/violet) | Unanswered | **Blocks §3.12 (applied grade) and the golden-palette default in §3.6.** Does not block measurement use (`look_targets.py`, already landed), the day-sky stops as a starting point, or any other scene piece. The grade question should be asked alongside the 3D-path proof frames, when Mai can see the ungraded render first |

## 6. Sequencing recommendation + open questions

### 6.1 Recommended sequence (for ATLAS as single-writer executor, after all 4 research reports)

**Phase S-A — 2D path, no new dependencies, no Mai decision needed.** Closes the largest proven defects with the proven renderer:
1. **P-S1** painters (PIL) — new module + tests, then wire into `render_environment()` behind the existing element model.
2. **P-S2** house relief + **P-S3** vegetation — extend archetype builders; keep the `EnvironmentPackage` contract unchanged (new element kinds only).
3. **P-S5** sight-line culling — post-pass with reported (never silent) adjustments; validate against the T2 shot set (floating facades / frame-exit) as a regression check.
4. **P-S12** foreground placement rules — small refinement of the existing FG fit; include the F2 standing-box non-occlusion validation.

**Phase S-B — 3D path, gated on the Windows smoke test producing real frames.** No 3D-path scene work before the first real `World25D` frame exists — otherwise the work cannot be verified:
5. **P-S8** shadow fit (small, safe) → **P-S7** sky dome + per-shot sun → **P-S4** batch merge (only if profiling shows need).
6. **P-S6** two-tone shading — only after the three-version question (Q2) is answered on the Windows machine; re-fit `untone()` for ACES.
7. **P-S9** ink outlines — last; re-fit widths on real 1080p frames.

**Blocked pending Mai:** applied grade (§3.12, V49), Kenney sourcing (§3.14, V48). **Never:** §4 reject list.

**Cross-cutting:** every ported mechanism adds an MIT attribution entry to `THIRD_PARTY_NOTICES.md` naming the source file + what was taken (pattern vs values). The audit's landed-but-unwired precedent (tests first, wiring after) applies to each piece.

### 6.2 Open questions

| # | Question | Why it matters | For |
|---|---|---|---|
| Q1 | Is the 2D PIL path or the 3D Motion Canvas path the primary render target for scene investment? | §3 splits cleanly by path, but effort allocation depends on the answer. The 2D path is the only proven renderer; the 3D path has zero proven frames. If 3D is primary, Phase S-B gates everything and the smoke test is the critical path. | ATLAS / Mai (product direction) |
| Q2 | What three version is installed on Mai's Windows machine — 0.170.0 (per `motioncanvas25d/package.json`) or 0.175 (per the repo's reports)? | Decides whether the two-tone LFB patch (P-S5) is verifiable or must be rewritten as a custom shader. Cannot be answered from this VM (no npm install allowed; VM Chrome is blocked anyway). | Windows smoke-test run |
| Q3 | Does Mai want DOF and/or ink outlines at all, beyond the V49 grade question? | P-S10/P-S11 are significant post-chain work. A "no" saves the effort; a "yes, later" keeps them sequenced last. Best asked with proof frames in hand. | Mai (art call) |
| Q4 | Foreground-occlusion rules vs the F2 standing-box rule: may an FG occluder ever overlap the subject's standing box? | P-S9-rules needs this as a validation constraint. Recommendation: never overlap the standing box (occluders frame, never cover). Needs confirmation, not invention. | ATLAS (framing test) / Mai if contested |
| Q5 | Should the PIL painters (P-S1) and the TS canvas-texture painters (3D path) share one algorithm specification, or diverge per path? | Sharing one spec (same seeds, same layout math) keeps 2D proofs and 3D renders visually consistent — the same argument W6 used for staging the same `EnvironmentPackage` in both paths. Recommendation: one spec, two implementations, shared test vectors. | ATLAS (implementation) |
| Q6 | The audit's P2-5 mentions V19 framing targets (headroom/horizon/camera-height values from `depth.md:19-20`, confirmed C16). Should those become framing *validations* in `camera_planner.validate_framing()`? | They are measurement values from a different reference channel; adopting them as validations would be a new constraint on Mai's framing, not a scene integration. Left open deliberately — do not adopt silently. | ATLAS / Mai |

---

## Appendix A — Verification method & reproducibility

- **Repo reads:** full reads of all 12 scene-code files listed in §1 + `SKILL.md` + spot reads of `references/reports/*.md` (characters, depth, outlines, lighting, textures, grade, CONTEXT). No file in the repo was modified; no command wrote into it. `node --check` was not needed (no execution; static reads + grep only).
- **Engine reads:** full read of `World25D.ts`; targeted reads of `environment_v2.py` (ARCHETYPES `:197`, `build_environment` `:1227`, `render_environment` `:1603`), `lighting.py` (palettes `:89`, `light_for` `:184`, `shadow_ellipse_spec` `:220`), `camera_planner.py` (`viewpoint_for_shot` `:993`, `plan_shot` `:1431`), `product_renderer.py` (`_render_shot` `:3476`, background build `:3790-3930`), `motioncanvas_spec.py` (`_env_boxes` `:375`, `build_world` `:433`), `map_renderer.py` API, `render25d.mjs` structure, `scene25d.tsx` / `ThreeWorld25DNode.ts` headers, `look_targets.py` header, `THIRD_PARTY_NOTICES.md` existence.
- **Counts re-verified:** 98 working-tree files / 29 `.git` files; 12,522 lines; 26 Kenney names; 15 shots; 21 DOF entries; 5 KICKS; 2 FOREGROUND entries; 10 environment archetypes (8 + INTERIOR_GENERIC + COUNTRYSIDE_ROAD, plus GENERIC_NEUTRAL fallback); 12 lighting palettes.
- **Hash re-check (Appendix R2):** see §1.2 R2. Current tree state: `product_renderer.py` 4986 lines, `camera_planner.py` 1765 lines, `environment_v2.py` 1738 lines, `motioncanvas_spec.py` 1135 lines, `map_renderer.py` 562 lines, `lighting.py` 315 lines, `World25D.ts` 307 lines.
- **Not verified by this task:** runtime behaviour of any repo code (forbidden); current test-suite counts (quoted from handoff); Motion Canvas rendering on any machine (no frames exist); the `references/frames` and `references/sheets` image contents beyond their STUDY-ONLY status (not opened for copying).

## Appendix B — Repo scene-code file inventory (for the executor)

| File | Lines (approx) | Role in scene pipeline | Integration relevance |
|---|---|---|---|
| `templates/bridge/story.ts` | ~330 | Shots, camera grammar, kicks, DOF, foreground, story physics | Grammar REJECT (§4 X4); DOF table measurement-only; FOREGROUND rules ADAPT |
| `templates/bridge/world.ts` | ~580 | Scene graph, sky, lights, water, bridge, per-frame pose | Sky/sun/shadow-fit ADAPT; water/bridge REJECT |
| `templates/bridge/build.ts` | ~600+ | Batch, Strand, vegetation, banners, houses, town | Houses/vegetation/batch/culling ADAPT; town layout REJECT |
| `templates/bridge/paint.ts` | ~560+ | Legacy + HD texture painters | Painters ADAPT (P-S1, highest gain) |
| `templates/bridge/lights.ts` | ~80 | LIGHTS/LOOK presets | Values measurement-only; structure ADAPT |
| `templates/bridge/shade.ts` | ~90 | Two-tone GLSL + untone | ADAPT with version rewrite (P-S5) |
| `templates/bridge/cardshade.ts` | ~90 | Character-card shading | REJECT (X11) |
| `templates/bridge/ink.ts` | ~390 | InkPass outline post | ADAPT last (P-S10) |
| `templates/bridge/lensblur.ts` | ~150 | DOF + grain post | REJECT for now (§3.11) |
| `templates/bridge/grade.ts` | ~180 | GradeEffect + presets | REJECT blocked (§3.12, V49) |
| `templates/bridge/Bridge.tsx` | — | Post chain assembly + crossfades | Chain order reference only; crossfades REJECT |
| `templates/bridge/cast.ts` | 473 | Cast staging, pools, tiers, blobs | Patterns only; content REJECT |
| `SKILL.md` | — | Skill definition + constraints | Confirms vertical/English/no-caption rules (X1–X3) |
| `references/reports/*.md` | — | Frame-measured look documentation | Measurement source for `look_targets.py`; values, not code |

---

*End of R2 report. No code was modified, no files copied, no push, no upload. The 6 FLAG-FOR-MAI items remain with Mai. ATLAS executes any merge/delete/integration only after reading all 4 consolidation reports (R1–R4).*
