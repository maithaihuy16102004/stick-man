# SYNTHETIC PROBE -- NOT A STORY SCRIPT. Character/prop/
# location blocks copied verbatim from WUKONG_EP001_V4.studio.md.
# CHAR_001's COSTUME_CHANGE lines replaced by one probe-only
# "SCENE 1: WK05" change (V4 scene numbers do not exist here).
# Rendered via _render_shot probes only, never a pipeline draft.

## PROJECT

PROJECT_ID: WUKONG_SYNTH_PROBE_01
TITLE: Probe -- WK05 combat + silhouettes
EPISODE: PROBE-01
GENRE: Animated Short Story
LANGUAGE: vi-VN
STORYTELLING_MODE: FIRST_PERSON_ROLEPLAY
PRIMARY_CHARACTER: CHAR_001
EXTERNAL_NARRATOR: NONE
PLATFORM: YouTube
ASPECT_RATIO: 16:9
RESOLUTION: 1920x1080
FPS: 24
DURATION_MODE: AUDIO_DRIVEN

## VISUAL_STYLE

STYLE: Premium Stylized 2.5D Cartoon Animation
QUALITY_REFERENCE: Ricks Clips
HEAD_RATIO: 0.34
HEAD_RATIO_DEFAULT: 0.34
HEAD_RATIO_MODE: CHARACTER_SPECIFIC
BODY_STYLE: Fully articulated cartoon body
OUTLINE: Clean, rounded, consistent

## CHARACTER: CHAR_001

NAME: Tôn Ngộ Không
ROLE: PROTAGONIST
NARRATION_ROLE: FIRST_PERSON
AGE: Ageless adult
GENDER: Male
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Compact athletic monkey
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.38
HAIR: Golden brown fur, upward tuft
FACIAL_HAIR: Short cheek fur
EYEBROWS: Expressive character-specific eyebrows
EYES: Expressive amber eyes
DEFAULT_EXPRESSION: Mischievous confidence
POSTURE: Energetic forward lean
COSTUME:
- Seven states WK01-WK06 + WK04B (WK04 robe, hat removed, SC11); see COSTUME_WK01..COSTUME_WK06, COSTUME_WK04B and COSTUME_CHANGE entries.
COSTUME_ID: WK01/WK02/WK03/WK04/WK04B/WK05/WK06
COSTUME_PALETTE: Golden brown #A66A32; Cream #E9C99C; Crimson #A92D30; Antique gold #D4A33D; Dark brown #493023
SPECIES: Monkey (anthropomorphic)
TAIL: Long articulated monkey tail, always visible unless restrained
TRAITS: Ngạo nghễ; Thông minh; Hài hước; Tự tin thái quá; Hay cà khịa; Có tình cảm với bầy khỉ; Không chấp nhận bị coi thường
DISTINCTIVE_FEATURES: Upward golden tuft; expressive muzzle; amber eyes; short cheek fur; mischievous smile; fiery eyes only after SC16; no golden circlet in Ep1
COSTUME_WK01:
- STATE: Stone monkey, SC02 and SC03_SH01
- MATERIAL: Golden brown fur, cream face and chest
- ACCESSORY: None; stone texture on shoulders
- FORBIDDEN: No sash, no robe, no armor
COSTUME_WK02:
- STATE: Monkey King, SC03_SH02, SC04, SC08
- ACCESSORY: Red royal sash, signature element
- MATERIAL: Leaf sash under the red sash; natural fur
- FORBIDDEN: No armor, no crown, no official robe
COSTUME_WK03:
- STATE: Bodhi disciple, SC05-SC07
- ROBE: Simple brown travel robe
- ACCESSORY: Cloth belt; bare feet
- FORBIDDEN: No sash, no armor, no gold
COSTUME_WK04:
- STATE: Bimawen celestial official, SC10_SH02, SC11
- HEADWEAR: Official hat PROP_017, REMOVABLE; worn through SC10, removed from SC11_SH01 onward
- ROBE: Celestial official robe, muted blue-grey
- BELT: Dark official belt
- SHOES: Black cloth shoes
- FORBIDDEN: Hat must never duplicate on the head; no armor, no red sash
COSTUME_WK04B:
- STATE: Bimawen celestial official, hat removed, SC11
- ROBE: WK04 celestial official robe, muted blue-grey
- HEADWEAR: None
- BELT: Dark official belt
- SHOES: Black cloth shoes
- FORBIDDEN: No headwear; no armor, no red sash
COSTUME_WK05:
- STATE: Great Sage hero armor, SC09, SC12-SC19, SC20_SH01; primary hero and thumbnail look
- HEADWEAR: Phoenix crown, gold with red and blue phoenix wings
- ARMOR: Gold chainmail with red trim; shoulder plates; smoke marks after SC16
- INNER: Crimson tunic under the armor
- BELT: Gold belt
- SHOES: Cloud-walking shoes with curled toes
- WEAPON: Kim Co Bong PROP_004
- FORBIDDEN: No golden circlet; no smoke marks before SC16; no fiery eyes before SC16
COSTUME_WK06:
- STATE: Imprisoned, SC01, SC20_SH02, SC20_SH03, SC21
- ARMOR: Aged WK05 armor, weathered and dull; NO crown
- STATE: Only head and one arm visible above the mountain; body restrained
- FORBIDDEN: No crown, no bright gold, no full body
COSTUME_CHANGE: SCENE 1: WK05
ANIMATION_CAPABILITIES:
- Bipedal locomotion, climbing, jumping, facial acting, tail articulation, prop grip, magical transformations, cloud flight, restrained pose


