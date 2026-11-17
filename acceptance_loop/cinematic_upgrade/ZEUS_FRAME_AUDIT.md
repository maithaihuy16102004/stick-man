# Zeus Draft Frame Audit (§18) — job req_e0b777f729a5

Date: 2026-11-13. Auditor: ATLAS (firsthand inspection of the rendered frames).
Method: the middle frame of each of the 87 shots (6 contact sheets,
`zeus_audit/sheet_1..6.png`), cross-checked against the job's own records
(`timeline.json` shot list, `camera_accounting.json`, `subtitles.json`,
`audio_plan.json`, `foley_sync.json`, `mp4_verification.json`).

## Verdict: 0 of 6,780 frames reused

Every shot is re-rendered. This is not a judgment that every frame looks bad —
several shots stage correctly — it follows from three independent facts:

1. **The clock changed.** The new plan (graph-mode lead durations + the
   unified frozen timeline) re-times every shot. No old frame aligns with any
   new shot boundary, so frame-level reuse would misplace every cut.
2. **The cast was incomplete in every shot.** The old render staged 4 of the
   14 declared characters (the `is_extra` parser bug: every silent character
   was excluded). No Cyclopes, no Titans, no siblings as distinct characters
   appear anywhere in the draft. The corrected cast is 14.
3. **The audio is regenerated wholesale.** The P0 narration bug misplaced all
   32 narration lines in the old mix (+3.0 to +8.3s, verified by the §19
   verifier); footsteps were computed but omitted (`omitted_peak`); the forge
   hammer strike rendered no sound (unmapped). Subtitles were built from the
   same buggy starts, so they match the old render, not the frozen schedule.

## Global defects (apply to the whole draft)

| Defect | Evidence |
|---|---|
| Cast 4/14 (extras gap) | `character_design.json` + every contact sheet: at most 3 figures per shot; Cyclopes/Titans/siblings absent |
| Brown-box props | Stone, trident, bolt, cup render as brown rectangles (shots 18–20, 23–26, 29, 31–37, 58–63, 74). The bolt as a brown box was already documented in Test F |
| Narration misplaced | §19 verifier: 19 onset failures, +3.025 to +8.285s on narration lines; dialogue exact |
| No footsteps | `foley_sync.json`: 129 placements, status `omitted_peak` (base mix peaked at the −1 dBFS bound) |
| No hammer sound | SFX_009 unmapped in the old job (0 anchored segments) |
| Subtitle word splits | "tiết / kiệm" (shot 13), "phương / pháp" (shot 15), "thần thánh" split (Test F); subtitles sit low |
| "street" location default | Scene 10 `location_keyword: "street"` (an invented default, §5.2) → a modern bus renders in ancient Greece (shots 75–85) |

## Defect classes (shot-specific)

- **FR-LEG** — leg-crop framing: heads cut, legs fill the frame.
- **FR-HEAD** — giant-head framing: one head fills the frame at a wildly
  different scale from the other figures.
- **FR-EXIT** — subject exited the frozen crop (black frame + head sliver).
- **FR-EMPTY** — subject tiny in a mostly empty frame.
- **FR-EDGE** — subject cut at the frame edge.
- **PROP-BOX** — brown-box prop visible in the mid-frame.
- **ENV-BLOB** — purple/blue ellipse artifact (mis-staged element).
- **ENV-BUS** — modern bus in scene 10.
- **ENV-DARK** — dark, near-empty interior (cave/Tartarus).
- **SUB-SPLIT** — subtitle word split visible in the mid-frame.
- **STAGE** — staging does not show what the shot is about.
- **CAST** — a named character is absent from a shot about them.

## Per-shot table

Shot = index in `timeline.json` (87 shots, 6,780 frames in shot dirs + 12 tail
frames = 6,792). "—" means no shot-specific defect in the mid-frame; the
global defects above still apply, and the timing verdict (re-render) applies
to every shot.

