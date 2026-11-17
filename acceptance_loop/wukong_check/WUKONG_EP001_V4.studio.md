# STUDIO SCRIPT V1

# V4 CHARACTER COSTUME UPDATE (Mai order 2026-11-17 00:42)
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


## PROJECT

PROJECT_ID: WUKONG_EP001
TITLE: Ta là Tôn Ngộ Không – 500 năm vì quá ngông
SERIES: MYTHOLOGY_FIRST_PERSON
EPISODE: 001
GENRE: Mythology / Comedy / Adventure
STORY_MODE: FIRST_PERSON_ROLEPLAY
PROTAGONIST: CHAR_001
LANGUAGE: vi-VN
ASPECT_RATIO: 16:9
RESOLUTION: 1920x1080
FPS: 24
TARGET_DURATION: 420s
DURATION_MODE: AUDIO_DRIVEN
EXTERNAL_NARRATOR: NONE
HISTORICAL_ACCURACY: NOT_APPLICABLE
MEME_MODE: NONE

## VISUAL_STYLE

STYLE: Premium Cinematic 2.5D Cartoon
ART_DIRECTION: Expressive Big-Head Cartoon
QUALITY_REFERENCE: RicksClips (high-level quality benchmark only)
ORIGINAL_CHARACTER_DESIGN: TRUE
HEAD_RATIO_DEFAULT: 0.34
HEAD_RATIO_MODE: CHARACTER_SPECIFIC
BODY_STYLE: Shaped Torso and Articulated Limbs
FACIAL_FEATURES: Expressive Eyes, Eyebrows, Mouth
HAND_STYLE: Simplified Cartoon Hands with Grip Poses
OUTLINE: Clean and Consistent
SHADING: Soft Directional Shading
LIGHTING: Cinematic
ENVIRONMENT_DETAIL: HIGH
CAMERA_STYLE: Cinematic Storytelling
CHARACTER_CONSISTENCY: STRICT
PERIOD_ACCURACY: NOT_APPLICABLE
STATIC_SLIDESHOW: FORBIDDEN
PLACEHOLDER_PROPS: FORBIDDEN
PREGENERATED_VIDEO: FORBIDDEN

## GLOBAL_AUDIO

TTS_ENGINE: VieNeu-TTS
TTS_LANGUAGE: vi-VN
VOICE_FALLBACK_LANGUAGE: NONE
NARRATION_VOICE: NONE
DIALOGUE_VOICE_MODE: CHARACTER_SPECIFIC
VOICE_STYLE: Natural Vietnamese Storytelling
SPEECH_SPEED: NATURAL
AUDIO_TIMELINE: IMMUTABLE_AFTER_FREEZE
SPEECH_TRUNCATION: FORBIDDEN
BGM_STYLE: Original Chinese-inspired orchestral folk, playful to reflective
BGM_DUCKING: ENABLED
SFX_MODE: SEMANTIC_EVENT_TRIGGERED
AUTO_WHOOSH: FALSE
AUTO_MEME_SFX: FALSE
SUBTITLE_LANGUAGE: vi-VN
SUBTITLE_STYLE: Short Phrase
SUBTITLE_FONT_SIZE: 64px
SUBTITLE_POSITION: Bottom Safe Area
SUBTITLE_HIGHLIGHT: OPTIONAL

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
COSTUME_CHANGE: SCENE 1: WK06
COSTUME_CHANGE: SCENE 2: WK01
COSTUME_CHANGE: SHOT SC03_SH02: WK02
COSTUME_CHANGE: SCENE 4: WK02
COSTUME_CHANGE: SCENE 5: WK03
COSTUME_CHANGE: SCENE 8: WK02
COSTUME_CHANGE: SCENE 9: WK05
COSTUME_CHANGE: SHOT SC10_SH02: WK04
COSTUME_CHANGE: SHOT SC11_SH01: WK04B
COSTUME_CHANGE: SCENE 12: WK05
COSTUME_CHANGE: SHOT SC20_SH02: WK06
COSTUME_CHANGE: SHOT SC20_SH03: WK06
COSTUME_CHANGE: SCENE 21: WK06
ANIMATION_CAPABILITIES:
- Bipedal locomotion, climbing, jumping, facial acting, tail articulation, prop grip, magical transformations, cloud flight, restrained pose

## CHARACTER: CHAR_002

NAME: Bầy khỉ
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Mixed ages and genders
GENDER: Mixed
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Varied monkey ensemble
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Brown and grey fur
FACIAL_HAIR: NONE
EYEBROWS: Expressive character-specific eyebrows
EYES: Dark eyes
DEFAULT_EXPRESSION: Curious and joyful
POSTURE: Character-specific natural posture
COSTUME:
- Monkey troop; natural fur with age variation; see COSTUME_MK01.
COSTUME_ID: MK01
SPECIES: Monkey (troop)
DISTINCTIVE_FEATURES: Varied heights, builds and faces by age: elder, adult, child; no cloned models; no identical faces
COSTUME_MK01:
- MATERIAL: Brown and grey fur, varied by individual
- ACCESSORY: Leaf and cloth loincloths; elder wears a moss-green shoulder cloth
- SHOES: Bare feet
- VARIATION: Elder, adult and child silhouettes; different fur tones and face shapes
- FORBIDDEN: No gold armor, no uniform red sashes, no identical bodies
ANIMATION_CAPABILITIES:
- Staggered crowd reactions, bowing, pointing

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

## CHARACTER: CHAR_004

NAME: Long Vương
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Adult male dragon deity
GENDER: Male
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Humanoid dragon head
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Blue scales and whiskers
FACIAL_HAIR: As defined by hair design
EYEBROWS: Expressive character-specific eyebrows
EYES: Gold eyes
DEFAULT_EXPRESSION: Concerned
POSTURE: Character-specific natural posture
COSTUME:
- Dragon king ceremonial robe; see COSTUME_DV01.
COSTUME_ID: DV01
SPECIES: Dragon deity (humanoid dragon head)
HORNS: Dragon horns, uncovered by any headwear
DISTINCTIVE_FEATURES: Dragon head with long whiskers; blue scales; imposing build; gold eyes
COSTUME_DV01:
- HEADWEAR: None; horns and whiskers stay visible
- ROBE: Deep blue ceremonial robe with wave and scale motifs; wide sleeves
- INNER: Pale blue inner robe
- BELT: Gold belt with a wave clasp
- ACCESSORY: Jade ornaments
- FORBIDDEN: No hat covering the horns; no armor
ANIMATION_CAPABILITIES:
- Gestures, observing

## CHARACTER: CHAR_005

NAME: Diêm Vương
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Adult male deity
GENDER: Male
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Broad human
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Black beard
FACIAL_HAIR: As defined by hair design
EYEBROWS: Expressive character-specific eyebrows
EYES: Dark eyes
DEFAULT_EXPRESSION: Stern
POSTURE: Character-specific natural posture
COSTUME:
- Underworld judicial robe; see COSTUME_YV01.
COSTUME_ID: YV01
BEARD: Black beard
COSTUME_YV01:
- HEADWEAR: Black judicial cap with flat wings
- ROBE: Dark red judicial robe with black trim
- INNER: Black inner robe
- BELT: Black belt with a bronze clasp
- ACCESSORY: Brush and ledger when seated
- FORBIDDEN: No gold armor; no celestial blue
ANIMATION_CAPABILITIES:
- Seated reaction, pointing

## CHARACTER: CHAR_006

