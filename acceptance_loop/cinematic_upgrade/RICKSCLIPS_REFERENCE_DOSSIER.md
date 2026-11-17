# RicksClips Reference Dossier — Browser Observation 2026-11-13

Source: browser watch of @RicksClips3000 (173k subscribers, 150 videos),
2026-11-13 00:40–00:47 +07. Two most-viewed original story Shorts watched
in full. No sign-in, no downloads, no likes/subscriptions/comments.

IMPORTANT SAMPLE NOTE: the channel shows ONLY a Shorts tab — all 150
videos are vertical 9:16 Shorts of ~1 minute. No long-form videos were
found even with a long-video filter. Mai's target is 16:9 YouTube; the
reference is used for character/scene/camera PRINCIPLES, not format.

## Videos watched

1. "The Ancient Jar That Warned an Empire"
   https://www.youtube.com/watch?v=VS1Z_Q-Klt8 — 33M views, 1:04.
   Inventor, bronze balls in 8 dragon mouths around a jar, earthquake
   warning; court laughs, palace collapses the next morning.
2. "Why Perfect Railroads Don't Work"
   https://www.youtube.com/watch?v=7xS87iActkU — 28M views, 1:05.
   Young engineer leaves finger-width rail gaps; rival lays perfect
   flush rails; summer heat buckles the perfect track.

## Observed reference traits (per category)

### Character design
- Big round WHITE head, thick black outline; head : body ~1:3–1:4
  (head roughly 1/4–1/5 of total height, VARIES by character/pose:
  the boss with very long stick legs reads ~1/5; the young engineer
  reads a much bigger head). Head nearly equals the upper body.
- Eyes: 2 small black dots, or closed curves/slants. Mouth: small
  horizontal line or small open oval.
- EYEBROWS carry most expression: short thick black strokes (angled
  down = angry, curved up = happy).
- Arms/legs: thin black sticks, NO fingers, NO detailed shoes;
  hands are stick ends (or bent at the hip); feet are small black
  ovals.
- Costume: 1–2 flat colors + ONE role-identifying accessory (hat,
  helmet, robe color, tie, cane, watch chain). Flat fills, no shading
  on characters.
- Props/hero objects are sometimes rendered 3D/textured (the jar,
  dragon heads) against flat characters.

### Locomotion
- NO full walk cycle observed in either video. Characters mostly
  hold poses, shift between poses, or slide across frame. Movement
  is suggested by pose, dialogue and cuts, not by stepping feet.
  No clear heel-toe contact, knee bend per step, arm swing, or bob.
- Perceived speed comes from cutting, not from stepping speed.

### Camera
- Hard cuts between STATIC shots; no visible pan/tilt/dolly inside
  a shot. One dissolve in video 1 (~0:44–0:46).
- Mostly medium + full shots (whole body visible), face close-ups
  for expression, object inserts for technical explanation
  (rail gap + paper, no character).
- ~10–12 shots per 64s → ~5–6s average shot length.

### Environments
- Flat 2D characters on DETAILED, almost photographic 3D
  backgrounds. Three depth layers: blurred foreground (e.g. red
  pillar), characters in midground, distant city/towers/clouds/
  moon/sun in background.
- Strong time-of-day palettes: night deep blue + white moon + orange
  torches; day bright blue; sunset pink–orange–purple with a large sun.
- Light/shadow/reflection live in the 3D background; characters are
  nearly flat with only a soft flat shadow under the feet; light on
  faces does not strictly match background light direction.

### Editing / pacing
- Fast 3-act structure in ~65s (setup – conflict – climax/explanation).
  Hard cuts dominant, no chapter cards.

### Text / audio
- SINGLE male narrator (American English), dramatic, throughout;
  guard dialogue read by the same voice in a mocking tone — no
  separated character voices.
- On-screen text: word-by-word "karaoke" subtitles, bold white with
  thick black outline, centered lower frame, 1–2 words at a time.
- Music very light (background only); SFX sparse, mostly implied by
  narration rather than prominent sounds.

## Comparison against AI Clip Studio (honest gaps + deliberate differences)

DELIBERATE DIFFERENCES (Mai's locked rules override the reference):
- Format 16:9 (Mai) vs 9:16 Shorts (reference).
- First-person per-character voices (Mai's prerequisite rule) vs the
  reference's single external narrator. The reference's narrator
  approach is FORBIDDEN by Mai's rule — no change.
- Head ratio locked 0.34 + v8 character design APPROVED by Mai
  2026-11-11 ("stop iterating characters"). The reference head reads
  smaller (~0.20–0.25) and VARIES by character. Do NOT change the
  locked ratio unilaterally — surface as a decision for Mai.

GAPS / QUESTIONS FOR MAI'S VERDICT (do not change unilaterally):
1. Eyebrows: the reference's primary expression carrier; our approved
   design has oval eyes and NO eyebrows. The static reference image
   (media_library/image.png) and the live videos disagree here.
2. Fingers: reference has NONE (stick hands); ours has 3 splayed
   fingers. Grip readability in the reference comes from contact +
   pose, not finger articulation. (Relevant to sprint P1: measure
   contact/stability/orientation; finger positions only where the
   rig has fingers.)
3. Subtitles: reference = word-by-word karaoke; ours = short phrases
   at one 64px size (Mai's QA rule). Do not change without her call.
4. Shot length: reference ~5–6s; ours ~4–4.4s average. Close; the
   planner's 2–5s guideline skews slightly short.

CODE ITERATION LEVERS (within the sprint's "finish what's built"):
5. Environment depth: blurred foreground layer + richer background
   detail + stronger day/night palette shifts (the biggest visual
   gap vs the reference's 3D backgrounds).
6. Walk readability: the reference avoids walk cycles entirely; our
   locomotion engine exceeds the reference in capability — iteration
   must target READABILITY (knee-bend side, arm-leg phase, foot
   planting), not more cycle complexity.
7. Role accessories: 1–2 flat colors + one identifying accessory per
   character (already the costume system's direction; verify on the
   two episode renders).

## Limits of this observation
- Two ~1-minute Shorts, not long-form; some motion (e.g. the run at
  video 1 ~0:40–0:44) could only be inferred from narration + cuts,
  not separated into individual step frames.
- Head-ratio figures are visual estimates from the watched frames,
  not measurements. A frame-measurement pass on reference stills
  would be needed for precise numbers (not done — no downloads).
