# Phase H — Motion Canvas proof / Windows execution package

Date: 2026-11-12 (verified 18:46 +07). Owner: ATLAS. Directive §11.

## Verdict

**No Motion Canvas frame has been rendered.** The VM block is
unchanged, re-confirmed fresh today (see §3). What Phase H delivers
is a Windows execution package verified as far as this VM can
verify it: dependencies install, the TypeScript compiles under
strict mode, the bundle builds, the Python emitter's output
validates and matches the renderer's contract field-for-field,
and the render script fails honestly without Chrome. The render
itself still needs Mai's Windows machine with real Chrome. No
claim of a rendered frame is made anywhere.

## 1. B-Q5: emitter tolerance for the new environment keys

Checked by reading `motioncanvas_spec._env_boxes`: it reads only
`id / center / size / color / geometry / kind / layer / material`
from each element. It never touches `extra` (where P-S2's
`window_layout` and P-S12's landmark tags live) and never touches
package-level `landmarks / fg_fit / negative_constraints_applied`
provenance. **Result: the emitter tolerates all of B's new keys —
no crash, no stripping needed.**

**Fidelity gap (honest):** tolerance is not fidelity. Window
layouts, landmark tags, relief provenance and fg_fit adjustments
are DROPPED on the 3D path — the Motion Canvas world gets boxes +
colours only. Emitting window layouts as emissive planes and
landmark tags as named groups is future work, recorded here, not
done.

## 2. Emitter output verification (real Ep1 package)

`emit_job_spec` on the authoritative Ep1 v2 package + Phase B
plan: `validate_job_spec` returns **0 errors** for all 6 scenes.
Scene worlds: 217 / 8 / 19 / 83 / 45 / 128 boxes. Scene 1 carries
`environment_archetype: EUROPEAN_STREET_1900`. Scene 2 (map) uses
the `map_deferred` phrase staging with its note; maps still render
via `map_renderer` on the 2D path.

Contract check against `World25D.ts` (`World25DSpec`): every
required field is present with the right shape — sky/ground,
`key_light` (color/intensity/position/target), ambient triple,
`point_lights`, `camera_initial`, `camera_keyframes`
(t/position/target/fov/cut), `character_anchors` (id/feet/height),
boxes (name/center/size/color/roughness). Extra emitter keys
(geometry/kind/layer/material) are harmless at runtime.

Hard-cut grammar reaches the 3D path: every shot-boundary
keyframe carries `cut: true` with a duplicate-t hold pair
(e.g. scene 1: 10 keyframes, cuts at 2.33 / 4.08 / 5.54 / ...).
The camera is fixed within a shot and jumps by cut, per D2.

## 3. VM block, re-confirmed 2026-11-12 18:46

- `/opt/meta-chromium/chrome --headless=new --disable-gpu
  --no-sandbox --dump-dom about:blank` → **exit 13**, stdout 0
  bytes, stderr: `Hatch WebGL domain policy is required for
  browser startup` (chrome_main_delegate.cc:1283). Identical to
  the W6 finding.
- No other browser: `chromium`, `google-chrome`, `firefox` all
  absent from PATH; no Playwright browsers in
  `~/.cache/ms-playwright`.
- `node render25d.mjs --spec example_spec.json --out ... --fps 24`
  → **exit 2**, message lists every Chrome candidate and why each
  failed, **no frames directory created**. The script never
  renders fake output.

## 4. TypeScript + bundle verification (scratch copy)

In a scratch copy under
`acceptance_loop/cinematic_upgrade/phase_h_ts/` (the tree itself
was not polluted with node_modules):

- `npm install` → exit 0 (67 packages).
- `npm run typecheck` (strict tsc) → **exit 0, zero errors**
  across World25D.ts, ThreeWorld25DNode.ts, scene25d.tsx.
- `npm run build-world` (esbuild bundle) → exit 0,
  `World25D.js` 846,252 bytes.
- Logs kept: `npm_install.log`, `typecheck.log`, `build.log`.
  (node_modules removed after verification to save 173 MB.)

## 5. What Mai needs to run on Windows (unchanged)

`README_WINDOWS.md` §2: `npm install`, `npm run build-world`,
`node render25d.mjs --spec example_spec.json --out frames --fps
24` → expected 120 frames, 1920×1080. The example spec covers a
continuous camera move + parallax + lighting; the full smoke
content the directive wants (standing / walking / turning / prop
interaction / hard cut / depth / lighting) comes from a REAL job
spec (`world25d_spec.json`, §2b) — the emitter now produces one
with cut flags, anchors and the scene's own environment. The
smoke-test evidence from her machine is still outstanding.

## 6. Open items

- The actual Motion Canvas render (Windows, Mai's machine).
- P-S2/P-S12 fidelity on the 3D path (window layouts, landmark
  tags) — see §1.
- `scene25d.tsx` (the Motion Canvas scene path) typechecks but
  has never executed; only `render25d.mjs` (the direct path) has
  a runnable smoke command.