NAME: Ngọc Hoàng
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Adult male deity
GENDER: Male
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Tall human
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Black beard
FACIAL_HAIR: As defined by hair design
EYEBROWS: Expressive character-specific eyebrows
EYES: Dark eyes
DEFAULT_EXPRESSION: Dignified
POSTURE: Character-specific natural posture
COSTUME:
- Imperial dragon robe; see COSTUME_NH01.
COSTUME_ID: NH01
BEARD: Black beard
COSTUME_NH01:
- HEADWEAR: Imperial mian crown with hanging beads
- ROBE: Gold imperial robe with dragon and cloud embroidery; yellow sleeves
- INNER: Red inner robe
- BELT: Jade belt
- SHOES: Black court shoes
- STATE: Tall, dignified, seated bearing
- FORBIDDEN: No armor; no plain robes
ANIMATION_CAPABILITIES:
- Seated reaction, gestures

## CHARACTER: CHAR_007

NAME: Tiên quan
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Adult male deity
GENDER: Male
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Slim human
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Black topknot
FACIAL_HAIR: NONE
EYEBROWS: Expressive character-specific eyebrows
EYES: Dark eyes
DEFAULT_EXPRESSION: Formal
POSTURE: Character-specific natural posture
COSTUME:
- Court official robe; see COSTUME_TQ01.
COSTUME_ID: TQ01
COSTUME_TQ01:
- HEADWEAR: Black court cap with side wings
- ROBE: Blue court robe with rank insignia
- INNER: White inner robe
- BELT: Dark belt
- ACCESSORY: Usually carries the edict scroll as a separate prop when scripted
- FORBIDDEN: No armor; no gold robe
ANIMATION_CAPABILITIES:
- Presenting documents, pointing

## CHARACTER: CHAR_008

NAME: Tiên nữ
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Adult female deity
GENDER: Female
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Slender human ensemble
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Black hair in buns
FACIAL_HAIR: NONE
EYEBROWS: Expressive character-specific eyebrows
EYES: Dark eyes
DEFAULT_EXPRESSION: Polite
POSTURE: Character-specific natural posture
COSTUME:
- Celestial maiden robes, four color variations; see COSTUME_TN01.
COSTUME_ID: TN01
COSTUME_TN01:
- HEADWEAR: Hair buns with floral pins; long trailing ribbons
- ROBE: Flowing pastel robes with long sleeves
- VARIATION: Four color variations: pink, mint, lavender, peach; same silhouette, different palette and ribbon color
- ACCESSORY: Flower baskets when scripted
- FORBIDDEN: No identical outfits across the group; no armor; no modern dress
ANIMATION_CAPABILITIES:
- Walking, basket carrying, gestures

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

## CHARACTER: CHAR_011

NAME: Như Lai
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Adult male sacred figure
GENDER: Male
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Large serene human form
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Dark curled hair
FACIAL_HAIR: NONE
EYEBROWS: Expressive character-specific eyebrows
EYES: Gentle eyes
DEFAULT_EXPRESSION: Compassionate composure
POSTURE: Character-specific natural posture
COSTUME:
- Sacred golden ochre robe; see COSTUME_NL01.
COSTUME_ID: NL01
DISTINCTIVE_FEATURES: Large serene form; curled black hair; stylized ushnisha; five clear fingers on the open palm; optional soft halo light; never treated as a meme; humor comes from Wukong reactions, never from the Buddha figure
COSTUME_NL01:
- HEADWEAR: None; curled hair and ushnisha visible
- ROBE: Golden ochre robe draped over one shoulder; layered kasaya panels
- INNER: Saffron inner robe
- STATE: Seated, calm, monumental scale
- FORBIDDEN: No armor; no crown; no meme treatment; no modern elements
ANIMATION_CAPABILITIES:
- Seated pose, open palm, scale illusion

## CHARACTER: CHAR_012

NAME: Đường Tam Tạng
ROLE: SUPPORTING_CHARACTER
NARRATION_ROLE: NONE
AGE: Adult male monk
GENDER: Male
VOICE: NONE
LANGUAGE: vi-VN
BODY_TYPE: Slender human
HEAD_SHAPE: Distinct rounded silhouette
HEAD_RATIO: 0.34
HAIR: Shaved head
FACIAL_HAIR: NONE
EYEBROWS: Expressive character-specific eyebrows
EYES: Gentle eyes
DEFAULT_EXPRESSION: Compassionate
POSTURE: Character-specific natural posture
COSTUME:
- Monastic kasaya; see COSTUME_DT01.
COSTUME_ID: DT01
COSTUME_DT01:
- HEADWEAR: None; shaved head
- ROBE: Red and ochre monastic kasaya with layered panels and dark borders
- INNER: Grey inner robe
- BELT: Cloth belt
- SHOES: Cloth shoes
- ACCESSORY: Travel staff and sutra bundle when scripted
- FORBIDDEN: No hair; no armor; no gold ornaments
ANIMATION_CAPABILITIES:
- Walking, looking down, kneeling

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

## LOCATION: LOC_001

NAME: Ngũ Hành Sơn
ALIASES: núi Ngũ Hành
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Mountain foot
ARCHITECTURE: NONE
GROUND: Rock and soil
ENVIRONMENT:
- Layered mountain
- narrow opening
- grass
WEATHER: Clear
TIME_OF_DAY: Dawn
LIGHTING: Cool dawn and warm rim light
ATMOSPHERE: Lonely
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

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

## LOCATION: LOC_003

NAME: Thác nước
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Waterfall
ARCHITECTURE: NONE
GROUND: Wet rocks
ENVIRONMENT:
- Water curtain
- pool
- cave entrance
WEATHER: Clear
TIME_OF_DAY: Day
LIGHTING: Bright reflected water
ATMOSPHERE: Adventurous
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_004

NAME: Thủy Liêm Động
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Natural cave
ARCHITECTURE: Original ancient Chinese-inspired fantasy architecture
GROUND: Stone
ENVIRONMENT:
- Stone seats
- bridge
- cave chambers
WEATHER: NONE
TIME_OF_DAY: Day
LIGHTING: Reflected cyan light
ATMOSPHERE: Welcoming
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_005

NAME: Đại dương
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Open sea
ARCHITECTURE: NONE
GROUND: Water
ENVIRONMENT:
- Raft
- horizon
- rolling waves
WEATHER: Clear
TIME_OF_DAY: Day
LIGHTING: Open daylight
ATMOSPHERE: Lonely
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_006

NAME: Tà Nguyệt Tam Tinh Động
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Monastery
ARCHITECTURE: Original ancient Chinese-inspired fantasy architecture
GROUND: Stone courtyard
ENVIRONMENT:
- Pine trees
- wooden hall
- training yard
WEATHER: Light mist
TIME_OF_DAY: Morning
LIGHTING: Soft light
ATMOSPHERE: Spiritual
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_007

NAME: Đông Hải Long Cung
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Underwater palace
ARCHITECTURE: Original ancient Chinese-inspired fantasy architecture
GROUND: Stone tiles
ENVIRONMENT:
- Coral pillars
- dragon throne
- treasure chamber
WEATHER: NONE
TIME_OF_DAY: Timeless
LIGHTING: Blue-gold caustics
ATMOSPHERE: Wonder
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_008

NAME: Âm phủ
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Mythic court
ARCHITECTURE: Original ancient Chinese-inspired fantasy architecture
GROUND: Dark stone
ENVIRONMENT:
- Judicial desk
- shelves
- lanterns
WEATHER: NONE
TIME_OF_DAY: Timeless
LIGHTING: Purple lantern light
ATMOSPHERE: Unsettling
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_009

NAME: Thiên đình
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Celestial court
ARCHITECTURE: Original ancient Chinese-inspired fantasy architecture
GROUND: Jade tiles
ENVIRONMENT:
- Cloud terraces
- imperial throne
- court pillars
WEATHER: Clear
TIME_OF_DAY: Day
LIGHTING: Gold and white light
ATMOSPHERE: Majestic
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_010

NAME: Ngự mã giám
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Celestial stable
ARCHITECTURE: Original ancient Chinese-inspired fantasy architecture
GROUND: Packed earth
ENVIRONMENT:
- Wooden stalls
- horses
- hay
WEATHER: Clear
TIME_OF_DAY: Day
LIGHTING: Warm sunlight
ATMOSPHERE: Comic
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_011

