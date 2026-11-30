# Character Asset Brief: `char_hitler`

Status: **BLOCKED — no reusable production character artwork or manifest verified.** Do not render `PRODUCTION_RELEASE` from the procedural character seen in earlier Blender logs.

## Discovery result

The repository scan found references in `motioncanvas_package.json` and old Blender render logs. It found no character sheet, layered PNG/SVG, source artwork, prior character manifest, or licensed reusable character asset for `char_hitler`.

## Shot-derived requirement

Minimum capability: `RIGGED_2D`.

| Shot | Required view | Performance |
|---|---|---|
| `SHOT_01_ISOLATED_INDIVIDUAL` | front | walk, slow down |
| `SHOT_04_PROTAGONIST_REACTION` | three-quarter | clutch portfolio, rotate, directed eyeline, reaction |
| `SHOT_05_DECISION_INSPECTION` | three-quarter back | approach, lean in, read decree |
| `SHOT_06_MONUMENTAL_RESOLUTION` | front | stand resolute |

Shots 02 and 03 do not establish a direct `char_hitler` requirement in the current package. A profile or full back view is not required by the present shot list. If the camera plan changes, rerun analysis before authoring.

## Artwork to provide

- Transparent views: `front`, `three_quarter`, `three_quarter_back`.
- Layers: torso; left upper/lower arm and hand; left and right upper/lower legs. Include head/neck layers if the directed eyeline is articulated rather than baked into expression variants.
- Expressions: `directed_eyeline`, `reaction`, each preserving the original character DNA. Do not add facial features absent from the approved identity design.
- Prop: the existing 1914 artist portfolio must remain a separate attachable asset.
- Verified anchors: root, hip, left shoulder/elbow/wrist, left/right hip/knee/ankle, and portfolio prop attachment. Add head/neck anchors if head motion is authored.
- Consistent 1914 identity: lean angular oval head, side-parted forehead sweep, period wide Kaiser mustache, dark civilian bohemian costume and fixed proportions from the episode package.
- Source/version, creator or generator, copyright owner, license evidence, internal-preview scope, and explicit commercial YouTube permission.

Export both the clean character sheets and individual transparent layer files. Do not include labels, guides, checkerboards or baked backgrounds in render layers.
