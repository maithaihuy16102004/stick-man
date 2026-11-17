"""Build WUKONG_EP001_V4.studio.md from WUKONG_EP001_V3.studio.md.

V4 = V3 + the character costume update Mai ordered 2026-11-17 00:42
(verbatim spec: WUKONG_EP001_V4_update.md). ONLY costume/identity
data changes; story, camera, action, SFX, VFX, crawl positions and
all 54 spoken TEXT lines change in exactly one place: L019 (new text
from the V4 spec).

Encoding conventions (general STUDIO SCRIPT V1, not per-script hacks):
- COSTUME_<VARIANT_ID>: bullets, one design note per bullet. Bullets
  starting with a SLOT prefix (HEADWEAR/ARMOR/ROBE/INNER/BELT/SHOES/
  ACCESSORY/WEAPON/STATE/MATERIAL/VARIATION/FORBIDDEN) are
  machine-readable slots for the costume system; plain bullets are
  human-readable design notes.
- COSTUME_CHANGE: SCENE <n>: <VARIANT_ID> sets the state from that
  scene until the next change (carry-forward). COSTUME_CHANGE: SHOT
  <id>: <VARIANT_ID> sets the state from that shot until the next
  change (a mid-scene change; parser extension).
- COSTUME_ID: the character's costume identity; CHAR_001 lists all
  six states.
- COSTUME_PALETTE: hex palette when the spec defines one.

Roster-mapping decisions (the V4 spec's IDs follow the 76-shot
roster; this file is the 54-shot V3 roster). All are documented in
the file header so Mai can correct them:
- Staff = PROP_004 (V3), NOT PROP_003 (wooden raft).
- Diamond ring / official hat / chains / Erlang blade = new
  PROP_016..PROP_019 (V3 PROP_013 is the somersault cloud).
- CHAR_013/CHAR_014 have no Ep1 shots in V3: library + lineup only,
  no invented scenes (per "giu nguyen cot truyen").
- The V4 spec's "SC11_SH03 hat removal" has no shot in V3 (SC11 is
  a single shot, SC11_SH01): the hat is WORN through SC10 and
  REMOVED from SC11_SH01 onward.
- V4 NAME variants (Dong Hai Long Vuong, Duong Tang) refer to the
  V3 NAME values (Long Vuong, Duong Tam Tang); NAME values are kept
  for identity/mention stability.

Assert-guarded and re-runnable: every replacement must apply exactly
once, the result must parse with 0 errors / 0 warnings, counts must
match, and all TEXT lines except L019 must be byte-identical to V3.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "WUKONG_EP001_V3.studio.md"
DST = HERE / "WUKONG_EP001_V4.studio.md"

sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402

L019_OLD = ("Nặng một vạn ba nghìn năm trăm cân, cất vừa bên tai. "
            "Đồ xịn, lại khỏi lo chỗ để.")
L019_NEW = ("Nặng một vạn ba nghìn năm trăm cân mà cất vừa bên tai! "
            "Mấy vị Long Vương còn tặng ta cả giáp vàng, mũ phượng và "
            "hài đi mây. Full đồ rồi!")

HEADER_NOTE = """# V4 CHARACTER COSTUME UPDATE (Mai order 2026-11-17 00:42)
# V4 = V3 + costume designs for 14 characters + costume-state
# continuity across 54 shots. Story, camera, action, SFX, VFX and
# crawl positions unchanged. Only L019 text changed (V4 spec).
# Prop mapping in this file: staff PROP_004 (NOT PROP_003, the raft);
# diamond ring PROP_016, official hat PROP_017, chains PROP_018,
# Erlang blade PROP_019 (new). V3 PROP_013 is the somersault cloud.
# CHAR_013/CHAR_014 have no Ep1 shots: asset library + lineup only.
# Hat state: worn through SC10, removed from SC11_SH01 onward (V3
# SC11 is a single shot; the spec SC11_SH03 follows 76-shot numbering).
# The removal renders as costume state WK04B (WK04 robe, no headwear):
# a variant change at SHOT SC11_SH01, since no prop-state mechanism
# drives headwear. WK04B inherits the WK04 robe via the WK04 reference.
# Costume resolution: a COSTUME_CHANGE takes effect at its position
# (scene start or named shot) and PERSISTS until the next change.
# WK05 visual debut is SC09_SH02, the first SC09 shot staging
# CHAR_001.