NAME: Vườn đào tiên
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Celestial orchard
ARCHITECTURE: Original ancient Chinese-inspired fantasy architecture
GROUND: Grass
ENVIRONMENT:
- Peach trees
- garden path
- gate
WEATHER: Clear
TIME_OF_DAY: Day
LIGHTING: Pink-gold sunlight
ATMOSPHERE: Playful
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_012

NAME: Hội Bàn Đào
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Celestial banquet hall
ARCHITECTURE: Original ancient Chinese-inspired fantasy architecture
GROUND: Jade tiles
ENVIRONMENT:
- Tables
- cups
- wine jars
- fruit
WEATHER: NONE
TIME_OF_DAY: Day
LIGHTING: Warm lanterns
ATMOSPHERE: Festive
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_013

NAME: Cung Đâu Suất
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Alchemy hall
ARCHITECTURE: Original ancient Chinese-inspired fantasy architecture
GROUND: Stone
ENVIRONMENT:
- Furnace
- shelves
- gourd vessels
WEATHER: NONE
TIME_OF_DAY: Day
LIGHTING: Amber glow
ATMOSPHERE: Mystical
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## LOCATION: LOC_014

NAME: Lòng bàn tay Như Lai
COUNTRY: Mythological world of Journey to the West
YEAR: Mythological era
TYPE: Mythic cosmic space
ARCHITECTURE: NONE
GROUND: Open palm and clouds
ENVIRONMENT:
- Five distant pillar-like fingers
- cloud horizon
WEATHER: NONE
TIME_OF_DAY: Timeless
LIGHTING: Soft gold
ATMOSPHERE: Awe
FORBIDDEN:
- Modern objects, modern architecture, copied film or game designs

## PROP: PROP_001

NAME: Tiên thạch
TYPE: Fracturable stone
OWNER: NONE
INITIAL_LOCATION: LOC_002 summit
INITIAL_STATE: Intact
MATERIAL: Stone
SUPPORTED_STATES: Intact, cracked, separated
INTERACTION: Magical fracture

## PROP: PROP_002

NAME: Quả đào rừng
TYPE: Fruit
OWNER: NONE
INITIAL_LOCATION: LOC_002 tree branch
INITIAL_STATE: Attached
MATERIAL: Organic
SUPPORTED_STATES: Attached, held, bitten
INTERACTION: Grip and bite

## PROP: PROP_003

NAME: Bè gỗ
TYPE: Raft
OWNER: CHAR_001
INITIAL_LOCATION: LOC_005 shore
INITIAL_STATE: Beached
MATERIAL: Wood
SUPPORTED_STATES: Beached, floating
INTERACTION: Boarding and buoyancy

## PROP: PROP_004

NAME: Như Ý Kim Cô Bổng
TYPE: Magical staff
OWNER: NONE
INITIAL_LOCATION: LOC_007 treasure chamber
INITIAL_STATE: Large upright
MATERIAL: Mythic metal
SUPPORTED_STATES: Large, hand-sized, miniature
INTERACTION: Magical scaling and grip

## PROP: PROP_005

NAME: Sổ sinh tử
TYPE: Ledger
OWNER: CHAR_005
INITIAL_LOCATION: LOC_008 judicial desk
INITIAL_STATE: Open
MATERIAL: Paper
SUPPORTED_STATES: Open, marked
INTERACTION: Page contact and visible mark

## PROP: PROP_006

NAME: Bút
TYPE: Brush
OWNER: CHAR_005
INITIAL_LOCATION: LOC_008 judicial desk
INITIAL_STATE: Resting
MATERIAL: Wood and fiber
SUPPORTED_STATES: Resting, held
INTERACTION: Right-hand writing grip

## PROP: PROP_007

NAME: Đào tiên
TYPE: Fruit
OWNER: NONE
INITIAL_LOCATION: LOC_011 branch
INITIAL_STATE: Attached
MATERIAL: Organic
SUPPORTED_STATES: Attached, held, bitten
INTERACTION: Grip and bite

## PROP: PROP_008

NAME: Chén rượu
TYPE: Cup
OWNER: NONE
INITIAL_LOCATION: LOC_012 banquet table
INITIAL_STATE: Filled
MATERIAL: Ceramic
SUPPORTED_STATES: Filled, held, empty
INTERACTION: Grip and sip

## PROP: PROP_009

NAME: Hồ lô tiên đan
TYPE: Gourd vessel
OWNER: CHAR_009
INITIAL_LOCATION: LOC_013 shelf
INITIAL_STATE: Closed
MATERIAL: Gourd
SUPPORTED_STATES: Closed, open, empty
INTERACTION: Opening and holding

## PROP: PROP_010

NAME: Lò bát quái
TYPE: Magical furnace
OWNER: CHAR_009
INITIAL_LOCATION: LOC_013 central platform
INITIAL_STATE: Closed
MATERIAL: Mythic bronze
SUPPORTED_STATES: Closed, glowing, open
INTERACTION: Magical opening

## PROP: PROP_011

NAME: Ngũ Hành Sơn
TYPE: Magical mountain
OWNER: NONE
INITIAL_LOCATION: LOC_001
INITIAL_STATE: Manifested in opening flash-forward
MATERIAL: Stone
SUPPORTED_STATES: Manifested, stationary
INTERACTION: Magical restraint without injury detail

## PROP: PROP_012

NAME: Giỏ đào
TYPE: Basket
OWNER: CHAR_008
INITIAL_LOCATION: LOC_011 entrance
INITIAL_STATE: Empty
MATERIAL: Woven bamboo
SUPPORTED_STATES: Empty, carried
INTERACTION: Arm grip

## PROP: PROP_013

NAME: Cân Đẩu Vân
TYPE: Magical cloud
OWNER: CHAR_001
INITIAL_LOCATION: LOC_006 training courtyard
INITIAL_STATE: Unmanifested
MATERIAL: Magic
SUPPORTED_STATES: Unmanifested, manifested, dissipated
INTERACTION: Cloud flight

## PROP: PROP_014

NAME: Bảng chức quan
TYPE: Official plaque
OWNER: CHAR_007
INITIAL_LOCATION: LOC_010 stable entrance
INITIAL_STATE: Displayed
MATERIAL: Wood
SUPPORTED_STATES: Displayed
INTERACTION: Reading

## PROP: PROP_015

NAME: Tiên đan
TYPE: Magical pills
OWNER: CHAR_009
INITIAL_LOCATION: Inside PROP_009
INITIAL_STATE: Contained
MATERIAL: Mythic material
SUPPORTED_STATES: Contained, held, consumed
INTERACTION: Hand-to-mouth contact

## PROP: PROP_016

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

## SCENE: SC01

TITLE: Năm trăm năm dưới chân núi
LOCATION: LOC_001
CHARACTERS: CHAR_001
COSTUME: Weathered gold-red armor
WEATHER: Clear
MOOD: Ironic and mysterious

AMBIENCE:
- Mountain wind
- distant birds

BGM:
STYLE: Sparse low strings
INTENSITY: LOW

### SHOT: SC01_SH01

CAMERA: CLOSE_UP
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L001
SPEAKER: CHAR_001
TEXT: "Ta thua đúng một ván cược. Cái giá? Năm trăm năm dưới cục đá này."

ACTION:
- Mandatory: CHAR_001 looks toward camera from the opening beneath PROP_011; brows rise as he recalls his past.

EXPRESSION:
- Wry confidence

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC01_SH02

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, PROP_011
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L002
SPEAKER: CHAR_001
TEXT: "Đánh cả Thiên Đình thì không sao. Cuối cùng lại thua một bàn tay. Nghe cay không?"

ACTION:
- Mandatory: Reveal PROP_011 towering over CHAR_001; he glances upward and exhales.

