# Editing and route-animation tooling review

Reviewed on 2026-12-02. This report separates reusable ideas from runtime
dependencies. No third-party editor was installed or silently added to the
production path.

## Travel Animator

Official documentation confirms a Python 3.12+ MCP package, account login and
credit-backed video export. Creating/editing a project does not consume credits,
but exporting does.

Decision: optional future adapter only. It is suitable for user-authored travel
routes, but it must not become a required VEBAY renderer because production
would then depend on an account, Internet access and per-export credits. The
local Cesium route primitive should implement the same useful grammar:
waypoints, vehicle, route trim, camera follow and vertical export.

Sources:

- https://www.travelanimator.com/mcp/quickstart
- https://www.travelanimator.com/mcp

## OpenChatCut

The official repository documents a resource catalog for motion graphics,
sound effects, transitions, zooms and LUTs, including preview-before-download,
creator/license metadata and local extension management. It also exposes an MCP
endpoint and an editable/undoable timeline workflow.

Decision: reuse the manifest ideas, not the application. VEBAY should retain its
single renderer and add a validated resource manifest containing license,
preview, semantic tags and capability compatibility. Installing the whole
editor would introduce a second timeline, a Node 24 runtime requirement and a
large separate desktop stack.

Source: https://github.com/0xsline/OpenChatCut

## OpenMontage

The official architecture uses pipeline manifests, stage skills, artifact
checkpoints, capability discovery, mechanical review and optional human gates.
It treats the agent as control plane rather than hiding unsupported tool calls
behind a fallback.

Decision: adopt capability registry + checkpoint + review concepts. Do not copy
the provider-heavy production stack into VEBAY. Gemini must plan only against
capabilities that the geographic renderer actually exposes.

Sources:

- https://github.com/OpenMontageInc/OpenMontage
- https://github.com/OpenMontageInc/OpenMontage/blob/main/docs/ARCHITECTURE.md

## GhostCut and generic local clippers

The verifiable GhostCut repository focuses on editable rough cuts, OTIO/FCPXML,
beat-synced recap reels, word-level captions and mechanical render checks. This
is useful for final editorial interchange and QA, not for geographic rendering.
The separate claims about an Ollama/Qwen faceless editor and a generic Local AI
Video Clipper were not tied to one authoritative repository in the supplied
material, so they are not dependencies.

Decision: keep FFmpeg as final mux/QC and consider OTIO export later. Do not add
an unverified repository to the production path.

Source: https://github.com/DanielSensual/ghostcut

## Implemented result

The current local proof implements the reusable portion directly:

1. Data-driven target and timing from `story_config.json`.
2. Continuous Earth rotation and geographic fly-to.
3. Country polygon selected from the shared Natural Earth dataset.
4. One border trace that remains visible; display stroke is simplified while
   the source polygon remains unchanged.
5. Country fill, flag card and safe-zone typography.
6. Geodesic route trim, endpoint pins, moving aircraft and trailing pulses.
7. Explicit `SCHEMATIC_DEMO` disclosure rather than inventing a real route.
8. Deterministic 60 fps frame export and FFmpeg validation.

The proof is intentionally isolated until NASA regional tile LOD, sourced route
ingestion and production timeline integration pass the next gates.
