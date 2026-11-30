# Visual acceptance 2.0 review

Reviewed the final 12-frame contact sheet and the contact section of the
10-second MP4. This is a technical and visual prototype, not a claim of
parity with the reference channels. Source observations are recorded in
`../../VISUAL_DIRECTION.md`.

## Before and after

| Criterion | 4-shot prototype | 5-shot acceptance |
| --- | --- | --- |
| Hero console | Single beveled cabinet | 16-part cabinet with inset, vents, bolts and status lamps |
| Button | Beveled block | Cylindrical cap, machined bezel and fasteners; cap moves on contact |
| Arm | Fixed sprite pose aligned by eye | Two-bone arm driven by projected 3D contact point |
| Camera | Establishing, push, reaction, reveal | Establishing, side tracking, contact insert, reaction, reveal |
| Environment | Wall panels and plain floor | Floor seams, cable trays, fixtures and structural trim |
| QA | Stream and asset checks | Geometry audit, full-frame projected contact check, contact sheet and stream checks |

## Verified measurements

- 300 frames, 10.000 seconds, 1080×1920, 30 fps, H.264 video and AAC audio.
- All 300 Blender frame metadata files exist. All actor ground anchors fall within the frame.
- Projected hand-to-button error is 0 px for the active press frames. This measures 2D projection, not a 3D collision.
- Four declared hero props are assemblies with materials; `logs/geometry_audit.json` has the part counts.
- Seven unit tests pass. `EP_TEST_GENERIC` rerendered a 3-second MP4 with video
  and audio. The earlier 4-shot acceptance episode passes the current audit.
- Twelve representative frames were decoded from the final MP4 and compared
  with the compositor contact sheet; the visible shot sequence matches.

## Visual findings and remaining work

- The cap visibly descends and the room light changes. The hand reaches the cap in the contact insert.
- The bent arm is still too long and stiff for a convincing acting performance. Pose transitions can briefly show a second silhouette.
- The set is richer than the previous box-only render but retains simple cabinet volumes and repeated paneling. It is not yet at the environmental detail of the sampled reference clips.
- The 2D actor remains composited in front of the 3D scene; real occlusion and collision with the cabinet are not solved. The light response on the sprite is a screen-space tint.
- The reaction and insert shots are readable but leave large empty wall areas in the vertical frame. Camera blocking needs stronger subject framing.
- Test narration is generated with the local Hữu Quân voice; music and effects are synthetic test audio. Production voice, SFX and music need an asset review.
- The input contract is backward compatible, but a full GPT package that automatically plans high-quality models, blocking and camera from just free-form script plus character sheet is not demonstrated by this acceptance.

The measured contact test passes. The overall 10/10 visual acceptance bar does
not yet pass because acting, 3D occlusion, framing and environment detail need
further work.