EXPRESSION:
- Exasperation

SFX:
ID: SFX_001
TYPE: Soft sigh
TRIGGER: EVT_SC01_SH02_SOFT_SIGH
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC01_SH03

CAMERA: CLOSE_UP
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L003
SPEAKER: CHAR_001
TEXT: "Ta là Tôn Ngộ Không. Xuất thân của ta hơi lạ: một hòn tiên thạch trên Hoa Quả Sơn."

ACTION:
- Mandatory: CHAR_001 closes eyes as the scene dissolves into memory.

EXPRESSION:
- Reflective

SFX: NONE

VFX: Soft dissolve
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC02

TITLE: Khỉ đá xuất thế
LOCATION: LOC_002
CHARACTERS: CHAR_001, CHAR_002
COSTUME: Natural fur
WEATHER: Clear
MOOD: Wonder and comedy

AMBIENCE:
- Birds
- leaves

BGM:
STYLE: Playful bamboo flute
INTENSITY: LOW

### SHOT: SC02_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: PROP_001, CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L004
SPEAKER: CHAR_001
TEXT: "Không cha mẹ, không gia sản. Vừa ra đời đã phải tự kiếm ăn. Hệ tự lực từ trong trứng... à nhầm, trong đá."

ACTION:
- Mandatory: PROP_001 cracks and separates magically; CHAR_001 emerges and looks around.

EXPRESSION:
- Curiosity

SFX:
ID: SFX_002
TYPE: Stone cracking
TRIGGER: EVT_SC02_SH01_STONE_CRACKING
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Golden dust
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC02_SH02

CAMERA: MEDIUM_SHOT
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L005
SPEAKER: CHAR_001
TEXT: "Cả bầy treo thưởng: ai nhảy qua thác, tìm được nguồn nước thì làm vua. Ta chốt kèo!"

ACTION:
- Mandatory: CHAR_001 examines his hands then touches his stomach.

EXPRESSION:
- Comic confusion

SFX:
ID: SFX_003
TYPE: Stomach rumble
TRIGGER: EVT_SC02_SH02_STOMACH_RUMBLE
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC02_SH03

CAMERA: MEDIUM_SHOT
SUBJECT: CHAR_001, CHAR_002, PROP_002
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L006
SPEAKER: CHAR_001
TEXT: "Bên kia là cả một hang đá. Ta dẫn chúng vào. Một cú nhảy, lên thẳng chức Mỹ Hầu Vương."

ACTION:
- Mandatory: CHAR_001 climbs to a branch, picks PROP_002 with right hand and bites it; CHAR_002 moves among trees.

EXPRESSION:
- Joy

SFX:
ID: SFX_004
TYPE: Fruit bite
TRIGGER: EVT_SC02_SH03_FRUIT_BITE
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC03

TITLE: Một cú nhảy đổi đời
LOCATION: LOC_003
CHARACTERS: CHAR_001, CHAR_002
COSTUME: Natural fur and leaf sash; CHAR_001 WK02 red sash from SH02
WEATHER: Clear
MOOD: Adventure

AMBIENCE:
- Waterfall
- river

BGM:
STYLE: Light adventure percussion
INTENSITY: LOW

### SHOT: SC03_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, CHAR_002
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L007
SPEAKER: CHAR_001
TEXT: "Làm vua đang vui, ta chợt nhận ra: rồi một ngày, cả ta lẫn những người bên cạnh đều sẽ chết."

ACTION:
- Mandatory: CHAR_002 gestures toward waterfall while CHAR_001 watches.

EXPRESSION:
- Curiosity

SFX: NONE

VFX: Water mist
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC03_SH02

CAMERA: WIDE_ACTION
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L008
SPEAKER: CHAR_001
TEXT: "Ta không cam lòng. Ta muốn tìm phép trường sinh để bảo vệ cả bầy. Thế là ta lên đường."

ACTION:
- Mandatory: CHAR_001 passes through the magical waterfall curtain into the hidden entrance.

EXPRESSION:
- Confidence

SFX:
ID: SFX_005
TYPE: Water splash
TRIGGER: EVT_SC03_SH02_WATER_SPLASH
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Water spray
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC04

TITLE: Mỹ Hầu Vương
LOCATION: LOC_004
CHARACTERS: CHAR_001, CHAR_002
COSTUME: Wet leaf sash; red royal sash after coronation
WEATHER: NONE
MOOD: Triumph to doubt

AMBIENCE:
- Muffled waterfall
- cave drips

BGM:
STYLE: Warm folk melody
INTENSITY: LOW

### SHOT: SC04_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L009
SPEAKER: CHAR_001
TEXT: "Ta đóng bè vượt biển, lang thang nhiều năm. Không biết đường, nhưng độ tự tin thì khỏi bàn."

ACTION:
- Mandatory: CHAR_001 enters from bridge and surveys the furnished cave.

EXPRESSION:
- Amazement

SFX:
ID: SFX_006
TYPE: Wet footsteps
TRIGGER: EVT_SC04_SH01_WET_FOOTSTEPS
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Water droplets
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC04_SH02

CAMERA: WIDE_GROUP_SHOT
SUBJECT: CHAR_001, CHAR_002
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L010
SPEAKER: CHAR_001
TEXT: "Cuối cùng ta tìm được Linh Đài Phương Thốn Sơn. Bao năm tìm thầy, lần này đúng địa chỉ rồi."

ACTION:
- Mandatory: After a time cut CHAR_002 gathers in the cave and bows; CHAR_001 wears red sash and smiles.

EXPRESSION:
- Pride

SFX:
ID: SFX_007
TYPE: Crowd cheers
TRIGGER: EVT_SC04_SH02_CROWD_CHEERS
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC04_SH03

CAMERA: CLOSE_UP
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L011
SPEAKER: CHAR_001
TEXT: "Bồ Đề Tổ Sư đặt tên ta là Tôn Ngộ Không. Ta cứ tưởng hôm sau được học bay luôn."

ACTION:
- Mandatory: CHAR_001 sits on stone seat; smile gradually fades.

EXPRESSION:
- Unease

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC05

TITLE: Vượt biển tìm đạo
LOCATION: LOC_005
CHARACTERS: CHAR_001
COSTUME: Brown travel robe
WEATHER: Clear
MOOD: Determination

AMBIENCE:
- Waves
- wind

BGM:
STYLE: Gentle journey theme
INTENSITY: LOW

### SHOT: SC05_SH01

CAMERA: CLOSE_UP
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L012
SPEAKER: CHAR_001
TEXT: "Thực tế: quét sân. Hóa ra muốn thành tiên cũng phải qua vòng thử việc."

ACTION:
- Mandatory: CHAR_001 watches the horizon from shore, hands relaxed at sides.

EXPRESSION:
- Fear to resolve

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC05_SH02

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, PROP_003
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L013
SPEAKER: CHAR_001
TEXT: "Một hôm sư phụ gõ đầu ta ba cái. Ta hiểu ngay: canh ba đến gặp ông. May mà lần này bắt đúng tín hiệu."

ACTION:
- Mandatory: CHAR_001 boards PROP_003; dissolve to raft floating at sea with character seated securely.

EXPRESSION:
- Determination

SFX:
ID: SFX_008
TYPE: Water lapping against wood
TRIGGER: EVT_SC05_SH02_WATER_LAPPING_AGAINST_WOOD
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Ocean spray
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC06

TITLE: Bồ Đề Tổ Sư
LOCATION: LOC_006
CHARACTERS: CHAR_001, CHAR_003
COSTUME: Brown travel robe; master white-blue robe
WEATHER: Light mist
MOOD: Wonder to embarrassment

AMBIENCE:
- Pine wind
- birds

BGM:
STYLE: Mystical flute and strings
INTENSITY: LOW