| Shot | Sc | Type | Fr | Defects |
|---|---|---|---|---|
| 0 | 1 | medium | 29 | — |
| 1 | 1 | medium | 29 | — |
| 2 | 1 | extreme_close_up | 74 | — (tight ECU, acceptable) |
| 3 | 1 | reaction | 84 | FR-HEAD |
| 4 | 1 | establishing | 72 | — |
| 5 | 1 | reaction | 81 | — |
| 6 | 2 | medium | 39 | — |
| 7 | 2 | medium | 83 | — |
| 8 | 2 | close_up | 83 | — |
| 9 | 2 | reaction | 91 | FR-HEAD |
| 10 | 2 | close_up | 115 | — |
| 11 | 2 | medium | 66 | — |
| 12 | 2 | close_up | 66 | — |
| 13 | 2 | medium | 67 | SUB-SPLIT (tiết / kiệm) |
| 14 | 2 | reaction | 74 | SUB-SPLIT (fragment "diện tích.") |
| 15 | 2 | reaction | 112 | SUB-SPLIT (phương / pháp) |
| 16 | 3 | tracking | 53 | ENV-DARK |
| 17 | 3 | medium | 39 | ENV-DARK, FR-EDGE |
| 18 | 3 | object_insert | 33 | ENV-DARK, PROP-BOX |
| 19 | 3 | establishing | 61 | PROP-BOX |
| 20 | 3 | object_insert | 61 | FR-LEG, PROP-BOX |
| 21 | 3 | reaction | 69 | ENV-BLOB (purple) |
| 22 | 3 | close_up | 114 | FR-HEAD |
| 23 | 3 | object_insert | 121 | FR-LEG, PROP-BOX |
| 24 | 3 | medium | 69 | PROP-BOX |
| 25 | 3 | reaction | 75 | ENV-DARK, PROP-BOX |
| 26 | 3 | medium | 84 | ENV-DARK, PROP-BOX |
| 27 | 4 | tracking | 34 | ENV-DARK |
| 28 | 4 | tracking | 45 | ENV-DARK |
| 29 | 4 | object_insert | 29 | FR-LEG, PROP-BOX (box on floor) |
| 30 | 4 | medium | 22 | ENV-DARK |
| 31 | 4 | establishing | 77 | ENV-DARK, PROP-BOX, FR-EMPTY |
| 32 | 4 | medium | 85 | ENV-DARK, PROP-BOX |
| 33 | 4 | tracking | 75 | ENV-DARK, PROP-BOX |
| 34 | 4 | medium | 82 | ENV-DARK, PROP-BOX |
| 35 | 4 | establishing | 127 | ENV-DARK, PROP-BOX, FR-EMPTY |
| 36 | 4 | tracking | 80 | ENV-BLOB (purple), PROP-BOX |
| 37 | 4 | medium | 88 | ENV-BLOB (purple), PROP-BOX |
| 38 | 5 | tracking | 58 | ENV-BLOB (blue, on head) |
| 39 | 5 | medium | 132 | ENV-BLOB (blue, on head) |
| 40 | 5 | over_the_shoulder | 124 | — (OTS reads correctly) |
| 41 | 5 | reaction | 97 | ENV-BLOB (blue, floating) |
| 42 | 6 | tracking | 69 | — |
| 43 | 6 | medium | 51 | STAGE (figure collapsed reaching for the cup) |
| 44 | 6 | tracking | 143 | — |
| 45 | 6 | close_up | 73 | — |
| 46 | 6 | reaction | 62 | — |
| 47 | 6 | object_insert | 62 | FR-LEG (legs only, heads cut entirely) |
| 48 | 6 | reaction | 70 | — |
| 49 | 6 | medium | 142 | — |
| 50 | 7 | tracking | 58 | ENV-DARK |
| 51 | 7 | extreme_close_up | 83 | FR-EXIT (black frame + head sliver) — severe |
| 52 | 7 | medium | 92 | FR-EMPTY (ECU shows a small full figure) |
| 53 | 7 | medium | 80 | ENV-DARK |
| 54 | 7 | close_up | 89 | FR-HEAD |
| 55 | 7 | establishing | 125 | ENV-DARK, FR-EMPTY |
| 56 | 7 | object_insert | 134 | STAGE (standing figure, no object) |
| 57 | 8 | tracking | 39 | — (forge reads well) |
| 58 | 8 | object_insert | 33 | FR-LEG, PROP-BOX |
| 59 | 8 | establishing | 78 | CAST (no Cyclopes), PROP-BOX |
| 60 | 8 | medium | 86 | PROP-BOX |
| 61 | 8 | object_insert | 79 | PROP-BOX (trident = brown box) — severe |
| 62 | 8 | medium | 88 | CAST (no helmet), PROP-BOX |
| 63 | 8 | medium | 78 | PROP-BOX |
| 64 | 8 | close_up | 87 | FR-HEAD |
| 65 | 9 | establishing | 49 | — |
| 66 | 9 | medium | 33 | — |
| 67 | 9 | extreme_close_up | 142 | — |
| 68 | 9 | tracking | 84 | — |
| 69 | 9 | reaction | 93 | — |
| 70 | 9 | medium | 108 | FR-EMPTY |
| 71 | 9 | medium | 107 | — |
| 72 | 9 | medium | 77 | — |
| 73 | 9 | close_up | 140 | FR-EDGE (head at bottom-right, mostly sky) |
| 74 | 10 | object_insert | 32 | FR-LEG, PROP-BOX |
| 75 | 10 | tracking | 62 | ENV-BUS — severe |
| 76 | 10 | medium | 25 | ENV-BUS — severe |
| 77 | 10 | medium | 25 | ENV-BUS — severe |
| 78 | 10 | extreme_close_up | 82 | FR-HEAD, ENV-BUS |
| 79 | 10 | medium | 90 | ENV-BUS (bus indoors) — severe |
| 80 | 10 | establishing | 82 | ENV-BUS — severe |
| 81 | 10 | medium | 92 | ENV-BUS — severe |
| 82 | 10 | establishing | 72 | ENV-BUS, FR-EMPTY — severe |
| 83 | 10 | medium | 81 | ENV-BUS — severe |
| 84 | 10 | close_up | 128 | FR-HEAD, ENV-BUS |
| 85 | 10 | reaction | 80 | FR-HEAD, ENV-BUS |
| 86 | 10 | establishing | 96 | — (end card + disclaimer correct) |

