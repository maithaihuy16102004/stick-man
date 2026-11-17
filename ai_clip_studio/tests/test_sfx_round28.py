"""Round-28 SFX tests (professional-studio bar, 2026-11-17).

The Wukong V4 draft rendered only 11 of 31 scripted SFX cues and 0
of 21 ambience cues: 20 SFX kinds had no synthesis mapping (one
more was vetoed by a trait routing to character_reaction/meme),
and the AMBIENCE bullet layers were dropped by the parser. These
tests pin the fixes: the new keyword mappings + ordering, the
trait fall-through to keyword mapping, the ambience-bullet parse,
and a real ffmpeg render of every new recipe (duration + audibly
non-silent RMS; ATLAS cannot hear, so no claim about beauty).
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from ai_clip_studio.audio_events import (  # noqa: E402
    SYNTHESIS_MAP,
    _match_part,
    resolve_v1_cues,
)
from ai_clip_studio.product_flow import _rms_db, _synth_segment  # noqa: E402
from ai_clip_studio.studio_script_v1 import (  # noqa: E402
    parse_studio_script_v1,
)

# Cue name/TYPE text exactly as the resolver sees it (name + TYPE),
# and the synthesis kind each must map to.
WUKONG_SFX = {
    "SFX_001 Soft sigh": "sigh",
    "SFX_004 Fruit bite": "fruit_bite",
    "SFX_005 Water splash": "water_splash",
    "SFX_007 Crowd cheers": "crowd_cheer",
    "SFX_008 Water lapping against wood": "water_lap",
    "SFX_010 Magical chime": "chime",
    "SFX_011 Magical cloud rush": "cloud_rush",
    "SFX_013 Magical metallic resonance": "metallic_resonance",
    "SFX_017 Horse neigh": "horse_neigh",
    "SFX_018 Horse snort": "horse_snort",
    "SFX_019 Crowd cheers": "crowd_cheer",
    "SFX_020 Fruit bite": "fruit_bite",
    "SFX_021 Basket creak": "basket_creak",
    "SFX_022 Ceramic cup clink": "cup_clink",
    "SFX_023 Gourd rattle": "gourd_rattle",
    "SFX_025 Distant thunder": "thunder",
    "SFX_026 Magical furnace resonance": "furnace_resonance",
    "SFX_027 Court commotion": "commotion_bed",
    "SFX_028 Magical cloud rush": "cloud_rush",
    "SFX_029 Magical marking chime": "chime",
}

AMBIENCE_PARTS = {
    "Mountain wind": "wind_bed",
    "distant birds": "birds_bed",
    "Birds": "birds_bed",
    "leaves": "leaves_bed",
    "Waterfall": "waterfall_bed",
    "river": "waterfall_bed",
    "Muffled waterfall": "waterfall_bed",
    "cave drips": "drip_bed",
    "Waves": "waves_bed",
    "wind": "wind_bed",
    "Pine wind": "wind_bed",
    "Underwater rumble": "artillery_rumble",
    "Low court ambience": "room_tone",
    "Court hush": "room_tone",
    "Horses": "stable_bed",
    "stable ambience": "stable_bed",
    "Forest birds": "birds_bed",
    "crowd": "crowd_bed",
    "Garden birds": "birds_bed",
    "breeze": "wind_bed",
    "Empty banquet room": "room_tone",
    "distant court": "room_tone",
    "Quiet alchemy hall": "room_tone",
    "crowd movement": "crowd_bed",
    "Furnace resonance": "furnace_resonance",
    "Court commotion": "commotion_bed",
    "Soft cosmic wind": "wind_bed",
    "seasonal birds": "birds_bed",
    "Dawn birds": "birds_bed",
    "gentle wind": "wind_bed",
}

NEW_KINDS = [
    "sigh", "fruit_bite", "water_splash", "water_lap", "chime",
    "cloud_rush", "metallic_resonance", "horse_neigh", "horse_snort",
    "basket_creak", "cup_clink", "gourd_rattle", "thunder",
    "furnace_resonance", "crowd_cheer", "commotion_bed", "birds_bed",
    "leaves_bed", "waterfall_bed", "waves_bed", "stable_bed",
]


class TestKeywordMapping(unittest.TestCase):
    def test_wukong_sfx_types_map(self):
        for text, kind in WUKONG_SFX.items():
            hit = _match_part(text)
            self.assertIsNotNone(hit, text)
            self.assertEqual(hit[0], kind, text)

    def test_ambience_parts_map(self):
        for text, kind in AMBIENCE_PARTS.items():
            hit = _match_part(text)
            self.assertIsNotNone(hit, text)
            self.assertEqual(hit[0], kind, text)

    def test_ordering_furnace_before_metallic(self):
        # Both share "resonance"; the furnace must win its own cue.
        self.assertEqual(_match_part("Furnace resonance")[0],
                         "furnace_resonance")
        self.assertEqual(_match_part("Magical metallic resonance")[0],
                         "metallic_resonance")

    def test_ordering_cheer_before_murmur(self):
        self.assertEqual(_match_part("Crowd cheers")[0], "crowd_cheer")
        self.assertEqual(_match_part("crowd murmur")[0], "crowd_bed")

    def test_ordering_commotion_before_room_tone(self):
        self.assertEqual(_match_part("Court commotion")[0],
                         "commotion_bed")
        self.assertEqual(_match_part("Court hush")[0], "room_tone")

    def test_metallic_does_not_steal_metal_strike(self):
        self.assertEqual(_match_part("hammer strike")[0], "metal_strike")
        self.assertEqual(_match_part("metallic ring")[0],
                         "metallic_resonance")

    def test_old_kinds_unchanged(self):
        pins = {
            "Heavy door knock on wood": "knock",
            "stone crack": "stone_crack",
            "paper rustle": "paper_rustle",
            "footsteps": "footstep",
            "rain": "rain_bed",
            "murmur": "crowd_bed",
            "room tone": "room_tone",
            "thud": "impact",
        }
        for text, kind in pins.items():
            self.assertEqual(_match_part(text)[0], kind, text)

    def test_truly_unmapped_stays_unmapped(self):
        self.assertIsNone(_match_part("bugle fanfare"))
        self.assertIsNone(_match_part("police siren"))


class TestExactPartAndCompound(unittest.TestCase):
    def test_bare_noun_maps_but_qualified_phrase_does_not(self):
        self.assertEqual(_match_part("crowd")[0], "crowd_bed")
        self.assertIsNone(_match_part("Massive crowd roar"))
        self.assertEqual(_match_part("Tin can rattle")[0],
                         "gourd_rattle")
        self.assertIsNone(_match_part("Temple song"))
        self.assertEqual(_match_part("Sông")[0], "waterfall_bed")
        self.assertEqual(_match_part("wave")[0], "waves_bed")
        self.assertEqual(_match_part("bird")[0], "birds_bed")
        self.assertEqual(_match_part("rush")[0], "cloud_rush")
        self.assertEqual(_match_part("crowd movement")[0], "crowd_bed")
        self.assertEqual(_match_part("stable ambience")[0], "stable_bed")

    def test_hammer_strike_beats_metallic_ring(self):
        # Loop01: "Hammer strike on anvil" + TYPE "Sharp metallic
        # ring" is a strike, not a free ring.
        self.assertEqual(
            _match_part("Hammer strike on anvil Sharp metallic ring")[0],
            "metal_strike")

    def test_comma_lists_split_into_layers(self):
        from ai_clip_studio.audio_events import _split_compound
        self.assertEqual(
            _split_compound("Birds, distant village sounds"),
            ["Birds", "distant village sounds"])


def _fixture_package():
    shots = [
        {"scene": 1, "kind": "dialogue", "duration": 2.0,
         "line_index": 1, "action_text": "", "action_cues": []},
    ]
    entries = [{"line_index": 1, "start": 0.0, "end": 2.0,
                "duration": 2.0}]
    package = {
        "scenes": [{"number": 1, "action_text": "",
                    "v1_scene": {
                        "number": 1, "shots": [],
                        "spoken_lines": [
                            {"line_id": "L001", "speaker": "An",
                             "text": "Câu một.", "kind": "dialogue",
                             "scene_number": 1}],
                        "sfx_none": False, "ambience_none": False,
                        "bgm_none": False, "meme_none": False}}],
    }
    return package, shots, entries


class TestTraitFallthrough(unittest.TestCase):
    def test_sigh_renders_despite_meme_routing(self):
        package, shots, entries = _fixture_package()
        package["trait_blocks"] = {"audio": [
            {"scene_number": 1, "cue_type": "SFX", "name": "Soft sigh",
             "event": "character_reaction"}]}
        cue = {"cue_type": "SFX", "name": "Soft sigh",
               "trigger": "L001", "priority": "REQUIRED",
               "scene_number": 1, "shot_id": None, "line": 42,
               "source_key": "SFX"}
        rep = resolve_v1_cues([cue], package=package, shots=shots,
                              timeline_entries=entries)
        resolved = rep["cues"][0]
        self.assertEqual(resolved["render"], "rendered")
        self.assertEqual(resolved["mapping"]["source"], "keyword")
        self.assertEqual(resolved["mapping"]["parts"][0]["synth_kind"],
                         "sigh")
        self.assertTrue(any("keyword mapping applied" in r
                            for r in resolved["reasons"]))
        self.assertEqual(rep["segments"][0]["synth_kind"], "sigh")

    def test_blocked_and_unmappable_stays_unrendered(self):
        package, shots, entries = _fixture_package()
        package["trait_blocks"] = {"audio": [
            {"scene_number": 1, "cue_type": "SFX", "name": "Bugle call",
             "event": "character_reaction"}]}
        cue = {"cue_type": "SFX", "name": "Bugle call",
               "trigger": "L001", "priority": "REQUIRED",
               "scene_number": 1, "shot_id": None, "line": 42,
               "source_key": "SFX"}
        rep = resolve_v1_cues([cue], package=package, shots=shots,
                              timeline_entries=entries)
        resolved = rep["cues"][0]
        self.assertEqual(resolved["render"], "unrendered")
        self.assertIn("character_reaction",
                      resolved["mapping"]["reason"])
        self.assertIn("no honest synthesis mapping",
                      resolved["mapping"]["reason"])


_AMBIENCE_SCRIPT = """# STUDIO SCRIPT V1

