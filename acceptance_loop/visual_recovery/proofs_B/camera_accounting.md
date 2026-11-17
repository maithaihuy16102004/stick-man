# Camera accounting — 17 shot directives (Ep1 v2)

Staging for OTS/SRS: Hitler x=-0.8, soldier x=+0.8 (proof staging, documented — directives carry no positions). Frame ranges are filled by ATLAS at render.

| shot_id | type | angle | azimuth | elev | radius | move requested -> executed | notes |
|---|---|---|---|---|---|---|---|
| SC01_SH01 | establishing | high_angle | 0.0 | 32.0 | 7.5 | TRACKING -> STATIC |  |
| SC01_SH02 | close_up | eye_level | 0.0 | 9.46 | 4.866 | STATIC -> STATIC |  |
| SC01_SH03 | reaction | eye_level | 0.0 | 9.46 | 4.866 | STATIC -> STATIC | same viewpoint as previous shot: repeated framing, not a new angle (counts as one angle) |
| SC02_SH01 | establishing | birds_eye | 0.0 | 62.0 | 7.5 | DOLLY_IN -> STATIC |  |
| SC03_SH01 | medium | eye_level | 0.0 | 9.46 | 4.866 | DOLLY_IN -> STATIC |  |
| SC03_SH02 | object_insert | high_angle | 0.0 | 32.0 | 4.866 | STATIC -> STATIC |  |
| SC03_SH03 | medium | eye_level | 0.0 | 9.46 | 4.866 | STATIC -> STATIC |  |
| SC04_SH01 | medium | eye_level | 0.0 | 9.46 | 4.866 | STATIC -> STATIC | same viewpoint as previous shot: repeated framing, not a new angle (counts as one angle) |
| SC04_SH02 | shot_reverse_shot | eye_level | -18.0 | 9.46 | 4.866 | STATIC -> STATIC |  |
| SC04_SH03 | over_the_shoulder | over_shoulder | 28.0 | 9.46 | 4.866 | STATIC -> STATIC |  |
| SC04_SH04 | reaction | eye_level | 0.0 | 9.46 | 4.866 | STATIC -> STATIC |  |
| SC05_SH01 | establishing | birds_eye | 0.0 | 62.0 | 7.5 | STATIC -> STATIC | location override: LOC_EUROPE_MAP |
| SC05_SH02 | tracking | eye_level | 0.0 | 9.46 | 4.866 | STATIC -> STATIC |  |
| SC06_SH01 | establishing | high_angle | 0.0 | 32.0 | 7.5 | PAN_RIGHT -> STATIC |  |
| SC06_SH02 | tracking | eye_level | 0.0 | 9.46 | 4.866 | STATIC -> STATIC |  |
| SC06_SH03 | close_up | eye_level | 0.0 | 9.46 | 4.866 | STATIC -> STATIC | same viewpoint as previous shot: repeated framing, not a new angle (counts as one angle) |
| SC06_SH04 | close_up | eye_level | 0.0 | 9.46 | 4.866 | STATIC -> STATIC | same viewpoint as previous shot: repeated framing, not a new angle (counts as one angle) |

Accounting: {'total_directives': 17, 'mapped': 17, 'with_errors': [], 'movement_overrides': ['SC01_SH01', 'SC02_SH01', 'SC03_SH01', 'SC06_SH01'], 'repeated_framing': ['SC01_SH03', 'SC04_SH01', 'SC06_SH03', 'SC06_SH04'], 'all_mapped': True}