"""

# ---------------------------------------------------------------------------
# Per-character V4 costume data.
# ---------------------------------------------------------------------------

COSTUMES = {
    "CHAR_001": {
        "summary": "Seven states WK01-WK06 + WK04B (WK04 robe, hat "
                   "removed, SC11); see COSTUME_WK01..COSTUME_WK06, "
                   "COSTUME_WK04B and COSTUME_CHANGE entries.",
        "extra": [
            ("COSTUME_ID", "WK01/WK02/WK03/WK04/WK04B/WK05/WK06"),
            ("COSTUME_PALETTE",
             "Golden brown #A66A32; Cream #E9C99C; Crimson #A92D30; "
             "Antique gold #D4A33D; Dark brown #493023"),
            ("SPECIES", "Monkey (anthropomorphic)"),
            ("TAIL", "Long articulated monkey tail, always visible "
                     "unless restrained"),
            ("TRAITS", "Ngạo nghễ; Thông minh; Hài hước; Tự tin thái quá; "
                       "Hay cà khịa; Có tình cảm với bầy khỉ; "
                       "Không chấp nhận bị coi thường"),
            ("DISTINCTIVE_FEATURES",
             "Upward golden tuft; expressive muzzle; amber eyes; "
             "short cheek fur; mischievous smile; fiery eyes only "
             "after SC16; no golden circlet in Ep1"),
        ],
        "variants": {
            "COSTUME_WK01": [
                "STATE: Stone monkey, SC02 and SC03_SH01",
                "MATERIAL: Golden brown fur, cream face and chest",
                "ACCESSORY: None; stone texture on shoulders",
                "FORBIDDEN: No sash, no robe, no armor",
            ],
            "COSTUME_WK02": [
                "STATE: Monkey King, SC03_SH02, SC04, SC08",
                "ACCESSORY: Red royal sash, signature element",
                "MATERIAL: Leaf sash under the red sash; natural fur",
                "FORBIDDEN: No armor, no crown, no official robe",
            ],
            "COSTUME_WK03": [
                "STATE: Bodhi disciple, SC05-SC07",
                "ROBE: Simple brown travel robe",
                "ACCESSORY: Cloth belt; bare feet",
                "FORBIDDEN: No sash, no armor, no gold",
            ],
            "COSTUME_WK04": [
                "STATE: Bimawen celestial official, SC10_SH02, SC11",
                "HEADWEAR: Official hat PROP_017, REMOVABLE; worn "
                "through SC10, removed from SC11_SH01 onward",
                "ROBE: Celestial official robe, muted blue-grey",
                "BELT: Dark official belt",
                "SHOES: Black cloth shoes",
                "FORBIDDEN: Hat must never duplicate on the head; "
                "no armor, no red sash",
            ],
            "COSTUME_WK04B": [
                "STATE: Bimawen celestial official, hat removed, SC11",
                "ROBE: WK04 celestial official robe, muted blue-grey",
                "HEADWEAR: None",
                "BELT: Dark official belt",
                "SHOES: Black cloth shoes",
                "FORBIDDEN: No headwear; no armor, no red sash",
            ],
            "COSTUME_WK05": [
                "STATE: Great Sage hero armor, SC09, SC12-SC19, "
                "SC20_SH01; primary hero and thumbnail look",
                "HEADWEAR: Phoenix crown, gold with red and blue "
                "phoenix wings",
                "ARMOR: Gold chainmail with red trim; shoulder "
                "plates; smoke marks after SC16",
                "INNER: Crimson tunic under the armor",
                "BELT: Gold belt",
                "SHOES: Cloud-walking shoes with curled toes",
                "WEAPON: Kim Co Bong PROP_004",
                "FORBIDDEN: No golden circlet; no smoke marks "
                "before SC16; no fiery eyes before SC16",
            ],
            "COSTUME_WK06": [
                "STATE: Imprisoned, SC01, SC20_SH02, SC20_SH03, SC21",
                "ARMOR: Aged WK05 armor, weathered and dull; "
                "NO crown",
                "STATE: Only head and one arm visible above the "
                "mountain; body restrained",
                "FORBIDDEN: No crown, no bright gold, no full body",
            ],
        },
        "changes": [
            "COSTUME_CHANGE: SCENE 1: WK06",
            "COSTUME_CHANGE: SCENE 2: WK01",
            "COSTUME_CHANGE: SHOT SC03_SH02: WK02",
            "COSTUME_CHANGE: SCENE 4: WK02",
            "COSTUME_CHANGE: SCENE 5: WK03",
            "COSTUME_CHANGE: SCENE 8: WK02",
            "COSTUME_CHANGE: SCENE 9: WK05",
            "COSTUME_CHANGE: SHOT SC10_SH02: WK04",
            "COSTUME_CHANGE: SHOT SC11_SH01: WK04B",
            "COSTUME_CHANGE: SCENE 12: WK05",
            "COSTUME_CHANGE: SHOT SC20_SH02: WK06",
            "COSTUME_CHANGE: SHOT SC20_SH03: WK06",
            "COSTUME_CHANGE: SCENE 21: WK06",
        ],
    },
    "CHAR_002": {
        "summary": "Monkey troop; natural fur with age variation; "
                   "see COSTUME_MK01.",
        "extra": [
            ("COSTUME_ID", "MK01"),
            ("SPECIES", "Monkey (troop)"),
            ("DISTINCTIVE_FEATURES",
             "Varied heights, builds and faces by age: elder, "
             "adult, child; no cloned models; no identical faces"),
        ],
        "variants": {
            "COSTUME_MK01": [
                "MATERIAL: Brown and grey fur, varied by individual",
                "ACCESSORY: Leaf and cloth loincloths; elder wears "
                "a moss-green shoulder cloth",
                "SHOES: Bare feet",
                "VARIATION: Elder, adult and child silhouettes; "
                "different fur tones and face shapes",
                "FORBIDDEN: No gold armor, no uniform red sashes, "
                "no identical bodies",
            ],
        },
    },
    "CHAR_003": {
        "summary": "Taoist master robe; see COSTUME_BD01.",
        "extra": [
            ("COSTUME_ID", "BD01"),
            ("BEARD", "Long white beard"),
        ],
        "variants": {
            "COSTUME_BD01": [
                "HEADWEAR: White topknot with a wooden pin",
                "ROBE: Ivory robe with pale blue trim; wide sleeves",
                "INNER: Cream inner robe",
                "BELT: Dark blue belt",
                "SHOES: Black cloth shoes",
                "STATE: Slim build; calm bearing; distinct from "
                "Lao Jun by color and by the absence of Ba Gua",
                "FORBIDDEN: No crown, no armor, no Ba Gua motif",
            ],
        },
    },
    "CHAR_004": {
        "summary": "Dragon king ceremonial robe; see COSTUME_DV01.",
        "extra": [
            ("COSTUME_ID", "DV01"),
            ("SPECIES", "Dragon deity (humanoid dragon head)"),
            ("HORNS", "Dragon horns, uncovered by any headwear"),
            ("DISTINCTIVE_FEATURES",
             "Dragon head with long whiskers; blue scales; "
             "imposing build; gold eyes"),
        ],
        "variants": {
            "COSTUME_DV01": [
                "HEADWEAR: None; horns and whiskers stay visible",
                "ROBE: Deep blue ceremonial robe with wave and "
                "scale motifs; wide sleeves",
                "INNER: Pale blue inner robe",
                "BELT: Gold belt with a wave clasp",
                "ACCESSORY: Jade ornaments",
                "FORBIDDEN: No hat covering the horns; no armor",
            ],
        },
    },
    "CHAR_005": {
        "summary": "Underworld judicial robe; see COSTUME_YV01.",
        "extra": [
            ("COSTUME_ID", "YV01"),
            ("BEARD", "Black beard"),
        ],
        "variants": {
            "COSTUME_YV01": [
                "HEADWEAR: Black judicial cap with flat wings",
                "ROBE: Dark red judicial robe with black trim",
                "INNER: Black inner robe",
                "BELT: Black belt with a bronze clasp",
                "ACCESSORY: Brush and ledger when seated",
                "FORBIDDEN: No gold armor; no celestial blue",
            ],
        },
    },
    "CHAR_006": {
        "summary": "Imperial dragon robe; see COSTUME_NH01.",
        "extra": [
            ("COSTUME_ID", "NH01"),
            ("BEARD", "Black beard"),
        ],
        "variants": {
            "COSTUME_NH01": [
                "HEADWEAR: Imperial mian crown with hanging beads",
                "ROBE: Gold imperial robe with dragon and cloud "
                "embroidery; yellow sleeves",
                "INNER: Red inner robe",
                "BELT: Jade belt",
                "SHOES: Black court shoes",
                "STATE: Tall, dignified, seated bearing",
                "FORBIDDEN: No armor; no plain robes",
            ],
        },
    },
    "CHAR_007": {
        "summary": "Court official robe; see COSTUME_TQ01.",
        "extra": [
            ("COSTUME_ID", "TQ01"),
        ],
        "variants": {
            "COSTUME_TQ01": [
                "HEADWEAR: Black court cap with side wings",
                "ROBE: Blue court robe with rank insignia",
                "INNER: White inner robe",
                "BELT: Dark belt",
                "ACCESSORY: Usually carries the edict scroll as a "
                "separate prop when scripted",
                "FORBIDDEN: No armor; no gold robe",
            ],
        },
    },
    "CHAR_008": {
        "summary": "Celestial maiden robes, four color variations; "
                   "see COSTUME_TN01.",
        "extra": [
            ("COSTUME_ID", "TN01"),
        ],
        "variants": {
            "COSTUME_TN01": [
                "HEADWEAR: Hair buns with floral pins; long "
                "trailing ribbons",
                "ROBE: Flowing pastel robes with long sleeves",
                "VARIATION: Four color variations: pink, mint, "
                "lavender, peach; same silhouette, different "
                "palette and ribbon color",
                "ACCESSORY: Flower baskets when scripted",
                "FORBIDDEN: No identical outfits across the group; "
                "no armor; no modern dress",
            ],
        },
    },
    "CHAR_009": {
        "summary": "Taoist alchemist robe with Ba Gua; see COSTUME_LQ01.",
        "extra": [
            ("COSTUME_ID", "LQ01"),
            ("BEARD", "White hair and beard"),
            ("DISTINCTIVE_FEATURES",
             "Ba Gua motif on the back; alchemy bearing; distinct "
             "from Bodhi by grey palette and the Ba Gua symbol"),
        ],
        "variants": {
            "COSTUME_LQ01": [
                "HEADWEAR: Grey topknot with a wooden pin",
                "ROBE: Grey Taoist robe; Ba Gua motif on the back",
                "INNER: Dark grey inner robe",
                "BELT: Cloth belt",
                "ACCESSORY: Fly whisk when supported; diamond ring "
                "PROP_016 is a separate prop, never worn as "
                "jewelry",
                "FORBIDDEN: No crown; no armor; no bright colors",
            ],
        },
    },
    "CHAR_010": {
        "summary": "Celestial soldier armor; see COSTUME_TB01.",
        "extra": [
            ("COSTUME_ID", "TB01"),
            ("DISTINCTIVE_FEATURES",
             "Ranks: regular soldiers and captains; varied "
             "heights and builds; captain wears dark-blue trim; "
             "faces not cloned"),
        ],
        "variants": {
            "COSTUME_TB01": [
                "HEADWEAR: Silver helmets with a small crest",
                "ARMOR: Silver celestial armor with laced plate "
                "skirt; captain trim dark blue",
                "INNER: Dark blue tunic",
                "BELT: Leather belt",
                "WEAPON: Spears and swords as scripted",
                "VARIATION: Regular and captain ranks; varied "
                "builds",
                "FORBIDDEN: No gold hero armor; no identical faces",
            ],
        },
    },
    "CHAR_011": {
        "summary": "Sacred golden ochre robe; see COSTUME_NL01.",
        "extra": [
            ("COSTUME_ID", "NL01"),
            ("DISTINCTIVE_FEATURES",
             "Large serene form; curled black hair; stylized "
             "ushnisha; five clear fingers on the open palm; "
             "optional soft halo light; never treated as a meme; "
             "humor comes from Wukong reactions, never from "
             "the Buddha figure"),
        ],
        "variants": {
            "COSTUME_NL01": [
                "HEADWEAR: None; curled hair and ushnisha visible",
                "ROBE: Golden ochre robe draped over one shoulder; "
                "layered kasaya panels",
                "INNER: Saffron inner robe",
                "STATE: Seated, calm, monumental scale",
                "FORBIDDEN: No armor; no crown; no meme treatment; "
                "no modern elements",
            ],
        },
    },
    "CHAR_012": {
        "summary": "Monastic kasaya; see COSTUME_DT01.",
        "extra": [
            ("COSTUME_ID", "DT01"),
        ],
        "variants": {
            "COSTUME_DT01": [
                "HEADWEAR: None; shaved head",
                "ROBE: Red and ochre monastic kasaya with layered "
                "panels and dark borders",
                "INNER: Grey inner robe",
                "BELT: Cloth belt",
                "SHOES: Cloth shoes",
                "ACCESSORY: Travel staff and sutra bundle when "
                "scripted",
                "FORBIDDEN: No hair; no armor; no gold ornaments",
            ],
        },
    },
}

NEW_CHARACTERS = """## CHARACTER: CHAR_013