## PROJECT

PROJECT_ID: AMB_TEST
TITLE: Ambience bullets test
LANGUAGE: vi-VN
STORYTELLING_MODE: FIRST_PERSON_ROLEPLAY
PRIMARY_CHARACTER: CHAR_HERO
EXTERNAL_NARRATOR: NONE

## CHARACTER: CHAR_HERO

NAME: Anh Hung
ROLE: Protagonist
VOICE: NONE
HEAD_RATIO: 0.34

## LOCATION: LOC_HOME

NAME: Nha
TYPE: Interior

---

## SCENE: SC01

TITLE: Mo dau
LOCATION: LOC_HOME
CHARACTERS: CHAR_HERO

AMBIENCE:
- Mountain wind
- distant birds

BGM:
STYLE: Sparse low strings
INTENSITY: LOW

### SHOT: SC01_SH01

TYPE: medium

NARRATION:
LINE_ID: L001
SPEAKER: CHAR_HERO
TEXT: "Một câu thử."

## SCENE: SC02

TITLE: Tiep
LOCATION: LOC_HOME
CHARACTERS: CHAR_HERO

AMBIENCE: Pine wind | MODE: LOOP
- birds

## SCENE: SC03

TITLE: Lang
LOCATION: LOC_HOME
CHARACTERS: CHAR_HERO

