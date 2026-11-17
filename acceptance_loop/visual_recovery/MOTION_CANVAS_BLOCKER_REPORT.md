# P7 — Motion Canvas: exact VM blocker + Windows test package status

Date: 2026-11-12. Verified by ATLAS on this VM. No Motion Canvas frame
has been rendered anywhere yet — nothing in this file claims otherwise.

## 1. Exact VM blocker (reproduced 2026-11-12)

Command:

```sh
/opt/meta-chromium/chrome --headless=new --disable-gpu --no-sandbox \
    --dump-dom about:blank
```

Result:

- Exit code: **13**
- stdout: **0 bytes** (no DOM dumped)
- stderr, first line:

  ```text
  [1112/152826.335230:ERROR:chrome/app/chrome_main_delegate.cc:1283]
  Hatch WebGL domain policy is required for browser startup
  ```

The VM's Chromium refuses to start at all: a Hatch WebGL domain policy
is required for browser startup. This is an environment policy, not a
missing flag — `--disable-gpu`, `--no-sandbox`, and `--use-gl=swiftshader`
do not change it, and the launch probe in `render25d.mjs` reports it
loudly (exit 2) instead of rendering anything. `render25d.mjs --scene 1`
against a real job spec reaches Chrome detection and stops with this
exact error, which also proves the spec-selection path works up to the
browser launch.

Consequence: **no Motion Canvas / Three.js frame can be produced on
this VM.** The 2D code renderer remains the only render path here. The
Windows package below is the only route to real Motion Canvas frames.

## 2. Windows test package (refreshed 2026-11-12)

Location: `ai_clip_studio/motioncanvas25d/` (7 files + this report's
parent folder). Versions: `@motion-canvas/2d` + `@motion-canvas/core`
3.17.2, `three` 0.170.0, `puppeteer-core` 25.16.0, `esbuild` 0.24.0,
`typescript` 5.6.3.

What changed in this refresh:

- `render25d.mjs` gained `--scene N`: a real pipeline job spec
  (`world25d_spec.json`) holds one world per scene under `scene_specs[]`,
  while the script previously accepted only single-world specs
  (`example_spec.json`). `--scene` selects by the scene number and
  fails loudly (exit 2) when omitted, out of range, or used on a
  single-world spec. Verified on the delivered Ep1 job spec: scene 1
  selects a 17.14 s world with 6 scenes listed.
- PENDING (W6, pipeline side): `motioncanvas_spec.py` must emit
  EnvironmentPackage elements into each scene `world` instead of the
  legacy boxes (see §3). The `--scene` mode above already consumes
  whatever `world` the emitter produces, so no renderer change is
  needed when the emitter lands.

Smoke test (Mai's Windows PC, real Chrome):

```powershell
cd <repo>\ai_clip_studio\motioncanvas25d
npm install
npm run build-world
node render25d.mjs --spec example_spec.json --out frames --fps 24
```

Expected: 120 frames `frame_0000.png` … `frame_0119.png`, 1920x1080,
24 fps. Then, with a real job spec copied from a pipeline run:

```powershell
node render25d.mjs --spec world25d_spec.json --scene 1 --out frames_sc1 --fps 24
```

Expected: one scene's frames at the scene's own duration. Send frames
(or the console output + exit code on failure) back for verification.
The Motion Canvas editor path (`scene25d.tsx` via `motion-canvas
render`) is the primary path; `render25d.mjs` is the independent
fallback that proves the same world renders without the Motion Canvas
toolchain.

## 3. Spec emitter status (pipeline side)

`ai_clip_studio/motioncanvas_spec.py` emits `world25d_spec.json` per
job (flow stage 7b, failures loud, never a gate). Each `scene_specs[]`
entry carries `world` in the exact shape `World25D.ts` consumes
(`boxes`, `camera_initial`, `camera_keyframes`, `character_anchors`,
`key_light`, `point_lights`, sky/ground). Camera keyframes mirror the
2D renderer's `viewpoint_for_shot` geometry (real per-shot viewpoints,
fixed within a shot).

W6 (landed 2026-11-12, verified on the Ep1 package): each scene world
now stages the SAME EnvironmentPackage the 2D renderer builds from the
scene's §15.3 trait block — same deterministic inputs, same archetype
(street 82 boxes, interior 19, barracks 38, countryside 32, trench
128), same light/sky/ground values, with the archetype + provenance
recorded on the world. Gable prisms are emitted as boxes (recorded;
World25D has no prism mesh); non-box geometries are skipped and
counted. Map-type scenes defer with a note (maps render via
map_renderer in the 2D path); per-shot location overrides are noted
(one world per scene cannot represent them). Camera poses in the spec
are PLANNED — stage 7b runs before the render, so no executed pose
exists yet; the planned geometry is identical to what the 2D renderer
executes via `viewpoint_for_shot`.

## 4. What is still unproven

- No frame from `World25D.ts` / `scene25d.tsx` / `render25d.mjs` has
  been seen on any machine (VM-blocked here; Mai's 2026-11-12
  confirmation that Motion Canvas "runs comfortably" on her PC has
  not been tied to THIS code — her clarification is still unanswered).
- The Motion Canvas editor render path (`motion-canvas render`) has
  never been executed.
- Character anchors in the spec are positions only; no 3D character
  rig exists in `World25D.ts` (2D characters are composited by the
  2D renderer; the 25D path stages boxes/anchors only).

Do not claim Motion Canvas production readiness from TypeScript
compilation, JSON specs, or this report. Frames or it didn't happen.
