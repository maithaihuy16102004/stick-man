# Voice Casting — Northern-only, sex-matched, story-flexible non-humans

## Rules (Mai's orders)

- 2026-11-17 07:28: speech must carry human emotion and emphasis, never
  one flat NPC intonation; a Northern (miền Bắc) voice.
- 2026-11-17 08:35: Northern accent is MANDATORY, not merely
  acceptable — emotional voice AND Northern voice, both required.
- 2026-11-17 08:40: use whichever voice sounds good ("hay") and is
  crisp and clear ("tròn vành rõ chữ"); male voices for male
  characters, female voices for female characters; non-human voices
  adapt flexibly to the story ("tuỳ biến theo cốt truyện").

ATLAS cannot hear. "Hay" and "tròn vành rõ chữ" are judged by Mai's
ear. Voice picks below rest on documented evidence only: VieNeu
editors' picks (hand-selected for naturalness and stability), the
default voice, and the character labels (Natural / News /
Storytelling). News voices are the clearest articulation by design.

## VieNeu-TTS v3 Turbo preset roster (SDK 3.7.1; renames in 3.8.2)

Source: the upstream README voice table and SDK docs
(`vieneu.list_preset_voices()` is authoritative at the installed
version). 3.8.2 renames — old names still accepted: Minh Quân Pro ->
Hải Đăng, Anh Khôi -> Thiện Minh, Mạnh Dũng -> Quốc Tuấn.

| Region | Male | Female |
|---|---|---|
| Bắc (North) | Hải Đăng (Natural, default), Thiện Minh (Storytelling), Minh Đức (News), Phạm Tuyên (Natural), Xuân Vĩnh (Natural), Thanh Bình (Storytelling), Quốc Tuấn (Natural), Thiền Tâm Đức | Trúc Ly (Natural), Mai Anh (News), Ngọc Huyền (Natural), Ngọc Linh (Storytelling), Đoan Trang (Natural), Quỳnh Anh (Storytelling) |
| Trung (Central) | Quang Sơn (Natural) | Ngọc Trân (Natural) |
| Nam (South) | Adam, Minh Triết (News), Thái Sơn (Storytelling), Đức Trí (Storytelling) | Kim Thanh, Mỹ Duyên, Thùy Dung (News), Thục Đoan |

EXCLUDED from all casting pools: every Trung/Nam voice above.
Preset voices are Apache-2.0 and may be used in commercial and
monetized content (upstream licensing FAQ).

## Mechanism (general system, no per-script code)

1. The script declares `GENDER` / `SPECIES` per character (parser
   accepts both keys). The adapter forwards them verbatim onto each
   package character (`gender`, `species`; None when undeclared —
   never invented). See `test_voice_casting_forwarding.py`.
2. The frontend plan route (`app/api/plan/route.ts`,
   `adaptStudioV1Plan`) casts spoken names only:
   - a scripted `voice_id`/`voice` (anything but NONE/AUTO) wins;
   - the first speaker gets the default voice (Thiện Minh);
   - other speakers round-robin through the sex-matched Northern
     pool, skipping already-used voices.
   - `gender` comes from the package (`character.gender`); a
     character with no declared gender falls into the male pool —
     scripts must declare GENDER for female speakers.
3. Non-human characters: no automatic pool. A scripted VOICE wins;
   otherwise the production documents a story-flexible pick per
   character (table below for Wukong). The route never invents a
   "creature" voice.
4. Emotion: the adapter exports a derived `emotion` label per spoken
   line (`voice_prosody.derive_line_emotion`, a deterministic
   heuristic from the line's own words — never claimed to BE the
   performed emotion). The route prefers `line.emotion` over its old
   index%4 cycle. On VieNeu, performed emotion comes from inline
   bracket cues `[cười]` / `[thở dài]` / `[hắng giọng]`
   (EXPERIMENTAL upstream) and temperature (~0.8 stable, higher =
   more expressive). The `style` parameter is deprecated/ignored on
   v3 Turbo; there are no documented per-line rate/pitch parameters
   (the route's rate/pitch fields are display constants).
5. VM stand-in engine (`tts` CLI): exposes only voice/language/
   format/speed, no accent metadata for its 4 voices, SSML ignored
   (measured 2026-11-17). VM clips are NEVER used for casting
   decisions — emotion comparison only. Phrase prosody
   (`voice_prosody.py` + provider phrase path, job flag
   `voice_prosody`, default on) is the honest maximum on that engine.

## Wukong EP001 — resulting cast (verified by simulating the route)

Speakers only (the route casts spoken names; the other 10 characters
have no lines in Ep1):

| Character | Gender | Voice | Why |
|---|---|---|---|
| Tôn Ngộ Không (narrator) | Male | Thiện Minh | Storytelling, editors' pick, route default |
| Tiên quan | Male | Hải Đăng | Natural, editors' pick, default voice |
| Tiên nữ | Female | Trúc Ly | Natural, editors' pick |
| Như Lai | Male | Minh Đức | News — authoritative, clearest articulation |

Proposed story-flexible picks for the non-speaking roster (NOT
wired — apply when they speak, via scripted VOICE or a production
override; reuse across episodes is acceptable):

| Character | Species / role | Proposed voice |
|---|---|---|
| Bồ Đề Tổ Sư | sage mentor | Xuân Vĩnh (Natural) |
| Long Vương | dragon deity | Thanh Bình (Storytelling) |
| Diêm Vương | underworld king | Phạm Tuyên (Natural) |
| Ngọc Hoàng | Jade Emperor | Minh Đức (News, reuse) |
| Thái Thượng Lão Quân | elderly sage | Thiền Tâm Đức |
| Thiên binh | celestial soldiers (group) | Quốc Tuấn (Natural) |
| Đường Tam Tạng | monk | Hải Đăng (reuse, serene) |
| Nhị Lang Thần | warrior god | Quốc Tuấn (reuse, stern) |
| Hắc Bạch Vô Thường | supernatural pair | Phạm Tuyên + Thanh Bình (contrast) |
| Bầy khỉ | monkey troop | varied, per scene — no fixed voice |

## Audition

- VM emotion comparison: `acceptance_loop/wukong_check/
  audition_20261117_v2/` (17 clips, Drive TEST folder).
- VieNeu Northern audition (runs on Mai's Windows PC):
  `acceptance_loop/wukong_check/vieneu_audition.py` — 12 clips,
  Northern candidates only, incl. one `[cười]` cue test. Never
  substitutes a missing voice.