### SHOT: SC06_SH01

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_003
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L014
SPEAKER: CHAR_001
TEXT: "Ta học phép trường sinh, bảy mươi hai phép biến hóa, rồi cả cân đẩu vân. Cuối cùng cũng được học cái mình cần!"

ACTION:
- Mandatory: CHAR_001 kneels before CHAR_003; master gestures in acknowledgement.

EXPRESSION:
- Gratitude

SFX:
ID: SFX_009
TYPE: Cloth rustle
TRIGGER: EVT_SC06_SH01_CLOTH_RUSTLE
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC06_SH02

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, CHAR_003, PROP_013
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L015
SPEAKER: CHAR_001
TEXT: "Một cú lộn đi mười vạn tám nghìn dặm. Từ đó ta bắt đầu có dấu hiệu ảo tưởng sức mạnh."

ACTION:
- Mandatory: CHAR_003 watches as CHAR_001 practices; a stylized magical silhouette changes into a pine tree then returns to monkey form; PROP_013 manifests.

EXPRESSION:
- Delight

SFX:
ID: SFX_010
TYPE: Magical chime
TRIGGER: EVT_SC06_SH02_MAGICAL_CHIME
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Transformation glow
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC06_SH03

CAMERA: WIDE_ACTION
SUBJECT: CHAR_001, PROP_013
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L016
SPEAKER: CHAR_001
TEXT: "Ta đem phép ra khoe, bị sư phụ đuổi xuống núi. Ông còn dặn ta không được tiết lộ mình là học trò của ông."

ACTION:
- Mandatory: CHAR_001 rides PROP_013 above clouds in a fantasy travel montage.

EXPRESSION:
- Exhilaration

SFX:
ID: SFX_011
TYPE: Magical cloud rush
TRIGGER: EVT_SC06_SH03_MAGICAL_CLOUD_RUSH
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Cloud trails
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC06_SH04

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_003
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L017
SPEAKER: CHAR_001
TEXT: "Về nhà, ta xuống Đông Hải tìm binh khí. Long Vương đưa món nào, ta cũng chê nhẹ."

ACTION:
- Mandatory: CHAR_001 grins boastfully; CHAR_003 gestures toward gate; CHAR_001 bows and walks away.

EXPRESSION:
- Embarrassment

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC06_SH05

CAMERA: MEDIUM_SHOT
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L018
SPEAKER: CHAR_001
TEXT: "Rồi ta gặp một khối thần thiết. Bảo nhỏ là nhỏ, bảo lớn là lớn. Đó chính là Như Ý Kim Cô Bổng!"

ACTION:
- Mandatory: CHAR_001 departs along the mountain path with confident stride.

EXPRESSION:
- Pride

SFX:
ID: SFX_012
TYPE: Footsteps
TRIGGER: EVT_SC06_SH05_FOOTSTEPS
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC07

TITLE: Bảo vật Đông Hải
LOCATION: LOC_007
CHARACTERS: CHAR_001, CHAR_004
COSTUME: Brown disciple robe; dragon king blue robe
WEATHER: NONE
MOOD: Wonder

AMBIENCE:
- Underwater rumble

BGM:
STYLE: Grand magical theme
INTENSITY: LOW

### SHOT: SC07_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, CHAR_004, PROP_004
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L019
SPEAKER: CHAR_001
TEXT: "Nặng một vạn ba nghìn năm trăm cân mà cất vừa bên tai! Mấy vị Long Vương còn tặng ta cả giáp vàng, mũ phượng và hài đi mây. Full đồ rồi!"

ACTION:
- Mandatory: CHAR_004 indicates PROP_004 in treasure chamber; CHAR_001 approaches the enormous upright staff.

EXPRESSION:
- Awe

SFX: NONE

VFX: Underwater caustics
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC07_SH02

CAMERA: OBJECT_INSERT
SUBJECT: CHAR_001, PROP_004
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L020
SPEAKER: CHAR_001
TEXT: "Ta tưởng mình đã bất tử. Ai ngờ đang ngủ ngon, hai ông âm phủ tới tận nơi bắt hồn."

ACTION:
- Mandatory: PROP_004 shrinks magically to hand-sized form; CHAR_001 receives it in right hand and admires it. Ownership passes to CHAR_001.

EXPRESSION:
- Delight

SFX:
ID: SFX_013
TYPE: Magical metallic resonance
TRIGGER: EVT_SC07_SH02_MAGICAL_METALLIC_RESONANCE
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Gold shimmer
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC08

TITLE: Sổ sinh tử
LOCATION: LOC_008
CHARACTERS: CHAR_001, CHAR_005
COSTUME: Red royal sash
WEATHER: NONE
MOOD: Comic defiance

AMBIENCE:
- Low court ambience

BGM:
STYLE: Low plucked strings
INTENSITY: LOW

### SHOT: SC08_SH01

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_005
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L021
SPEAKER: CHAR_001
TEXT: "Tên ta vẫn nằm trong sổ sinh tử! Thôi khỏi khiếu nại. Ta cầm bút gạch luôn tên mình và cả lũ khỉ trong sổ."

ACTION:
- Mandatory: CHAR_001 appears before judicial desk; CHAR_005 indicates open PROP_005.

EXPRESSION:
- Disbelief

SFX: NONE

VFX: Soft spectral mist
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC08_SH02

CAMERA: OBJECT_INSERT
SUBJECT: CHAR_001, PROP_005, PROP_006
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L022
SPEAKER: CHAR_001
TEXT: "Ta tưởng thế là giải quyết xong. Diêm Vương nhìn ta như nhìn một vụ việc vượt quá thẩm quyền."

ACTION:
- Mandatory: CHAR_001 takes PROP_006 from desk with right hand and marks rows in PROP_005; ledger remains on desk; brush returned to desk.

EXPRESSION:
- Defiance

SFX:
ID: SFX_014
TYPE: Brush on paper
TRIGGER: EVT_SC08_SH02_BRUSH_ON_PAPER
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC08_SH03

CAMERA: MEDIUM_SHOT
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L023
SPEAKER: CHAR_001
TEXT: "Long Vương với âm phủ kiện lên trời. Thiên Đình không đánh ngay, họ chuyển sang phương án tuyển dụng."

ACTION:
- Mandatory: CHAR_001 exits mythic court smiling; transition to next scene for the petitions.

EXPRESSION:
- Smug satisfaction

SFX:
ID: SFX_015
TYPE: Footsteps
TRIGGER: EVT_SC08_SH03_FOOTSTEPS
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC09

TITLE: Thiên đình để mắt
LOCATION: LOC_009
CHARACTERS: CHAR_004, CHAR_005, CHAR_006, CHAR_007, CHAR_001
COSTUME: Court robes; CHAR_001 WK05 hero armor
WEATHER: Clear
MOOD: Formal and comic

AMBIENCE:
- Court hush

BGM:
STYLE: Ceremonial strings
INTENSITY: LOW

### SHOT: SC09_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_004, CHAR_005, CHAR_006, CHAR_007
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L024
SPEAKER: CHAR_001
TEXT: "Ta được phong Bật Mã Ôn. Nghe tên chức danh thôi đã thấy tương lai rộng mở."

ACTION:
- Mandatory: CHAR_004 and CHAR_005 present petitions before CHAR_006; CHAR_006 gestures to CHAR_007.

EXPRESSION:
- Concern

SFX:
ID: SFX_016
TYPE: Cloth rustle
TRIGGER: EVT_SC09_SH01_CLOTH_RUSTLE
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC09_SH02

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_007
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L025
SPEAKER: CHAR_001
TEXT: "Đến nơi, ta có nguyên một đàn thuộc hạ. Mỗi đứa bốn chân. Ta còn chăm chúng béo tốt hẳn lên."

ACTION:
- Mandatory: After time cut CHAR_007 greets CHAR_001 in court and indicates appointment.

EXPRESSION:
- Proud anticipation

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC10

