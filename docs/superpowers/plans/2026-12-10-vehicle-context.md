# Vehicle scale and contextual editing implementation plan

**Goal:** Apply the approved two-mode scale and contextual documentary rules in shared code, then verify the three existing episodes through the actual renderer.

**Architecture:** Pure projection/context contracts in `engine/entity_3d`; existing MapEffect renderer consumes them. Missing physical/provenance evidence produces explicit illustrative labels and release blockers, never invented measurements. Existing episode scripts remain unchanged.

**Tech stack:** Python, Pillow, existing GLB rasterizer, real-route projector, ffmpeg and the production renderer.

**Spec:** User-approved 2026-12-10 specification in this chat: close-up at zoom >=12.5, regional symbols below12.5, bank <=12 degrees, context-gated weather, sourced route semantics, location/development/result, Full-HD60 acceptance.

## Constraints and review focus

- Preserve unrelated working-tree changes; only shared engine/tools/docs edits.
- Meter projection must include the camera transform, not only nominal Web Mercator resolution.
- A minimum-size floor must disclose enlargement; missing dimensions cannot be called true scale.
- Do not equate a CDN publication date with capture date or publisher with photographer/rights holder.
- A rights-valid photograph may still show the wrong subject, date or place.
- Generated artifacts stay inside their existing episode folders. No upload or script rewrite.

## Tasks

- [ ] Regression tests: scale at latitude/zoom, projected scale, unknown dimensions, bank, weather masks, provenance fail-closed.
- [ ] Shared projection policy; wire into moving models and automatic route heads; directional shadow and bank.
- [ ] Shared weather/route context checks, protected title/data masks and three-beat evidence checks.
- [ ] Image and claim audit with explicit unresolved evidence; SHA-bound acceptance runner.
- [ ] Run focused regression tests, full three-episode preflight, actual Full-HD60 render attempts, contact sheets/crops and post-render audits.

Run steps inline using the executing-plans workflow. No automatic commit or external publication.