NAME: Nhị Lang Thần
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Adult male deity
GENDER: Male
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Tall athletic human
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Black topknot
FACIAL_HAIR: NONE
EYEBROWS: Sharp angled eyebrows
EYES: Three eyes; the third eye on the forehead, always drawn
DEFAULT_EXPRESSION: Stern focus
POSTURE: Upright warrior bearing
COSTUME:
- Silver-blue warrior armor; see COSTUME_NLT01
COSTUME_ID: NLT01
DISTINCTIVE_FEATURES:
- Three eyes; angular face; sharp gaze; distinct silhouette from
  Wukong: taller, broader, cooler palette
COSTUME_NLT01:
- HEADWEAR: Silver helmet with a small crest
- ARMOR: Silver-blue lamellar armor with dark trim
- INNER: Dark blue tunic
- BELT: Leather belt with a bronze clasp
- SHOES: Black warrior boots
- WEAPON: Three-pointed double-edged blade PROP_019; grip and
  collision checked; never replaced by the staff PROP_004
- FORBIDDEN: No gold hero armor; no missing third eye
ANIMATION_CAPABILITIES:
- Combat stances, blade grip, pursuit

## CHARACTER: CHAR_014

NAME: Hắc Bạch Vô Thường
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Adult pair
GENDER: Mixed
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Two contrasting figures: tall black-robed, slender white-robed
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Hidden under tall hats
FACIAL_HAIR: NONE
EYEBROWS: Expressive character-specific eyebrows
EYES: Dark eyes
DEFAULT_EXPRESSION: Neutral and eerie
POSTURE: Paired gliding movement
COSTUME:
- Black and white paired robes; see COSTUME_VT01
COSTUME_ID: VT01
DISTINCTIVE_FEATURES:
- Always a PAIR: one black figure, one white figure; never merged
  into a single figure; contrasting heights and palettes
