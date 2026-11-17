# MEME AND CRAWL POLICY (standing pipeline standard)

**Ordered by Mai, 2026-11-17 14:42. Effective immediately. This is a
standing standard, not a per-script setting.**

Machine-readable form: `ai_clip_studio/meme_crawl_policy.py`
(`POLICY` dict + enforcement helpers). Producers and validators MUST
enforce that module. Where this doc and the code disagree, the code
is the enforcement and this doc must be corrected.

## The policy (verbatim values)

| Key | Value |
|---|---|
| MEME_MODE | CONTEXT_AWARE |
| MEME_DENSITY | LOW |
| CRAWL_MODE | SELECTIVE |
| STORY_PRIORITY | HIGHEST |

**MEME_ALLOWED** (beat kinds where a meme may improve the scene):
situational irony, unexpected failure, awkward reaction,
overconfidence, Gen Z punchline, visual comparison.

**MEME_FORBIDDEN** (contexts that VETO insertion): emotional climax,
major plot twist, serious character development, important combat
sequences. Also forbidden as selection failures: random trending
memes, repeated meme templates, unrelated reaction images.

**CRAWL_ALLOWED**: real-world locations, historical references,
cultural references, relevant visual comparisons, contextually
appropriate memes, character costume references, environment
references.

**CRAWL_REQUIREMENTS**: exact semantic relevance, verified image
identity, commercial usage rights, high image quality, no watermark,
no misleading context.

**MEME_SELECTION**: select only when it improves the scene; never
insert memes to meet a quota; prefer original character reactions;
avoid interrupting narration; skip when no suitable asset exists.

**POPUP_DURATION**: 0.5–1.5s for meme reaction inserts (narrowed
2026-11-17 15:46, standing criteria; was 0.5–2.5s). Crawl photo
cards use the separate complexity-aware dwell below — see the
RESOLVED section.

**POPUP_PLACEMENT**: CONTEXT_AWARE. POPUP_COVER_CHARACTER_FACE:
FALSE. POPUP_COVER_SUBTITLES: FALSE.

**FALLBACK** (in order, when no insert is suitable): original
character reaction → facial expression → camera punch-in → comedic
pause → appropriate SFX → no insert.

**FINAL RULE: Story first. Comedy second. Technology third.**

## MEME_MODE vs MEME_POLICY (two knobs, never confused)

| Knob | Script key | Values | Gates |
|---|---|---|---|
| Mode | `MEME_MODE` | `CONTEXT_AWARE` (default), `NONE` | AUTOMATIC insertion: may the pipeline invent placements? |
| Policy | `MEME_POLICY` | `CONTEXTUAL` (default), `NONE`, `ALWAYS` | VALIDATION of whatever decisions exist |

`MEME_MODE: NONE` means the beat-selection producers invent
nothing; script-marked `OPTIONAL_MEME` slots may still appear,
and they pass the full policy validation (window, veto,
relevance, no-repeat, density cap). `MEME_POLICY: NONE` is the
stronger prohibition: it refuses every decision, marked or not.
The effective mode is recorded in the package (`v1_meta.meme_mode`)
and in `meme_overlays.json`. The gate helper is
`meme_crawl_policy.automatic_memes_allowed` (absent mode = the
standing default; unrecognised values fail closed).

## RESOLVED: two window rules, never confused (Mai 2026-11-17 14:52; superseded values 15:46)

POPUP_DURATION applies to **MEME inserts ONLY**: 0.5–1.5s
(narrowed 2026-11-17 15:46 from 0.5–2.5s, standing criteria;
only when truly adding comedic value, never quota-fill). Crawl
photo cards use the complexity-aware dwell rule: 2–4s depending
on image complexity, synced to the spoken line, never past the
shot end (standing criteria 2026-11-17 15:46, SUPERSEDING the
CYCLE_05 rest-of-line 5.0s-floor/8.0s-cap rule). The two rules
are encoded separately with distinct names in distinct modules:

| Rule | Constants | Module | Values |
|---|---|---|---|
| Meme overlay window | `MEME_WINDOW_MIN_S` / `MEME_WINDOW_MAX_S` | `meme_crawl_policy.py` | 0.5s – 1.5s |
| Crawl card dwell | `CRAWL_DWELL_MIN_S` / `CRAWL_DWELL_MAX_S` | `reference_popups.py` | 2.0s – 4.0s by image complexity |

(`POPUP_MIN_S` / `POPUP_MAX_S` remain as backward-compatible aliases
for the crawl dwell constants.) No code may use one rule's constants
for the other's inserts. Complexity is measured from the fetched
image (`reference_popups.image_complexity`: mean grayscale
gradient on a thumbnail; flat ≈ 0, typical photos ≈ 0.5, busy ≈ 1);
an unmeasurable image earns the middle of the range (3.0s). A
script-explicit per-card `POPUP_DURATION` still overrides the
dwell for that card only (CYCLE_11).

## Implementation mapping

### Modes, density, selectivity

- `MEME_MODE CONTEXT_AWARE` == the format's `MEME_POLICY CONTEXTUAL`
  (the parser value). `MEME_POLICY NONE` still disables everything
  (an explicit prohibition is stricter than the policy, so it
  stands). `MEME_POLICY ALWAYS` is honored as CONTEXTUAL: every
  guard still applies; nothing in this pipeline inserts blindly.
- `MEME_DENSITY LOW` is enforced by SELECTIVITY, not by a number:
  the density cap (`MEME_MAX_PER_MINUTE`, default 2) is a MAXIMUM,
  never a quota target. The beat-selection pass must be selective;
  a job that earns zero memes carries zero. Typical jobs carry far
  fewer than the cap.
