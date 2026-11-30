# VEBAY Universal Character Asset Contract v2

The engine validates artwork against what each shot uses. A missing capability blocks that shot; it does not authorize a mannequin, procedural redraw, invented feature, or camera move unsupported by the artwork.

## Capability levels

| Level | Valid use | Required only when used by shots |
|---|---|---|
| `STATIC_2D` | Display, translate, scale, limited camera-relative motion | Every visible view |
| `CUTOUT_2D` | Articulated body-part motion | Used layers and their verified joint anchors |
| `MULTIVIEW_2D` | Switch among authored views | Each camera-facing view actually requested |
| `RIGGED_2D` | IK, acting, facial performance, prop interaction | Used layers, expressions, joints and attachment anchors |
| `2.5D_CHARACTER` | Authored 2D/2.5D planes in Blender space | All above plus shot-declared 2.5D constraints |

Levels describe capability, not visual quality. A higher level does not create absent views or features. The Scene Director must constrain camera and performance to the compiled capability manifest.

## Manifest rules

- `provenance` records source and version. It is separate from `rights`.
- `rights` records copyright owner, license, internal-preview permission and commercial permission independently.
- Commercial `PRODUCTION_RELEASE` accepts only evidenced commercial licenses and `commercial_use: true`.
- Internal preview may use a narrower license only when `internal_preview: true`.
- `features` declares design truth. `false` means the feature must not be invented (for example, brows).
- `views`, `layers`, and `expressions` point to files inside the episode folder.
- Every required anchor contains an authored numeric `point` or `position` and `verified: true`. Automatic or guessed anchors are not verified.
- The compiled rig records file hashes and the exact shot requirements for which it was verified.

The JSON schema is [`character_asset_manifest.schema.json`](character_asset_manifest.schema.json). A production package puts its editable sources, manifest, revisions, generated rig, and final media under the same `episodes/<ID>/` tree.

## GPT production handoff

1. Supply the original transparent artwork and identity reference; do not supply a labeled contact sheet as the only render asset.
2. Export only the camera views identified by shot analysis. Keep identity, proportions, costume, palette and line language consistent across them.
3. Export separate transparent layers for every body part that the planned performance moves. Do not flatten occluded joint geometry needed for articulation.
4. Provide authored anchors in source-pixel coordinates after checking them against the actual layer geometry.
5. Export only expressions and facial parts present in the original design. Record absent features explicitly in `features`.
6. Record generator/artist, source/version, copyright owner, license evidence, and whether commercial YouTube use is allowed.
7. Run the compiler and review representative keyframes before production render. A schema-valid package is not visual approval.

Asset discovery searches shared assets, prior episodes, and the current episode before reporting a missing manifest. A JSON reference or old render log is only a candidate, never proof that reusable production artwork exists.