COSTUME_VT01:
- BLACK: Tall figure; black robe with white trim; tall black hat
- WHITE: Slender figure; white robe with black trim; tall white hat
- HEADWEAR: Tall hats, one black and one white
- ROBE: Long black and white robes
- SHOES: Black cloth shoes
- ACCESSORY: Chains PROP_018 with held and released states; chains
  are never rigidly attached to the body
- FORBIDDEN: No merged single figure; no gore; no fake hat characters
ANIMATION_CAPABILITIES:
- Paired movement, chain carry and release

"""

NEW_PROPS = """## PROP: PROP_016

NAME: Vòng Kim Cang
TYPE: Magical ring
OWNER: CHAR_009
INITIAL_LOCATION: With CHAR_009
INITIAL_STATE: Held
MATERIAL: Mythic metal
SUPPORTED_STATES: Held, thrown, returned
INTERACTION: Separate prop; never worn as jewelry; never confused with the somersault cloud PROP_013

## PROP: PROP_017

NAME: Mũ quan Bật Mã Ôn
TYPE: Official hat
OWNER: CHAR_001
INITIAL_LOCATION: LOC_010
INITIAL_STATE: Worn
MATERIAL: Cloth
SUPPORTED_STATES: Worn, removed, placed
INTERACTION: Removable; worn through SC10, removed from SC11_SH01 onward; never duplicated on the head