## CHARACTER: CHAR_003

NAME: Bồ Đề Tổ Sư
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Elderly male immortal
GENDER: Male
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Tall slender human
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: White topknot and beard
FACIAL_HAIR: As defined by hair design
EYEBROWS: Expressive character-specific eyebrows
EYES: Calm dark eyes
DEFAULT_EXPRESSION: Serene
POSTURE: Character-specific natural posture
COSTUME:
- Taoist master robe; see COSTUME_BD01.
COSTUME_ID: BD01
BEARD: Long white beard
COSTUME_BD01:
- HEADWEAR: White topknot with a wooden pin
- ROBE: Ivory robe with pale blue trim; wide sleeves
- INNER: Cream inner robe
- BELT: Dark blue belt
- SHOES: Black cloth shoes
- STATE: Slim build; calm bearing; distinct from Lao Jun by color and by the absence of Ba Gua
- FORBIDDEN: No crown, no armor, no Ba Gua motif
ANIMATION_CAPABILITIES:
- Seated gestures, standing, pointing


## CHARACTER: CHAR_009

NAME: Thái Thượng Lão Quân
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Elderly male deity
GENDER: Male
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Slender human
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: White hair and beard
FACIAL_HAIR: As defined by hair design
EYEBROWS: Expressive character-specific eyebrows
EYES: Dark eyes
DEFAULT_EXPRESSION: Composed
POSTURE: Character-specific natural posture
COSTUME:
- Taoist alchemist robe with Ba Gua; see COSTUME_LQ01.
COSTUME_ID: LQ01
BEARD: White hair and beard
DISTINCTIVE_FEATURES: Ba Gua motif on the back; alchemy bearing; distinct from Bodhi by grey palette and the Ba Gua symbol
COSTUME_LQ01:
- HEADWEAR: Grey topknot with a wooden pin
- ROBE: Grey Taoist robe; Ba Gua motif on the back
- INNER: Dark grey inner robe
- BELT: Cloth belt
- ACCESSORY: Fly whisk when supported; diamond ring PROP_016 is a separate prop, never worn as jewelry
- FORBIDDEN: No crown; no armor; no bright colors
ANIMATION_CAPABILITIES:
- Standing, observing


## CHARACTER: CHAR_010

NAME: Thiên binh
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Adult ensemble
GENDER: Mixed
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Varied human silhouettes
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Black hair
FACIAL_HAIR: NONE
EYEBROWS: Expressive character-specific eyebrows
EYES: Dark eyes
DEFAULT_EXPRESSION: Alert
POSTURE: Character-specific natural posture
COSTUME:
- Celestial soldier armor; see COSTUME_TB01.
COSTUME_ID: TB01
DISTINCTIVE_FEATURES: Ranks: regular soldiers and captains; varied heights and builds; captain wears dark-blue trim; faces not cloned
COSTUME_TB01:
- HEADWEAR: Silver helmets with a small crest
- ARMOR: Silver celestial armor with laced plate skirt; captain trim dark blue
- INNER: Dark blue tunic
- BELT: Leather belt
- WEAPON: Spears and swords as scripted
- VARIATION: Regular and captain ranks; varied builds
- FORBIDDEN: No gold hero armor; no identical faces
ANIMATION_CAPABILITIES:
- Crowd movement, non-graphic fantasy confrontation


## CHARACTER: CHAR_013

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


## PROP: PROP_004

NAME: Như Ý Kim Cô Bổng
TYPE: Magical staff
OWNER: NONE
INITIAL_LOCATION: LOC_007 treasure chamber
INITIAL_STATE: Large upright
MATERIAL: Mythic metal
SUPPORTED_STATES: Large, hand-sized, miniature
INTERACTION: Magical scaling and grip


## LOCATION: LOC_002

NAME: Hoa Quả Sơn
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Mountain forest
ARCHITECTURE: NONE
GROUND: Stone and roots
ENVIRONMENT:
- Immortal stone
- fruit trees
- distant sea
WEATHER: Clear
TIME_OF_DAY: Morning
LIGHTING: Warm sunlight
ATMOSPHERE: Joyful
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## SCENE: SC01

LOCATION: LOC_002
TITLE: Probe staging
STORY_PURPOSE: Costume render tests T4/T7/T8.

### SHOT: SC01_SH01

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_010
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: P001
SPEAKER: CHAR_001
TEXT: "Thử gậy đây."

ACTION:
- Mandatory: CHAR_001 slashes CHAR_010 with Như Ý Kim Cô Bổng.

### SHOT: SC01_SH02

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_013
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: P002
SPEAKER: CHAR_001
TEXT: "Đối mặt."

ACTION:
- Mandatory: CHAR_001 and CHAR_013 stand facing each other.

### SHOT: SC01_SH03

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_003, CHAR_009
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: P003
SPEAKER: CHAR_001
TEXT: "Hai vị tiên."

ACTION:
- Mandatory: CHAR_003 and CHAR_009 stand facing each other.