AMBIENCE: NONE
"""


class TestAmbienceBullets(unittest.TestCase):
    def test_bullets_join_cue_name(self):
        doc = parse_studio_script_v1(_AMBIENCE_SCRIPT)
        self.assertEqual(len(doc.validation_errors), 0)
        cues = [c for sc in doc.scenes for c in sc.audio_cues
                if c.cue_type == "AMBIENCE"]
        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[0].name,
                         "Mountain wind and distant birds")
        self.assertEqual(cues[0].mode, "LOOP")
        # Inline name + bullets: bullets append.
        self.assertEqual(cues[1].name, "Pine wind and birds")

    def test_none_flag_still_recorded(self):
        doc = parse_studio_script_v1(_AMBIENCE_SCRIPT)
        self.assertTrue(doc.scenes[2].ambience_none)


class TestRecipeRender(unittest.TestCase):
    def test_every_new_recipe_renders_audible(self):
        with tempfile.TemporaryDirectory() as tmp:
            for kind in NEW_KINDS:
                spec = SYNTHESIS_MAP[kind]
                out = Path(tmp) / f"{kind}.wav"
                _synth_segment(spec, spec["duration_default"], out)
                self.assertTrue(out.exists(), kind)
                probe = subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries",
                     "format=duration", "-of",
                     "default=noprint_wrappers=1:nokey=1", str(out)],
                    capture_output=True, text=True)
                dur = float(probe.stdout.strip())
                self.assertAlmostEqual(
                    dur, spec["duration_default"], delta=0.06, msg=kind)
                rms = _rms_db(out)
                self.assertIsNotNone(rms, kind)
                # Audibly non-silent, and the lavfi volumes keep
                # every recipe well under clipping.
                self.assertGreater(rms, -60.0, kind)


if __name__ == "__main__":
    unittest.main()