TITLE: Quan trông ngựa
LOCATION: LOC_010
CHARACTERS: CHAR_001, CHAR_007
COSTUME: CHAR_001 WK05 hero armor, then WK04 official robe from SH02; celestial official robe
WEATHER: Clear
MOOD: Comedy to indignation

AMBIENCE:
- Horses
- stable ambience

BGM:
STYLE: Playful woodwinds
INTENSITY: LOW

### SHOT: SC10_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

DIALOGUE:
LINE_ID: L026
SPEAKER: CHAR_007
TEXT: "Bật Mã Ôn ấy à? Chức đó còn chẳng có phẩm hàm!"

ACTION:
- Mandatory: CHAR_001 walks past healthy horses and checks stalls.

EXPRESSION:
- Pride

SFX:
ID: SFX_017
TYPE: Horse neigh
TRIGGER: EVT_SC10_SH01_HORSE_NEIGH
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC10_SH02

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_007, PROP_014
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L027
SPEAKER: CHAR_001
TEXT: "Ủa? Ta làm vua dưới đất, lên trời trông ngựa? Đừng khinh thường một con khỉ chưa nổi giận! Ta nghỉ!"

ACTION:
- Mandatory: CHAR_007 indicates PROP_014; CHAR_001 stares at plaque and then at horses.

EXPRESSION:
- Shock

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC10_SH03

CAMERA: CLOSE_UP
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L028
SPEAKER: CHAR_001
TEXT: "Ta về núi, tự xưng Tề Thiên Đại Thánh. Bá khí chưa? Thiên Đình đánh không xong, lại mời ta lên."

ACTION:
- Mandatory: CHAR_001 folds arms and frowns toward camera.

EXPRESSION:
- Indignation

SFX:
ID: SFX_018
TYPE: Horse snort
TRIGGER: EVT_SC10_SH03_HORSE_SNORT
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC11

TITLE: Tề Thiên Đại Thánh
LOCATION: LOC_002
CHARACTERS: CHAR_001, CHAR_002
COSTUME: WK04B celestial official robe, hat removed; monkey troop natural fur
WEATHER: Clear
MOOD: Defiant triumph

AMBIENCE:
- Forest birds
- crowd

BGM:
STYLE: Triumphant folk brass
INTENSITY: LOW

### SHOT: SC11_SH01

CAMERA: LOW_ANGLE_MEDIUM
SUBJECT: CHAR_001, CHAR_002
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L029
SPEAKER: CHAR_001
TEXT: "Họ công nhận danh hiệu. Nghe sang hẳn. Mỗi tội chẳng có thực quyền. Ta lại dính bẫy lần hai."

ACTION:
- Mandatory: CHAR_001 stands on rock with hands on hips; CHAR_002 celebrates below.

EXPRESSION:
- Pride

SFX:
ID: SFX_019
TYPE: Crowd cheers
TRIGGER: EVT_SC11_SH01_CROWD_CHEERS
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC12

TITLE: Danh hiệu được công nhận
LOCATION: LOC_009
CHARACTERS: CHAR_001, CHAR_006, CHAR_007
COSTUME: WK05 hero armor; court robes
WEATHER: Clear
MOOD: Comic satisfaction

AMBIENCE:
- Court hush

BGM:
STYLE: Ceremonial flute
INTENSITY: LOW

### SHOT: SC12_SH01

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_006, CHAR_007
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L030
SPEAKER: CHAR_001
TEXT: "Sau đó họ giao một con khỉ trông vườn đào tiên. Ai duyệt phương án này vậy?"

ACTION:
- Mandatory: CHAR_006 gestures in acknowledgement; CHAR_001 bows with exaggerated satisfaction.

EXPRESSION:
- Smug joy

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC13

TITLE: Vườn đào tiên
LOCATION: LOC_011
CHARACTERS: CHAR_001, CHAR_008
COSTUME: WK05 hero armor; pastel celestial robes
WEATHER: Clear
MOOD: Playful to insulted

AMBIENCE:
- Garden birds
- breeze

BGM:
STYLE: Pizzicato folk strings
INTENSITY: LOW

### SHOT: SC13_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

DIALOGUE:
LINE_ID: L031
SPEAKER: CHAR_008
TEXT: "Hội Bàn Đào sắp mở. Nhưng trong danh sách khách mời không có Đại Thánh."

ACTION:
- Mandatory: CHAR_001 enters orchard and looks from one peach tree to another.

EXPRESSION:
- Mischievous grin

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC13_SH02

CAMERA: OBJECT_INSERT
SUBJECT: CHAR_001, PROP_007
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L032
SPEAKER: CHAR_001
TEXT: "Đào thì bắt ta trông. Tiệc thì không cho ta dự. Được, ta tự tới."

ACTION:
- Mandatory: CHAR_001 picks PROP_007 with right hand and bites; fruit remains visibly bitten.

EXPRESSION:
- Bliss

SFX:
ID: SFX_020
TYPE: Fruit bite
TRIGGER: EVT_SC13_SH02_FRUIT_BITE
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC13_SH03

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_008, PROP_012
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L033
SPEAKER: CHAR_001
TEXT: "Khách chính chưa tới, khách không mời đã uống say. Bữa tiệc này ta đến hơi sớm, nhưng về thì chắc hơi khó."

ACTION:
- Mandatory: CHAR_008 arrives carrying PROP_012; silent gestures indicate banquet; CHAR_001 points to himself and receives a negative head shake.

EXPRESSION:
- Disappointment

SFX:
ID: SFX_021
TYPE: Basket creak
TRIGGER: EVT_SC13_SH03_BASKET_CREAK
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC13_SH04

CAMERA: CLOSE_UP
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L034
SPEAKER: CHAR_001
TEXT: "Ta còn đi lạc vào cung Đâu Suất, ăn hết mấy hồ lô tiên đan. Tỉnh rượu, trong đầu chỉ còn một chữ: chạy!"

ACTION:
- Mandatory: CHAR_001 lowers bitten peach and stares toward palace.

EXPRESSION:
- Hurt pride

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC14

TITLE: Hội Bàn Đào
LOCATION: LOC_012
CHARACTERS: CHAR_001
COSTUME: WK05 hero armor
WEATHER: NONE
MOOD: Mischief

AMBIENCE:
- Empty banquet room
- distant court

BGM:
STYLE: Comic plucked strings
INTENSITY: LOW

### SHOT: SC14_SH01

CAMERA: MEDIUM_SHOT
SUBJECT: CHAR_001, PROP_008
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L035
SPEAKER: CHAR_001
TEXT: "Lần này thiên binh kéo xuống thật. Bầy khỉ phải bỏ chạy vì ta. Lúc ấy ta mới thấy mình đã đi quá xa."

ACTION:
- Mandatory: CHAR_001 takes PROP_008 from table with right hand, sips and returns empty cup to table.

EXPRESSION:
- Reckless satisfaction

SFX:
ID: SFX_022
TYPE: Ceramic cup clink
TRIGGER: EVT_SC14_SH01_CERAMIC_CUP_CLINK
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC15

TITLE: Tiên đan
LOCATION: LOC_013
CHARACTERS: CHAR_001
COSTUME: WK05 hero armor
WEATHER: NONE
MOOD: Comic to worried

AMBIENCE:
- Quiet alchemy hall

BGM:
STYLE: Mischievous low flute
INTENSITY: LOW

### SHOT: SC15_SH01

CAMERA: OBJECT_INSERT
SUBJECT: CHAR_001, PROP_009, PROP_015
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L036
SPEAKER: CHAR_001
TEXT: "Nhị Lang Thần chặn đường. Ta biến hóa, hắn cũng biến hóa. Lần đầu gặp người khắc chế được mình."

ACTION:
- Mandatory: CHAR_001 takes PROP_009 from shelf with left hand, opens it, pours magical PROP_015 into right palm and eats; sets empty vessel back on shelf.

EXPRESSION:
- Giddy surprise

