"""Voice-casting data forwarding: GENDER/SPECIES + line emotion.

Mai's casting rules (2026-11-17): Northern voices only, male voices
for male characters, female voices for female characters, non-human
voices flexible per story. The VieNeu plan route casts from the
package, so the adapter must forward the script's declared GENDER and
SPECIES verbatim onto each package character, and every spoken line
must carry its derived emotion label (the route prefers it over its
old index%4 cycle). A script that declares neither field yields None
-- never an invented value.
"""
import unittest

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

SCRIPT = """# STUDIO SCRIPT V1
PROJECT: TEST_CASTING
LANGUAGE: vi-VN

CHARACTER: Tiên nữ
ROLE: Nàng tiên mang đào
GENDER: Female
SPECIES: Celestial being
VOICE: NONE

CHARACTER: Long Vương
ROLE: Vua rồng
GENDER: Male
SPECIES: Dragon deity
VOICE: NONE

CHARACTER: Người Lạ
ROLE: Không rõ lai lịch
VOICE: NONE

LOCATION: CUNG_DIEN
NAME: Cung điện
GEOGRAPHY: Ven biển
ARCHITECTURE: Cung điện ngọc
FEATURES: Cột ngọc
LIGHTING: Sáng

SCENE 1: Gặp gỡ
LOCATION: CUNG_DIEN
TIME_OF_DAY: Ngày
MOOD: Trang trọng
DURATION: AUTO
VISUAL: Tiên nữ dâng đào cho Long Vương.
ACTION: Tiên nữ bước tới.
CAMERA: Góc rộng

SHOT SH01:
TYPE: MEDIUM
SUBJECT: Tiên nữ
ACTION: Tiên nữ dâng đào.

NARRATION [L001]: Ta mang đào tiên tới đây!

DIALOGUE:
LINE_ID: L002
SPEAKER: Long Vương
TEXT: "Tốt lắm, lui đi."
"""


class TestVoiceCastingForwarding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc = parse_studio_script_v1(SCRIPT)
        assert not doc.validation_errors, doc.validation_errors[:3]
        cls.pkg = adapt_document(doc)

    def test_gender_species_forwarded_verbatim(self):
        by_name = {c["name"]: c for c in self.pkg["characters"]}
        self.assertEqual(by_name["Tiên nữ"]["gender"], "Female")
        self.assertEqual(by_name["Tiên nữ"]["species"],
                         "Celestial being")
        self.assertEqual(by_name["Long Vương"]["gender"], "Male")
        self.assertEqual(by_name["Long Vương"]["species"],
                         "Dragon deity")

    def test_missing_gender_species_is_none_not_invented(self):
        by_name = {c["name"]: c for c in self.pkg["characters"]}
        self.assertIsNone(by_name["Người Lạ"]["gender"])
        self.assertIsNone(by_name["Người Lạ"]["species"])

    def test_spoken_lines_carry_emotion(self):
        lines = [ln for sc in self.pkg["scenes"]
                 for ln in sc["lines"]]
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assertIn("emotion", line)
            self.assertIsInstance(line["emotion"], str)
            self.assertTrue(line["emotion"])
        # The exclamation reads playful/confident, never neutral-flat.
        self.assertIn(lines[0]["emotion"],
                      ("playful", "confident", "surprised", "curious"))


if __name__ == "__main__":
    unittest.main()