## PROP: PROP_018

NAME: Dây xích Vô Thường
TYPE: Chains
OWNER: CHAR_014
INITIAL_LOCATION: LOC_008
INITIAL_STATE: Held
MATERIAL: Metal
SUPPORTED_STATES: Held, released
INTERACTION: Held and released states; never rigidly attached to the body

## PROP: PROP_019

NAME: Tam tiêm lưỡng nhận đao
TYPE: Three-pointed double-edged blade
OWNER: CHAR_013
INITIAL_LOCATION: With CHAR_013
INITIAL_STATE: Held
MATERIAL: Steel
SUPPORTED_STATES: Held
INTERACTION: Grip and collision checked; never replaced by the staff PROP_004

"""

# Scene COSTUME notes corrected to the V4 continuity table (the V3
# notes contradicted it in SC07/SC09/SC11/SC12-SC15).
SCENE_COSTUMES = {
    "SC03": "Natural fur and leaf sash; CHAR_001 WK02 red sash from SH02",
    "SC07": "Brown disciple robe; dragon king blue robe",
    "SC09": "Court robes; CHAR_001 WK05 hero armor",
    "SC10": "CHAR_001 WK05 hero armor, then WK04 official robe from SH02; celestial official robe",
    "SC11": "WK04B celestial official robe, hat removed; monkey troop natural fur",
    "SC12": "WK05 hero armor; court robes",
    "SC13": "WK05 hero armor; pastel celestial robes",
    "SC14": "WK05 hero armor",
    "SC15": "WK05 hero armor",
    "SC20": "WK05 hero armor in SH01; weathered armor WK06 from SH02",
}

QA_ADDITIONS = """EXPECTED_CHARACTERS: 14
EXPECTED_PROPS: 19
COSTUME_CONTINUITY: REQUIRED
HEADWEAR_CONTINUITY: REQUIRED
ACCESSORY_CONTINUITY: REQUIRED
COLOR_PALETTE_CONSISTENCY: REQUIRED
COSTUME_CLIPPING: FORBIDDEN
FLOATING_ACCESSORIES: FORBIDDEN
RANDOM_COSTUME_CHANGE: FORBIDDEN
COSTUME_DECLARATION_ONLY_PASS: FORBIDDEN
CHARACTER_DESIGN_SHEET_REVIEW: HUMAN_REQUIRED
COSTUME_RENDER_TESTS: REQUIRED
"""


def _replace_costume_section(block: str, char_id: str) -> str:
    """Replace the COSTUME bullet run in one CHARACTER block with the
    V4 structured costume section, preserving all other fields."""
    data = COSTUMES[char_id]
    m = re.search(r"^COSTUME:\n(?:- .*\n)+", block, re.MULTILINE)
    assert m, f"no COSTUME bullet run in {char_id}"
    parts = [f"COSTUME:\n- {data['summary']}\n"]
    for key, value in data["extra"]:
        parts.append(f"{key}: {value}\n")
    for var_key, bullets in data["variants"].items():
        parts.append(f"{var_key}:\n")
        for bullet in bullets:
            parts.append(f"- {bullet}\n")
    for change in data.get("changes", []):
        parts.append(f"{change}\n")
    return block[:m.start()] + "".join(parts) + block[m.end():]


def build() -> str:
    text = SRC.read_text(encoding="utf-8")
    assert text.startswith("# STUDIO SCRIPT V1\n"), "unexpected V3 header"

    # 1. Header note.
    text = text.replace("# STUDIO SCRIPT V1\n",
                        "# STUDIO SCRIPT V1\n\n" + HEADER_NOTE, 1)

    # 2. Per-character costume sections.
    for char_id in COSTUMES:
        header = f"## CHARACTER: {char_id}\n"
        start = text.index(header)
        nxt = text.index("\n## ", start + len(header))
        block = text[start:nxt + 1]
        new_block = _replace_costume_section(block, char_id)
        assert new_block != block, char_id
        text = text[:start] + new_block + text[nxt + 1:]

    # 3. New characters after CHAR_012's block (before ## LOCATION).
    loc_anchor = "\n## LOCATION: LOC_001\n"
    assert text.count(loc_anchor) == 1
    text = text.replace(loc_anchor, "\n" + NEW_CHARACTERS + loc_anchor[1:], 1)

    # 4. New props after PROP_015's block (before ## SCENE: SC01).
    scene_anchor = "\n## SCENE: SC01\n"
    assert text.count(scene_anchor) == 1
    text = text.replace(scene_anchor, "\n" + NEW_PROPS + scene_anchor[1:], 1)

    # 5. Scene COSTUME notes corrected to the continuity table.
    for scene_id, new_costume in SCENE_COSTUMES.items():
        header = f"## SCENE: {scene_id}\n"
        start = text.index(header)
        seg_end = text.index("\n### SHOT:", start)
        seg = text[start:seg_end]
        m = re.search(r"^COSTUME: .*$", seg, re.MULTILINE)
        assert m, f"no scene COSTUME in {scene_id}"
        seg2 = seg[:m.start()] + f"COSTUME: {new_costume}" + seg[m.end():]
        text = text[:start] + seg2 + text[seg_end:]

    # 6. L019 new text (the ONLY spoken-text change).
    assert text.count(f'TEXT: "{L019_OLD}"') == 1, "L019 old text not found once"
    text = text.replace(f'TEXT: "{L019_OLD}"', f'TEXT: "{L019_NEW}"', 1)

    # 7. QA block additions.
    qa_anchor = "CHARACTER_IDENTITY_CONSISTENCY: REQUIRED\n"
    assert text.count(qa_anchor) == 1
    text = text.replace(qa_anchor, qa_anchor + QA_ADDITIONS, 1)

    # 8. OUTPUT: AUTO_RENDER_FULL FALSE (V4 QA requirement).
    out_anchor = "EXPORT_MASTER: FALSE\n"
    assert text.count(out_anchor) == 1
    text = text.replace(out_anchor,
                        "AUTO_RENDER_FULL: FALSE\n" + out_anchor, 1)
    return text


def verify(new_text: str) -> None:
    old_text = SRC.read_text(encoding="utf-8")
    doc = parse_studio_script_v1(new_text)
    assert doc.validation_errors == [], doc.validation_errors
    assert doc.warnings == [], doc.warnings
    assert len(doc.characters) == 14, len(doc.characters)
    assert len(doc.props) == 19, len(doc.props)
    assert len(doc.scenes) == 21, len(doc.scenes)
    shots = sum(len(s.shots) for s in doc.scenes)
    assert shots == 54, shots

    # Spoken TEXT lines: only L019 differs.
    old_texts = re.findall(r'^TEXT: "(.*)"$', old_text, re.MULTILINE)
    new_texts = re.findall(r'^TEXT: "(.*)"$', new_text, re.MULTILINE)
    assert len(old_texts) == 54 and len(new_texts) == 54
    diffs = [(a, b) for a, b in zip(old_texts, new_texts) if a != b]
    assert len(diffs) == 1, diffs
    assert diffs[0][0] == L019_OLD and diffs[0][1] == L019_NEW

    # CHAR_001 costume changes: 9 scene + 4 shot entries.
    hero = next(c for c in doc.characters if c.id == "CHAR_001")
    changes = hero.costume_changes
    assert len(changes) == 13, changes
    assert sum(1 for c in changes if "scene_number" in c) == 8
    assert sum(1 for c in changes if "shot_id" in c) == 5
    assert {c["outfit"] for c in changes} <= {
        "WK01", "WK02", "WK03", "WK04", "WK04B", "WK05", "WK06"}

    # Every character carries a COSTUME_ID field.
    for char in doc.characters:
        assert "COSTUME_ID" in char.fields, char.id

    # New props exist with the mapped IDs.
    prop_ids = {p.id for p in doc.props}
    assert {"PROP_016", "PROP_017", "PROP_018", "PROP_019"} <= prop_ids
    staff = next(p for p in doc.props if p.id == "PROP_004")
    assert "Kim Cô Bổng" in staff.name
    raft = next(p for p in doc.props if p.id == "PROP_003")
    assert "Bè gỗ" in raft.name
    cloud = next(p for p in doc.props if p.id == "PROP_013")
    assert "Cân Đẩu Vân" in cloud.name
    print("V4 verify OK: 14 chars, 19 props, 21 scenes, 54 shots, "
          "54 lines, 13 costume changes, 0 errors, 0 warnings")


if __name__ == "__main__":
    built = build()
    verify(built)
    DST.write_text(built, encoding="utf-8")
    print(f"wrote {DST} ({len(built.splitlines())} lines)")