SFX:
ID: SFX_023
TYPE: Gourd rattle
TRIGGER: EVT_SC15_SH01_GOURD_RATTLE
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Subtle magical sparkle
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC15_SH02

CAMERA: MEDIUM_SHOT
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L037
SPEAKER: CHAR_001
TEXT: "Đang so tài thì vòng kim cang của Lão Quân từ trên cao bay xuống. Ta ngã, thiên binh ùa vào bắt."

ACTION:
- Mandatory: CHAR_001 looks around at the empty vessel and exits hall with worried expression.

EXPRESSION:
- Alarm

SFX:
ID: SFX_024
TYPE: Footsteps
TRIGGER: EVT_SC15_SH02_FOOTSTEPS
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC16

TITLE: Thiên đình nổi giận
LOCATION: LOC_002
CHARACTERS: CHAR_001, CHAR_010
COSTUME: Gold-red armor; celestial ensemble armor
WEATHER: Clear
MOOD: Tension

AMBIENCE:
- Mountain wind
- crowd movement

BGM:
STYLE: Dramatic low drums
INTENSITY: LOW

### SHOT: SC16_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, CHAR_010
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L038
SPEAKER: CHAR_001
TEXT: "Đao kiếm không giết nổi ta. Lão Quân chuyển sang nhốt ta trong lò Bát Quái suốt bốn mươi chín ngày."

ACTION:
- Mandatory: Clouds gather above mountain; celestial figures surround CHAR_001; dissolve to his captive silhouette without depicting combat mechanics.

EXPRESSION:
- Defiance to surprise

SFX:
ID: SFX_025
TYPE: Distant thunder
TRIGGER: EVT_SC16_SH01_DISTANT_THUNDER
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Cloud silhouettes
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC17

TITLE: Bốn mươi chín ngày
LOCATION: LOC_013
CHARACTERS: CHAR_001, CHAR_009
COSTUME: Gold-red armor
WEATHER: NONE
MOOD: Supernatural triumph

AMBIENCE:
- Furnace resonance

BGM:
STYLE: Rising orchestral motif
INTENSITY: LOW

### SHOT: SC17_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, CHAR_009, PROP_010
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L039
SPEAKER: CHAR_001
TEXT: "Ta né được lửa, không né được khói. Mắt đỏ rát. Thế mà lại luyện ra hỏa nhãn kim tinh."

ACTION:
- Mandatory: A stylized time passage precedes PROP_010 opening magically; CHAR_001 emerges unharmed in glowing light; CHAR_009 reacts.

EXPRESSION:
- Triumphant

SFX:
ID: SFX_026
TYPE: Magical furnace resonance
TRIGGER: EVT_SC17_SH01_MAGICAL_FURNACE_RESONANCE
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Amber glow and eye shimmer
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC18

TITLE: Không còn biết sợ
LOCATION: LOC_009
CHARACTERS: CHAR_001, CHAR_006, CHAR_010
COSTUME: Gold-red armor
WEATHER: Clear
MOOD: Overconfidence

AMBIENCE:
- Court commotion

BGM:
STYLE: Dramatic orchestral build
INTENSITY: LOW

### SHOT: SC18_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, CHAR_006, CHAR_010
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L040
SPEAKER: CHAR_001
TEXT: "Nắp vừa mở, ta lao ra đá đổ lò. Sống sót tới mức ấy thì ai mà chẳng tưởng mình vô địch?"

ACTION:
- Mandatory: Celestial court reacts to CHAR_001 standing proudly amid drifting clouds; show mythic chaos through startled reactions and displaced curtains, no combat choreography.

EXPRESSION:
- Arrogance

SFX:
ID: SFX_027
TYPE: Court commotion
TRIGGER: EVT_SC18_SH01_COURT_COMMOTION
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Cloud eddies
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC18_SH02

CAMERA: CLOSE_UP
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L041
SPEAKER: CHAR_001
TEXT: "Ta đánh tới gần điện Linh Tiêu, đòi cả ngai Ngọc Hoàng. Rồi đột nhiên, cả trận chiến im bặt."

ACTION:
- Mandatory: CHAR_001 turns toward warm light beyond frame.

EXPRESSION:
- Curiosity

SFX: NONE

VFX: Soft golden light
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC19

TITLE: Cuộc cá cược
LOCATION: LOC_014
CHARACTERS: CHAR_001, CHAR_011
COSTUME: Gold-red armor; sacred ochre robe
WEATHER: NONE
MOOD: Awe and irony

AMBIENCE:
- Soft cosmic wind

BGM:
STYLE: Sparse contemplative strings
INTENSITY: LOW

### SHOT: SC19_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, CHAR_011
CAMERA_MOTION: STATIC_ANCHORED

DIALOGUE:
LINE_ID: L042
SPEAKER: CHAR_011
TEXT: "Nếu ngươi nhảy ra khỏi lòng bàn tay ta, Ngọc Hoàng sẽ nhường ngôi. Nếu thua, hãy trở về tu luyện."

ACTION:
- Mandatory: CHAR_011 sits serenely and opens palm; CHAR_001 stands on palm in magical scale composition.

EXPRESSION:
- Confidence

SFX: NONE

VFX: Golden clouds
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC19_SH02

CAMERA: MEDIUM_SHOT
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L043
SPEAKER: CHAR_001
TEXT: "Một bàn tay? Ta lộn một cái đi mười vạn tám nghìn dặm. Kèo này thơm quá còn gì!"

ACTION:
- Mandatory: CHAR_001 laughs and gestures at the apparent edge of palm.

EXPRESSION:
- Mocking confidence

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC19_SH03

CAMERA: WIDE_ACTION
SUBJECT: CHAR_001, PROP_013
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L044
SPEAKER: CHAR_001
TEXT: "Ta lao qua hết tầng mây này đến tầng mây khác. Tận cuối chân trời, có năm cột lớn."

ACTION:
- Mandatory: PROP_013 manifests beneath CHAR_001; he travels through stylized clouds and approaches five pillar-like forms.

EXPRESSION:
- Excitement

SFX:
ID: SFX_028
TYPE: Magical cloud rush
TRIGGER: EVT_SC19_SH03_MAGICAL_CLOUD_RUSH
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Cloud trail
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC19_SH04

CAMERA: MEDIUM_SHOT
SUBJECT: CHAR_001, PROP_013
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L045
SPEAKER: CHAR_001
TEXT: "Ta viết lên cột giữa: Tề Thiên Đại Thánh đã tới đây. Có bằng chứng rồi, về nhận ngai thôi!"

ACTION:
- Mandatory: CHAR_001 traces a magical mark on one pillar with right index finger; returns on PROP_013.

EXPRESSION:
- Smug satisfaction

SFX:
ID: SFX_029
TYPE: Magical marking chime
TRIGGER: EVT_SC19_SH04_MAGICAL_MARKING_CHIME
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Glowing mark
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC19_SH05

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, CHAR_011
CAMERA_MOTION: STATIC_ANCHORED

DIALOGUE:
LINE_ID: L046
SPEAKER: CHAR_011
TEXT: "Ngươi xem kỹ ngón tay ta đi."

ACTION:
- Mandatory: CHAR_011 raises open hand; camera reveals the same mark on one finger, matching previous shot.

EXPRESSION:
- Shock

SFX: NONE

VFX: Scale reveal
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC19_SH06

CAMERA: CLOSE_UP
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L047
SPEAKER: CHAR_001
TEXT: "Ủa... khoan. Nét chữ này... là của ta mà?"

ACTION:
- Mandatory: CHAR_001 looks at mark and slowly lowers shoulders.

EXPRESSION:
- Disbelief to humility

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC20

TITLE: Năm trăm năm
LOCATION: LOC_001
CHARACTERS: CHAR_001
COSTUME: WK05 hero armor in SH01; weathered armor WK06 from SH02
WEATHER: Clear
MOOD: Regret