- `CRAWL_MODE SELECTIVE`: the deterministic decision pass creates
  decisions ONLY for registry locations the speaker names in a
  spoken line, and every decision must survive the crawl gates
  below. Selectivity is structural, not a quota.
- `STORY_PRIORITY HIGHEST`: the fallback chain (below) prefers
  story-native reactions over any insert, and every veto in this
  policy exists to protect the story.

### Meme selection (producer + validator)

- Beat classification: the producer classifies each candidate beat
  into one of the six allowed kinds (`allowed_beat_kind`). A beat
  that is none of the six earns no meme.
- Forbidden contexts VETO (`forbidden_contexts_for`, enforced in
  validation from the shot's mood/cues/text/reveal flag): emotional
  climax, major plot twist, serious character development,
  important combat. The planner's structural reveal flag vetoes as
  a plot twist. Narration text is scanned ONLY for explicit
  twist/climax phrases — a punchline joking about a battle does
  not make the scene an important combat sequence.
- No repeated templates: the validator tracks used `meme_id`
  values within a job; a repeat drops (`repeat_template`).
- No unrelated reaction images: the validator's relevance backstop
  (`meme_text_relevant`) requires a labeled decision to share a
  content token with the shot's spoken text, unless the producer
  attested an allowed beat kind (situational relevance the text
  gate cannot see). The producer's beat classification is the
  primary relevance evidence; the text gate catches only the
  wholly-unrelated image.
- Narration: the audio path's dialogue-overlap guard
  (`resolve_meme`) still applies to audio memes; visual overlays
  never cover subtitles (placement rule below).
- The audio serious-scene guard (`is_serious_scene`) remains in
  force alongside this policy's forbidden-context veto. A meme
  must satisfy BOTH.

### Crawl requirements (gating)

- Exact semantic relevance: the existing relevance gate stands
  (≥2 shared content tokens, diacritic-aware; see
  `reference_crawl.title_is_relevant`), plus photo-over-map
  ranking. The gate always uses the PRIMARY query + trigger,
  never a variant's generic suffixes.
- Commercial usage rights: the license allowlist
  (`license_allows_commercial`) permits CC0, public-domain marks,
  CC BY and CC BY-SA (any version, Commons long names and
  Openverse short codes). It REJECTS: NonCommercial (NC),
  NoDerivatives (ND — a card crops/rescales), GFDL (copyleave
  terms a card cannot satisfy), "copyrighted", "unknown", and
  empty values. An unrecognised license is rejected: rights must
  be affirmatively commercial, never assumed. The check applies
  to candidates AND cached records (a cached NC/unknown record is
  purged and re-fetched, never grandfathered in). Openverse
  searches already filter `license_type=commercial`; Commons
  searches do not, so the allowlist is the enforcement there.
- High image quality: the quality floor is 800×400 px
  (`CRAWL_MIN_WIDTH_PX` / `CRAWL_MIN_HEIGHT_PX`), enforced on
  candidate metadata AND the downloaded file.
- HONEST LIMITS (human review, not automatable here):
  - **Verified image identity**: the pipeline records provider,
    title, page URL, license, author and sha256 for every asset,
    and the relevance gate checks the title — but confirming a
    photo truly depicts the named place needs a human (or a
    vision model). The manifest exists so a human CAN review
    rights and identity before publish. The pipeline never claims
    identity verification it cannot do.
  - **No watermark**: watermark detection needs image inspection;
    not implemented. Watermarked candidates are a human-review
    item via the manifest.
  - **No misleading context**: partly addressed (relevance gate +
    photo-over-map ranking + no substitution), fully a human
    judgment. The "never substitute, drop honestly" rule is the
    automatable part, and it stands.

### Placement

- `card_rect` (shared by crawl cards and meme overlays) chooses
  among four candidates (upper/lower anchor × left/right side),
  fewest covered heads wins, ties prefer the upper
  opposite-speaker side. The card never leaves the upper 62% of
  the frame, so it never covers the subtitle band — the rule
  holds even if subtitle burn-in is ever re-enabled.
- HONEST LIMIT: face avoidance is best-effort at render time.
  When every candidate rect covers a head (a crowded shot), the
  fewest-hits rect still wins. Guaranteed avoidance would need
  head positions at validation time, which the validator does
  not have. The producer mitigates this with the one-overlay-per-
  shot rule and the density cap; a crowded shot should fall back
  the chain (below) instead of forcing an insert.

### Fallback chain

When no insert is suitable, fall back IN ORDER:

1. Original character reaction (the character reacts in acting)
2. Facial expression (expression change carries the beat)
3. Camera punch-in — **as a CUT to a tighter framing, NEVER an
   in-shot zoom** (the fixed-camera-by-cut rule stands; the
   producer requests a shot split, never a zoom)
4. Comedic pause (a beat of held timing)
5. Appropriate SFX
6. No insert (the scene plays clean)

`meme_crawl_policy.fallback_chain()` / `next_fallback()` encode
the order. The beat-selection producer implements the chain;
steps 1–2 are acting/expression decisions the producer requests
through the normal shot systems, step 3 is a planner contract.

### Overlay loading safety

The memekoo catalog holds a 13668×8184 template (~447MB as RGBA).
`load_overlay_frames` downscales any frame above 4M pixels
(aspect preserved) before use — overlays render at most 480×300
on screen, so nothing visible is lost and the renderer cannot
OOM on a catalog image.

## What this policy does NOT change

- The crawl-card dwell rule (complexity-aware 2–4s) — confirmed
  separate from the meme window, see the resolution above.
- The crawl-only rule (no illustrated cards), the relevance gate,
  the no-substitution rule, the no-burned-subtitles default.
- The fixed-camera-by-cut rule (reinforced: punch-in is a cut).
- Voice casting, the emotion recipe, or any script content.
