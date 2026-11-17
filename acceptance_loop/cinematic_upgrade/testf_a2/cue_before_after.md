# Cue extraction before / after (A2 proof c)

BEFORE evidence grades: the Hitler row uses the RECORDED old
cue list from the real job record; the other rows reconstruct
the old behaviour from the two old map entries quoted verbatim
in CONTAMINATION_INVESTIGATION.md §3 (the full old map was not
preserved -- no git history -- so only decisive cues are
claimed there). AFTER is the new phrase-aware extractor,
run live on the same texts.

| Text | OLD bend_pick | OLD take | NEW cues |
|---|---|---|---|
| hitler_sc01 | YES | YES | `walk, head_tilt, stop, take_out, open, look, put_away` |
| minh_lan_pickup | YES | no | `bend_pick` |
| zeus_forge | no | YES | `give, take` |
| office_fixture | YES | YES | `head_tilt, wave, take_out, smile` |

## Hitler SC01, full lists (both measured)

OLD (recorded): `walk, stop, bend_pick, take, open, put_away, look`

NEW (live): `walk, head_tilt, stop, take_out, open, look, put_away`

The old list invents `bend_pick` and loses the pocket source
(`take` instead of `take_out`); the new list has `head_tilt`
for the bow and `take_out` for the pocket take, and no
`bend_pick`. The genuine ground pickup (Minh/Lan row) keeps
`bend_pick` under both extractors: the true case is preserved.

## Decisive-cue detail

| Text | OLD bend_pick / take / take_out / head_tilt | NEW bend_pick / take / take_out / head_tilt |
|---|---|---|
| hitler_sc01 | YES / YES / no / no | no / no / YES / YES |
| minh_lan_pickup | YES / no / no / no | YES / no / no / no |
| zeus_forge | no / YES / no / no | no / YES / no / no |
| office_fixture | YES / YES / no / no | no / no / YES / YES |

Old evidence, Hitler row: RECORDED: jobs/req_b741afd59822/scene_package.json SC01 action_cues

Old evidence, other rows: RECONSTRUCTED from the two old map entries quoted in CONTAMINATION_INVESTIGATION.md §3 (full old map not preserved); decisive cues only