Counts: FR-LEG 6, FR-HEAD 8, FR-EXIT 1, FR-EMPTY 6, FR-EDGE 2, PROP-BOX 22,
ENV-BLOB 6, ENV-BUS 11, ENV-DARK 16, SUB-SPLIT 3, STAGE 2, CAST 2.
60 of 87 shots carry at least one shot-specific defect; all 87 carry the
global defects and the superseded timing.

## What the re-render must verify (checklist for the new draft)

1. Scene 10 renders no bus (location default fixed; verify visually).
2. Cyclopes visible in scene 8 (cast 14); Titans/siblings present in their
   scenes as distinct characters.
3. Bolt/trident/helmet/stone/cup render as geometry, not brown boxes; the
   bolt glows when held (energy spec).
4. No FR-LEG/FR-EXIT frames: close-ups keep the head in frame; inserts show
   the object, not legs.
5. No purple/blue blob artifacts.
6. Cave/Tartarus shots readable (not near-black empty rooms).
7. Hammer strike audible at the strike times; footsteps audible in the mix
   (foley status `placed`, not `omitted_peak`).
8. §19 verifier passes on the new MP4: all 40 lines, onsets ≤ 100 ms,
   exactly-once, complete tails.
9. Subtitles: no word splits, phrases tile the speech.
10. End card + disclaimer intact.

## Contact sheets

`zeus_audit/sheet_1.png` … `sheet_6.png` (mid-frame per shot, labeled with
shot/scene/directive/type/frame count). The audit's frame-level evidence;
kept with the job records, not uploaded as a deliverable on their own.