AMBIENCE:
- Mountain wind
- seasonal birds

BGM:
STYLE: Melancholic flute
INTENSITY: LOW

### SHOT: SC20_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, PROP_011
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L048
SPEAKER: CHAR_001
TEXT: "Năm cái cột là năm ngón tay. Ta bay xa đến thế mà vẫn chưa ra khỏi lòng bàn tay ông."

ACTION:
- Mandatory: Magical dissolve reveals CHAR_001 already beneath manifested PROP_011; seasonal changes pass around stationary mountain.

EXPRESSION:
- Loneliness

SFX:
ID: SFX_030
TYPE: Seasonal wind
TRIGGER: EVT_SC20_SH01_SEASONAL_WIND
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Seasonal time passage
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC20_SH02

CAMERA: MEDIUM_SHOT
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L049
SPEAKER: CHAR_001
TEXT: "Ta định nhảy lại. Muộn rồi. Như Lai lật tay, núi Ngũ Hành đè xuống."

ACTION:
- Mandatory: CHAR_001 looks at distant clouds from the opening.

EXPRESSION:
- Longing

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC20_SH03

CAMERA: CLOSE_UP
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L050
SPEAKER: CHAR_001
TEXT: "Pháp thiếp trấn trên đỉnh. Mùa này qua mùa khác, ta vẫn nằm nguyên một chỗ."

ACTION:
- Mandatory: CHAR_001 watches a falling leaf and blinks slowly.

EXPRESSION:
- Reflection

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC20_SH04

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, PROP_011
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L051
SPEAKER: CHAR_001
TEXT: "Ta đi tìm sự bất tử để không phải chết. Ai ngờ lại dùng nó để chịu phạt suốt năm trăm năm. Kèo này lỗ hơi sâu."

ACTION:
- Mandatory: Camera holds on small figure beneath vast mountain; CHAR_001 lowers gaze.

EXPRESSION:
- Regret

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: CUT

## SCENE: SC21

TITLE: Một hành trình khác
LOCATION: LOC_001
CHARACTERS: CHAR_001, CHAR_012
COSTUME: Weathered gold-red armor; monk red-ochre robe
WEATHER: Clear
MOOD: Hope

AMBIENCE:
- Dawn birds
- gentle wind

BGM:
STYLE: Hopeful reprise
INTENSITY: LOW

### SHOT: SC21_SH01

CAMERA: WIDE_ESTABLISHING
SUBJECT: CHAR_001, CHAR_012
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L052
SPEAKER: CHAR_001
TEXT: "Rồi một ngày, tiếng chân vang lên. Một nhà sư đi tới. Cuối cùng cũng có người cứu ta."

ACTION:
- Mandatory: CHAR_012 approaches mountain opening and kneels near CHAR_001.

EXPRESSION:
- Hope

SFX:
ID: SFX_031
TYPE: Footsteps on soil
TRIGGER: EVT_SC21_SH01_FOOTSTEPS_ON_SOIL
DURATION: ACTION_DURATION
INTENSITY: LOW

VFX: Warm dawn light
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC21_SH02

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_012
CAMERA_MOTION: STATIC_ANCHORED

DIALOGUE:
LINE_ID: L053
SPEAKER: CHAR_001
TEXT: "Sư phụ! Cứu ta! Ta xin theo người đi Tây Thiên!"

ACTION:
- Mandatory: CHAR_001 smiles toward CHAR_012; monk listens silently. Future companions are not visually introduced in this shot.

EXPRESSION:
- Amused anticipation

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.

### SHOT: SC21_SH03

CAMERA: CLOSE_UP
SUBJECT: CHAR_001
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L054
SPEAKER: CHAR_001
TEXT: "Ta tưởng từ đây được tự do. Ai ngờ vừa hết án dưới núi, đã sắp có một cái vòng trên đầu. Còn chuyện đó... để tập sau ta kể."

ACTION:
- Mandatory: CHAR_001 looks toward camera with a small knowing smile; fade to black.

EXPRESSION:
- Humble confidence

SFX: NONE

VFX: NONE
CONSTRAINT:
- Preserve character identity, scene-local lighting, and the stated object contact and resulting state; voice-over is retrospective and must not trigger lip sync on flashback actors.
TRANSITION: FADE_TO_BLACK
TRANSITION_DURATION: 1.0s

## END_CARD

DURATION: 3.0s
BACKGROUND: Black
TITLE: HÀNH TRÌNH THỈNH KINH BẮT ĐẦU
SUBTITLE: NONE
DISCLAIMER: Chuyển thể sáng tạo từ Tây Du Ký; lời kể hư cấu, không phải trích dẫn nguyên tác.
AUDIO: BGM_FADE_OUT
NARRATION: NONE

## QA

EXPECTED_SCENES: 21
EXPECTED_SCRIPT_SHOTS: 54
EXPECTED_SPOKEN_LINES: 54
EXPECTED_NARRATION_LINES: 49
EXPECTED_DIALOGUE_LINES: 5
EXPECTED_EXPLICIT_SFX: 31
EXPECTED_EXTERNAL_NARRATION: 0
SCRIPT_INTEGRITY: REQUIRED
SEMANTIC_ACTION_COVERAGE: 100_PERCENT_MANDATORY
HISTORICAL_MAP_VERIFICATION: NOT_APPLICABLE
CHARACTER_IDENTITY_CONSISTENCY: REQUIRED
EXPECTED_CHARACTERS: 14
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
PROP_STATE_VALIDATION: REQUIRED
SCENE_LOCAL_WEATHER: REQUIRED
SCENE_LOCAL_AUDIO: REQUIRED
VIETNAMESE_LANGUAGE_VALIDATION: REQUIRED
SUBTITLE_SYNCHRONIZATION: REQUIRED
NARRATION_COMPLETENESS: REQUIRED
MAX_SPEECH_ONSET_ERROR: 100ms
SFX_EVENT_SYNCHRONIZATION: REQUIRED
PLACEHOLDER_GEOMETRY: FORBIDDEN
UNAUTHORIZED_STORY_CHANGES: FORBIDDEN
MANDATORY_UNSUPPORTED_ACTION: BLOCK_DRAFT
MIN_TECHNICAL_QA_SCORE: 8/10
TARGET_VISUAL_QUALITY: 90/100
CREATIVE_REVIEW: HUMAN_REQUIRED
MASTER_APPROVAL: HUMAN_REQUIRED

## OUTPUT

FORMAT: MP4
VIDEO_CODEC: H264
PIXEL_FORMAT: yuv420p
RESOLUTION: 1920x1080
FPS: 24
AUDIO_CODEC: AAC
AUDIO_SAMPLE_RATE: 48000
ASPECT_RATIO: 16:9
PROJECT_FOLDER: WUKONG_EP001

DELIVERABLES:
- source_script.studio.md
- script_snapshot.json
- canonical_scene_graph.json
- unified_timeline.json
- storyboard.json
- narration.wav
- dialogue.wav
- sfx.wav
- ambience.wav
- bgm.wav
- mix.wav
- subtitles.srt
- subtitles.ass
- draft.mp4
- contact_sheet.png
- action_coverage_report.json
- audio_verification_report.json
- sfx_sync_report.json
- qa_report.json
- production_manifest.json
- historical_map_verification.json (when applicable)
- ATTRIBUTION.md (when applicable)
- youtube_attribution.txt (when applicable)

DRIVE_ROOT: AI_CLIP_STUDIO
DRIVE_FOLDERS:
- 01_SCRIPT
- 02_STORYBOARD
- 03_AUDIO
- 04_DRAFT
- 05_QA_REPORTS
- 06_MASTER

AUTO_RENDER_FULL: FALSE
EXPORT_MASTER: FALSE
AUTO_PUBLISH: FALSE
GITHUB_PUSH: FALSE

# END STUDIO SCRIPT V1
