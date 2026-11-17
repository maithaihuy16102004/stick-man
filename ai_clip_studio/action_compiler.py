"""Semantic action compiler (Visual Quality Recovery, Priority 1).

Converts every ACTION directive in a V1 scene package into executable
animation events -- or into an EXPLICIT unsupported entry. Nothing is
silently replaced by an idle animation: a sentence the engine cannot
execute appears in the ``unsupported`` list with a reason and a
category, never as a standing pose.

Input: a V1 scene package (the adapter's ``scene_package`` dict, with
``v1_scene`` blocks carrying SHOT ACTION lists) plus a ``timeline``
dict. Output: ``(events, unsupported)``.

Event dict (exact contract):
  action_id: stable id, e.g. "SC01_SH02_ACT01" (shot id + ordinal).
  actor_id: resolved character identity id (or None, only when the
    sentence names an undeclared group -- then the event is still
    emitted with actor_id None and a note, so coverage stays exact;
    the renderer must skip actor-less events, never invent an actor).
  action_type: verb from ACTION_TYPES (documented enum below).
  target_id: interaction target (character / prop / None).
  prop_id: manipulated prop id (or None).
  start_time / end_time: seconds, from the timeline (see _shot_spans).
  required_pose: {"primitive": PRIMITIVES key (or "face_only" for
    face-system events), "params": {...semantic params...},
    "completion": <completion-state description>}. Geometry (pixel
    targets, chair/desk positions) is NOT invented here: params carry
    semantic references (hand, prop, target, furniture kind) and the
    animation stage / staging assigns pixels -- the same rule the
    section-15 directives follow.
  contact_points: [{joint, target_kind, target_id, tolerance_px,
    (tolerance_deg for gaze)}] -- measurable contact requirements.
  animation_dependencies: [action_ids that must complete first].
  completion_state: {"state": POSE_HELD | PROP_GRASPED |
    PROP_TRANSFERRED | OBJECT_STATE_CHANGED | POSITION_REACHED |
    GAZE_HELD | EXPRESSION_HELD, "details": {...}}.
  Plus provenance: shot_id, scene_number, directive_text, expression
  (the shot's resolved base expression, or None), time_source
  ("timeline" | "estimated"), notes, semantic_action_type (the
  resolved SemanticAction type, or None when the sentence does not
  resolve), and the authorization contract from semantic_contracts:
  source_script_hash (the package's immutable snapshot hash, None
  when the package carries none -- never invented), source_scene_id,
  source_shot_id, source_directive_id (== action_id), action_origin
  (ActionOrigin: EXPLICIT_SCRIPT_ACTION for rule-matched directives,
  SAFE_SUPPORTING_ACTION for gait notes), inference_reason (the
  matched classification phrase), authorization_status
  (AuthorizationStatus.AUTHORIZED). Unsupported entries carry the
  same provenance with action_origin UNSUPPORTED_ACTION and
  authorization_status REJECTED (not authorized to render; an
  explicit unsupported entry, never a substitution). The conflict
  mechanism (detect_conflicts, run when the caller supplies
  inferred_cues) produces ConflictRecords across the parser / cues /
  compiled_events / shot_staging / renderer_events levels with
  resolve_conflict semantics; an unresolved MANDATORY conflict
  raises UnauthorizedStoryChange.

Unsupported dict: {action_id, reason, directive_text, category,
shot_id, scene_number}. Categories: ENVIRONMENT, CAMERA, MAP, AUDIO,
DIALOGUE, COSTUME_STATE, UNCLEAR, NO_ACTOR.

First-person pronoun resolution (documented rule): when the package
declares STORYTELLING_MODE == FIRST_PERSON_ROLEPLAY (read from
``v1_meta`` / ``v1_first_person`` / ``meta`` -- all three shapes are
accepted), first-person pronouns in ACTION text resolve to the
PRIMARY_CHARACTER id, actor-less imperative sentences default to the
primary character (Vietnamese subject elision), and the generic
subject "nhân vật" ("the character") also resolves to the primary
character. FIRST_PERSON_PRONOUNS is the full documented list. In any
other mode, actor-less sentences use carry-over (last actor in the
shot, else the scene's first visible character) and otherwise become
NO_ACTOR unsupported entries -- the compiler never guesses an actor.

No character, story or script/project id is hardcoded anywhere in
this module: actors, props and extras resolve from the package's own
data, and the verb vocabulary is generic Vietnamese/English.
"""
from __future__ import annotations

import math
import re

from .expression_library import interpret as interpret_expression
from .animation.primitives import COMBAT_CONTACT_U
from .prop_system import geometry_footprint
from .semantic_contracts import (
    ActionAuthority,
    ActionOrigin,
    AuthorizationStatus,
    ConflictRecord,
    SEMANTIC_ACTION_TYPES,
    SemanticAction,
    resolve_conflict,
)

__all__ = [
    "ACTION_TYPES",
    "ACTION_DURATIONS",
    "PRIMITIVE_MAP",
    "FIRST_PERSON_PRONOUNS",
    "MIN_EVENT_SEC",
    "UnauthorizedStoryChange",
    "check_cue_authorization",
    "detect_conflicts",
    "LEVEL_AUTHORITY",
    "SEMANTIC_TO_COMPILER_VERB",
    "FORBIDDEN_SEMANTIC_COMPILATIONS",
    "resolve_semantic_action",
    "resolve_semantic_actions",
    "compile_actions",
    "compile_shot_expressions",
    "compile_shot_character_expressions",
    "resolve_first_person",
    "resolve_sentence_roles",
]

# --- Verb enum -----------------------------------------------------------
# Every action_type the compiler can emit, with its primitive, default
# duration and completion-state kind. "face_only" is a pseudo-primitive
# executed by the expression system (expression_library.params_at),
# not by animation.primitives.
ACTION_TYPES = (
    "WALK", "RUN", "MARCH", "WALK_MUD", "STOP", "IDLE", "WAIT", "TURN",
    "SIT_DOWN", "STAND_UP", "SIT_AT_DESK", "STAND_FROM_CHAIR",
    "BEND_PICK", "KNEEL_PICK",
    "PICK_UP", "TAKE_OUT", "PUT_AWAY", "RELEASE", "OPEN_WALLET",
    "CLOSE_WALLET", "OPEN", "CLOSE", "INSERT_KEY",
    "HOLD", "HOLD_PEN", "WRITE", "SIGN", "HAND_OVER", "RECEIVE_PROP",
    "CARRY", "CROUCH", "BOARD",
    "HAMMER_STRIKE",
    "REACH", "POINT", "RAISE_HAND", "WAVE", "NOD", "SHRUG",
    "COVER_FACE", "LOOK_AT", "HEAD_TILT", "BREATHE", "REACT",
    "SHIELD",
    "PUNCH", "KICK", "SLASH", "THRUST", "THROW", "BLOCK",
    "DODGE", "CHARGE", "FIRE", "HIT_REACT",
    "CRACK", "ACTIVATE", "EMIT",
    "EXPRESSION_HOLD", "BROW_RAISE", "BLINK",
    # Action-system phase 2 (Round 27, Mai order 2026-11-16): full
    # fight / acrobatic / manipulation coverage. Every type has a
    # PRIMITIVE_MAP entry and a renderer dispatch branch -- no dead
    # verbs. EXCHANGE is deliberately NOT a type: an exchange
    # expands in the first pass into two strike events (see
    # _EXCHANGE_PHRASES), so no fabricated directive text is ever
    # emitted and no exchange primitive can silently idle.
    "JUMP", "SOMERSAULT", "ROLL", "CLIMB", "FLY", "RIDE",
    "STEP_BACK", "RETREAT", "TRIP", "FALL", "STAGGER", "LEAD",
    "HEADBUTT", "PUSH", "GRAB", "GRAPPLE", "GRAPPLED",
    "IMMOBILIZE", "FREEZE",
    "TRANSFORM", "VANISH", "APPEAR", "SHRINK_PROP",
    "EAT", "DRINK", "POUR", "SWEEP", "SLIDE", "TAP",
    "GENTLE_TOUCH", "TRACE", "GRIND", "STIR", "SPIN_PROP",
    "SCRATCH", "WIPE", "BRUSH_OFF",
    "BOW", "KNEEL", "FOLD_ARMS", "HANDS_ON_HIPS", "LAUGH", "CRY",
    "LIE_DOWN", "CHEER",
    "EXAMINE", "READ", "GESTURE", "FACE_SHIFT", "PRESENT", "COUNT",
    "SURROUND",
    "ADJUST", "BALANCE", "SWALLOW", "FLIP_HAND",
)

# action_type -> (primitive, default duration sec, completion state)
PRIMITIVE_MAP = {
    "WALK": ("walk_to", 1.6, "POSITION_REACHED"),
    "RUN": ("run_to", 1.2, "POSITION_REACHED"),
    "MARCH": ("walk_to", 1.6, "POSITION_REACHED"),
    "WALK_MUD": ("walk_mud", 2.4, "POSITION_REACHED"),
    "STOP": ("idle", 0.8, "POSE_HELD"),
    "IDLE": ("idle", 1.0, "POSE_HELD"),
    "WAIT": ("idle", 1.0, "POSE_HELD"),
    "TURN": ("turn_to", 0.35, "POSE_HELD"),
    "SIT_DOWN": ("sit_down", 0.8, "POSE_HELD"),
    "STAND_UP": ("stand_up", 0.8, "POSE_HELD"),
    "SIT_AT_DESK": ("sit_at_desk", 1.2, "POSE_HELD"),
    "STAND_FROM_CHAIR": ("stand_from_chair", 1.0, "POSE_HELD"),
    "BEND_PICK": ("bend_pick", 1.2, "PROP_GRASPED"),
    "KNEEL_PICK": ("kneel_pick", 1.2, "PROP_GRASPED"),
    "PICK_UP": ("pick_up", 1.0, "PROP_GRASPED"),
    "TAKE_OUT": ("pick_up", 1.0, "PROP_GRASPED"),
    "PUT_AWAY": ("put_away", 1.0, "OBJECT_STATE_CHANGED"),
    "RELEASE": ("put_away", 0.8, "OBJECT_STATE_CHANGED"),
    "OPEN_WALLET": ("open_wallet", 1.0, "OBJECT_STATE_CHANGED"),
    "CLOSE_WALLET": ("close_wallet", 0.8, "OBJECT_STATE_CHANGED"),
    # Generic open/close reuse the two-hand open/close execution;
    # the object articulation is the prop/environment's job.
    "OPEN": ("open_wallet", 1.0, "OBJECT_STATE_CHANGED"),
    "CLOSE": ("close_wallet", 0.8, "OBJECT_STATE_CHANGED"),
    "INSERT_KEY": ("insert_key", 1.2, "OBJECT_STATE_CHANGED"),
    "HOLD": ("pick_up", 1.0, "PROP_GRASPED"),
    "HOLD_PEN": ("hold_pen", 1.0, "PROP_GRASPED"),
    "WRITE": ("write_on_paper", 2.0, "OBJECT_STATE_CHANGED"),
    "SIGN": ("sign_document", 1.2, "OBJECT_STATE_CHANGED"),
    "HAND_OVER": ("hand_over", 1.5, "PROP_TRANSFERRED"),
    "RECEIVE_PROP": ("receive_prop", 1.0, "PROP_GRASPED"),
    "CARRY": ("carry_bag", 1.0, "POSE_HELD"),
    "CROUCH": ("crouch", 0.8, "POSE_HELD"),
    # Boarding stages as the approach to the vehicle door; the
    # step-up is a staging concern (ATLAS).
    "BOARD": ("walk_to", 1.6, "POSITION_REACHED"),
    "HAMMER_STRIKE": ("hammer_strike", 1.8, "OBJECT_STATE_CHANGED"),
    "REACH": ("reach_to", 1.0, "POSE_HELD"),
    "POINT": ("point_at", 0.8, "POSE_HELD"),
    "RAISE_HAND": ("raise_hand", 0.8, "POSE_HELD"),
    "WAVE": ("wave", 1.2, "POSE_HELD"),
    "NOD": ("nod", 0.6, "POSE_HELD"),
    "SHRUG": ("shrug", 0.8, "POSE_HELD"),
    "COVER_FACE": ("cover_face", 1.0, "POSE_HELD"),
    "SHIELD": ("shield", 1.0, "POSE_HELD"),
    # Combat (Round 22): durations are single exchanges; a longer
    # fight is several sentences, one exchange each.
    "PUNCH": ("punch", 0.9, "POSE_HELD"),
    "KICK": ("kick", 1.0, "POSE_HELD"),
    "SLASH": ("slash", 1.0, "POSE_HELD"),
    "THRUST": ("thrust", 1.0, "POSE_HELD"),
    "THROW": ("throw_prop", 1.1, "OBJECT_STATE_CHANGED"),
    "BLOCK": ("block", 1.0, "POSE_HELD"),
    "DODGE": ("dodge", 0.7, "POSITION_REACHED"),
    "CHARGE": ("charge", 1.2, "POSITION_REACHED"),
    "FIRE": ("fire_ranged", 1.0, "POSE_HELD"),
    "HIT_REACT": ("hit_react", 0.6, "POSE_HELD"),
    "CRACK": ("present_prop", 1.0, "OBJECT_STATE_CHANGED"),
    "ACTIVATE": ("present_prop", 1.0, "OBJECT_STATE_CHANGED"),
    "EMIT": ("present_prop", 1.0, "OBJECT_STATE_CHANGED"),
    "LOOK_AT": ("look_at_point", 0.8, "GAZE_HELD"),
    "HEAD_TILT": ("head_tilt", 0.8, "POSE_HELD"),
    "BREATHE": ("breathe", 1.5, "POSE_HELD"),
    "REACT": ("react_event", 1.2, "POSE_HELD"),
    "EXPRESSION_HOLD": ("face_only", 1.0, "EXPRESSION_HELD"),
    "BROW_RAISE": ("face_only", 0.6, "EXPRESSION_HELD"),
    "BLINK": ("face_only", 0.4, "EXPRESSION_HELD"),
    # Action-system phase 2 (Round 27). Durations are single beats;
    # a longer fight is several clauses, one beat each. Movers
    # (JUMP/SOMERSAULT/ROLL/CLIMB/FLY/RIDE/STEP_BACK/RETREAT/
    # STAGGER/LEAD/SURROUND) report POSITION_REACHED so the renderer
    # updates the staging tracker; in-place beats report POSE_HELD.
    "JUMP": ("jump_leap", 1.0, "POSITION_REACHED"),
    "SOMERSAULT": ("somersault", 1.2, "POSITION_REACHED"),
    "ROLL": ("roll_tumble", 1.0, "POSITION_REACHED"),
    "CLIMB": ("climb_steps", 1.6, "POSITION_REACHED"),
    "FLY": ("fly_hover", 2.0, "POSITION_REACHED"),
    "RIDE": ("ride_prop", 2.0, "POSITION_REACHED"),
    "STEP_BACK": ("step_back", 0.8, "POSITION_REACHED"),
    "RETREAT": ("step_back", 1.6, "POSITION_REACHED"),
    "TRIP": ("trip_stumble", 0.9, "POSE_HELD"),
    "FALL": ("fall_down", 1.0, "POSE_HELD"),
    "STAGGER": ("stagger_walk", 1.4, "POSITION_REACHED"),
    "LEAD": ("lead_walk", 1.6, "POSITION_REACHED"),
    "HEADBUTT": ("headbutt", 0.9, "POSE_HELD"),
    "PUSH": ("push_shove", 1.0, "POSE_HELD"),
    "GRAB": ("grab_hold", 0.9, "POSE_HELD"),
    "GRAPPLE": ("grapple_clinch", 1.4, "POSE_HELD"),
    "GRAPPLED": ("grappled_hold", 1.4, "POSE_HELD"),
    "IMMOBILIZE": ("immobilize_cast", 1.0, "POSE_HELD"),
    "FREEZE": ("freeze_hold", 1.0, "POSE_HELD"),
    "TRANSFORM": ("transform_flash", 1.2, "POSE_HELD"),
    "VANISH": ("vanish_fade", 0.8, "POSE_HELD"),
    "APPEAR": ("appear_fade", 0.8, "POSE_HELD"),
    "SHRINK_PROP": ("shrink_prop", 1.0, "OBJECT_STATE_CHANGED"),
    "EAT": ("eat_cycle", 1.2, "POSE_HELD"),
    "DRINK": ("drink_cycle", 1.2, "POSE_HELD"),
    "POUR": ("pour_liquid", 1.2, "OBJECT_STATE_CHANGED"),
    "SWEEP": ("sweep_floor", 1.6, "POSE_HELD"),
    "SLIDE": ("slide_prop", 1.0, "OBJECT_STATE_CHANGED"),
    "TAP": ("tap_target", 0.9, "POSE_HELD"),
    "GENTLE_TOUCH": ("gentle_touch", 1.0, "POSE_HELD"),
    "TRACE": ("trace_mark", 1.2, "OBJECT_STATE_CHANGED"),
    "GRIND": ("grind_mortar", 1.6, "POSE_HELD"),
    "STIR": ("stir_pot", 1.6, "POSE_HELD"),
    "SPIN_PROP": ("spin_prop", 1.2, "POSE_HELD"),
    "SCRATCH": ("groom_self", 1.0, "POSE_HELD"),
    "WIPE": ("groom_self", 0.9, "POSE_HELD"),
    "BRUSH_OFF": ("groom_self", 0.9, "POSE_HELD"),
    "BOW": ("bow_pose", 1.0, "POSE_HELD"),
    "KNEEL": ("kneel_pose", 1.0, "POSE_HELD"),
    "FOLD_ARMS": ("fold_arms", 0.9, "POSE_HELD"),
    "HANDS_ON_HIPS": ("hands_on_hips", 0.9, "POSE_HELD"),
    "LAUGH": ("laugh_shake", 1.2, "POSE_HELD"),
    "CRY": ("cry_shake", 1.4, "POSE_HELD"),
    "LIE_DOWN": ("lie_down", 1.2, "POSE_HELD"),
    "CHEER": ("cheer_jump", 1.0, "POSE_HELD"),
    "EXAMINE": ("examine_lean", 1.2, "GAZE_HELD"),
    "READ": ("read_pose", 1.4, "GAZE_HELD"),
    "GESTURE": ("gesture_hand", 1.0, "POSE_HELD"),
    "FACE_SHIFT": ("face_only", 0.8, "EXPRESSION_HELD"),
    "PRESENT": ("present_prop", 1.0, "POSE_HELD"),
    "COUNT": ("count_fingers", 1.0, "POSE_HELD"),
    "SURROUND": ("surround_stance", 1.6, "POSITION_REACHED"),
    "ADJUST": ("adjust_clothing", 1.0, "POSE_HELD"),
    "BALANCE": ("regain_balance", 1.0, "POSE_HELD"),
    "SWALLOW": ("swallow", 0.6, "POSE_HELD"),
    "FLIP_HAND": ("flip_hand", 0.8, "POSE_HELD"),
}

ACTION_DURATIONS = {k: v[1] for k, v in PRIMITIVE_MAP.items()}

# --- Semantic mapping (TOTAL over SEMANTIC_ACTION_TYPES) ------------
# Every semantic action type resolves to exactly one compiler verb.
# The mapping is total by construction and asserted total by test:
# set(SEMANTIC_TO_COMPILER_VERB) == SEMANTIC_ACTION_TYPES and every
# value is a member of ACTION_TYPES. Many-to-one is expected (GIVE
# and HAND_OVER share the transfer execution; BEND_PICK and
# PICK_FROM_GROUND share the kneel_pick execution, the engine's
# canonical ground pickup). The resolver (below) produces the
# semantic type; _classify produces the compiler verb from the same
# sentence; FORBIDDEN_SEMANTIC_COMPILATIONS names the verb choices
# that CONTRADICT a resolved type (the R3 conflict rule) -- it is a
# forbidden-pairs table, not full agreement checking, so compiler
# specializations (OPEN_WALLET for a wallet OPEN, SIT_AT_DESK for a
# desk SIT) never false-positive.
SEMANTIC_TO_COMPILER_VERB = {
    "HEAD_TILT_DOWN": "HEAD_TILT",
    "BEND_PICK": "KNEEL_PICK",
    "TAKE_FROM_POCKET": "TAKE_OUT",
    "PICK_FROM_GROUND": "KNEEL_PICK",
    "PICK_FROM_SURFACE": "PICK_UP",
    "CROUCH": "CROUCH",
    "RECEIVE_PROP": "RECEIVE_PROP",
    "HAMMER_STRIKE": "HAMMER_STRIKE",
    "SHIELD": "SHIELD",
    "CRACK": "CRACK",
    "ACTIVATE": "ACTIVATE",
    "EMIT": "EMIT",
    "WALK": "WALK",
    "RUN": "RUN",
    "STOP": "STOP",
    "TURN": "TURN",
    "LOOK_AT": "LOOK_AT",
    "GIVE": "HAND_OVER",
    "TAKE": "PICK_UP",
    "OPEN": "OPEN",
    "CLOSE": "CLOSE",
    "PUT_AWAY": "PUT_AWAY",
    "TAKE_OUT": "TAKE_OUT",
    "SIT": "SIT_DOWN",
    "STAND": "STAND_UP",
    "WAVE": "WAVE",
    "SHRUG": "SHRUG",
    "NOD": "NOD",
    "BREATHE": "BREATHE",
    "WRITE": "WRITE",
    "SIGN": "SIGN",
    "HAND_OVER": "HAND_OVER",
    "HOLD": "HOLD",
    "CARRY": "CARRY",
    "BOARD": "BOARD",
    "REACT": "REACT",
    "RELEASE_PROP": "RELEASE",
    "PLACE_ON_SURFACE": "RELEASE",
    # Combat verbs (Round 22): semantic type == compiler verb.
    "PUNCH": "PUNCH",
    "KICK": "KICK",
    "SLASH": "SLASH",
    "THRUST": "THRUST",
    "THROW": "THROW",
    "BLOCK": "BLOCK",
    "DODGE": "DODGE",
    "CHARGE": "CHARGE",
    "FIRE": "FIRE",
    "HIT_REACT": "HIT_REACT",
    # Action-system phase 2 (Round 27): semantic type == compiler
    # verb. GESTURE and FACE_SHIFT are deliberately absent (no
    # SemanticAction type, like POINT and BROW_RAISE): a hand wave
    # or a face change is not a story state change.
    "JUMP": "JUMP",
    "SOMERSAULT": "SOMERSAULT",
    "ROLL": "ROLL",
    "CLIMB": "CLIMB",
    "FLY": "FLY",
    "RIDE": "RIDE",
    "STEP_BACK": "STEP_BACK",
    "RETREAT": "RETREAT",
    "TRIP": "TRIP",
    "FALL": "FALL",
    "STAGGER": "STAGGER",
    "LEAD": "LEAD",
    "HEADBUTT": "HEADBUTT",
    "PUSH": "PUSH",
    "GRAB": "GRAB",
    "GRAPPLE": "GRAPPLE",
    "GRAPPLED": "GRAPPLED",
    "IMMOBILIZE": "IMMOBILIZE",
    "FREEZE": "FREEZE",
    "TRANSFORM": "TRANSFORM",
    "VANISH": "VANISH",
    "APPEAR": "APPEAR",
    "SHRINK_PROP": "SHRINK_PROP",
    "EAT": "EAT",
    "DRINK": "DRINK",
    "POUR": "POUR",
    "SWEEP": "SWEEP",
    "SLIDE": "SLIDE",
    "TAP": "TAP",
    "GENTLE_TOUCH": "GENTLE_TOUCH",
    "TRACE": "TRACE",
    "GRIND": "GRIND",
    "STIR": "STIR",
    "SPIN_PROP": "SPIN_PROP",
    "SCRATCH": "SCRATCH",
    "WIPE": "WIPE",
    "BRUSH_OFF": "BRUSH_OFF",
    "BOW": "BOW",
    "KNEEL": "KNEEL",
    "FOLD_ARMS": "FOLD_ARMS",
    "HANDS_ON_HIPS": "HANDS_ON_HIPS",
    "LAUGH": "LAUGH",
    "CRY": "CRY",
    "LIE_DOWN": "LIE_DOWN",
    "CHEER": "CHEER",
    "EXAMINE": "EXAMINE",
    "READ": "READ",
    "PRESENT": "PRESENT",
    "COUNT": "COUNT",
    "SURROUND": "SURROUND",
    "ADJUST": "ADJUST",
    "BALANCE": "BALANCE",
    "SWALLOW": "SWALLOW",
    "FLIP_HAND": "FLIP_HAND",
}

# Phase-2 action types whose semantic type is the type itself
# (identity mapping in _disambiguate_semantic). Explicit, so a
# reader can see the set without deriving it from the map; the
# totality test pins it against SEMANTIC_TO_COMPILER_VERB.
_PHASE2_IDENTITY_TYPES = frozenset({
    "JUMP", "SOMERSAULT", "ROLL", "CLIMB", "FLY", "RIDE",
    "STEP_BACK", "RETREAT", "TRIP", "FALL", "STAGGER", "LEAD",
    "HEADBUTT", "PUSH", "GRAB", "GRAPPLE", "GRAPPLED",
    "IMMOBILIZE", "FREEZE",
    "TRANSFORM", "VANISH", "APPEAR", "SHRINK_PROP",
    "EAT", "DRINK", "POUR", "SWEEP", "SLIDE", "TAP",
    "GENTLE_TOUCH", "TRACE", "GRIND", "STIR", "SPIN_PROP",
    "SCRATCH", "WIPE", "BRUSH_OFF",
    "BOW", "KNEEL", "FOLD_ARMS", "HANDS_ON_HIPS", "LAUGH", "CRY",
    "LIE_DOWN", "CHEER",
    "EXAMINE", "READ", "PRESENT", "COUNT", "SURROUND",
    "ADJUST", "BALANCE", "SWALLOW",
    "FLIP_HAND",
})

FORBIDDEN_SEMANTIC_COMPILATIONS = {
    # The proven contamination pairs: a head bow compiled as a
    # ground pickup, a pocket take compiled as a ground pickup.
    "HEAD_TILT_DOWN": frozenset({"BEND_PICK", "KNEEL_PICK", "PICK_UP"}),
    "BEND_PICK": frozenset({"HEAD_TILT", "TAKE_OUT"}),
    "TAKE_FROM_POCKET": frozenset({"BEND_PICK", "KNEEL_PICK", "PICK_UP"}),
    "PICK_FROM_SURFACE": frozenset({"TAKE_OUT", "BEND_PICK", "KNEEL_PICK"}),
    "PICK_FROM_GROUND": frozenset({"HEAD_TILT", "TAKE_OUT"}),
    "CROUCH": frozenset({"BEND_PICK", "KNEEL_PICK", "PICK_UP"}),
    "RECEIVE_PROP": frozenset({"BEND_PICK", "KNEEL_PICK", "PICK_UP",
                               "TAKE_OUT"}),
    # Release destinations: a drop or a surface put-down compiled
    # as a pocketing (PUT_AWAY) stages the wrong rest -- the
    # renderer pockets PUT_AWAY and surfaces RELEASE.
    "RELEASE_PROP": frozenset({"PUT_AWAY", "TAKE_OUT", "PICK_UP",
                               "KNEEL_PICK"}),
    "PLACE_ON_SURFACE": frozenset({"PUT_AWAY", "TAKE_OUT", "PICK_UP",
                                   "KNEEL_PICK"}),
    # Shielding is a guard pose, never a pickup, pocketing, or drop:
    # compiling it as one would stage a prop transfer the script
    # never directed.
    "SHIELD": frozenset({"BEND_PICK", "KNEEL_PICK", "PICK_UP",
                         "TAKE_OUT", "PUT_AWAY", "RELEASE"}),
    # A crack is a prop state change, never a pickup, pocketing, or
    # drop: compiling it as one would stage a prop transfer the
    # script never directed.
    "CRACK": frozenset({"BEND_PICK", "KNEEL_PICK", "PICK_UP",
                        "TAKE_OUT", "PUT_AWAY", "RELEASE"}),
}

# Shortest an event may be compressed to fit a shot span. Below this
# the event keeps its floor and the shot is flagged "overflow" --
# durations are never silently crushed to zero.
MIN_EVENT_SEC = 0.4

# --- First-person pronouns ----------------------------------------------
# Word-boundary matched, case-insensitive. "em" is deliberately NOT
# listed: it can mean "I" or "you" depending on the speaker, so it
# must never silently resolve. "nhân vật" ("the character") is handled
# separately: in FIRST_PERSON_ROLEPLAY it resolves to the primary
# character as the generic protagonist reference.
FIRST_PERSON_PRONOUNS = (
    "tôi", "mình", "ta", "tớ", "tui", "tao",
    "i", "me", "myself",
)

# --- Action authorization ----------------------------------------------
# Every compiled event and every shot cue record carries the
# provenance contract: source_script_hash / source_scene_id /
# source_shot_id / source_directive_id / action_origin /
# inference_reason / authorization_status. The vocabularies are
# ATLAS-owned (semantic_contracts.py -- imported, never redefined
# here): action_origin is an ActionOrigin value, authorization_status
# an AuthorizationStatus value. Cue records (vi_script_parser) carry
# origin PLANNER_INFERRED_ACTION + status INFERRED. A compiled event
# that stages something an explicit directive contradicts is an
# unauthorized story change: the conflict mechanism raises
# UnauthorizedStoryChange on unresolved mandatory conflicts, never
# renders a different story.


class UnauthorizedStoryChange(ValueError):
    """An inferred cue stages something an explicit directive
    contradicts (e.g. a ground pickup staged against a pocket-take
    directive). Raised loudly by check_cue_authorization so the
    pipeline never silently renders a different story. Callers must
    NOT swallow this into an empty event list: it is a distinct
    type so the pipeline can fail the job on it."""


def _script_hash(package: dict):
    """Source script hash from the package, or None (never invented).

    The adapter records the immutable snapshot hash as
    ``v1_snapshot_hash``; older/alternate shapes (script_hash,
    snapshot_hash, v1_meta/meta blocks) are accepted.
    """
    for key in ("v1_snapshot_hash", "script_hash", "snapshot_hash"):
        value = package.get(key)
        if value:
            return str(value)
    for block_key in ("v1_meta", "meta"):
        block = package.get(block_key) or {}
        if isinstance(block, dict):
            for key in ("script_hash", "snapshot_hash",
                        "v1_snapshot_hash"):
                if block.get(key):
                    return str(block[key])
    return None


def _scene_id(number) -> str | None:
    """Canonical scene id (SC01) from a scene number, or None."""
    if number is None:
        return None
    try:
        return f"SC{int(number):02d}"
    except (TypeError, ValueError):
        return str(number)


# Hand mentions that select the RECEIVER hand of a handover. The
# first mention in the shot's sentences wins; with no mention the
# receiver hand stays "l" (the engine's historical default -- the
# product renderer and prop state machine both assume it).
_HAND_MENTIONS = (("tay phải", "r"), ("right hand", "r"),
                  ("tay trái", "l"), ("left hand", "l"))


def _hand_mentioned(text: str) -> str | None:
    """First hand mention ("l" | "r") in action text, or None."""
    normed = _normalize(text or "")
    best = None
    for phrase, hand in _HAND_MENTIONS:
        found = re.search(r"(?:^| )" + re.escape(phrase) + r"(?: |$)",
                          normed)
        if found and (best is None or found.start() < best[0]):
            best = (found.start(), hand)
    return best[1] if best is not None else None


def _receive_hand_from_text(text: str) -> str:
    """Receiver hand ("l" | "r" | "both") named in action text.

    A sentence that classifies as RECEIVE_PROP and names both hands
    ("nhận bằng hai tay") yields "both"; otherwise the first
    single-hand mention wins, else the engine default "l". The
    per-sentence classification keeps a giver-side "hai tay" from
    setting the receiver hand.
    """
    for _segment in re.split(r"[.!?;\n]", text or ""):
        _normed = _normalize(_segment)
        if not _normed:
            continue
        _atype, _cat, _notes, _match = _classify(
            _normed, {"locomotion": None, "seated": False})
        if _atype == "RECEIVE_PROP" and _semantic_hand(_normed) == "BOTH":
            return "both"
    return _hand_mentioned(text) or "l"

# Collective markers: "<marker> + <group noun>" names a background
# group (extras), never an individual character.
_COLLECTIVE_MARKERS = ("các", "đoàn", "hàng", "đội", "nhóm", "đám",
                       "một nhóm", "một đoàn")

# Group-noun families for extras resolution. A family matches an
# extras group when the group's id/name/role/costume contains one of
# the family's identity words.
_GROUP_FAMILIES = {
    "soldiers": {
        "nouns": ("binh lính", "lính", "tân binh", "quân lính",
                  "soldiers", "troops", "recruits"),
        "identity": ("soldier", "binh", "quân"),
    },
    "civilians": {
        "nouns": ("người dân", "dân thường", "người qua đường",
                  "người đi đường", "civilians", "passersby",
                  "bystanders"),
        "identity": ("civilian", "dân sự", "background"),
    },
}

# Prop-kind noun vocabulary (generic Vietnamese/English). A prop
# matches when any term for its kind -- or any word from its own
# name/description -- appears in the sentence.
PROP_KIND_NOUNS = {
    "wallet": ("ví", "bóp", "wallet", "purse"),
    "pen": ("bút", "ngòi bút", "pen"),
    "letter": ("đơn", "tờ đơn", "lá đơn", "thư", "tài liệu", "giấy tờ",
               "giấy", "letter", "document", "paper", "form"),
    "bag": ("túi hành quân", "ba lô", "túi xách", "cặp sách", "túi",
            "bag", "backpack", "pack", "sack"),
    "book": ("sách", "quyển sách", "vở", "book", "notebook"),
    "key": ("chìa khóa", "key"),
    "phone": ("điện thoại", "phone"),
    "cup": ("cốc", "ly", "tách", "chén", "cup", "glass"),
    "sword": ("kiếm", "sword"),
    "bolt": ("tia chớp", "tia sét", "lightning", "bolt"),
    "hammer": ("búa", "hammer"),
    "trident": ("đinh ba", "trident"),
    "helmet": ("mũ sắt", "mũ tàng hình", "helmet"),
    "chain": ("xích", "dây xích", "chain", "shackle"),
    "stone": ("hòn đá", "viên đá", "tảng đá", "stone", "rock", "boulder",
              "pebble"),
    "boulder": ("tảng đá", "boulder", "mountain rock", "giant rock"),
    "staff": ("gậy", "quyền trượng", "staff", "scepter"),
    "shield": ("khiên", "shield"),
    "crown": ("vương miện", "crown"),
    "ring": ("nhẫn", "ring"),
    "hat": ("mũ", "nón", "hat"),
    "umbrella": ("ô", "dù", "umbrella"),
    "chair": ("ghế", "chair"),
    "desk": ("bàn", "desk", "table"),
}

# Pocket phrases: "túi áo" / "túi quần" is a pocket, never the bag
# prop. Bare "túi" in TAKE_OUT / PUT_AWAY sentences is also a pocket
# (a wallet goes into a pocket, not into a military bag); bare "túi"
# elsewhere resolves to a bag prop when one exists.
_POCKET_PHRASES = ("túi áo", "túi quần", "túi ngực", "pocket")

# --- Classification ------------------------------------------------------
# (action_type, keyword phrases), checked in order: most specific
# first. All matching is word-boundary on normalised text, so "chỉ"
# never fires inside "chỉ huy" and "đi" never fires inside "điều".
# A rule may carry a guard: a callable(sentence_norm, context) that
# must also pass (e.g. SIT_AT_DESK needs a desk/chair word).
_CLASSIFICATION_RULES: list[tuple[str, tuple[str, ...]]] = [
    # Light-payoff vocabulary (round 2, system 5): a prop cracks,
    # activates, or emits light. FIRST in the list: "mở máy" (turn
    # on a machine) must win over the generic OPEN rule below, and
    # "sáng lên" must not be swallowed by any earlier rule. Only
    # multi-word / directional phrases match -- bare "vỡ" would fire
    # on "vỡ òa" (burst into tears), bare "bật" on "bật khóc", and
    # bare "sáng" on "sáng mai" (tomorrow morning).
    ("CRACK", ("nứt ra", "nứt toác", "nứt vỡ", "rạn nứt",
               "vỡ ra", "vỡ vụn", "vỡ làm đôi", "vỡ thành",
               "xuất hiện vết nứt", "crack", "cracks",
               "cracking")),
    ("ACTIVATE", ("kích hoạt", "khởi động", "bật máy",
                  "bật công tắc", "mở máy", "vận hành",
                  "activate", "turn on", "switch on",
                  "power on")),
    ("EMIT", ("phát sáng", "tỏa sáng", "sáng lên", "sáng rực",
              "rực sáng", "lóe sáng", "bừng sáng",
              "phát ra ánh sáng", "tỏa ra ánh sáng",
              "emit light", "glow", "glows", "glowing")),
    # Combat (Round 22, Mai order 2026-11-16): fight/action verbs.
    # BEFORE the generic rules: "giơ khiên đỡ" must win as BLOCK
    # over SHIELD's "giơ khiên", and "đánh rơi" (RELEASE, drop)
    # must never match a PUNCH phrase. Every phrase is word-boundary
    # matched (_has_phrase), so bare verbs are safe EXCEPT the
    # documented traps: bare "đá" is NEVER a rule (it is also the
    # noun "stone" -- Loop 01 is full of "viên đá"), bare "đâm"
    # is never a rule (it also means "crash into"), bare "lao" is
    # never a rule (it is also the noun "spear"), bare "đỡ"/"chặn"
    # are never rules (support / stand-in-the-way senses). "chém"
    # is guarded by _SLASH_EXCLUSIONS ("chém gió").
    ("PUNCH", ("đấm", "đấm thẳng", "đấm móc", "đấm mạnh", "đấm vào",
               "đánh nhau", "đánh lộn", "đánh trúng", "đánh mạnh vào",
               "đánh vào", "ra đòn", "tung đòn",
               "punch", "punches", "punching", "jab", "uppercut",
               "fight", "fights", "fighting", "brawl", "brawls")),
    ("KICK", ("đá vào", "đá mạnh vào", "đá thẳng", "đá xoáy",
              "đá vòng", "đá bồi", "tung cước", "giơ chân đá",
              "co chân đá", "lên gối",
              "kick", "kicks", "kicking", "knee strike")),
    ("SLASH", ("chém", "chém mạnh", "chém xuống", "chém ngang",
               "chém đứt", "vung kiếm", "vung đao", "vung gậy",
               "vung rìu", "bổ xuống", "bổ kiếm",
               "slash", "slashes", "slashing", "swing the sword",
               "swing a sword", "weapon blows", "exchange blows",
               "trade blows", "trading blows", "sword blows")),
    ("THRUST", ("đâm kiếm", "đâm giáo", "đâm tới", "đâm thẳng",
                "đâm mạnh", "thọc kiếm",
                "thrust", "stab", "stabs", "stabbed", "stabbing", "lunge at")),
    ("THROW", ("ném", "ném mạnh", "ném đá", "ném về phía",
               "ném trúng", "ném đi", "quăng", "quăng mạnh",
               "throw", "throws", "throwing", "thrown",
               "hurl", "hurls", "toss", "tosses", "tossed")),
    ("BLOCK", ("đỡ đòn", "chặn đòn", "gạt đòn", "đỡ kiếm",
               "chặn kiếm", "giơ tay đỡ", "đưa tay đỡ",
               "dùng khiên đỡ",
               "block", "blocks", "blocked", "blocking", "parry", "parries",
               "deflect", "deflects", "blocks the", "blocks a",
               "parries the", "parried")),
    ("DODGE", ("né", "né tránh", "né sang", "né đòn", "né khỏi",
               "lách sang", "lách người", "tránh đòn",
               "nghiêng người tránh",
               "dodge", "dodges", "dodged", "dodging", "sidestep",
               "sidesteps", "duck", "ducks", "evades", "evade",
               "evading", "evaded", "tránh né", "lách mình")),
    ("CHARGE", ("lao tới", "lao vào", "lao lên", "xông tới",
                "xông vào", "xông lên",
                "charge", "charges", "charged", "charging", "rush at",
                "rush forward", "rushes at", "rushes", "rush",
                "rushing", "lao ra", "lao xuống", "lao về",
                "charges forward")),
    ("FIRE", ("bắn", "bắn tên", "bắn ra", "phóng tên", "phóng sét",
              "phóng tia sét", "phóng ra", "phóng điện",
              "shoot", "shoots", "shooting", "fire a", "fires a",
              "fires", "fired", "firing", "shoots out", "blasts",
              "blast", "blasting", "zaps", "zap", "takes flight",
              "took flight")),
    # --- Action-system phase 2 (Round 27, Mai order 2026-11-16) ---
    # Ordered most-specific first, BEFORE the generic rules below:
    # FACE_SHIFT wins over OPEN/CLOSE for "opens/closes eyes",
    # FREEZE wins over STOP for "freezes", and the acrobatic verbs
    # win over WALK/RUN. Every phrase is word-boundary matched;
    # the documented traps live in the _*_EXCLUSIONS tables and the
    # guards in _classify (bare "đá"/"xô"/"vật"/"ground"/"open" /
    # "brush" / "lies" / "count on" are NEVER rules).
    ("FACE_SHIFT", ("opens eyes", "open eyes", "opens his eyes",
                   "opens her eyes", "closes eyes", "close eyes",
                   "closes his eyes", "closes her eyes",
                   "mở mắt", "nhắm mắt", "nhắm mắt lại",
                   "smile fades", "smile disappears", "smiles fade",
                   "nụ cười biến mất", "nụ cười dần biến mất",
                   "nụ cười tắt", "nụ cười vụt tắt",
                   "smiles", "smile", "smiling", "mỉm cười",
                   "cười mỉm", "cười gượng", "cười trừ", "cười nhẹ",
                   "frowns", "frown", "frowning", "cau mày",
                   "nhíu mày", "grins", "grin", "grinning",
                   "cười toe", "squints", "squint", "squinting",
                   "nheo mắt", "widens eyes", "widen eyes",
                   "eyes widen", "mắt mở lớn", "mắt mở to",
                   "narrows eyes", "narrow eyes", "nheo mắt lại",
                   "blushes", "blush", "đỏ mặt",
                   "recognizes", "recognize", "recognise",
                   "recognises", "nhận ra", "recalls", "recall",
                   "nhớ lại", "realizes", "realize", "realises",
                   "realise", "clenches jaw", "clenches his jaw",
                   "clenches her jaw", "nghiến răng",
                   "nghiến chặt răng",
                   "expression shifts", "expression changes",
                   "biểu cảm chuyển", "biểu cảm thay đổi",
                   "vẻ mặt chuyển", "vẻ mặt thay đổi",
                   "looks shocked", "looks surprised", "looks angry",
                   "looks sad", "looks happy", "looks worried",
                   "looks confused", "looks disappointed",
                   "looks relieved", "looks determined",
                   "looks proud", "looks embarrassed", "looks scared",
                   "looks afraid", "looks nervous", "looks curious",
                   "looks suspicious", "rolls eyes", "rolls his eyes",
                   "rolls her eyes", "đảo mắt")),
    ("FREEZE", ("freezes", "freeze", "frozen", "đứng sững",
                "đứng hình", "khựng lại", "chết lặng",
                "đứng chết lặng")),
    ("IMMOBILIZE", ("immobilizes", "immobilize", "immobilizing",
                    "immobilises", "immobilise", "paralyzes",
                    "paralyze", "paralyzing", "paralyses",
                    "paralyse", "đóng băng", "phong bế",
                    "khóa chặt", "khóa cứng")),
    ("TRANSFORM", ("transforms", "transform", "transforming",
                   "transformation", "biến hóa", "biến thành",
                   "hóa thành", "biến hình", "morphs", "morph",
                   "morphing", "shapeshifts", "shapeshift",
                   "changes shape", "changes into", "turns into",
                   "turn into", "hóa thân")),
    ("VANISH", ("vanishes", "vanish", "vanishing", "vanished",
                "disappears", "disappear", "disappearing",
                "disappeared", "biến mất", "tan biến", "biến đi",
                "thoắt biến")),
    ("APPEAR", ("appears", "appear", "appearing", "appeared",
                "materializes", "materialize", "materializing",
                "hiện ra", "hiện lên", "xuất hiện ra", "xuất hiện")),
    # Round-27 probe fix: bare "xuất hiện" was missing, so a
    # character appearing fell through to the ENVIRONMENT veto
    # ("xuất hiện" in _NON_CHARACTER_RULES). The phenomenon-
    # subject veto still runs first, so "khói xuất hiện" stays
    # environment, and CRACK's "xuất hiện vết nứt" still wins.
    ("SHRINK_PROP", ("shrinks", "shrink", "shrinking", "shrunk",
                     "shrinks it", "thu nhỏ", "nhỏ lại",
                     "thu bé lại", "thu nhỏ lại")),
    ("HEADBUTT", ("headbutts", "headbutt", "headbutting",
                  "head-butts", "húc", "húc đầu", "húc vào",
                  "butts heads", "dùng đầu húc")),
    ("PUSH", ("pushes", "push", "pushing", "pushed",
              "pushes against", "shoves", "shove", "shoving",
              "shoved", "đẩy", "đẩy mạnh", "đẩy ra", "xô đẩy",
              "xô ngã", "xô vào", "đẩy tới", "đẩy lui")),
    ("GRAB", ("grabs", "grab", "grabbing", "grabbed",
              "grabs hold", "seizes", "seize", "seizing",
              "seized", "seizes hold", "chộp", "chộp lấy",
              "tóm", "tóm lấy", "vồ lấy", "chộp được",
              "tóm được")),
    ("GRAPPLE", ("grapples", "grapple", "grappling", "grappled",
                 "wrestles", "wrestle", "wrestling", "wrestled",
                 "clinches", "clinch", "clinching", "clinched",
                 "vật lộn", "quấn lấy", "quật ngã", "vật ngã")),
    ("SOMERSAULT", ("somersaults", "somersault", "somersaulting",
                    "lộn nhào", "nhào lộn", "lộn một vòng",
                    "lộn vòng", "lộn ngược", "lộn người",
                    "backflip", "frontflip", "back flip",
                    "front flip", "somersaulted")),
    ("JUMP", ("jumps", "jump", "jumping", "jumped", "leaps",
              "leap", "leaping", "leapt", "nhảy", "nhảy lên",
              "nhảy qua", "nhảy xuống", "nhảy tới", "nhảy về",
              "nhảy lùi", "nhảy vọt", "hops", "hop", "hopping",
              "hopped", "nhảy xổ")),
    ("ROLL", ("rolls over", "roll over", "rolling over", "tumbles",
              "tumble", "tumbling", "tumbled", "lăn", "lăn lộn",
              "lăn tròn", "cuộn tròn", "cuộn mình",
              # Directional rolls only: bare "rolls" would steal
              # "rolls his eyes" (FACE_SHIFT, earlier) and "rolls
              # sleeves" (ADJUST, later).
              "rolls across", "roll across", "rolling across",
              "rolls along", "rolls on the floor",
              "rolls on the ground", "rolls down the hill",
              "rolls down the slope")),
    ("CLIMB", ("climbs", "climb", "climbing", "climbed",
               "climbs up", "climbs down", "leo", "leo lên",
               "leo xuống", "leo trèo", "trèo", "trèo lên",
               "trèo xuống", "scales", "scale", "scaling",
               "ascends", "ascend", "ascending", "descends",
               "descend", "descending", "leo núi", "leo cây")),
    ("FLY", ("flies", "fly", "flying", "flew", "soars", "soar",
             "soaring", "soared", "hovers", "hover", "hovering",
             "hovered", "bay", "bay lên", "bay qua", "bay tới",
             "bay về", "bay lượn", "lượn", "bay vút", "bay vọt")),
    ("RIDE", ("rides", "ride", "riding", "rode", "cưỡi",
              "cưỡi lên", "cưỡi mây", "cưỡi ngựa", "ngồi lên mây")),
    ("STEP_BACK", ("steps back", "step back", "steps backward",
                   "step backward", "steps backwards",
                   "step backwards", "stepping back", "bước lùi",
                   "bước lui", "lùi lại", "lùi một bước",
                   "lùi về", "lui lại", "lui về", "back away",
                   "backs away", "backing away", "steps aside",
                   "step aside", "bước sang một bên",
                   "lùi lại một bước", "lùi ra sau")),
    ("RETREAT", ("retreats", "retreat", "retreating", "retreated",
                 "withdraws", "withdraw", "withdrawing",
                 "withdrawn", "rút lui", "rút về", "tháo lui",
                 "tháo chạy", "rút quân")),
    ("TRIP", ("trips", "tripping", "tripped", "trips over",
              "trip over", "trips on",
              "stumbles", "stumble", "stumbling", "stumbled",
              "vấp", "vấp ngã", "vấp phải", "trượt chân",
              "sảy chân", "hụt chân", "vấp chân")),
    ("FALL", ("falls", "fall", "falling", "fell", "falls down",
              "fall down", "falls over", "fall over",
              "collapses", "collapse", "collapsing", "collapsed",
              "ngã", "ngã xuống", "ngã nhào", "ngã lăn",
              "đổ xuống", "gục ngã", "sụp đổ", "ngã sấp",
              "ngã ngửa", "té", "té ngã", "té xuống")),
    ("STAGGER", ("staggers", "stagger", "staggering", "staggered",
                 "lảo đảo", "loạng choạng", "chao đảo",
                 "bước đi loạng choạng", "totters", "totter",
                 "tottering", "wobbles", "wobble", "wobbling",
                 "wobbled", "đi loạng choạng", "đi lảo đảo")),
    ("LEAD", ("leads", "lead", "leading", "led", "dẫn",
              "dẫn đi", "dẫn đường", "dắt", "dắt đi",
              "dẫn dắt", "escorts", "escort", "escorting",
              "escorted", "hộ tống", "dẫn vào", "dẫn ra")),
    ("SURROUND", ("surrounds", "surround",
                  "encircles", "encircle", "bao vây",
                  "vây quanh", "vây lấy", "bao quanh",
                  "vây kín")),
    ("EAT", ("eats", "eat", "eating", "ate", "bites", "bite",
             "biting", "bit", "bitten", "chews", "chew",
             "chewing", "chewed", "munches", "munch",
             "munching", "nibbles", "nibble", "nibbling",
             "ăn", "cắn", "gặm", "nhai", "ăn ngấu nghiến",
             "cắn một miếng")),
    ("DRINK", ("drinks", "drink", "drinking", "drank", "sips",
               "sip", "sipping", "sipped", "gulps", "gulp",
               "gulping", "gulped", "uống", "uống nước",
               "nhấp", "nhấp một ngụm", "nốc", "uống cạn")),
    ("POUR", ("pours", "pour", "pouring", "poured", "đổ vào",
              "rót", "rót vào", "rót nước", "chắt", "chắt vào",
              "đổ nước", "rót đầy")),
    ("SWEEP", ("sweeps", "sweep", "sweeping", "swept", "quét",
               "quét sân", "quét nhà", "quét dọn", "quét lá")),
    ("SLIDE", ("slides", "slide", "sliding", "slid",
               "trượt qua", "trượt tới", "trượt đi",
               "trượt trên", "đẩy trượt")),
    ("TAP", ("taps", "tap", "tapping", "tapped", "gõ",
             "gõ nhẹ", "gõ đầu", "gõ cửa", "gõ ba cái",
             "gõ vào", "gõ gõ")),
    ("GENTLE_TOUCH", ("pats", "pat", "patting", "patted",
                      "strokes", "stroke", "stroking", "stroked",
                      "touches", "touch", "touching", "touched",
                      "vỗ", "vỗ nhẹ", "vuốt", "vuốt ve", "chạm",
                      "chạm vào", "sờ", "sờ vào", "xoa", "xoa đầu",
                      "vỗ vai", "vỗ về")),
    ("TRACE", ("traces", "trace", "tracing", "traced", "vẽ",
               "vẽ lên", "vạch", "vạch ra", "khắc", "khắc lên",
               "writes on", "writes upon", "viết lên",
               "viết trên", "ghi lên", "vẽ vời")),
    ("GRIND", ("grinds", "grind", "grinding", "nghiền",
               "nghiền nát", "xay", "giã", "giã nát",
               "nghiền nhỏ")),
    ("STIR", ("stirs", "stir", "stirring", "stirred", "khuấy",
              "khuấy đều", "quấy", "đảo đều", "khuấy nhẹ")),
    ("SPIN_PROP", ("spins it", "spins the", "spins his",
                   "spins her", "spins a", "spinning the",
                   "spinning it", "spins staff", "twirls",
                   "twirl", "twirling", "twirls the",
                   "xoay tròn", "xoay tít", "xoay gậy",
                   "xoay kiếm", "xoay thương", "múa gậy",
                   "múa kiếm", "xoay tít mù", "xoay cây gậy",
                   "xoay cây kiếm")),
    ("SCRATCH", ("scratches", "scratch", "scratching",
                 "scratched", "gãi", "gãi đầu", "gãi lưng",
                 "gãi tai", "gãi gãi")),
    ("WIPE", ("wipes", "wipe", "wiping", "wiped", "lau",
              "lau nước mắt", "lau mặt", "quệt", "chùi",
              "lau khô", "quệt nước mắt")),
    ("BRUSH_OFF", ("brushes off", "brush off", "brushes dust",
                   "brushes the dust", "dusts off", "dust off",
                   "phủi", "phủi áo", "phủi bụi", "phủi đi",
                   "phủi phủi")),
    ("BOW", ("bows", "bow", "bowing", "bowed", "bows to",
             "bows down", "cúi chào", "cúi lạy",
             "vái", "vái chào", "lạy",
             "cúi người chào", "cúi rạp")),
    # NOTE: "cúi đầu chào" (bows the HEAD in greeting) is deliberately
    # NOT a BOW phrase: a head-only gesture belongs to HEAD_TILT_DOWN,
    # per the cue paraphrase table. BOW is the whole-body bend.
    ("FOLD_ARMS", ("folds arms", "fold arms", "folding arms",
                   "folds his arms", "folds her arms",
                   "crosses arms", "cross arms",
                   "crosses his arms", "crosses her arms",
                   "khoanh tay", "khoanh tay lại",
                   "khoanh tay trước ngực")),
    ("HANDS_ON_HIPS", ("hands on hips", "hands on his hips",
                       "hands on her hips", "hand on hip",
                       "hands on waist", "chống nạnh",
                       "chống tay lên hông", "chống hông",
                       "chống hai tay lên hông")),
    ("LAUGH", ("laughs", "laugh", "laughing", "laughed",
               "cười", "cười lớn", "cười to", "cười phá lên",
               "cười ha hả", "chuckles", "chuckle",
               "chuckling", "giggles", "giggle", "giggling",
               "cười khúc khích", "cười vang")),
    ("CRY", ("cries", "cry", "crying", "cried", "weeps",
             "weep", "weeping", "wept", "sobs", "sob",
             "sobbing", "sobbed", "khóc", "khóc lóc",
             "khóc òa", "bật khóc", "òa khóc",
             "rơi nước mắt", "rơi lệ", "khóc nức nở")),
    ("LIE_DOWN", ("lies down", "lie down", "lying down",
                  "nằm", "nằm xuống", "nằm dài", "reclines",
                  "recline", "reclining", "reclined",
                  "nằm nghỉ", "nằm dài ra")),
    ("CHEER", ("cheers", "cheer", "cheering", "cheered",
               "celebrates", "celebrate", "celebrating",
               "celebrated", "hoan hô", "rejoices", "rejoice",
               "rejoicing", "ăn mừng", "hò reo", "reo hò",
               "reo lên")),
    ("EXAMINE", ("examines", "examine", "examining", "examined",
                 "inspects", "inspect", "inspecting",
                 "inspected", "checks", "check", "checking",
                 "checked", "checks on", "looks closely",
                 "looks closely at", "examines closely",
                 "scrutinizes", "scrutinize", "scrutinizing",
                 "studies", "study", "studying", "studied",
                 "quan sát", "xem xét", "kiểm tra", "ngắm",
                 "ngắm nghía", "soi", "admires", "admire",
                 "admiring", "admired", "xem kỹ", "nhìn kỹ")),
    ("READ", ("reads", "read", "reading", "reads aloud",
              "đọc", "đọc sách", "đọc kỹ", "đọc to",
              "peruses", "peruse", "scans", "scan", "scanning",
              "đọc ngấu nghiến")),
    ("GESTURE", ("gestures", "gesture", "gesturing", "gestured",
                 "gestures at", "gestures toward",
                 "gestures with", "ra hiệu", "ra dấu",
                 "khoa tay", "múa tay", "opens palm",
                 "open palm", "opens his palm", "opens her palm",
                 "mở bàn tay", "mở lòng bàn tay",
                 "xòe bàn tay", "xòe tay",
                 "closes his hand", "closes her hand",
                 "closes his free hand", "closes fist",
                 "clenches", "clenches his hand",
                 "clenches her hand", "clenches fist",
                 "clenches his fist", "clenches her fist",
                 "nắm chặt tay", "nắm tay lại")),
    ("PRESENT", ("presents", "present", "presenting",
                 "presented", "presents the", "presents a",
                 "dâng lên", "dâng", "trưng bày", "trình lên",
                 "cung kính dâng")),
    ("COUNT", ("counts", "count", "counting", "counted",
               "counts fingers", "counts on fingers", "đếm",
               "đếm ngón tay", "đếm trên đầu ngón tay",
               "đếm đi đếm lại")),
    ("ADJUST", ("adjusts", "adjust", "adjusting", "adjusted",
                "straightens", "straighten", "straightening",
                "straightened", "tidies", "tidy", "tidying",
                "chỉnh", "chỉnh lại", "chỉnh trang",
                "sửa sang", "thẳng lưng", "ưỡn ngực",
                "rolls sleeves", "rolls up sleeves",
                "rolls up his sleeves", "rolls up her sleeves",
                "xắn tay áo", "xắn ống tay áo",
                "rolls his sleeves", "rolls her sleeves")),
    ("BALANCE", ("regains balance", "regain balance",
                 "regaining balance", "maintains balance",
                 "maintain balance", "maintaining balance",
                 "keeps his balance", "keeps her balance",
                 "steadies himself", "steadies herself",
                 "steady himself", "steady herself",
                 "regains her balance", "regains his balance",
                 "regain her balance", "regain his balance",
                 "regains their balance", "regain their balance",
                 "lấy lại thăng bằng", "lấy lại cân bằng",
                 "vững lại", "đứng vững lại", "balances",
                 "balancing", "balances on")),
    ("SWALLOW", ("swallows", "swallow", "swallowing",
                 "swallowed", "nuốt", "nuốt nước bọt",
                 "nuốt khan", "nuốt ực")),
    ("FLIP_HAND", ("turns palm", "turns his palm", "turns her palm",
                   "turns his hand", "turns her hand",
                   "flips his palm", "flips her palm", "lật tay",
                   "flips his hand", "flips her hand", "flips hand",
                   "flip hand", "flips his hand over",
                   "flips her hand over",
                   "lật bàn tay", "lật ngửa bàn tay", "úp bàn tay",
                   "lật úp", "lật tay lại", "xoay bàn tay",
                   "xoay lòng bàn tay", "lật ngửa")),
    ("SIGN", ("ký tên", "kí tên", "ký vào", "sign", "signing")),
    ("WRITE", ("bắt đầu viết", "viết", "ngòi bút tiếp xúc",
               "cổ tay chuyển động", "write", "writing", "writes",
               "wrote", "written", "scribbles", "scribble",
               "jots down", "ghi chép", "ghi vào sổ")),    ("SIT_AT_DESK", ("ngồi trước bàn", "ngồi ở bàn", "ngồi vào bàn",
                     "ngồi trước", "ngồi bên bàn", "sit at the desk",
                     "sit at a desk")),
    # Key into a lock (Round 16, L02-D2): inserting / turning a
    # key is its own verb -- "mở khóa" must not fall through to
    # the generic OPEN rule (a lock is not a door). The "khóa
    # học" guard in _classify vetoes course-opening sentences.
    ("INSERT_KEY", ("tra vào ổ khóa", "tra chìa khóa vào",
                    "cắm chìa khóa vào", "tra khóa vào",
                    "vặn chìa khóa", "xoay chìa khóa",
                    "vặn khóa", "mở khóa", "mở ổ khóa",
                    "insert the key", "inserts the key",
                    "insert a key", "turn the key",
                    "turns the key", "unlock the",
                    "unlocks the", "unlock with", "unlocks",
                    "unlocks it", "unlocking")),
    ("OPEN_WALLET", ("mở ví", "mở bóp", "open the wallet",
                     "open wallet")),
    ("CLOSE_WALLET", ("đóng ví", "gấp ví", "đậy ví", "close the wallet",
                      "close wallet")),
    # Generic open/close (a door, box, lid): the wallet phrases
    # above win for wallets. Bare "mở" is NOT a rule: "mở rộng"
    # (widen, a camera verb) must never compile to OPEN.
    ("OPEN", ("mở cửa", "mở hộp", "mở nắp", "mở túi", "mở ra",
             "mở cổng", "mở thư", "mở sách", "mở phong bì",
             "open the", "open a", "opens", "opened", "opening",
             "unrolls", "unroll", "unrolling", "opens it",
             "opens the", "opens a", "open up", "mở banh ra")),
    ("CLOSE", ("đóng cửa", "đóng hộp", "đóng nắp", "đóng lại",
              "đóng túi", "đóng cổng", "close the", "close a",
              "closes", "closed", "closing", "closes it",
              "closes the", "closes a", "shuts", "shut",
              "shutting")),
    ("TAKE_OUT", ("lấy ví từ", "lấy từ túi", "móc ví", "móc từ túi",
                  "rút ví", "take out", "pull out", "takes out",
                  "takes it out", "pulls out", "rút ra", "móc ra",
                  "lôi ra")),
    ("PUT_AWAY", ("cất ví", "cất vào túi", "bỏ ví vào", "bỏ vào túi",
                  "put away", "put back", "puts away", "put it away",
                  "stores", "store", "storing", "stored",
                  "stores it", "puts it away", "cất đi", "cất giữ",
                  "cất vào tai", "cất bên tai")),
    ("RELEASE", ("đặt xuống", "để xuống", "đặt bút xuống",
                 "đánh rơi", "làm rơi", "rơi khỏi tay",
                 "tuột khỏi tay", "đặt lên", "đặt vào", "đặt trên",
                 "để lại", "bỏ lại", "left behind",
                 "put down", "set down", "place down", "lay down",
                 "places", "placed", "placing", "sets down",
                 "set down", "puts down", "put it down",
                 "puts it down", "sets it down",
                 "leaves behind", "leaving behind")),
    ("CARRY", ("túi dao động", "đeo túi", "mang túi", "vác túi",
               "vác", "mang theo", "carry", "carrying", "carries",
               "carried", "carries it", "bears", "bear",
               "bearing", "mang vác", "gánh", "gánh vác")),
    ("HOLD_PEN", ("cầm bút", "cầm lấy bút", "hold the pen",
                  "hold a pen", "grip the pen")),
    # Hammer work (Test F): the phrases name the TOOL or the strike,
    # never just the place -- "lò rèn" (the forge) alone must NOT
    # match, or "bước vào lò rèn" (entering the forge) would compile
    # to hammering instead of walking. Bare "rèn" is likewise
    # excluded: it appears in the location name. A generic "working
    # around the forge" sentence stays UNCLEAR (honest: it names no
    # executable action); the specific hammer sentence in the same
    # shot compiles.
    ("HAMMER_STRIKE", ("nâng búa", "đập búa", "gõ búa", "vung búa",
                       "đóng búa", "dập búa", "búa đập", "búa gõ",
                       "rèn kim loại", "rèn vũ khí", "đập đe",
                       "gõ đe", "đập xuống đe", "hammer",
                       "hammering", "smithing", "strike the anvil",
                       "hit the anvil", "swing the hammer")),
    ("HAND_OVER", ("đưa cho", "trao cho", "đưa về phía",
                   "đưa đơn", "trao đơn", "trao tay", "chuyển giao",
                   "bàn giao", "hand over", "give the", "gives",
                   "gave", "giving", "hands over", "hands him",
                   "hands her", "hands the", "hands it", "shares",
                   "share", "sharing", "delivers", "deliver",
                   "delivering", "delivered", "gives the",
                   "gives him", "gives her", "gives it",
                   "trao tặng", "ban tặng", "phát cho",
                   "phát tặng")),
    # Receiving: the receiver side of a transfer. "nhận ra" /
    # "nhận thấy" (realize/notice) and "thừa nhận" (admit) are NOT
    # receives -- the _RECEIVE_EXCLUSIONS guard in _classify vetoes
    # them after the phrase match.
    ("RECEIVE_PROP", ("nhận bằng tay", "nhận lấy", "đón lấy",
                      "nhận", "receive", "receives", "received",
                      "receiving", "receives it", "đón nhận")),
    ("WALK_MUD", ("bước qua lối đi đầy bùn", "lội bùn", "lội",
                  "đi qua bùn", "bước qua bùn", "di chuyển khó khăn",
                  "giày lún", "lún nhẹ", "walk through mud",
                  "wade through mud", "wades", "wade", "wading",
                  "slogs", "slog", "trudges", "trudge",
                  "lội nước", "lội qua")),
    ("MARCH", ("hành quân", "đi giữa đội hình", "march", "marching",
              "marches", "advances", "advance", "advancing",
              "advanced", "tiến lên", "tiến tới", "tiến vào")),
    ("BROW_RAISE", ("nhướng mày", "nhướn mày", "raise an eyebrow",
                    "raise eyebrows", "raised brow",
                    "raises one eyebrow", "raise one eyebrow",
                    "raises an eyebrow", "raises eyebrow",
                    "raised eyebrow", "raised eyebrows",
                    "nhướng một bên lông mày",
                    "nhướn một bên lông mày", "nhướng lông mày",
                    "arches an eyebrow", "arches eyebrow",
                    "lifts an eyebrow", "nhướng một bên mày")),
    ("BLINK", ("chớp mắt", "nháy mắt", "blink", "blinking",
               "blinks", "blinked", "winks", "wink", "winking",
               "winks at", "chớp mắt chậm rãi")),
    ("EXPRESSION_HOLD", ("giữ biểu cảm", "giữ vẻ", "giữ nét mặt",
                         "hold the expression")),
    # Shield: both arms interposed as a guard. Checked BEFORE
    # RAISE_HAND ("giơ tay") and COVER_FACE ("che mặt"): shield
    # phrasing contains both ("giơ hai tay che chắn"). Only
    # multi-word shield phrases match -- bare "chắn" would fire
    # on "chắc chắn" (certainly), and bare "che" is not a pose.
    ("SHIELD", ("che chắn", "giơ tay che", "giơ hai tay che",
                "đưa tay che", "đưa hai tay che", "lấy thân che",
                "dùng thân che", "lấy mình che", "đứng chắn",
                "chắn trước mặt", "chắn phía trước", "làm lá chắn",
                "giơ khiên", "dựng khiên", "giơ khiên chắn",
                "shield", "raise shield", "hold up a shield",
                "hold up shield", "shields", "shielding",
                "shielded")),
    ("REACT", ("giật mình", "vai co lại", "cúi người theo phản xạ",
               "theo phản xạ", "rùng mình", "startle", "flinch",
               "recoil", "recoils", "recoiled", "flinches",
               "flinched", "startles", "startled", "giật nảy",
               "giật bắn", "giật thót",
               # Round 27: bare "reacts" (Wukong SC17 -- Laojun
               # reacts to the furnace) is the general reaction
               # beat; the primitive is a visible startle.
               "reacts", "react", "reacting")),
    ("HEAD_TILT", ("hơi cúi đầu", "cúi đầu", "ngẩng đầu", "nghiêng đầu",
                   "cúi mặt", "ngẩng mặt", "gục đầu", "bow the head",
                   "raise the head", "tilt the head", "lowers head",
                   "lowers his head", "lowers her head",
                   "raises head", "raises his head",
                   "raises her head", "lifts head", "lifts his head",
                   "tilts head", "tilts his head", "tilts her head",
                   "bows head", "bows his head", "bows her head",
                   "bow his head", "bow her head", "cúi đầu xuống",
                   "ngẩng đầu lên", "ngẩng cao đầu", "cúi gằm",
                   "ngẩng đầu nhìn lên")),
    ("RAISE_HAND", ("đưa một tay lên", "đưa tay lên", "giơ tay",
                    "giơ một tay", "raise a hand", "raise hand",
                    "raises hand", "raises his hand",
                    "raises her hand", "raises a hand",
                    "raises right hand", "raises left hand",
                    "raises open hand", "raise open hand",
                    "raises an open hand", "lifts open hand",
                    "lifts hand", "lifts his hand", "lifts her hand",
                    "holds up hand", "holds up his hand",
                    "holds up her hand", "holds up a hand",
                    "raises staff", "raises his staff",
                    "lifts staff", "giơ tay lên", "nâng tay",
                    "giơ cao tay", "giơ tay lên cao",
                    "đưa tay lên cao")),
    # Bare "quỳ" (kneel) is NOT a pickup: kneeling to pray is a
    # posture, and compiling it to KNEEL_PICK would stage a ground
    # pickup the script never directed (the same error class as the
    # Hitler contamination). Only kneel + pickup phrasing matches.
    ("KNEEL_PICK", ("cúi xuống nhặt", "cúi nhặt", "quỳ xuống nhặt",
                    "quỳ nhặt", "nhặt lên",
                    "nhặt", "pick up from the ground",
                    "kneels to pick", "kneel to pick",
                    "kneels down to pick", "quỳ xuống lấy")),
    ("BEND_PICK", ("cúi xuống lấy", "cúi lấy",
                   "bend down to pick", "bends down to pick",
                   "bend down and pick", "bends down and picks",
                   "bends to pick", "bend to pick")),
    # Kneel (Round 27): kneeling WITHOUT picking anything up.
    # KNEEL_PICK / BEND_PICK above win for kneel/bend + pickup
    # phrasing, so a prayer kneel never stages a ground pickup.
    ("KNEEL", ("kneels", "kneel", "kneeling", "knelt",
               "kneels down", "kneel down", "quỳ", "quỳ xuống",
               "quỳ gối", "quỳ trước", "quỳ lạy", "quỳ rạp")),
    # Crouch: torso bends WITHOUT picking anything up. KNEEL_PICK
    # (any "nhặt") and REACT ("theo phản xạ") are checked before
    # this rule, so a pickup or a flinch never becomes a crouch.
    ("CROUCH", ("cúi người tránh", "cúi người xuống", "cúi thấp người",
               "hạ thấp người", "ngồi xổm", "cúi người",
               "khom người né", "khom người tránh",
               "khom lưng né", "khom lưng tránh",
               "crouch", "duck down", "bend down", "bends down",
               "bend over", "bends over", "bending down",
               "crouches", "crouching", "crouched", "crouch down",
               "squats", "squat", "squatting", "squatted",
               "khom lưng", "khom người", "cúi khom",
               "bends knees", "bend knees", "bends his knees",
               "bends her knees", "hạ thấp trọng tâm")),
    ("PICK_UP", ("cầm lên", "cầm lấy", "nhấc lên", "lấy lên",
                 "pick up", "pickup", "take hold", "picks",
                 "picked", "picking", "picks up", "picked up",
                 "picking up", "takes hold of", "snatches",
                 "snatch", "snatching", "snatched", "nhặt lấy",
                 "vơ lấy")),
    ("HOLD", ("cầm", "giữ chặt", "nắm chặt lấy", "nắm chặt",
              "nắm lấy", "nắm tay", "hold", "holding", "holds",
              "held", "holds it", "holds steady", "hold steady",
              "grips", "grip", "gripping", "gripped", "grasps",
              "grasp", "grasping", "clutches", "clutch",
              "clutching", "giữ yên", "giữ lấy", "ôm chặt",
              "ôm lấy")),
    ("SIT_DOWN", ("ngồi xuống", "ngồi", "sit down", "sit",
                  "sits", "sat", "sitting", "sits down",
                  "sits on", "sat down", "ngồi lên", "ngồi phịch",
                  "ngồi bệt", "ngồi vào ghế")),
    ("STAND_UP", ("đứng dậy", "đứng lên", "stand up",
                  "stands up", "standing up", "rises", "rise",
                  "rising", "rose", "gets up", "get up", "got up",
                  "đứng phắt dậy", "bật dậy", "ngồi dậy",
                  "rises to his feet", "rises to her feet")),
    ("BOARD", ("lên xe buýt", "lên xe", "bước lên xe",
              "board the", "boarding", "boards", "boarded",
              "gets on", "gets aboard", "lên thuyền", "lên tàu",
              "lên đò", "bước lên thuyền")),
    ("RUN", ("chạy tới", "chạy đến", "lao tới", "chạy", "run",
             "running", "runs", "ran", "sprints", "sprint",
             "sprinting", "dashes", "dash", "dashing", "chases",
             "chase", "chasing", "chased", "gives chase",
             "give chase", "flees", "flee", "fleeing", "fled",
             "đuổi theo", "chạy trốn", "bỏ chạy",
             "chạy thục mạng", "chạy vội", "takes off",
             "took off", "chạy ào", "chạy ùa")),
    ("TURN", ("quay sang", "quay lại", "quay đầu", "quay người",
              "quay", "turn around", "turn to", "turns",
              "turned", "turning", "turns toward", "turns to",
              "turns back", "turns around", "turns away",
              "turns towards", "xoay người", "xoay lại",
              "xoay sang", "quay về phía", "quay mặt về",
              "quay đầu lại", "quay lưng lại", "quay phắt")),
    ("LOOK_AT", ("quay mắt", "nhìn quanh", "nhìn về", "nhìn sang",
                 "nhìn vào", "nhìn", "liếc", "ngó", "look at",
                 "look toward", "look", "gaze", "looks",
                 "looked", "looking", "looks at", "looks toward",
                 "looks towards", "looks up", "looks down",
                 "looks around", "looks back", "looks over",
                 "looks into", "looks onto", "watches",
                 "watching", "watched", "stares", "stare",
                 "staring", "stared", "stares at", "surveys",
                 "survey", "surveying", "surveyed", "gazes",
                 "gazing", "glances", "glance", "glancing",
                 "glanced", "peeks", "peek", "peeking",
                 "peeked", "nhìn chằm chằm", "dõi theo",
                 "nhìn đăm đăm", "ngó nghiêng", "liếc nhìn",
                 "liếc mắt", "nhìn thẳng", "nhìn xa xăm")),
    ("STOP", ("dừng bước", "dừng lại", "dừng chân", "dừng", "stop",
              "halt", "stops", "stopped", "stopping", "halts",
              "halted", "pauses", "dừng khựng", "đứng lại")),
    ("WALK", ("đi bộ", "bước đi", "đi ngang", "đi qua", "đi tới",
              "bước đến", "bước", "đi", "di chuyển", "walk",
              "walking", "stroll", "walks", "walked", "enters",
              "enter", "enters the", "enters a", "approaches",
              "approach", "approaching", "approached", "departs",
              "depart", "departing", "departed", "leaves",
              "leave", "leaving", "left the", "left for",
              "exits", "exit", "exiting", "exited", "emerges",
              "emerge", "emerging", "emerged", "arrives",
              "arrive", "arriving", "arrived", "heads",
              "heading", "headed", "heads toward", "heads to",
              "heads for", "heads off", "heads out", "heads back",
              "gathers", "gather", "gathering", "gathered",
              "tập hợp", "tụ tập", "tụ họp", "bước vào",
              "đi vào", "tiếp cận", "rời đi", "rời khỏi",
              "tiến vào", "đi ra", "ra khỏi", "đi tới nơi",
              "tới nơi", "đi dạo", "dạo bước", "đi ngang qua",
              "đi vòng quanh", "passes", "pass", "passing",
              "passed", "passes through", "pass through",
              "goes", "go", "going", "went", "goes to",
              "goes past", "moves", "move", "moving", "moved",
              "moves to", "moves toward", "moves past",
              "walks past", "walks toward", "walks away",
              "walks in", "walks out", "walks along",
              "walks around", "walks up", "walks down",
              "walks over", "walks through", "đi dọc",
              "đi quanh", "đi lên", "đi xuống", "đi về",
              "đi lại", "đi tuần", "đi khập khiễng")),
    ("POINT", ("chỉ tay", "chỉ", "point", "points",
               "pointed", "pointing", "points at", "points to",
               "points toward", "chỉ vào", "chỉ về",
               "chỉ tay vào", "chỉ thẳng",
               # Round 27: "indicates PROP_..." (Wukong court
               # scenes) is a pointing gesture at the prop.
               "indicates", "indicate", "indicating")),
    # Bare "với" is NOT a reach verb: it is the preposition "with"
    # ("trả lời với vẻ thờ ơ" = answer indifferently). Only the
    # "với lấy / với tới" grasp forms reach.
    ("REACH", ("với lấy", "với tới", "vươn tay", "vươn tới",
               "reach", "reaches", "reached", "reaching",
               "reaches toward", "reaches for", "reaches out",
               "reaches up", "vươn tay ra", "với tay",
               "vươn tay tới")),
    ("WAVE", ("vẫy tay", "vẫy", "wave", "waving", "waves",
               "waved", "waves at", "waves to", "vẫy tay chào",
               "vẫy gọi", "vẫy vẫy")),
    ("NOD", ("gật đầu", "gật", "nod", "nods", "nodded",
              "nodding", "nods eagerly", "gật gù",
              "gật đầu lia lịa")),
    ("SHRUG", ("nhún vai", "shrug", "shrugs", "shrugged",
                "shrugging")),
    ("COVER_FACE", ("che mặt", "ôm mặt", "úp mặt", "cover face",
                    "covers face", "covers his face",
                    "covers her face", "covers their face",
                    "buries face", "buries his face",
                    "hides face", "hides his face",
                    "lấy tay che mặt", "che mặt lại")),
    ("BREATHE", ("hít một hơi", "hít thở", "hít sâu", "hít vào",
                 "hít", "thở nhẹ", "thở dài", "thở", "breathe",
                 "sigh", "breath", "sighs", "sighing", "sighed",
                 "takes a breath", "takes a deep breath",
                 "inhales", "inhale", "exhales", "exhale",
                 "thở phào", "thở hắt", "lowers shoulders",
                 "lowers his shoulders", "drops shoulders",
                 "shoulders slump", "shoulders sag", "sags",
                 "slumps", "slumping", "hít thở sâu",
                 "thở dài thườn thượt")),
    ("WAIT", ("im lặng", "đợi", "chờ", "wait", "pause",
              "waits", "waiting", "waited", "remains", "remain",
              "remaining", "stays", "stay", "staying", "stayed",
              "lingers", "linger", "lingering", "ở lại",
              "ở yên", "đứng chờ", "chờ đợi")),
    ("IDLE", ("đứng yên", "đứng im", "đứng", "stand still", "idle",
              "stands", "standing", "stands on", "standing on",
              "stands there", "standing there", "đứng trên",
              "đứng đó", "đứng sừng sững", "đứng im lặng")),
]

# CRACK is an object-state rule (a stone cracks, a shell splits):
# it must survive the phenomenon/inanimate subject vetoes, which
# exist to stop CHARACTER-action steals. Derived from the rule
# table so the two can never drift apart.
_CRACK_PHRASES = dict(_CLASSIFICATION_RULES)["CRACK"]

# Object-state action types: changes to the world (a stone cracks,
# a device activates, light emits), not movements of a character
# body. All three share the OBJECT_STATE_CHANGED semantic in
# PRIMITIVE_MAP. When no character actor resolves for one of
# these, the sentence routes to the environment stage instead of
# failing the job with NO_ACTOR: there is no character the
# pipeline could have named, and the CRACK hoist above exists
# precisely so stone-crack sentences classify. (Wukong V4
# SC02_SH01 "PROP_001 cracks and separates magically" fated
# preflight until this rule landed, 2026-11-17.)
_OBJECT_STATE_TYPES = frozenset({"CRACK", "ACTIVATE", "EMIT"})

# "mở khóa" false friends: opening a course / thesis, never a lock.
_INSERT_KEY_EXCLUSIONS = (
    "khóa học", "khoá học", "khóa luận", "khoá luận",
)

# "nhận" false friends: cognition / admission, never a prop receive.
_SLASH_EXCLUSIONS = (
    # "chém gió" (shooting the breeze) is chatting, not slashing.
    "chém gió",
)

# Phase-2 false friends (Round 27). Each table vetoes one rule's
# match so a later rule / UNCLEAR handles the sentence -- the same
# guard pattern as _SLASH_EXCLUSIONS / _RECEIVE_EXCLUSIONS.
_JUMP_EXCLUSIONS = (
    # "nhảy múa" (dancing) is not a jump.
    "nhảy múa", "múa hát",
)
_TAP_EXCLUSIONS = (
    # Hammer/anvil work is HAMMER_STRIKE, never a light TAP: the
    # bare "gõ" in the TAP rule stole "gõ búa xuống đe" and broke
    # the hammer-shot bystander clearance (the tap_target
    # primitive does not swing the hammer).
    "búa", "đe", "hammer", "anvil", "smithing", "rèn",
)
_FALL_EXCLUSIONS = (
    # "falls asleep / falls silent" are states, not falls.
    "falls asleep", "fall asleep", "falling asleep",
    "falls silent", "fall silent", "ngủ thiếp đi",
    # Steal #10: "ngã ba/tư/rẽ" are road junctions, not falls
    # ("An đứng giữa ngã ba phố" -- standing at an intersection).
    "ngã ba", "ngã tư", "ngã năm", "ngã sáu", "ngã bảy",
    "ngã rẽ",
)
_BOW_EXCLUSIONS = (
    # The weapon "bow" (archery), never the bending gesture. Only
    # consulted when the matched phrase is bare "bow" -- "bows"
    # (the verb) never means the weapon.
    "bow and arrow", "draws the bow", "draws his bow",
    "draws her bow", "string the bow", "his bow", "her bow",
    "the bow", "cung tên", "giương cung", "bắn cung",
)
_EAT_EXCLUSIONS = (
    # "ăn mặc" (attire) and lip-biting are not eating.
    "ăn mặc", "bites lip", "bites his lip", "bites her lip",
    "cắn môi", "biting lip",
)
_PRESENT_EXCLUSIONS = (
    # "is/are/was present" (attendance) is not presenting.
    "is present", "are present", "was present", "were present",
    "có mặt",
)
_COUNT_EXCLUSIONS = (
    # "count on" (rely on) is not counting.
    "count on", "counting on", "counts on", "counted on",
    "trông cậy", "dựa vào",
)
_CHEER_EXCLUSIONS = (
    # "cheer up" (comfort) is not cheering.
    "cheer up", "cheers up", "cheering up", "động viên",
    "an ủi",
)
_SPIN_EXCLUSIONS = (
    # A body spin ("spins/twirls around", no object) is a turn,
    # not a prop spin. "spins the staff around" does not contain
    # these phrases (the object intervenes), so it still spins.
    "spins around", "spin around", "twirls around",
    "twirl around", "xoay người",
)
_HAND_OVER_EXCLUSIONS = (
    # "gives chase / gives up" are not handovers.
    "gives chase", "give chase", "giving chase",
    "gives up", "give up", "giving up", "give in", "gives in",
    "bỏ cuộc", "đầu hàng",
    # Round-27 probe fix: "flips her hand over" contains "hand
    # over" across the pronoun boundary -- a flip, never a
    # handover (FLIP_HAND claims it once HAND_OVER vetoes).
    "flip", "flips", "flipped", "flipping", "lật",
)

_PUSH_EXCLUSIONS = (
    # "đẩy trượt" (push-slide) is a SLIDE, not a shove: PUSH's
    # bare "đẩy" would otherwise claim it before SLIDE's rule.
    "đẩy trượt",
)

_LOOK_EXCLUSIONS = (
    # "looks like / looks as if" (resemblance) is not a gaze.
    "looks like", "look like", "looking like",
    "looks as if", "look as if", "trông giống",
    "trông như",
)

_WALK_EXCLUSIONS = (
    # "passes away" (dies) is not locomotion.
    "passes away", "pass away", "passing away",
    "qua đời", "từ trần",
)


_COVER_FACE_PHRASES = (
    # Covering the face is the primary gesture; a laugh or cry in
    # the same sentence is the expression, not the action --
    # "Anh che mặt khóc" is COVER_FACE, not CRY.
    "che mặt", "úp mặt", "covers his face", "covers her face",
    "covers face", "cover his face", "cover her face",
    "hide his face", "hide her face", "hides his face",
    "hides her face",
)

_LAUGH_EXCLUSIONS = _COVER_FACE_PHRASES + (
    # A smile being hidden or suppressed is not a laugh --
    # "quay mặt đi để giấu nụ cười" is a TURN, not LAUGH.
    # "tiếng cười" (the sound of laughter) is AUDIO, not LAUGH.
    "nụ cười", "giấu nụ cười", "nén cười", "nhịn cười",
    "cố nén cười", "nén nụ cười", "hide a smile",
    "hides a smile", "hidden smile", "suppress a smile",
    "suppresses a smile", "stifle a laugh", "stifles a laugh",
    "tiếng cười",
)

_CRY_EXCLUSIONS = _COVER_FACE_PHRASES + (
    # "tiếng khóc" (the sound of crying) is AUDIO, not CRY.
    "tiếng khóc",
)

_READ_EXCLUSIONS = (
    # Legibility is not reading -- "Giữ bản đồ dễ đọc" (keep the map
    # legible) is a map note, not a character READ.
    "dễ đọc", "khó đọc", "readable", "legible", "illegible",
)


_RECEIVE_EXCLUSIONS = (
    "nhận ra", "nhận thấy", "nhận xét", "thừa nhận", "công nhận",
    "nhận được tin", "nhận định",
    # Abstract objects: receiving dominion, responsibility or a
    # mission is not receiving a prop ("Mỗi người nhận một phần
    # quyền cai quản"). Bare "quyền" is NOT excluded: "quyền
    # trượng" (scepter) is a prop receive.
    "quyền cai quản", "quyền lực", "trách nhiệm", "nhiệm vụ",
)


# Bare-"lấy" fallback vocabulary: generic graspable-object nouns
# (the PROP_KIND_NOUNS vocabulary minus furniture and single-letter
# nouns, plus the tool/weapon kinds the table does not list). A
# sentence with "lấy" + one of these nouns and no earlier rule match
# is a TAKE (PICK_UP) -- e.g. "Lấy bút trên bàn" (the normative
# PICK_FROM_SURFACE example), which no verb-phrase rule matches.
# Exclusions veto the idioms where "lấy" is not a grasp verb.
_TAKE_OBJECTS = tuple(sorted(
    {noun for kind, nouns in PROP_KIND_NOUNS.items()
     if kind not in ("chair", "desk") for noun in nouns
     if len(noun) > 1}
    | {"búa", "hammer", "đinh ba", "trident", "mũ sắt", "helmet",
       "lõi", "core"}))
_TAKE_EXCLUSIONS = (
    "lấy làm", "lấy vợ", "lấy chồng", "lấy cớ", "lấy lòng",
    "lấy lệ", "lấy danh",
)


# Abstract senses of "nâng" that are never lifts: upgrade, raise
# (a standard), support, cherish, elevate. The bare-"nâng" fallback
# vetoes any sentence containing one of these phrases.
_LIFT_EXCLUSIONS = (
    "nâng cấp", "nâng cao", "nâng đỡ", "nâng niu", "nâng tầm",
)


# Gait/quality notes: sentences that describe HOW a locomotion or
# action is performed rather than a new action. They compile to the
# scene's current locomotion type with a gait_note flag, so the
# requirement is visible to the animation stage instead of dropped.
_GAIT_NOTE_PHRASES = (
    "chuyển động theo bước chân", "chuyển động đúng chu kỳ",
    "bước lệch pha", "tay và chân chuyển động",
    "chuyển động tự nhiên", "tay chuyển động",
    "cơ thể nghiêng để giữ thăng bằng", "giữ thăng bằng",
)

# Phenomenon subjects: sentences whose SUBJECT is a non-character
# phenomenon ("Điện chạy nhẹ quanh cánh tay" -- electricity running
# around the arm, a VFX description) must never compile to a
# character action ("chạy" -> RUN would make the character run).
# The guard requires the phenomenon phrase at the START of the
# sentence (the subject position); the same noun as an object
# ("Zeus nhận tia sét") is unaffected. "tiếng" (sound) is excluded:
# the AUDIO non-character rules already own sound subjects.
_PHENOMENON_SUBJECTS = (
    "điện", "ánh sáng", "lửa", "khói", "bóng tối", "tia sét",
    "tia chớp", "gió", "mưa", "nước", "bóng",
    # Wukong V4 preflight (2026-11-17): English phenomenon and
    # unnamed-collective subjects classified as character actions
    # and fated the job via NO_ACTOR -- "Clouds gather above
    # mountain", "seasonal changes pass around stationary
    # mountain", "A stylized time passage precedes ...",
    # "celestial figures surround CHAR_001", "Celestial court
    # reacts to ...". Head-match only, like the rest of the
    # table; the multi-word collective heads never name a
    # declared character. ("cloud" as a head trades against a
    # hypothetical character named Cloud; no script has one --
    # the same class of trade-off as the "bóng" guard below.)
    "cloud", "clouds", "mây",
    "seasonal changes", "seasons",
    "time passage", "stylized time passage",
    "celestial figures", "celestial court",
)


# Sentence-initial inanimate subjects: depiction elements and objects
# are never character actors -- "Các biểu tượng biến mất" (the symbols
# disappear) is not a character VANISH, and "Món quà tặng ... nằm trên
# bàn" (the gift lies on the table) is not a character LIE_DOWN. The
# check is sentence-initial only: "Bé Na nhận quà tặng" (receives a
# gift) still classifies, because the gift is the object, not the
# subject. Routed to UNCLEAR (not ENVIRONMENT): nothing happens.
_INANIMATE_SUBJECTS = (
    "biểu tượng", "các biểu tượng", "ký hiệu", "các ký hiệu",
    "món quà", "quà tặng", "hình ảnh", "chữ",
    "symbol", "symbols", "the symbols", "text",
    # Round-27: bare "xuất hiện" (APPEAR) stole prop/effect
    # subjects the sentence-initial veto missed behind leading
    # quantifiers ("Năm chiếc nôi...", "Ba biểu tượng...").
    "nôi", "hòn đá", "tia điện",
    # Steal #9: bare "nằm" (LIE_DOWN) claimed stone subjects
    # ("Viên đá nằm trên đe." -- the stone lies on the anvil).
    # The "đá" homonym family is an inanimate subject, never a
    # character lying down.
    "viên đá", "tảng đá", "khối đá", "cục đá",
)

# Words that may precede a subject without changing it: numerals,
# quantifiers and inanimate classifiers. Stripping a leading run
# of these before the phenomenon/inanimate checks lets "Một hình
# ảnh..." and "Năm chiếc nôi..." veto exactly like the bare
# subjects do. Character nouns ("vị thần", "bóng dáng",
# "cyclopes") are not in either veto table, so stripping never
# vetoes a character sentence.
_LEADING_QUANTIFIERS = (
    "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám",
    "chín", "mười", "mấy", "vài", "các", "những", "mỗi", "mọi",
    "chiếc", "cái", "hòn", "tia", "bức", "tấm", "ngọn", "viên",
    "quả", "sợi", "đám", "làn", "vệt", "chùm", "dải",
    "a", "an", "the", "one", "two", "three", "four", "five",
)


def _strip_leading_quantifiers(normed):
    words = normed.split(" ")
    idx = 0
    while idx < len(words) and words[idx] in _LEADING_QUANTIFIERS:
        idx += 1
    return " ".join(words[idx:]) if idx else normed


# Director's-note prefixes: a sentence that OPENS by refusing to
# depict something is a content instruction, not an action --
# "Không mô tả trực diện hành động nuốt trẻ em" must never compile
# to SWALLOW. Checked sentence-initially, before the display verbs;
# the clause splitter lets a real action clause beside such a note
# still compile.
_META_NOTE_PREFIXES = (
    "không mô tả", "không miêu tả", "không thể hiện",
    "không hiển thị", "không nên mô tả",
    "do not depict", "do not show",
)


# Non-character categories, checked when no action rule matches.
_NON_CHARACTER_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("MAP", ("bản đồ", "quốc gia", "biên giới", "tuyến di chuyển",
             "tuyến đường", "đường kết nối", "đường nối", "kết nối",
             "làm nổi bật", "khu vực", "vị trí",
             "map", "country", "border", "route")),
    ("CAMERA", ("camera", "cận cảnh", "mở rộng", "góc quay",
                "quay cận", "zoom", "pan")),
    ("ENVIRONMENT", ("chiến hào", "khói", "mưa", "nước đọng",
                     "vũng bùn", "xuất hiện", "hiển thị",
                     "trench", "smoke", "rain", "puddle")),
    ("AUDIO", ("tiếng pháo", "tiếng nổ", "tiếng", "sound of")),
    ("DIALOGUE", ("trả lời", "đáp lời", "nói", "answer", "reply",
                  "respond")),
    ("COSTUME_STATE", ("quần áo", "trang phục", "bám bùn", "ướt",
                       "mặc", "áo khoác", "đội mũ",
                       "costume", "clothes", "wearing", "wears",
                       "dressed in")),
]

_SENTENCE_SPLIT_RE = re.compile(r"[.!?;\n]+")
_WORD_SPLIT_RE = re.compile(r"[^\w']+", re.UNICODE)


# --- Clause splitting (Round 27) --------------------------------------
# One ACTION sentence often directs several beats ("closes his hand,
# slowly opens it and looks up"). Before Round 27 the compiler took
# the FIRST matching rule for the whole sentence and dropped the
# rest -- the main reason Wukong compiled at 6%. _split_clauses
# splits a sentence at conjunction / comma boundaries ONLY when
# both sides independently classify to an action type (the
# self-validating property): a split can never produce fewer events
# than the unsplit sentence, compound subjects ("CHAR_001 and
# CHAR_013 exchange blows") never split (the bare subject does not
# classify), appositives never split, and discontinuous verb
# phrases never split inside themselves (the orphan fragment does
# not classify). Camera / environment / audio clauses are NOT split
# off: a mixed sentence keeps its first-match action compile, and
# no noise unsupported entry is manufactured for the camera part.
# A sentence that does not split behaves EXACTLY as before.
_CLAUSE_MARKERS = (
    ", and ", " and then ", ", then ", " and ",
    " và rồi ", ", rồi ", " rồi ", " và ",
    ", sau đó ", " sau đó ", " while ", " trong khi ", ", ",
)

# A split that would yield more than this many clauses from one
# sentence stops splitting the remainder: durations below
# MIN_EVENT_SEC would overflow the shot span.
_MAX_CLAUSES_PER_SENTENCE = 8


def _resolves_to_action(fragment: str) -> bool:
    """True when the fragment classifies to an action type."""
    action_type, _category, _notes, _match = _classify(
        _normalize(fragment), {"locomotion": None, "seated": False})
    return action_type is not None


def _split_clauses(sentence: str, _budget: int = _MAX_CLAUSES_PER_SENTENCE
                   ) -> list[str]:
    """Split one ACTION sentence into sequentially played clauses.

    Returns [sentence] when no validated split exists. Clauses keep
    the original wording (no text is invented); the caller yields
    each clause as its own directive with the same shot/line, and
    the compiler's carry-actor mechanism resolves actor-less
    follow-up clauses ("and looks up") to the previous actor.
    """
    text = (sentence or "").strip()
    if _budget <= 1 or not text:
        return [text] if text else []
    lowered = text.lower()
    candidates: list[tuple[int, int]] = []
    for marker in _CLAUSE_MARKERS:
        start = 0
        while True:
            pos = lowered.find(marker, start)
            if pos < 0:
                break
            candidates.append((pos, len(marker)))
            start = pos + 1
    # Leftmost boundary first; at one position the longest marker
    # wins (", and " beats ", ").
    candidates.sort(key=lambda c: (c[0], -c[1]))
    seen: set[int] = set()
    for pos, length in candidates:
        if pos in seen:
            continue
        seen.add(pos)
        left = text[:pos].strip(" \t")
        right = text[pos + length:].strip(" \t")
        if not left or not right:
            continue
        if not (_resolves_to_action(left)
                and _resolves_to_action(right)):
            continue
        left_clauses = _split_clauses(left, _budget - 1)
        right_clauses = _split_clauses(
            right, _budget - len(left_clauses))
        return left_clauses + right_clauses
    return [text]


# --- Mutual-combat exchange (Round 27) ---------------------------------
# "A and B exchange blows" is TWO strikes (A->B, B->A), not one.
# The first pass expands such a clause into two planned events
# sharing the original directive text (provenance stays honest);
# the strike verb is SLASH when a weapon is named, else PUNCH.
# When two actors do not resolve, the clause falls through to the
# normal path (SLASH's "exchange blows" phrase).
_EXCHANGE_PHRASES = (
    "exchange blows", "exchange weapon blows", "trade blows",
    "trading blows", "trao đổi đòn", "đánh qua đánh lại",
    "đánh đi đánh lại", "quần thảo", "giao đấu",
    "đấu qua đấu lại", "đánh nhau", "đánh lộn",
    "fight each other", "fights each other",
    "fighting each other",
)

_WEAPON_WORDS = (
    "weapon", "staff", "sword", "blade", "spear", "axe", "mace",
    "trident", "gậy", "kiếm", "đao", "vũ khí", "thương", "búa",
    "đinh ba", "rìu", "chùy", "côn", "giáo", "kích",
)

# Hit-stated wording: a THROW/FIRE pairs a hit reaction ONLY when
# the directive says the projectile lands ("ném trúng", "hits").
# A bare throw may miss; pairing a reaction would invent a hit.
_HIT_STATED_PHRASES = (
    "trúng", "hits", "hit", "strikes", "struck", "strike",
    "đánh trúng", "bắn trúng", "ném trúng", "hits the",
    "hits his", "hits her",
)

# Knockback distance (fixed staging px, the dodge precedent) by
# strike type, stamped on auto-paired HIT_REACT events. The
# renderer moves the staging tracker by the same amount, so the
# knocked-back character stays knocked back.
_KNOCKBACK_PX = {"PUNCH": 40.0, "KICK": 70.0, "SLASH": 55.0,
                 "THRUST": 55.0}


def _normalize(text: str) -> str:
    lowered = (text or "").lower().replace("’", "'")
    return " ".join(_WORD_SPLIT_RE.split(lowered)).strip()


def _tokens(text: str) -> list[str]:
    return [t for t in _WORD_SPLIT_RE.split(
        (text or "").lower().replace("’", "'")) if t]


def _has_phrase(normed: str, phrase: str) -> bool:
    """Word-boundary phrase match on normalised text."""
    if not phrase:
        return False
    pattern = r"(?:^| )" + re.escape(phrase) + r"(?: |$)"
    return re.search(pattern, normed) is not None


def _phrase_pos(normed: str, phrase: str):
    """Start index of the phrase itself in normalised text (the
    character after the leading boundary space), or None."""
    if not phrase:
        return None
    m = re.search(r"(?:^| )" + re.escape(phrase) + r"(?: |$)", normed)
    if m is None:
        return None
    return m.start() + (1 if m.group(0).startswith(" ") else 0)


def _has_any(normed: str, phrases) -> bool:
    return any(_has_phrase(normed, p) for p in phrases)


def _matching_phrase(normed: str, phrases):
    """First phrase (in listed order) matching the text, or None."""
    for phrase in phrases:
        if _has_phrase(normed, phrase):
            return phrase
    return None


# --- Package reading -----------------------------------------------------

def _first_person_info(package: dict) -> dict:
    """{enabled, primary_character} from any meta shape the adapter
    emits: ``v1_meta`` / ``v1_first_person`` / ``meta``."""
    info = {"enabled": False, "primary_character": None}
    for key in ("v1_first_person", "v1_meta", "meta"):
        block = package.get(key) or {}
        if not isinstance(block, dict):
            continue
        mode = (block.get("storytelling_mode")
                or block.get("STORYTELLING_MODE") or "")
        primary = (block.get("primary_character")
                   or block.get("PRIMARY_CHARACTER"))
        if str(mode).upper() == "FIRST_PERSON_ROLEPLAY":
            info["enabled"] = True
            info["primary_character"] = primary
        elif primary and info["primary_character"] is None:
            info["primary_character"] = primary
    return info


def _character_index(package: dict):
    """(char_map, extras) for actor resolution.

    char_map: normalised-name-key -> identity id, from characters +
    v1_characters. extras: list of extras-group dicts (v1_extras /
    is_extra characters) for collective-noun resolution.
    """
    char_map: dict[str, str] = {}
    extras: list[dict] = []

    def _add(char: dict, is_extra: bool):
        ident = char.get("identity_id") or char.get("id")
        name = char.get("name") or ""
        if is_extra:
            extras.append(char)
        if not ident or not name:
            return
        normed = _normalize(name)
        char_map[normed] = ident
        # Last word of the name (e.g. "Minh" from "Anh Minh") and
        # the identity id itself are resolvable mentions.
        words = normed.split()
        if words:
            char_map.setdefault(words[-1], ident)
        char_map[_normalize(str(ident))] = ident
        # Identity-id tokens (e.g. "cyclops" from CHAR_CYCLOPS) are
        # resolvable mentions: script prose names a character by
        # its short id form ("Một Cyclops") where the declared NAME
        # is the plural/collective form ("Cyclopes"). Only for
        # non-extras characters (extras resolve via collective
        # nouns); never overrides a name-derived key.
        if not is_extra:
            id_tokens = str(ident).lower().replace("_", " ").split()
            if id_tokens and id_tokens[0] == "char":
                id_tokens = id_tokens[1:]
            for tok in id_tokens:
                if len(tok) >= 3:
                    char_map.setdefault(tok, ident)
        # Role words (e.g. "người lính" inside a two-word role name).
        if len(words) >= 2:
            char_map.setdefault(" ".join(words[:2]), ident)

    for char in package.get("characters") or []:
        if isinstance(char, dict):
            _add(char, bool(char.get("is_extra")))
    for char in package.get("v1_characters") or []:
        if isinstance(char, dict):
            _add(char, bool(char.get("is_extra"))
                 or str(char.get("identity_id", "")).startswith("CHAR_BACKGROUND"))
    for char in package.get("v1_extras") or []:
        if isinstance(char, dict):
            _add(char, True)
    return char_map, extras


def _extras_group_for(family: str, extras: list[dict]):
    """Extras group whose id/name/role/costume matches the family."""
    identity_words = _GROUP_FAMILIES[family]["identity"]
    for group in extras:
        hay = _normalize(" ".join(str(group.get(k) or "") for k in
                                  ("identity_id", "id", "name", "role",
                                   "costume")))
        if any(w in hay for w in identity_words):
            return group.get("identity_id") or group.get("id")
    return None


def _resolve_actor_mention(normed: str, char_map: dict,
                           extras: list[dict]):
    """Longest character-name / collective-group mention in the text.

    Collective mentions ("các binh lính", "đoàn binh lính", "người
    dân") resolve to extras groups BEFORE individual names, so the
    plural never steals the singular soldier's identity.
    Returns (actor_id, was_collective).
    """
    for family, spec in _GROUP_FAMILIES.items():
        for noun in spec["nouns"]:
            if _has_phrase(normed, noun):
                collective = _has_any(
                    normed, _COLLECTIVE_MARKERS) or noun in (
                        "binh lính", "tân binh", "người dân")
                if collective:
                    group_id = _extras_group_for(family, extras)
                    if group_id:
                        return group_id, True
    best = None
    for key, ident in char_map.items():
        if key and _has_phrase(normed, key):
            if best is None or len(key) > len(best[0]):
                best = (key, ident)
    if best is not None:
        return best[1], False
    return None, False


# Recipient-complement markers: "<marker> + <name>" at or after the
# transfer verb names the recipient, never the actor. Restricted to
# transfer sentences (HAND_OVER) -- "cho" also introduces purpose
# clauses ("cho chắc chắn") and permission ("cho phép"), which carry
# no character mention and therefore mark nothing. A marker BEFORE
# the verb never marks a recipient: "Cho tôi đưa cốc cho Cronus"
# ("let me give the cup to Cronus") has its recipient after the verb,
# and the pre-verbal pronoun is the subject.
_RECIPIENT_MARKERS = ("cho", "tặng", "đến", "tới", "to", "for")

# Action types whose event carries a character target (the
# target-eligible set compile_actions has always used -- unchanged).
_TARGET_ELIGIBLE = ("LOOK_AT", "TURN", "HAND_OVER", "POINT",
                    "REACH", "SHIELD",
                    # Round 22 (combat): aim-strikes resolve the
                    # struck character as the event target.
                    "PUNCH", "KICK", "SLASH", "THRUST", "THROW",
                    "FIRE",
                    # Round 27 (Phase 2): contact/grapple verbs
                    # resolve the other character as the target --
                    # the pairing post-pass keys the paired
                    # FREEZE/GRAPPLED events off target_id, and
                    # the renderer aims headbutt/push/grab at it.
                    "HEADBUTT", "PUSH", "GRAB", "GRAPPLE",
                    "IMMOBILIZE")  # SHIELD: the protected
# figure ("che chắn cho Bé Nam") is the event target, so the
# planner/renderer stages them in the shot.


def _find_mentions(normed, char_map, extras):
    """Character mentions with token spans.

    Returns [(start, end, ident, was_collective)] with overlaps
    resolved: the longest span wins at each position, collectives
    win ties (the previous global preference, kept positionally).
    Individual names come from char_map; collective group nouns
    resolve to extras groups under the same sentence-level
    collective test _resolve_actor_mention used.
    """
    tokens = normed.split()
    found = []
    for key, ident in char_map.items():
        if not key:
            continue
        ktoks = key.split()
        n = len(ktoks)
        if n == 0 or n > len(tokens):
            continue
        for i in range(len(tokens) - n + 1):
            if tokens[i:i + n] == ktoks:
                found.append((i, i + n, ident, False))
    has_marker = _has_any(normed, _COLLECTIVE_MARKERS)
    for family, spec in _GROUP_FAMILIES.items():
        for noun in spec["nouns"]:
            ntoks = noun.split()
            n = len(ntoks)
            if n == 0 or n > len(tokens):
                continue
            collective = has_marker or noun in (
                "binh lính", "tân binh", "người dân")
            if not collective:
                continue
            group_id = _extras_group_for(family, extras)
            if not group_id:
                continue
            for i in range(len(tokens) - n + 1):
                if tokens[i:i + n] == ntoks:
                    found.append((i, i + n, group_id, True))
    found.sort(key=lambda m: (m[0], -(m[1] - m[0]), not m[3]))
    kept = []
    for mention in found:
        if any(mention[0] < k[1] and k[0] < mention[1] for k in kept):
            continue
        kept.append(mention)
    return kept


def _verb_start(normed, match):
    """Token index of the classified verb head, or None.

    The head is the first word of the classification phrase ("đưa"
    in "đưa cho", "trao" in "trao ... cho", "lấy" in "lấy + ...").
    When the phrase is missing or its head word is not found, the
    caller falls back to whole-sentence order (documented
    degradation, never a guessed position).
    """
    phrase = (match or {}).get("phrase") or ""
    words = [w for w in str(phrase).split() if w.strip(" .+")]
    if not words:
        return None
    head = words[0]
    for i, tok in enumerate(normed.split()):
        if tok == head:
            return i
    return None


def resolve_sentence_roles(sentence, *, normed=None, char_map, extras,
                           action_type=None, match=None,
                           primary_character=None,
                           first_person_enabled=False, carry_actor=None):
    """Positional semantic role resolution for one directive sentence.

    Returns {"actor_id", "recipient_id", "target_id",
    "was_collective", "notes"}.

    The actor is the subject-slot occupant: the character mention,
    first-person pronoun, or generic subject ("nhân vật") CLOSEST
    BEFORE the classified verb head. A mention inside a recipient
    complement ("cho/tặng/đến/tới + name", at or after the transfer
    verb) is the recipient and can never be the actor; a
    first-person pronoun after the verb is the object, never the
    actor. Fallbacks, in order: the generic subject anywhere ->
    the shot's carried-over actor -> the primary character
    (first-person subject elision) -> None (no actor resolvable;
    the caller records NO_ACTOR).

    The previous rule -- longest name match over the whole
    sentence -- inverted giver and receiver ("Rhea đưa bọc khăn
    cho Cronus" resolved actor Cronus) and let the first-person
    default overwrite supporting characters ("Một Cyclops đưa tia
    sét cho Zeus" resolved actor Zeus). Position, not length,
    decides roles.
    """
    text = normed if normed is not None else _normalize(sentence)
    tokens = text.split()
    mentions = _find_mentions(text, char_map, extras)
    verb_at = _verb_start(text, match)
    notes = []

    # Recipient complements (transfer sentences only).
    recipient_id = None
    recipient_spans = []
    if action_type == "HAND_OVER":
        for i, tok in enumerate(tokens):
            if tok not in _RECIPIENT_MARKERS:
                continue
            if verb_at is not None and i < verb_at:
                continue
            for j in range(i + 1, min(i + 4, len(tokens))):
                if (first_person_enabled and primary_character
                        and tokens[j] in FIRST_PERSON_PRONOUNS):
                    recipient_id = primary_character
                    recipient_spans.append((j, j + 1))
                    notes.append(
                        "recipient is the primary character "
                        f"({tok} + first-person pronoun)")
                    break
                hit = next((m for m in mentions if m[0] == j), None)
                if hit is not None:
                    recipient_id = hit[2]
                    recipient_spans.append((hit[0], hit[1]))
                    notes.append(
                        f"recipient {recipient_id} ({tok} complement)")
                    break
            if recipient_id is not None:
                break

    def _in_recipient(start, end):
        return any(start < r_end and r_start < end
                   for r_start, r_end in recipient_spans)

    # Subject-slot candidates: mentions, first-person pronouns and
    # the generic subject, none of them inside a recipient span.
    candidates = []
    for start, end, ident, collective in mentions:
        if not _in_recipient(start, end):
            candidates.append((start, end, ident, collective))
    if first_person_enabled and primary_character:
        for i, tok in enumerate(tokens):
            if (tok in FIRST_PERSON_PRONOUNS
                    and not _in_recipient(i, i + 1)):
                candidates.append((i, i + 1, primary_character, False))
        for i in range(len(tokens) - 1):
            if (tokens[i] == "nhân" and tokens[i + 1] == "vật"
                    and not _in_recipient(i, i + 2)):
                candidates.append((i, i + 2, primary_character, False))

    actor_id = None
    was_collective = False
    if verb_at is not None:
        before = [c for c in candidates if c[1] <= verb_at]
        if before:
            # Closest to the verb wins: "Tôi thấy Chú Tư đưa..."
            # is Chú Tư's give, not the narrator's.
            start, _end, actor_id, was_collective = max(
                before, key=lambda c: c[0])
            notes.append(
                f"actor {actor_id} (subject mention at token {start})")
    elif candidates:
        start, _end, actor_id, was_collective = min(
            candidates, key=lambda c: c[0])
        notes.append(
            f"actor {actor_id} (earliest mention; verb unlocated)")

    if actor_id is None:
        if (first_person_enabled and primary_character
                and _has_phrase(text, "nhân vật")):
            actor_id = primary_character
            notes.append("generic subject 'nhân vật' resolved to "
                         "the primary character")
        elif carry_actor is not None:
            actor_id = carry_actor
            notes.append("actor carried over from the previous "
                         "sentence in this shot")
        elif first_person_enabled and primary_character:
            actor_id = primary_character
            notes.append("subject elision in FIRST_PERSON_ROLEPLAY: "
                         "actor defaults to the primary character")
        else:
            notes.append("no actor resolvable from the sentence, "
                         "the shot or the scene")

    # Target: the recipient for transfers; otherwise the earliest
    # non-actor mention, or a post-verbal first-person pronoun as
    # the object ("Chú Tư nhìn tôi" targets the primary character).
    target_id = None
    if action_type in _TARGET_ELIGIBLE:
        if action_type == "HAND_OVER":
            target_id = recipient_id
        else:
            others = [(s, e, ident) for (s, e, ident, _c) in mentions
                      if ident != actor_id
                      and not _in_recipient(s, e)]
            if others:
                target_id = min(others, key=lambda c: c[0])[2]
            elif (first_person_enabled and primary_character
                    and actor_id != primary_character):
                for i, tok in enumerate(tokens):
                    if (tok in FIRST_PERSON_PRONOUNS
                            and not _in_recipient(i, i + 1)
                            and (verb_at is None or i > verb_at)):
                        target_id = primary_character
                        notes.append("first-person pronoun as object "
                                     "resolved to the primary "
                                     "character")
                        break

    return {"actor_id": actor_id, "recipient_id": recipient_id,
            "target_id": target_id, "was_collective": was_collective,
            "notes": notes}


def resolve_first_person(text: str, primary_character: str | None) -> bool:
    """True when ACTION text uses a first-person pronoun (word-boundary
    match). The pronoun list is FIRST_PERSON_PRONOUNS."""
    if not primary_character:
        return False
    toks = set(_tokens(text))
    return bool(toks & set(FIRST_PERSON_PRONOUNS))


# Words that must never become prop match terms when extracted
# from a prop's own descriptive fields. A prop's INTERACTION text
# ("Cầm, tra vào ổ khóa, đánh rơi, nhặt lên") and DESCRIPTION
# ("Bức thư tay gấp ba") are full of verbs, classifiers, body
# parts and colours -- extracting them as terms made "tay đung
# đưa" match the letter (via 'tay') and "nhận bức thư bằng tay
# trái" match the key (via 'bằng'/'cầm'). Only NOUNS that name the
# prop may match. The curated PROP_KIND_NOUNS vocabulary bypasses
# this filter (it names kinds, not sentences); the filter applies
# to extracted tokens only.
_PROP_TERM_STOPWORDS = frozenset({
    # Classifiers / quantifiers.
    "chiếc", "cái", "con", "cây", "tấm", "tờ", "lá", "quyển",
    "cuốn", "bộ", "đôi", "cặp", "quả", "hạt", "viên", "hòn",
    "mảnh", "miếng", "sợi", "giọt", "loại",
    # Prepositions / particles / conjunctions.
    "bằng", "vào", "lên", "xuống", "từ", "cho", "với", "của",
    "ở", "trên", "dưới", "trong", "ra", "về", "đến", "tới",
    "qua", "theo", "như", "là", "và", "hoặc", "nhưng", "mà",
    "thì", "đã", "đang", "sẽ", "rất", "hơn", "nhất", "cũng",
    "còn", "chỉ", "mới", "lại", "nữa", "không", "chưa", "đừng",
    "hãy", "nên", "phải", "có", "được", "bị", "do", "vì", "nếu",
    "khi", "để",
    # Pronouns / people words.
    "tôi", "tao", "mày", "anh", "chị", "em", "ông", "bà", "cô",
    "chú", "bác", "nó", "hắn", "họ", "chúng", "mình", "ta",
    "người", "ai", "gì", "nào", "đâu",
    # Body parts (a "thư tay" is handwritten, not a hand).
    "đầu", "mặt", "mắt", "mũi", "miệng", "tai", "cổ", "vai",
    "lưng", "bụng", "chân", "tay", "ngón", "tóc", "da", "răng",
    "lưỡi", "gối", "khuỷu",
    # Colours / materials as bare words.
    "vàng", "đỏ", "xanh", "trắng", "đen", "nâu", "xám", "hồng",
    "tím", "cam", "bạc", "đồng", "sắt", "thép", "gỗ", "vải",
    "nhựa", "kim",
    # Common verbs (action words, never prop names).
    "cầm", "giữ", "lấy", "đặt", "mang", "đeo", "đưa", "nhận",
    "mở", "đóng", "đọc", "gấp", "tra", "đánh", "rơi", "nhặt",
    "nhấc", "nắm", "vác", "xách", "kéo", "đẩy", "quay", "nhìn",
    "đi", "đứng", "ngồi", "chạy", "bước", "nói", "cười", "khóc",
    "nghe", "thấy", "biết", "muốn", "thích", "làm", "chơi", "ăn",
    "uống", "ngủ", "thức", "mặc", "cởi", "rửa", "quét", "dọn",
    "cất", "bỏ", "tìm", "gặp", "gọi", "hỏi", "trả", "mua", "bán",
    "tặng", "mượn", "viết", "ký", "vẽ", "học", "dạy",
})

# Raw V1 record fields whose words may name a prop. INTERACTION
# lists actions (verbs) and OWNER names a character -- neither
# ever names the prop itself, so both are excluded.
_PROP_TERM_FIELDS = frozenset({
    "TYPE", "COLOR", "MATERIAL", "DESCRIPTION", "NAME", "KIND",
})
_ENGLISH_NOUN_KINDS: dict[str, tuple[str, ...]] = {}
for _kind, _nouns in PROP_KIND_NOUNS.items():
    for _noun in _nouns:
        if (_noun.isascii() and _noun.isalpha()
                and _noun not in ("form", "glass", "pack", "sack")):
            _ENGLISH_NOUN_KINDS.setdefault(_noun, []).append(_kind)
_ENGLISH_NOUN_KINDS = {k: tuple(v)
                       for k, v in _ENGLISH_NOUN_KINDS.items()}


def _prop_index(package: dict):
    """(props, terms): package props + match terms per prop id.

    Terms come from the prop's kind vocabulary plus nouns from its
    own name/description -- never from a hardcoded story list, and
    never from action words: INTERACTION/OWNER fields and stopwords
    (classifiers, prepositions, verbs, body parts, colours) are
    excluded, so a sentence about a hand never matches a letter.
    """
    props = []
    terms: dict[str, list[str]] = {}
    for prop in package.get("props") or []:
        if not isinstance(prop, dict):
            continue
        pid = prop.get("id") or prop.get("name")
        if not pid:
            continue
        props.append(prop)
        words = set()
        kind = str(prop.get("kind") or "").lower()
        words.update(PROP_KIND_NOUNS.get(kind, ()))
        for field in ("name", "kind", "description"):
            for word in _tokens(str(prop.get(field) or "")):
                if len(word) >= 3 and word not in _PROP_TERM_STOPWORDS:
                    words.add(word)
        fields = prop.get("fields") or {}
        if isinstance(fields, dict):
            for key, value in fields.items():
                if str(key).upper() not in _PROP_TERM_FIELDS:
                    continue
                for word in _tokens(str(value)):
                    if (len(word) >= 3
                            and word not in _PROP_TERM_STOPWORDS):
                        words.add(word)
        # The prop's own id token (e.g. "prop_wallet" -> "wallet")
        # is a match term too.
        for word in _tokens(str(pid)):
            if (word != "prop" and len(word) >= 3
                    and word not in _PROP_TERM_STOPWORDS):
                words.add(word)
        # Cross-language bridge: a prop described in English
        # ("Divine lightning bolt", kind "generic") must still
        # match its Vietnamese script mentions ("tia sét"). When a
        # token of the prop's own name/description/kind/id equals
        # an English noun of a known kind, that kind's full
        # vocabulary (including Vietnamese nouns) joins the prop's
        # terms. Longest-match selection in _resolve_prop keeps
        # this safe: a bridged term wins only when it is the
        # longest mention in the sentence.
        for token in list(words):
            for kind_key in _ENGLISH_NOUN_KINDS.get(token, ()):
                words.update(PROP_KIND_NOUNS[kind_key])
        terms[pid] = sorted(words, key=len, reverse=True)
    # Script ID references: V1 scripts name props PROP_001.. in
    # SUBJECT/ACTION lines ("PROP_004 shrinks magically"), but the
    # package props carry name ids ("như_ý_kim_cô_bổng") -- the ID
    # token matched nothing, so the sentence fell through to
    # vocabulary guessing and "hand-sized form" resolved to the
    # ledger prop via the bridged word "form" (the Wukong 480p
    # render then shrank the wrong prop). When v1_props carries
    # the script IDs, add each ID token to the same-named prop's
    # terms: an explicit ID reference is the longest match and
    # beats any vocabulary guess. Packages without v1_props are
    # unchanged.
    # Script ID references: V1 scripts name props PROP_001.. in
    # SUBJECT/ACTION lines ("PROP_004 shrinks magically"), but the
    # package props carry name ids ("như_ý_kim_cô_bổng") -- the ID
    # token matched nothing, so the sentence fell through to
    # vocabulary guessing and "hand-sized form" resolved to the
    # ledger prop via the bridged word "form" (the Wukong 480p
    # render then shrank the wrong prop). When v1_props carries
    # the script IDs, add each ID token to the same-named prop's
    # terms: an explicit ID reference is the longest match and
    # beats any vocabulary guess. Packages without v1_props are
    # unchanged.
    _normed_names = {}
    for _prop in props:
        _nm = _normalize(str(_prop.get("name") or ""))
        if _nm:
            _normed_names[_nm] = _prop.get("id") or _prop.get("name")
    for _vp in package.get("v1_props") or []:
        if not isinstance(_vp, dict):
            continue
        _vid = _normalize(str(_vp.get("id") or ""))
        if not re.fullmatch(r"prop_\d+", _vid):
            continue
        _pid = _normed_names.get(
            _normalize(str(_vp.get("name") or "")))
        if _pid and _pid in terms and _vid not in terms[_pid]:
            terms[_pid] = sorted(terms[_pid] + [_vid],
                                 key=len, reverse=True)
    return props, terms


def _resolve_prop(normed: str, terms: dict, action_type: str | None):
    """Longest prop-term match; ties break to the term mentioned
    FIRST in the sentence (the verb's object is usually named
    first -- "takes PROP_006 ... marks rows in PROP_005" must
    resolve to the brush, not the ledger). In TAKE_OUT / PUT_AWAY
    sentences the bare word "túi" means the POCKET, never the bag
    prop, so bag matches from that bare word are excluded before
    selection (the manipulated prop -- e.g. the wallet -- still
    matches)."""
    best = None  # (pid, word, pos)
    for pid, words in terms.items():
        for word in words:
            if (word == "túi" and action_type in ("TAKE_OUT", "PUT_AWAY")):
                continue
            pos = _phrase_pos(normed, word)
            if pos is None:
                continue
            if (best is None or len(word) > len(best[1])
                    or (len(word) == len(best[1]) and pos < best[2])):
                best = (pid, word, pos)
    return best[0] if best is not None else None


def _pocket_mentioned(normed: str) -> bool:
    return _has_any(normed, _POCKET_PHRASES) or _has_phrase(normed, "túi")


# Display verbs: a sentence that STARTS with one presents something
# (a map, an environment, a framing) instead of describing a
# character action, so it routes straight to the non-character
# categories -- "Hiển thị tuyến di chuyển" is a map route, not a
# walk, even though it contains "di chuyển".
_DISPLAY_VERBS = ("hiển thị", "hiện thị", "cho thấy", "trình bày",
                  "display", "show", "present")

# Discontinuous verb patterns: (first word, later word, action_type).
# Vietnamese verb phrases split around their object ("cầm tờ đơn
# lên", "đặt bút xuống"), so contiguous phrase matching alone misses
# them. The second word must come AFTER the first in the sentence.
_DISCONTINUOUS_PATTERNS: list[tuple[str, str, str]] = [
    ("cầm", "lên", "PICK_UP"),
    ("nhấc", "lên", "PICK_UP"),
    ("nâng", "lên", "PICK_UP"),
    ("đặt", "xuống", "RELEASE"),
    ("để", "xuống", "RELEASE"),
    ("đặt", "lên bàn", "RELEASE"),
    ("để", "lên bàn", "RELEASE"),
    ("đặt", "lên kệ", "RELEASE"),
    ("để", "lên kệ", "RELEASE"),
    ("đặt", "lên bệ", "RELEASE"),
    ("để", "lên bệ", "RELEASE"),
    ("đặt", "lên tủ", "RELEASE"),
    ("để", "lên tủ", "RELEASE"),
    ("đặt", "lên đe", "RELEASE"),
    ("để", "lên đe", "RELEASE"),
    ("mở", "thư", "OPEN"),
    ("mở", "sách", "OPEN"),
    ("giơ", "lên", "RAISE_HAND"),
    ("đưa", "cho", "HAND_OVER"),
    ("trao", "cho", "HAND_OVER"),
    ("tặng", "cho", "HAND_OVER"),
    # Carry with a split object ("mang chiếc túi", "xách cái cặp"):
    # the classifier sits between the verb and the object noun.
    ("mang", "túi", "CARRY"),
    ("mang", "cặp", "CARRY"),
    ("mang", "ba lô", "CARRY"),
    ("xách", "túi", "CARRY"),
    ("xách", "cặp", "CARRY"),
]

# Bag/prop sway: a sway word + a carried-object noun is secondary
# prop motion (CARRY), never locomotion -- "túi hành quân dao động"
# is the marching bag swaying, not a march, even though the bag's
# name contains "hành quân".
_SWAY_WORDS = ("dao động", "đung đưa", "lung lay", "sway", "swaying")
_SWAY_OBJECTS = ("túi", "ba lô", "cặp", "bag", "pack", "sack")


def _has_discontinuous(normed: str, first: str, later: str) -> bool:
    toks = _tokens(normed)
    # ``later`` may be a multi-word phrase ("lên bàn"): its tokens
    # must appear consecutively after the first word.
    tail = _tokens(later)
    start = 0
    while True:
        try:
            i = toks.index(first, start)
        except ValueError:
            return False
        # "trao đổi" (exchange/discuss) is not a give: skip a
        # "trao" immediately followed by "đổi" and keep looking.
        if (first == "trao" and i + 1 < len(toks)
                and toks[i + 1] == "đổi"):
            start = i + 1
            continue
        # "quà tặng" (gift, noun compound) is not a give: skip a
        # "tặng" immediately preceded by "quà" and keep looking.
        if first == "tặng" and i > 0 and toks[i - 1] == "quà":
            start = i + 1
            continue
        # "mang tên" (named/called) is not a carry: skip a "mang"
        # immediately followed by "tên" and keep looking.
        if (first == "mang" and i + 1 < len(toks)
                and toks[i + 1] == "tên"):
            start = i + 1
            continue
        rest = toks[i + 1:]
        if any(rest[j:j + len(tail)] == tail
               for j in range(len(rest) - len(tail) + 1)):
            return True
        start = i + 1


# Take-from-pocket with a split object: "rút điện thoại từ túi",
# "móc ví ra khỏi túi áo", "take the wallet from the pocket". The
# take verb must precede a from-pocket marker in token order; the
# marker (not the bare noun "túi") is required, so "lấy túi" (take
# the bag) never becomes a pocket take.
_TAKE_FROM_POCKET_VERBS = ("lấy", "rút", "móc", "take", "pull")
_TAKE_FROM_POCKET_MARKERS = (("từ", "túi"), ("khỏi", "túi"),
                             ("from", "pocket"))


def _has_take_from_pocket(normed: str) -> bool:
    toks = _tokens(normed)
    for verb in _TAKE_FROM_POCKET_VERBS:
        if verb not in toks:
            continue
        rest = toks[toks.index(verb) + 1:]
        for marker, noun in _TAKE_FROM_POCKET_MARKERS:
            if marker in rest:
                after = rest[rest.index(marker) + 1:]
                if noun in after[:3]:
                    return True
    return False


def _classify(normed: str, context: dict):
    """(action_type | None, category | None, notes, match_info).

    ``context`` carries the scene's locomotion state (last locomotion
    type, seated actor set) for gait notes and sit/stand pairing.
    ``match_info`` is {"mechanism", "phrase", "detail"} naming exactly
    what decided the classification -- the inference_reason source
    for the event's provenance record. Mechanisms: "rule" (a
    classification phrase matched verbatim), "discontinuous" (a
    split verb phrase), "sway" (secondary prop motion), "gait_note"
    (a quality note compiled to the surrounding locomotion),
    "display_verb" / "non_character" (routed to a non-character
    category), "none" (no rule matched).
    """
    notes: list[str] = []
    info = {"mechanism": "none", "phrase": None, "detail": ""}
    # Director's notes refusing depiction are never character actions.
    for prefix in _META_NOTE_PREFIXES:
        if normed == prefix or normed.startswith(prefix + " "):
            info.update(mechanism="meta_note", phrase=prefix,
                        detail="sentence opens with a refusal-to-depict "
                               "note; no character action")
            return None, "UNCLEAR", notes, info
    # Display-verb sentences are never character actions.
    if normed.startswith(_DISPLAY_VERBS):
        verb = next((v for v in _DISPLAY_VERBS
                     if normed.startswith(v)), None)
        info.update(mechanism="display_verb", phrase=verb,
                    detail="sentence starts with a display verb; "
                           "routed to the non-character categories")
        for category, phrases in _NON_CHARACTER_RULES:
            phrase = _matching_phrase(normed, phrases)
            if phrase is not None:
                info["detail"] += (f"; matched {category} phrase "
                                   f"{phrase!r}")
                return None, category, notes, info
        return None, "UNCLEAR", notes, info
    # Phenomenon subjects are never character actions. Both the
    # raw sentence and the quantifier-stripped head are checked:
    # stripping alone would hide multi-word subjects whose first
    # word is a classifier ("hòn đá" -> "đá ..."). CRACK sentences
    # skip both vetoes: cracking is an object state, and the stone
    # vetoes would otherwise eat "Viên đá nứt ra."
    _subject_heads = (normed, _strip_leading_quantifiers(normed))
    _cracks = _has_any(normed, _CRACK_PHRASES)
    for subject in _PHENOMENON_SUBJECTS:
        # "bóng dáng" (a figure/silhouette) is a character
        # depiction, not the "bóng" (shadow) phenomenon.
        if subject == "bóng" and any(
                head.startswith("bóng dáng")
                for head in _subject_heads):
            continue
        if not _cracks and any(
                head == subject or head.startswith(subject + " ")
                for head in _subject_heads):
            info.update(mechanism="non_character", phrase=subject,
                        detail="sentence subject is a non-character "
                               "phenomenon; routed to ENVIRONMENT")
            return None, "ENVIRONMENT", notes, info
    # Inanimate subjects (depiction elements, objects) are never
    # character actors.
    for subject in _INANIMATE_SUBJECTS:
        if not _cracks and any(
                head == subject or head.startswith(subject + " ")
                for head in _subject_heads):
            info.update(mechanism="non_character", phrase=subject,
                        detail="sentence subject is an inanimate "
                               "depiction element or object; no "
                               "character action")
            return None, "UNCLEAR", notes, info
    # Bag/prop sway before locomotion rules (see _SWAY_WORDS).
    sway_word = _matching_phrase(normed, _SWAY_WORDS)
    sway_obj = _matching_phrase(normed, _SWAY_OBJECTS)
    if sway_word is not None and sway_obj is not None:
        notes.append("secondary prop motion (sway), not locomotion")
        info.update(mechanism="sway",
                    phrase=f"{sway_word} + {sway_obj}",
                    detail="sway word + carried-object noun -> CARRY")
        return "CARRY", None, notes, info
    # Discontinuous verb phrases ("cầm tờ đơn lên").
    for first, later, action_type in _DISCONTINUOUS_PATTERNS:
        if _has_discontinuous(normed, first, later):
            info.update(
                mechanism="discontinuous",
                phrase=f"{first} ... {later}",
                detail=f"split verb phrase -> {action_type}")
            return action_type, None, notes, info
    # Split take-from-pocket ("rút điện thoại từ túi quần").
    if _has_take_from_pocket(normed):
        info.update(
            mechanism="discontinuous",
            phrase="lấy/rút/móc ... từ/khỏi túi",
            detail="split take-from-pocket phrase -> TAKE_OUT")
        return "TAKE_OUT", None, notes, info
    # Gait / quality notes compile to the current locomotion type --
    # EXCEPT writing-body sentences ("cổ tay chuyển động" is the
    # wrist moving while writing, not a gait note).
    gait_phrase = _matching_phrase(normed, _GAIT_NOTE_PHRASES)
    if (gait_phrase is not None
            and not _has_any(normed, ("cổ tay", "ngòi bút"))):
        loco = context.get("locomotion") or "WALK"
        notes.append("gait/quality note for the surrounding locomotion")
        info.update(mechanism="gait_note", phrase=gait_phrase,
                    detail=f"quality note compiled to the surrounding "
                           f"locomotion {loco}")
        return loco, None, notes, info
    for action_type, phrases in _CLASSIFICATION_RULES:
        phrase = _matching_phrase(normed, phrases)
        if phrase is not None:
            # "nhận ra" (realize) etc. are not receives: veto the
            # match and let later rules / UNCLEAR handle the sentence.
            if action_type == "RECEIVE_PROP" and _has_any(
                    normed, _RECEIVE_EXCLUSIONS):
                continue
            # "chém gió" (chatting) is not a slash: veto the match
            # and let later rules / UNCLEAR handle the sentence.
            if action_type == "SLASH" and _has_any(
                    normed, _SLASH_EXCLUSIONS):
                continue
            # "mở khóa học" (open a course) is not a key: veto
            # the match and let later rules / UNCLEAR handle it.
            if action_type == "INSERT_KEY" and _has_any(
                    normed, _INSERT_KEY_EXCLUSIONS):
                continue
            # Phase-2 guards (Round 27): false friends veto the
            # match; later rules / UNCLEAR handle the sentence.
            if action_type == "JUMP" and _has_any(
                    normed, _JUMP_EXCLUSIONS):
                continue
            if action_type == "TAP" and _has_any(
                    normed, _TAP_EXCLUSIONS):
                continue
            if action_type == "PUSH" and _has_any(
                    normed, _PUSH_EXCLUSIONS):
                continue
            if action_type == "FALL" and _has_any(
                    normed, _FALL_EXCLUSIONS):
                continue
            if action_type == "BOW" and phrase == "bow" and _has_any(
                    normed, _BOW_EXCLUSIONS):
                continue
            if action_type == "BOW" and _has_any(
                    normed, ("bows his head", "bows her head",
                             "bows head", "bow his head",
                             "bow her head")):
                # A head bow is HEAD_TILT, not a full bow.
                continue
            if action_type == "EAT" and _has_any(
                    normed, _EAT_EXCLUSIONS):
                continue
            if action_type == "PRESENT" and _has_any(
                    normed, _PRESENT_EXCLUSIONS):
                continue
            if action_type == "COUNT" and _has_any(
                    normed, _COUNT_EXCLUSIONS):
                continue
            if action_type == "CHEER" and _has_any(
                    normed, _CHEER_EXCLUSIONS):
                continue
            if action_type == "LAUGH" and _has_any(
                    normed, _LAUGH_EXCLUSIONS):
                continue
            if action_type == "CRY" and _has_any(
                    normed, _CRY_EXCLUSIONS):
                continue
            if action_type == "READ" and _has_any(
                    normed, _READ_EXCLUSIONS):
                continue
            if action_type == "SPIN_PROP" and _has_any(
                    normed, _SPIN_EXCLUSIONS):
                continue
            if action_type == "HAND_OVER" and _has_any(
                    normed, _HAND_OVER_EXCLUSIONS):
                continue
            if action_type == "LOOK_AT" and _has_any(
                    normed, _LOOK_EXCLUSIONS):
                continue
            if action_type == "WALK" and _has_any(
                    normed, _WALK_EXCLUSIONS):
                continue
            info.update(mechanism="rule", phrase=phrase,
                        detail=f"classification rule {action_type}")
            # "ngồi" + desk/chair word is sitting AT A DESK, not a
            # plain sit_down. The SIT_AT_DESK phrases catch the
            # common forms; this guard catches the rest.
            if action_type == "SIT_DOWN" and _has_any(
                    normed, ("bàn", "ghế", "desk", "chair", "table")):
                info["detail"] += ("; desk/chair guard -> SIT_AT_DESK")
                return "SIT_AT_DESK", None, notes, info
            # "đứng dậy" after sitting at a desk stands FROM A CHAIR.
            if action_type == "STAND_UP" and context.get("seated"):
                info["detail"] += ("; seated context -> "
                                   "STAND_FROM_CHAIR")
                return "STAND_FROM_CHAIR", None, notes, info
            # "mở" + a non-wallet prop has no open primitive.
            if action_type in ("OPEN_WALLET", "CLOSE_WALLET"):
                pass  # wallet phrases already require the wallet noun
            return action_type, None, notes, info
    # Bare-"lấy" fallback: "lấy" + a graspable-object noun, with no
    # earlier rule match, is a take. The object noun is required --
    # bare "lấy" alone ("lấy làm lạ") never matches.
    if (_has_phrase(normed, "lấy")
            and not _has_any(normed, _TAKE_EXCLUSIONS)):
        obj = _matching_phrase(normed, _TAKE_OBJECTS)
        if obj is not None:
            info.update(mechanism="take_fallback", phrase=f"lấy + {obj}",
                        detail="bare 'lấy' + graspable-object noun "
                               "-> PICK_UP")
            return "PICK_UP", None, notes, info
    # Bare-"nâng" fallback: "nâng" + a graspable-object noun, with no
    # earlier rule match, is a lift ("nâng lõi đá bằng hai tay").
    # The object noun is required and the abstract senses are
    # excluded -- bare "nâng" alone never matches, and "nâng cấp" /
    # "nâng cao" stay UNCLEAR.
    if (_has_phrase(normed, "nâng")
            and not _has_any(normed, _LIFT_EXCLUSIONS)):
        obj = _matching_phrase(normed, _TAKE_OBJECTS)
        if obj is not None:
            info.update(mechanism="lift_fallback", phrase=f"nâng + {obj}",
                        detail="bare 'nâng' + graspable-object noun "
                               "-> PICK_UP")
            return "PICK_UP", None, notes, info
    # Bare-"take" fallback (Round 27): "take/takes/took" + a
    # graspable-object noun, a prop token (PROP_006), or a
    # contextual "it/them" is a take -- e.g. "takes PROP_006 from
    # desk", "takes the cup". "takes a breath" never reaches here
    # (BREATHE's "breath" rule wins first); "takes place" /
    # "takes a break" name no object and stay UNCLEAR. The object
    # noun is required unless "it/them" carries the reference.
    if _has_any(normed, ("take", "takes", "took", "taking")):
        obj = _matching_phrase(normed, _TAKE_OBJECTS)
        propish = ("prop_" in normed
                   or _has_any(normed, ("prop", "it", "them",
                                        "this", "that")))
        if obj is not None or propish:
            info.update(mechanism="take_fallback",
                        phrase=f"take + {obj or 'prop/it'}",
                        detail="bare 'take' + object/prop/it "
                               "-> PICK_UP")
            return "PICK_UP", None, notes, info
    for category, phrases in _NON_CHARACTER_RULES:
        phrase = _matching_phrase(normed, phrases)
        if phrase is not None:
            info.update(mechanism="non_character", phrase=phrase,
                        detail=f"non-character category {category}")
            return None, category, notes, info
    info["detail"] = "no classification rule matched"
    return None, "UNCLEAR", notes, info


def _contact_points(action_type: str, hand: str, prop_id, target_id,
                    paper_id, target_hand: str | None = None
                    ) -> list[dict]:
    """Measurable contact requirements for an action type.

    ``hand`` "both" yields one point per hand: a two-hand grip is
    only satisfied when EACH hand meets the prop (the flank offset
    keeps each hand inside the 15 px prop tolerance).
    """
    pts: list[dict] = []
    joints = ("hand_l", "hand_r") if hand == "both" \
        else ("hand_" + hand,)
    if action_type in ("WRITE", "SIGN"):
        for joint in joints:
            pts.append({"joint": joint, "target_kind": "prop",
                        "target_id": prop_id, "tolerance_px": 8.0})
            pts.append({"joint": joint,
                        "target_kind": "prop_surface",
                        "target_id": paper_id, "tolerance_px": 12.0})
    elif action_type in ("PICK_UP", "TAKE_OUT", "HOLD", "HOLD_PEN",
                         "BEND_PICK", "KNEEL_PICK", "OPEN", "CLOSE",
                         "INSERT_KEY"):
        if prop_id:
            for joint in joints:
                pts.append({"joint": joint, "target_kind": "prop",
                            "target_id": prop_id,
                            "tolerance_px": 15.0})
    elif action_type == "HAND_OVER":
        for joint in joints:
            point = {"joint": joint,
                     "target_kind": "character_hand",
                     "target_id": target_id, "tolerance_px": 20.0}
            if target_hand in ("l", "r", "both"):
                # The receiving hand(s) the script names ("tay
                # phải" / "tay trái" / "hai tay"); contact_report
                # measures that hand only when present ("both"
                # measures the pair's midpoint), else the nearer
                # hand (legacy behaviour).
                point["target_hand"] = target_hand
            pts.append(point)
        if prop_id:
            for joint in joints:
                pts.append({"joint": joint, "target_kind": "prop",
                            "target_id": prop_id,
                            "tolerance_px": 15.0})
    elif action_type == "RECEIVE_PROP":
        # The receiver's hand meets the prop; when the giver
        # resolved, the hands must meet (same tolerance as the
        # giver-side HAND_OVER contact, same named-hand rule).
        if target_id:
            for joint in joints:
                point = {"joint": joint,
                         "target_kind": "character_hand",
                         "target_id": target_id, "tolerance_px": 20.0}
                if target_hand in ("l", "r", "both"):
                    point["target_hand"] = target_hand
                pts.append(point)
        if prop_id:
            for joint in joints:
                pts.append({"joint": joint, "target_kind": "prop",
                            "target_id": prop_id,
                            "tolerance_px": 15.0})
    elif action_type == "CROUCH":
        # Feet stay planted through the crouch.
        pts.append({"joint": "foot_l", "target_kind": "ground",
                    "target_id": None, "tolerance_px": 4.0})
        pts.append({"joint": "foot_r", "target_kind": "ground",
                    "target_id": None, "tolerance_px": 4.0})
    elif action_type == "HAMMER_STRIKE":
        # The hand grips the tool; the TOOL HEAD contacts the
        # surface (target_kind "tool_head", measured through
        # hammer_head_position in prop_system). The surface point is
        # emitted only when a surface target resolved: without a
        # staged surface there is nothing measurable to check
        # against, and the strike-time head measurement in tests /
        # proofs covers the contact directly.
        if prop_id:
            pts.append({"joint": "hand_" + hand, "target_kind": "prop",
                        "target_id": prop_id, "tolerance_px": 15.0})
        if target_id:
            pts.append({"joint": "hand_" + hand,
                        "target_kind": "tool_head",
                        "target_id": target_id, "tolerance_px": 12.0})
    elif action_type == "CARRY":
        if prop_id:
            pts.append({"joint": "hand_" + hand, "target_kind": "prop",
                        "target_id": prop_id, "tolerance_px": 10.0})
    elif action_type == "SIT_AT_DESK":
        pts.append({"joint": "foot_l", "target_kind": "ground",
                    "target_id": None, "tolerance_px": 4.0})
        pts.append({"joint": "foot_r", "target_kind": "ground",
                    "target_id": None, "tolerance_px": 4.0})
        pts.append({"joint": "hip", "target_kind": "furniture",
                    "target_id": "chair", "tolerance_px": 10.0})
    elif action_type == "WALK_MUD":
        # Feet sink BELOW the ground plane; the tolerance covers the
        # sink depth (staging supplies the exact sink).
        pts.append({"joint": "foot_l", "target_kind": "ground",
                    "target_id": None, "tolerance_px": 20.0})
        pts.append({"joint": "foot_r", "target_kind": "ground",
                    "target_id": None, "tolerance_px": 20.0})
    elif action_type == "LOOK_AT":
        pts.append({"joint": "head", "target_kind": "gaze_target",
                    "target_id": target_id or prop_id,
                    "tolerance_px": None, "tolerance_deg": 15.0})
    elif action_type == "PUT_AWAY":
        pts.append({"joint": "hand_" + hand, "target_kind": "anchor",
                    "target_id": "pocket", "tolerance_px": 15.0})
    elif action_type == "RELEASE":
        if prop_id:
            pts.append({"joint": "hand_" + hand, "target_kind": "prop",
                        "target_id": prop_id, "tolerance_px": 15.0})
    return pts


# --- Conflict detection (A2 mechanism, ATLAS rules; directive §4) ---
# Semantic disagreements between levels, as ConflictRecords from
# semantic_contracts.py (imported -- the record shape and
# resolve_conflict semantics are ATLAS-owned, never redefined here).
# Levels: parser / cues / compiled_events / shot_staging /
# renderer_events. Higher authority (lower number) wins; equal
# authority with disagreement stays unresolved, and an unresolved
# MANDATORY conflict fails semantic preflight (check_cue_authorization
# raises UnauthorizedStoryChange; ATLAS wires preflight).
#
# Rules (first enforcement set; ATLAS extends the rule set):
#   R1 ground-pickup cue vs explicit pocket take/put-away in scope.
#   R2 rain cue vs an explicit no-rain directive in scope.
#   R3 parser resolution vs compiled verb (FORBIDDEN_SEMANTIC_
#      COMPILATIONS pairs only -- specializations never flag).
#   R4 shot staging rests a prop on the ground while its semantic
#      location is not ON_GROUND (the ground rule).
#   R5 a renderer event substitutes a different primitive than the
#      compiled event requires (equal authority -> unresolved).
# LIMITS (honest): the check sees only what it is given -- compiled
# events + directive texts in the same shot (preferred) or scene
# (fallback), plus the staging/renderer records the caller supplies.
# It cannot catch contradictions against environment/audio state no
# level reports (e.g. a job-level rain bed leaking across scenes --
# an audio-stage defect, ATLAS's). A cue record with neither a shot
# nor a scene id cannot be bound and is skipped, never guessed. R4
# skips props whose location is unknown, never guessing ON_GROUND.

LEVEL_AUTHORITY = {
    "parser": ActionAuthority.EXPLICIT_DIRECTIVE,
    "cues": ActionAuthority.PLANNER_SUGGESTION,
    "compiled_events": ActionAuthority.COMPILED_EVENT,
    "shot_staging": ActionAuthority.SUPPORTING_ACTION,
    "renderer_events": ActionAuthority.COMPILED_EVENT,
}

_NO_RAIN_PHRASES = (
    "không mưa", "không có mưa", "không còn mưa", "hết mưa",
    "trời quang", "trời nắng", "no rain", "without rain",
    "dry weather", "clear sky",
)


def _scene_number_of(scene_id):
    if scene_id is None:
        return None
    found = re.search(r"(\d+)", str(scene_id))
    return int(found.group(1)) if found else None


def _rec_get(record, key):
    """Attribute-or-item read (SemanticAction objects or plain dicts)."""
    if isinstance(record, dict):
        return record.get(key)
    return getattr(record, key, None)


def _conflict_ground_pickup_vs_pocket(bound_events, scope):
    """R1: bend_pick vs an explicit pocket take/put-away in scope."""
    pocket_take = [
        e for e in bound_events
        if (e.get("action_type") in ("TAKE_OUT", "PUT_AWAY")
            and ((e.get("required_pose") or {}).get("params") or {}
                 ).get("pocket"))
        or e.get("semantic_action_type") == "TAKE_FROM_POCKET"]
    if not pocket_take:
        return None
    if any(e.get("action_type") in ("BEND_PICK", "KNEEL_PICK")
           or e.get("semantic_action_type") in (
               "BEND_PICK", "PICK_FROM_GROUND")
           for e in bound_events):
        return None  # a genuine ground pickup is also directed
    first = pocket_take[0]
    return ConflictRecord(
        level_a="cues", level_b="compiled_events",
        entity_id=first.get("action_id") or scope,
        description=(
            f"cue 'bend_pick' stages a ground pickup, but directive "
            f"{first.get('action_id')} is an explicit pocket action "
            f"({first.get('action_type')}, pocket=True): "
            f"{first.get('directive_text')!r}; no ground-pickup "
            f"directive exists in {scope}"),
        mandatory=True)


def _conflict_rain_vs_no_rain(cue_record, bound_texts, scope):
    """R2: rain staging vs an explicit no-rain directive in scope."""
    for text in bound_texts:
        phrase = _matching_phrase(_normalize(text), _NO_RAIN_PHRASES)
        if phrase is not None:
            return ConflictRecord(
                level_a="cues", level_b="parser",
                entity_id=(cue_record.get("source_shot_id")
                           or cue_record.get("source_scene_id") or scope),
                description=(
                    f"cue 'rain' stages rain, but an explicit "
                    f"directive states no rain ({phrase!r}): {text!r}"),
                mandatory=True)
    return None


def _conflict_parser_vs_event(action, event):
    """R3: parser resolution vs a forbidden compiled verb."""
    sem_type = _rec_get(action, "action_type")
    verb = event.get("action_type")
    forbidden = FORBIDDEN_SEMANTIC_COMPILATIONS.get(sem_type,
                                                    frozenset())
    if verb in forbidden:
        return ConflictRecord(
            level_a="parser", level_b="compiled_events",
            entity_id=event.get("action_id") or _rec_get(
                action, "source_directive_id"),
            description=(
                f"parser resolved {sem_type} for directive "
                f"{_rec_get(action, 'source_directive_id')!r} "
                f"({_rec_get(action, 'source_text')!r}), but the "
                f"compiler emitted forbidden verb {verb}"),
            mandatory=True)
    return None


def _conflict_staging_ground(staging, prop_locations):
    """R4: ground rest while the semantic location is not ON_GROUND."""
    if staging.get("rest") != "ground":
        return None
    pid = staging.get("prop_id")
    location = (prop_locations or {}).get(pid)
    if location is None or location == "ON_GROUND":
        return None  # unknown: never guess; ON_GROUND: allowed
    return ConflictRecord(
        level_a="shot_staging", level_b="compiled_events",
        entity_id=pid,
        description=(
            f"shot staging rests prop {pid!r} on the ground, but "
            f"its semantic location is {location} (ground rest "
            f"requires ON_GROUND)"),
        mandatory=True)


def _conflict_renderer_primitive(renderer_event, event):
    """R5: renderer substitutes a different primitive."""
    want = (event.get("required_pose") or {}).get("primitive")
    got = renderer_event.get("primitive")
    if want is None or got is None or want == got:
        return None
    return ConflictRecord(
        level_a="renderer_events", level_b="compiled_events",
        entity_id=event.get("action_id"),
        description=(
            f"renderer event for {event.get('action_id')} uses "
            f"primitive {got!r}, but the compiled event requires "
            f"{want!r}"),
        mandatory=True)


def detect_conflicts(*, semantic_actions=(), cue_records=(),
                     compiled_events=(), unsupported=(),
                     staging_records=(), renderer_events=(),
                     prop_locations=None):
    """Detect semantic conflicts across levels; resolve by authority.

    Every rule runs only on the levels supplied. Returns
    ConflictRecords with resolve_conflict already applied (resolved
    records carry winner_authority; equal-authority disagreements
    stay unresolved). A record whose fails_preflight is true must
    fail semantic preflight -- the pipeline must not render a story
    it cannot agree on.
    """
    events = list(compiled_events or [])
    unsupported = list(unsupported or [])
    records: list = []
    # R1/R2: bind each cue record to its shot (preferred) or scene.
    by_shot: dict = {}
    by_scene: dict = {}
    for event in events:
        by_shot.setdefault(event.get("shot_id"), []).append(event)
        by_scene.setdefault(event.get("scene_number"), []).append(event)
    texts_by_shot: dict = {}
    texts_by_scene: dict = {}
    for entry in events + unsupported:
        text = entry.get("directive_text")
        if not text:
            continue
        texts_by_shot.setdefault(entry.get("shot_id"), []).append(text)
        texts_by_scene.setdefault(entry.get("scene_number"),
                                  []).append(text)
    for record in cue_records or []:
        if not isinstance(record, dict):
            continue
        cue = record.get("cue")
        if cue is None:
            continue
        shot_id = record.get("source_shot_id")
        scene_id = record.get("source_scene_id")
        if shot_id is not None:
            bound = by_shot.get(shot_id, [])
            texts = texts_by_shot.get(shot_id, [])
            scope = f"shot {shot_id}"
        elif scene_id is not None:
            number = _scene_number_of(scene_id)
            bound = by_scene.get(number, [])
            texts = texts_by_scene.get(number, [])
            scope = f"scene {scene_id}"
        else:
            continue
        found = None
        if cue == "bend_pick":
            found = _conflict_ground_pickup_vs_pocket(bound, scope)
        elif cue == "rain":
            found = _conflict_rain_vs_no_rain(record, texts, scope)
        if found is not None:
            records.append(found)
    # R3: pair semantic actions with compiled events by directive id.
    events_by_id = {e.get("action_id"): e for e in events}
    for action in semantic_actions or []:
        event = events_by_id.get(
            _rec_get(action, "source_directive_id"))
        if event is None:
            continue
        found = _conflict_parser_vs_event(action, event)
        if found is not None:
            records.append(found)
    # R4: staging ground rests vs semantic locations.
    for staging in staging_records or []:
        if not isinstance(staging, dict):
            continue
        found = _conflict_staging_ground(staging, prop_locations)
        if found is not None:
            records.append(found)
    # R5: renderer primitives vs compiled requirements.
    for rev in renderer_events or []:
        if not isinstance(rev, dict):
            continue
        event = events_by_id.get(rev.get("action_id"))
        if event is None:
            continue
        found = _conflict_renderer_primitive(rev, event)
        if found is not None:
            records.append(found)
    return [resolve_conflict(r, LEVEL_AUTHORITY[r.level_a],
                             LEVEL_AUTHORITY[r.level_b])
            for r in records]


def check_cue_authorization(events, cue_records, unsupported=None):
    """Detect cue conflicts; raise on unresolved mandatory ones.

    Returns every ConflictRecord found. Resolved records carry
    winner_authority -- the consumer must discard the losing
    level's instruction (a losing cue must never reach staging).
    Raises UnauthorizedStoryChange listing records whose
    fails_preflight is true (mandatory + unresolved).
    Cross-authority cue conflicts (R1/R2) resolve to the higher
    authority and do NOT raise: the compiled event wins.
    """
    records = detect_conflicts(
        cue_records=cue_records, compiled_events=events,
        unsupported=unsupported)
    failing = [r for r in records if r.fails_preflight]
    if failing:
        detail = "; ".join(
            f"[{r.level_a} vs {r.level_b}] {r.entity_id}: "
            f"{r.description}" for r in failing)
        raise UnauthorizedStoryChange(
            f"unresolved mandatory semantic conflict(s): {detail}")
    return records


def _iter_action_sentences(package: dict):
    """Yield (scene_number, shot_id, shot, sentence, source_line).

    V1 path: shot fields.ACTION lists (preferred) or the shot's joined
    action text, plus scene-level actions. Free-form fallback: the
    scene's action_text split into sentences under one synthetic shot.
    """
    scenes = package.get("scenes") or []
    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        v1 = scene.get("v1_scene") or {}
        number = v1.get("number", scene.get("number"))
        shots = v1.get("shots") or []
        if shots:
            for shot in shots:
                fields = shot.get("fields") or {}
                raw_actions = fields.get("ACTION")
                if isinstance(raw_actions, str):
                    raw_actions = [raw_actions]
                sentences: list[str] = []
                if raw_actions:
                    for item in raw_actions:
                        sentences.extend(
                            s.strip(" \t\r\n•*-")
                            for s in _SENTENCE_SPLIT_RE.split(str(item)))
                elif shot.get("action"):
                    sentences.extend(
                        s.strip(" \t\r\n•*-")
                        for s in _SENTENCE_SPLIT_RE.split(
                            str(shot.get("action"))))
                # Round 27: clause splitting -- one sentence may
                # direct several beats; each validated clause
                # becomes its own directive (same shot/line).
                expanded: list[str] = []
                for _s in sentences:
                    expanded.extend(_split_clauses(_s))
                sentences = expanded
                shot_id = shot.get("id") or shot.get("shot_id")
                for sentence in sentences:
                    if sentence:
                        yield (number, shot_id, shot, sentence,
                               shot.get("line"))
            for item in v1.get("actions") or []:
                for sentence in _SENTENCE_SPLIT_RE.split(str(item)):
                    sentence = sentence.strip(" \t\r\n•*-")
                    for clause in _split_clauses(sentence):
                        if clause:
                            yield (number, None, None, clause, None)
        else:
            # Free-form fallback: one synthetic shot per scene.
            text = scene.get("action_text") or ""
            shot_id = f"SC{int(number or 0):02d}_SH01"
            for sentence in _SENTENCE_SPLIT_RE.split(text):
                sentence = sentence.strip(" \t\r\n•*-")
                for clause in _split_clauses(sentence):
                    if clause:
                        yield (number, shot_id, None, clause, None)


def _shot_spans(package: dict, timeline: dict | None):
    """{shot_id: (start, end)} + time_source flag.

    Preferred: timeline["spans"] ({shot_id: [start, end]}), or
    timeline["shots"] entries carrying a V1 shot id with start/end
    (or cumulative durations). Otherwise ESTIMATED spans from the
    package (action_lead_sec + spoken-line durations, shots sharing
    the scene span) -- flagged time_source="estimated" on every
    event, never presented as measured.
    """
    timeline = timeline or {}
    spans: dict[str, tuple[float, float]] = {}
    # 1. Explicit spans dict.
    raw_spans = timeline.get("spans")
    if isinstance(raw_spans, dict):
        for shot_id, span in raw_spans.items():
            if isinstance(span, dict):
                spans[str(shot_id)] = (float(span["start"]),
                                       float(span["end"]))
            elif isinstance(span, (list, tuple)) and len(span) == 2:
                spans[str(shot_id)] = (float(span[0]), float(span[1]))
        if spans:
            return spans, "timeline"
    # 2. Timeline shots carrying V1 shot ids.
    tl_shots = timeline.get("shots")
    if isinstance(tl_shots, list):
        cursor = 0.0
        found = False
        for entry in tl_shots:
            if not isinstance(entry, dict):
                continue
            shot_id = entry.get("shot_id") or entry.get("v1_shot_id")
            dur = entry.get("duration")
            start = entry.get("start")
            end = entry.get("end")
            if start is None:
                start = cursor
            if end is None and dur is not None:
                end = float(start) + float(dur)
            if dur is not None:
                cursor = float(start) + float(dur)
            elif end is not None:
                cursor = float(end)
            if shot_id and end is not None:
                spans[str(shot_id)] = (float(start), float(end))
                found = True
        if found:
            return spans, "timeline"
    # 3. Estimates from the package.
    line_durations: dict[str, float] = {}
    tl_lines = timeline.get("lines")
    if isinstance(tl_lines, list):
        flat_ids: list[str] = []
        for scene in package.get("scenes") or []:
            v1 = (scene or {}).get("v1_scene") or {}
            for shot in v1.get("shots") or []:
                flat_ids.extend(shot.get("spoken_line_ids") or [])
            for line in (scene or {}).get("lines") or []:
                lid = line.get("line_id")
                if lid and lid not in flat_ids:
                    flat_ids.append(lid)
        for idx, entry in enumerate(tl_lines):
            if not isinstance(entry, dict):
                continue
            dur = entry.get("duration")
            if dur is None:
                continue
            lid = entry.get("line_id")
            if not lid and idx < len(flat_ids):
                lid = flat_ids[idx]
            if lid:
                line_durations[lid] = float(dur)
    cursor = 0.0
    for scene in package.get("scenes") or []:
        if not isinstance(scene, dict):
            continue
        v1 = scene.get("v1_scene") or {}
        shots = v1.get("shots") or []
        lead = float(scene.get("action_lead_sec") or 0.0)
        scene_line_ids: list[str] = []
        for shot in shots:
            scene_line_ids.extend(shot.get("spoken_line_ids") or [])
        if not scene_line_ids:
            for line in scene.get("lines") or []:
                if line.get("line_id"):
                    scene_line_ids.append(line["line_id"])
        line_total = sum(line_durations.get(lid, 4.0)
                         for lid in scene_line_ids)
        scene_total = max(lead + line_total, 1.5 * max(len(shots), 1))
        if not shots:
            shot_id = f"SC{int(v1.get('number', scene.get('number') or 0)):02d}_SH01"
            spans[shot_id] = (cursor, cursor + scene_total)
            cursor += scene_total
            continue
        # Shots with spoken lines take their lines' durations;
        # action-only shots share the lead time equally.
        weights = []
        for shot in shots:
            ids = shot.get("spoken_line_ids") or []
            weights.append(sum(line_durations.get(i, 4.0) for i in ids)
                           if ids else None)
        n_action = sum(1 for w in weights if w is None)
        per_action = (lead / n_action) if n_action else 0.0
        weights = [per_action if w is None else w for w in weights]
        total_w = sum(weights) or 1.0
        for shot, weight in zip(shots, weights):
            shot_id = shot.get("id") or shot.get("shot_id")
            dur = scene_total * (weight / total_w)
            spans[str(shot_id)] = (cursor, cursor + dur)
            cursor += dur
    return spans, "estimated"


def compile_shot_expressions(package: dict) -> dict:
    """{shot_id: {raw, expression, negated, label}} for every V1 shot
    carrying an EXPRESSION field. Uses expression_library.interpret
    (negation-aware); labels with no match resolve to None, never to
    a guessed expression."""
    out: dict[str, dict] = {}
    for scene in package.get("scenes") or []:
        v1 = (scene or {}).get("v1_scene") or {}
        for shot in v1.get("shots") or []:
            shot_id = shot.get("id") or shot.get("shot_id")
            raw = shot.get("expression") or ""
            if not raw or not shot_id:
                continue
            from .expression_library import interpret_detailed
            detail = interpret_detailed(raw)
            out[str(shot_id)] = {
                "raw": raw,
                "expression": detail["expression"],
                "negated": detail["negated"],
                "label": detail["label"],
            }
    return out


def compile_shot_character_expressions(package: dict,
                                       char_map: dict) -> dict:
    """{shot_id: {scene_number, entries: {identity_id: {...}}}} for
    every V1 shot carrying a NAMED-character EXPRESSION field.

    Named forms are the colon form (``"Cronus: suspicious"``) and
    the comma form (``"Cronus suspicious, Rhea worried"``), parsed
    by expression_library.parse_character_expressions against the
    package's character index. Scene-level named expressions govern
    every shot of the scene; shot-level entries override them per
    character (the adapter's "shot wins" rule). Bare expressions
    ("Deadpan") are NOT here: the line/speaker path owns them, and
    no target is ever guessed. Remainders that interpret to None
    drop that character only (never a guessed face). Each entry
    carries the resolved expression name, the raw field text and
    the source line for the event's provenance.
    """
    from .expression_library import (
        interpret_detailed, parse_character_expressions)
    out: dict[str, dict] = {}

    def _resolve(text, line_no):
        parsed = parse_character_expressions(text, char_map, _normalize)
        if not parsed:
            return {}
        resolved = {}
        for ident, remainder in parsed.items():
            detail = interpret_detailed(remainder)
            if detail["expression"] is None:
                continue
            resolved[ident] = {
                "expression": detail["expression"],
                "raw": text,
                "line": line_no,
            }
        return resolved

    for scene in package.get("scenes") or []:
        v1 = (scene or {}).get("v1_scene") or {}
        number = v1.get("number") or scene.get("number")
        shots = v1.get("shots") or []
        shot_ids = [str(s.get("id") or s.get("shot_id"))
                    for s in shots]
        shot_ids = [s for s in shot_ids if s]
        # Scene-level named expressions govern the whole scene.
        scene_entries: dict[str, dict] = {}
        for entry in v1.get("expressions") or []:
            if isinstance(entry, str):
                entry = {"character": None, "expression": entry,
                         "line": None}
            if not isinstance(entry, dict):
                continue
            char_name = entry.get("character")
            expr_text = str(entry.get("expression") or "")
            line_no = entry.get("line")
            if char_name:
                ident = char_map.get(_normalize(str(char_name)))
                if ident is None:
                    continue
                detail = interpret_detailed(expr_text)
                if detail["expression"] is None:
                    continue
                scene_entries[ident] = {
                    "expression": detail["expression"],
                    "raw": expr_text,
                    "line": line_no,
                }
            else:
                scene_entries.update(_resolve(expr_text, line_no))
        for shot in shots:
            shot_id = str(shot.get("id") or shot.get("shot_id") or "")
            if not shot_id:
                continue
            entries = dict(scene_entries)
            raw = shot.get("expression") or ""
            if raw:
                entries.update(
                    _resolve(str(raw), shot.get("line")))
            if entries:
                out[shot_id] = {"scene_number": number,
                                "entries": entries}
    return out


def _gait_profile_index(package: dict) -> dict[str, object]:
    """Identity id -> gait_profile value from character data.

    The value is passed through verbatim (a preset name or a profile
    dict); locomotion.resolve_gait_profile validates it at render
    time. Characters without a gait_profile key are absent here --
    the renderer then uses the canonical gait. This is dormant until
    trait derivation supplies gait_profile (ATLAS spec); it adds no
    events and changes no existing event.
    """
    index: dict[str, object] = {}
    for key in ("characters", "v1_characters"):
        for char in package.get(key) or []:
            if not isinstance(char, dict):
                continue
            ident = char.get("identity_id") or char.get("id")
            if ident and "gait_profile" in char:
                index[str(ident)] = char["gait_profile"]
    return index


# Action type -> LocomotionState name (cinematic_contracts) for the
# locomotion_state event param. MARCH is a walk (its gait profile
# carries the march cadence/posture); STOP/IDLE/WAIT are holds.
# Prop verbs whose primitives support a two-hand grip ("both"):
# PICK_UP/TAKE_OUT/HOLD (pick_up), BEND_PICK/KNEEL_PICK
# (bend_pick/kneel_pick), RECEIVE_PROP (receive_prop + the
# hand_over/give_to pair fn), PUT_AWAY/RELEASE (put_away), CARRY
# (carry_bag). WRITE/SIGN/HOLD_PEN are deliberately absent: pen
# verbs are inherently single-hand.
_BOTH_HAND_EVENT_TYPES = frozenset({
    "PICK_UP", "TAKE_OUT", "HOLD", "BEND_PICK", "KNEEL_PICK",
    "RECEIVE_PROP", "PUT_AWAY", "RELEASE", "CARRY"})


_LOCOMOTION_STATES = {
    "WALK": "WALK",
    "RUN": "RUN",
    "MARCH": "WALK",
    "WALK_MUD": "TERRAIN_ADAPTATION",
    "TURN": "TURN",
    "STOP": "STOP_WALK",
    "IDLE": "IDLE",
    "WAIT": "IDLE",
    # Round 27 movers: the renderer keys gait/pose selection off
    # the locomotion_state param; acrobatic and flight states are
    # distinct so a jump never reuses the walk gait.
    "JUMP": "JUMP",
    "SOMERSAULT": "SOMERSAULT",
    "ROLL": "ROLL",
    "CLIMB": "CLIMB",
    "FLY": "FLY",
    "RIDE": "RIDE",
    "STEP_BACK": "STEP_BACK",
    "RETREAT": "RETREAT",
    "STAGGER": "WALK",
    "LEAD": "WALK",
    "SURROUND": "WALK",
}


# --- Contextual semantic resolution (A2, directive §3) -------------------
# Phrase-level + contextual interpretation: each directive sentence
# resolves to ONE SemanticAction (the 16-field record + origin /
# authority / authorization from semantic_contracts.py, imported
# here -- never a parallel record shape). This is NOT keyword soup
# and NOT the parser's ACTION_VERBS map: _classify supplies the verb
# family, and the disambiguation below decides the semantic type
# from the DISCRIMINATING context -- the source location for the
# take family (pocket vs ground vs surface), the body part for the
# cúi family (head vs torso), the named hand for receives. The
# seven normative EXAMPLE_RESOLUTIONS resolve on their context, and
# the "wrong" column of each row is unreachable for its phrase.
#
# One action per sentence, the same granularity as _classify: a
# sentence naming two actions resolves to the higher-priority one
# (the cue layer, which is multi-action per sentence, is separate
# and preserves both). Face-only sentences (brow raise, blink,
# expression hold), idle/wait, and pure pointing/raising have no
# SemanticAction type in the contract vocabulary and resolve to
# None -- they are expression/stance records, not story actions.
# A sentence whose actor cannot be resolved gets no record: the
# caller (compile_actions) owns actor resolution and supplies the
# actor id; resolve_semantic_action raises on a missing actor
# rather than inventing one.

_GROUND_SOURCE_PHRASES = (
    "dưới đất", "trên đất", "mặt đất", "dưới chân", "trên đường",
    "mặt đường", "trên mặt đất", "dưới đường",
)
_SURFACE_SOURCE_PHRASES = (
    "trên bàn", "trên ghế", "trên kệ", "mặt bàn", "trên bệ",
    "trên tủ", "trên mặt bàn",
)


def _semantic_source_location(normed: str):
    """pocket / ground / surface, from explicit source phrasing."""
    if (_has_any(normed, _POCKET_PHRASES)
            or _has_phrase(normed, "từ túi")
            or _has_phrase(normed, "ra khỏi túi")
            or _has_phrase(normed, "trong túi")):
        return "pocket"
    if _has_any(normed, _GROUND_SOURCE_PHRASES):
        return "ground"
    if _has_any(normed, _SURFACE_SOURCE_PHRASES):
        return "surface"
    return None


def _semantic_destination_location(normed: str, sem_type=None):
    """Destination from directional phrasing. Bare locatives
    ("dưới đất", "trên bàn") are sources in take sentences and
    destinations only for placement verbs, so they count only
    when the semantic type is a placement (PUT_AWAY). Directional
    phrases ("vào túi", "xuống đất", "lên xe") always count."""
    if _has_any(normed, ("vào túi", "bỏ túi")):
        return "pocket"
    if _has_any(normed, ("xuống đất", "xuống sàn")):
        return "ground"
    if _has_any(normed, ("lên bàn", "xuống bàn", "lên kệ", "xuống kệ")):
        return "surface"
    if _has_any(normed, ("lên xe", "vào xe")):
        return "vehicle"
    if sem_type in ("PUT_AWAY", "RELEASE_PROP", "PLACE_ON_SURFACE"):
        if _has_any(normed, ("dưới đất",)):
            return "ground"
        if _has_any(normed, ("trên bàn",)):
            return "surface"
        if _has_any(normed, ("trong túi",)):
            return "pocket"
    return None


# Placement destinations that name a support surface. Altar is
# checked before pedestal: "lên bệ thờ" contains "lên bệ". Only
# directional/locative phrasing names a support -- bare nouns
# never do ("bàn" alone is not a placement, and bare "đe"
# collides with "đe dọa", threaten).
_DESTINATION_SUPPORT_PHRASES = (
    ("altar", ("lên bệ thờ", "trên bệ thờ", "xuống bệ thờ",
               "lên bàn thờ", "trên bàn thờ", "xuống bàn thờ",
               "onto the altar", "on the altar",
               "onto altar", "on altar", "onto an altar",
               "on an altar")),
    ("pedestal", ("lên bệ", "trên bệ", "xuống bệ",
                  "onto the pedestal", "on the pedestal",
                  "on a pedestal", "onto pedestal", "on pedestal",
                  "onto a pedestal")),
    ("table", ("lên bàn", "trên bàn", "xuống bàn",
               "onto the table", "on the table",
               "onto the desk", "on the desk",
               "onto table", "on table", "onto a table",
               "on a table", "onto desk", "on desk",
               "onto a desk", "on a desk")),
    ("shelf", ("lên kệ", "trên kệ", "xuống kệ",
               "onto the shelf", "on the shelf",
               "onto shelf", "on shelf", "onto a shelf",
               "on a shelf")),
    ("anvil", ("lên đe", "trên đe", "xuống đe",
               "onto the anvil", "on the anvil",
               "onto anvil", "on anvil", "onto an anvil",
               "on an anvil")),
    ("cabinet", ("lên tủ", "trên tủ", "xuống tủ",
                 "onto the cabinet", "on the cabinet",
                 "onto cabinet", "on cabinet",
                 "onto a cabinet", "on a cabinet")),
)

_PLACEMENT_SEMANTIC_TYPES = frozenset(
    {"PUT_AWAY", "RELEASE_PROP", "PLACE_ON_SURFACE"})


def destination_support_name(normed: str, sem_type) -> str | None:
    """Named support surface for a placement sentence, or None.

    Only placement semantic types name a support: "nhìn lên bệ"
    (look up at the pedestal) and "lấy bút trên bàn" (take the
    pen from the table) are not placements and return None. The
    name is the renderer's lookup key into the shot's support
    anchors -- never a placement the environment does not have.
    """
    if sem_type not in _PLACEMENT_SEMANTIC_TYPES:
        return None
    for name, phrases in _DESTINATION_SUPPORT_PHRASES:
        if _has_any(normed, phrases):
            return name
    return None


# Take sources that name a support surface: the prop's HOME rest
# (where it sits before the take). Same altar-before-pedestal
# order and directional-phrasing discipline as the destination
# table; "từ" (from) forms join the "trên" (on) forms. English
# forms carry article-less variants too: script text says "from
# desk" as often as "from the desk", and the word-boundary match
# requires the exact phrase (job req_9e34a777e4a2: "takes PROP_006
# from desk" named no source support, so the brush rested hidden
# in a pocket instead of on the desk).
_SOURCE_SUPPORT_PHRASES = (
    ("altar", ("từ trên bệ thờ", "từ bệ thờ", "trên bệ thờ",
               "từ trên bàn thờ", "từ bàn thờ", "trên bàn thờ",
               "from the altar", "off the altar",
               "from altar", "off altar", "from an altar",
               "off an altar")),
    ("pedestal", ("từ trên bệ", "từ bệ", "trên bệ",
                  "from the pedestal", "off the pedestal",
                  "from pedestal", "off pedestal",
                  "from a pedestal", "off a pedestal")),
    ("table", ("từ trên bàn", "từ bàn", "trên bàn", "mặt bàn",
               "trên mặt bàn",
               "from the table", "off the table",
               "from the desk", "off the desk",
               "from table", "off table", "from a table",
               "off a table", "from desk", "off desk",
               "from a desk", "off a desk")),
    ("shelf", ("từ trên kệ", "từ kệ", "trên kệ",
               "from the shelf", "off the shelf",
               "from shelf", "off shelf", "from a shelf",
               "off a shelf")),
    ("anvil", ("từ trên đe", "từ đe", "trên đe",
               "from the anvil", "off the anvil",
               "from anvil", "off anvil", "from an anvil",
               "off an anvil")),
    ("cabinet", ("từ trên tủ", "từ tủ", "trên tủ",
                 "from the cabinet", "off the cabinet",
                 "from cabinet", "off cabinet",
                 "from a cabinet", "off a cabinet")),
)

_TAKE_SEMANTIC_TYPES = frozenset(
    {"PICK_FROM_SURFACE", "BEND_PICK", "TAKE"})


# Resting sentences that name a support surface: the prop's HOME
# rest (where it sits while not held). Unlike the take table above,
# the resting verb itself is the evidence, so this fires for ANY
# semantic type: "Viên đá nằm trên đe, phát sáng" (EMIT) rests the
# stone on the anvil even though EMIT is neither a take nor a
# placement (round-7 insert discipline: the R6 insert showed the
# stone held against a leg because no support was named). Bare
# "trên X" stays gated (a look or a walk past a table is not a
# rest); only the resting verbs below name the home. Altar before
# pedestal: "nằm trên bệ" is a substring of "nằm trên bệ thờ".
_REST_SUPPORT_PHRASES = (
    ("altar", ("nằm trên bệ thờ", "đặt trên bệ thờ",
               "để trên bệ thờ", "nằm trên bàn thờ",
               "đặt trên bàn thờ", "để trên bàn thờ",
               "lies on the altar", "lying on the altar",
               "rests on the altar", "resting on the altar",
               "sits on the altar", "sitting on the altar",
               "placed on the altar",
               "lies on altar", "lying on altar",
               "rests on altar", "resting on altar",
               "sits on altar", "sitting on altar",
               "placed on altar")),
    ("pedestal", ("nằm trên bệ", "đặt trên bệ", "để trên bệ",
                  "lies on the pedestal", "lying on the pedestal",
                  "rests on the pedestal", "resting on the pedestal",
                  "sits on the pedestal", "sitting on the pedestal",
                  "placed on the pedestal",
                  "lies on pedestal", "lying on pedestal",
                  "rests on pedestal", "resting on pedestal",
                  "sits on pedestal", "sitting on pedestal",
                  "placed on pedestal")),
    ("table", ("nằm trên bàn", "đặt trên bàn", "để trên bàn",
               "nằm trên mặt bàn", "đặt trên mặt bàn",
               "để trên mặt bàn",
               "lies on the table", "lying on the table",
               "rests on the table", "resting on the table",
               "sits on the table", "sitting on the table",
               "placed on the table",
               "lies on the desk", "lying on the desk",
               "rests on the desk", "resting on the desk",
               "sits on the desk", "sitting on the desk",
               "placed on the desk",
               "lies on table", "lying on table",
               "rests on table", "resting on table",
               "sits on table", "sitting on table",
               "placed on table",
               "lies on desk", "lying on desk",
               "rests on desk", "resting on desk",
               "sits on desk", "sitting on desk",
               "placed on desk")),
    ("shelf", ("nằm trên kệ", "đặt trên kệ", "để trên kệ",
               "lies on the shelf", "lying on the shelf",
               "rests on the shelf", "resting on the shelf",
               "sits on the shelf", "sitting on the shelf",
               "placed on the shelf",
               "lies on shelf", "lying on shelf",
               "rests on shelf", "resting on shelf",
               "sits on shelf", "sitting on shelf",
               "placed on shelf")),
    ("anvil", ("nằm trên đe", "đặt trên đe", "để trên đe",
               "lies on the anvil", "lying on the anvil",
               "rests on the anvil", "resting on the anvil",
               "sits on the anvil", "sitting on the anvil",
               "placed on the anvil",
               "lies on anvil", "lying on anvil",
               "rests on anvil", "resting on anvil",
               "sits on anvil", "sitting on anvil",
               "placed on anvil")),
    ("cabinet", ("nằm trên tủ", "đặt trên tủ", "để trên tủ",
                 "lies on the cabinet", "lying on the cabinet",
                 "rests on the cabinet", "resting on the cabinet",
                 "sits on the cabinet", "sitting on the cabinet",
                 "placed on the cabinet",
                 "lies on cabinet", "lying on cabinet",
                 "rests on cabinet", "resting on cabinet",
                 "sits on cabinet", "sitting on cabinet",
                 "placed on cabinet")),
)


def source_support_name(normed: str, sem_type) -> str | None:
    """Named support surface a take lifts the prop FROM, or None.

    Only take semantic types name a source support: pocket takes
    (TAKE_FROM_POCKET) and ground takes (PICK_FROM_GROUND) never
    do. The name tells the renderer where the prop rests while
    it is not held -- its home on the support. A resting sentence
    (\"nằm/đặt/để trên X\") names the same home for ANY semantic
    type: the resting verb is the evidence, not the action class.
    """
    for name, phrases in _REST_SUPPORT_PHRASES:
        if _has_any(normed, phrases):
            return name
    if sem_type not in _TAKE_SEMANTIC_TYPES:
        return None
    for name, phrases in _SOURCE_SUPPORT_PHRASES:
        if _has_any(normed, phrases):
            return name
    return None


def _semantic_hand(normed: str) -> str:
    """Interaction hand from explicit mention; NONE when unmentioned
    (the record states story meaning, not the engine's default
    hand -- the event params carry the engine default separately)."""
    if _has_any(normed, ("hai tay", "cả hai tay", "both hands")):
        return "BOTH"
    if _has_any(normed, ("tay phải", "right hand")):
        return "RIGHT"
    if _has_any(normed, ("tay trái", "left hand")):
        return "LEFT"
    return "NONE"


def _held_state(hand: str) -> str:
    return {"RIGHT": "HELD_RIGHT", "LEFT": "HELD_LEFT",
            "BOTH": "HELD_BOTH"}.get(hand, "HELD")


def _semantic_object_states(sem_type: str, hand: str, dest):
    """(before, after) in PropLocation/PropContainer vocabulary."""
    held = _held_state(hand)
    if sem_type == "TAKE_FROM_POCKET":
        return ("IN_POCKET", held)
    if sem_type == "TAKE_OUT":
        return (None, held)
    if sem_type in ("BEND_PICK", "PICK_FROM_GROUND"):
        return ("ON_GROUND", held)
    if sem_type == "PICK_FROM_SURFACE":
        return ("ON_SURFACE", held)
    if sem_type == "TAKE":
        return (None, held)
    if sem_type == "PUT_AWAY":
        after = {"pocket": "IN_POCKET", "ground": "ON_GROUND",
                 "surface": "ON_SURFACE"}.get(dest)
        return (held, after)
    if sem_type == "RELEASE_PROP":
        return (held, "ON_GROUND")
    if sem_type == "PLACE_ON_SURFACE":
        return (held, "ON_SURFACE")
    if sem_type == "OPEN":
        return ("CLOSED", "OPEN")
    if sem_type == "CLOSE":
        return ("OPEN", "CLOSED")
    if sem_type == "RECEIVE_PROP":
        return ("IN_TRANSIT", held)
    if sem_type in ("GIVE", "HAND_OVER"):
        return (held, "IN_TRANSIT")
    if sem_type == "HOLD":
        return (None, held)
    return (None, None)


_SEMANTIC_BODY_PARTS = {
    "HEAD_TILT_DOWN": "head",
    "CROUCH": "torso",
    "WAVE": "hand",
    "NOD": "head",
    "SHRUG": "shoulder",
    "WRITE": "hand",
    "SIGN": "hand",
    "HAMMER_STRIKE": "hand",
    "RECEIVE_PROP": "hand",
    "HOLD": "hand",
    "LOOK_AT": "head",
    "RELEASE_PROP": "hand",
    "PLACE_ON_SURFACE": "hand",
    "SHIELD": "arms",
    "CRACK": "arms",
    "ACTIVATE": "arms",
    "EMIT": "arms",
    "PUNCH": "hand",
    "SLASH": "hand",
    "THRUST": "hand",
    "THROW": "hand",
    "FIRE": "hand",
    "KICK": "foot",
    "BLOCK": "arms",
    "DODGE": "torso",
    "CHARGE": "torso",
    "HIT_REACT": "torso",
}


def _disambiguate_semantic(action_type, normed, match):
    """(semantic_type, rule_name, confidence) or None.

    The verb family comes from _classify; the discriminating
    context decides the semantic type. Confidence is 1.0 when the
    discriminating evidence is explicit in the sentence, 0.85 when
    the source is inferred from verb sense (bare "nhặt", "cúi
    xuống lấy") or the type came from the bare-"lấy" fallback.
    """
    mechanism = match.get("mechanism")
    if mechanism in ("gait_note", "display_verb", "non_character"):
        return None
    if action_type is None:
        return None
    if action_type == "HEAD_TILT":
        raising = _has_any(normed, ("ngẩng đầu", "ngẩng mặt"))
        looking = _has_any(normed, ("nhìn", "liếc", "ngó", "look"))
        if raising and not looking:
            # Head UP: the contract vocabulary has no HEAD_TILT_UP.
            return None
        if raising:
            return ("LOOK_AT", "raise_head_to_look", 1.0)
        return ("HEAD_TILT_DOWN", "head_tilt_down", 1.0)
    if action_type in ("KNEEL_PICK", "BEND_PICK"):
        ground = _has_any(normed, _GROUND_SOURCE_PHRASES)
        bent = _has_any(normed, ("cúi xuống", "cúi", "quỳ"))
        if action_type == "BEND_PICK" or bent:
            return ("BEND_PICK", "bend_pick",
                    1.0 if (ground or bent) else 0.85)
        return ("PICK_FROM_GROUND", "pick_from_ground",
                1.0 if ground else 0.85)
    if action_type == "TAKE_OUT":
        if _semantic_source_location(normed) == "pocket":
            return ("TAKE_FROM_POCKET", "take_from_pocket", 1.0)
        return ("TAKE_OUT", "take_out", 0.85)
    if action_type == "PICK_UP":
        src = _semantic_source_location(normed)
        if src == "surface":
            return ("PICK_FROM_SURFACE", "pick_from_surface", 1.0)
        if src == "ground":
            return ("PICK_FROM_GROUND", "pick_from_ground", 1.0)
        if src == "pocket":
            return ("TAKE_FROM_POCKET", "take_from_pocket", 1.0)
        conf = 0.85 if mechanism in ("take_fallback",
                                     "lift_fallback") else 1.0
        return ("TAKE", "take", conf)
    if action_type == "PUT_AWAY":
        return ("PUT_AWAY", "put_away", 1.0)
    if action_type == "RELEASE":
        # Release destinations decide the semantic type: a drop
        # goes to the ground, a put-down to a surface, and a bare
        # put-down defaults to a surface (0.85 -- pocketing needs
        # the explicit "vào túi", which is PUT_AWAY's rule and
        # matches first). Never PUT_AWAY: the renderer pockets
        # PUT_AWAY and surfaces RELEASE.
        if _has_any(normed, ("đánh rơi", "làm rơi", "rơi khỏi tay",
                             "tuột khỏi tay", "xuống đất", "xuống sàn",
                             "dưới đất")):
            return ("RELEASE_PROP", "release_drop", 1.0)
        if _has_any(normed, ("xuống bàn", "lên bàn", "xuống kệ",
                             "lên kệ", "trên bàn", "xuống ghế")):
            return ("PLACE_ON_SURFACE", "release_place_surface", 1.0)
        return ("PLACE_ON_SURFACE", "release_put_down", 0.85)
    if action_type in ("OPEN_WALLET", "OPEN"):
        return ("OPEN", "open", 1.0)
    if action_type in ("CLOSE_WALLET", "CLOSE"):
        return ("CLOSE", "close", 1.0)
    if action_type in ("HOLD", "HOLD_PEN"):
        return ("HOLD", "hold", 1.0)
    if action_type == "WRITE":
        return ("WRITE", "write", 1.0)
    if action_type == "SIGN":
        return ("SIGN", "sign", 1.0)
    if action_type == "HAND_OVER":
        if _has_any(normed, ("trao tay", "chuyển giao", "bàn giao")):
            return ("HAND_OVER", "hand_over_transfer", 1.0)
        return ("GIVE", "give", 1.0)
    if action_type == "RECEIVE_PROP":
        return ("RECEIVE_PROP", "receive_prop", 1.0)
    if action_type == "CARRY":
        return ("CARRY", "carry", 1.0)
    if action_type == "CROUCH":
        return ("CROUCH", "crouch", 1.0)
    if action_type == "BOARD":
        return ("BOARD", "board", 1.0)
    if action_type == "HAMMER_STRIKE":
        return ("HAMMER_STRIKE", "hammer_strike", 1.0)
    if action_type in ("WALK", "WALK_MUD"):
        return ("WALK", "walk", 1.0)
    if action_type == "MARCH":
        return ("WALK", "march", 1.0)
    if action_type == "RUN":
        return ("RUN", "run", 1.0)
    if action_type == "STOP":
        return ("STOP", "stop", 1.0)
    if action_type == "TURN":
        return ("TURN", "turn", 1.0)
    if action_type == "LOOK_AT":
        return ("LOOK_AT", "look_at", 1.0)
    if action_type in ("SIT_DOWN", "SIT_AT_DESK"):
        return ("SIT", "sit", 1.0)
    if action_type in ("STAND_UP", "STAND_FROM_CHAIR"):
        return ("STAND", "stand", 1.0)
    if action_type == "WAVE":
        return ("WAVE", "wave", 1.0)
    if action_type == "NOD":
        return ("NOD", "nod", 1.0)
    if action_type == "SHRUG":
        return ("SHRUG", "shrug", 1.0)
    if action_type == "BREATHE":
        return ("BREATHE", "breathe", 1.0)
    if action_type == "REACT":
        return ("REACT", "react", 1.0)
    if action_type == "SHIELD":
        return ("SHIELD", "shield", 1.0)
    if action_type == "CRACK":
        return ("CRACK", "crack", 1.0)
    if action_type == "ACTIVATE":
        return ("ACTIVATE", "activate", 1.0)
    if action_type == "EMIT":
        return ("EMIT", "emit", 1.0)
    if action_type in ("PUNCH", "KICK", "SLASH", "THRUST", "THROW",
                       "BLOCK", "DODGE", "CHARGE", "FIRE",
                       "HIT_REACT"):
        return (action_type, action_type.lower(), 1.0)
    # Action-system phase 2 (Round 27): identity mapping, like the
    # combat verbs. GESTURE / FACE_SHIFT fall through to None (no
    # SemanticAction type -- see the semantic map comment).
    if action_type in _PHASE2_IDENTITY_TYPES:
        return (action_type, action_type.lower(), 1.0)
    if action_type == "REACH":
        if _has_phrase(normed, "với lấy"):
            return ("TAKE", "reach_take", 0.85)
        return None
    # RAISE_HAND, POINT, COVER_FACE, face-only, IDLE/WAIT: no
    # SemanticAction type in the contract vocabulary.
    return None


def _resolve_semantic_target(normed, sem_type, prop_id, target_id,
                             prop_index, char_index):
    """Canonical target id: compiler-supplied ids win; mention
    indices serve standalone use; None when unresolvable (never a
    guessed name)."""
    if sem_type in ("GIVE", "HAND_OVER", "LOOK_AT", "TURN",
                      "PUNCH", "KICK", "SLASH", "THRUST", "THROW",
                      "FIRE", "HIT_REACT"):
        if target_id:
            return target_id
    elif prop_id:
        return prop_id
    if prop_index:
        best = None
        for mention, pid in prop_index.items():
            if mention and _has_phrase(normed, mention):
                if best is None or len(mention) > len(best[0]):
                    best = (mention, pid)
        if best is not None:
            return best[1]
    if char_index and sem_type in ("GIVE", "HAND_OVER"):
        match = re.search(r"\bcho\s+([a-zà-ỹ]+(?:\s+[a-zà-ỹ]+)?)",
                          normed)
        if match:
            name = match.group(1).strip()
            if name in char_index:
                return char_index[name]
            for key, ident in char_index.items():
                if key and name.startswith(key):
                    return ident
    return None


def resolve_semantic_action(sentence, *, actor_id, source_scene_id,
                            source_shot_id=None, source_directive_id=None,
                            prop_id=None, target_id=None,
                            classification=None, prop_index=None,
                            char_index=None):
    """Resolve one directive sentence to a SemanticAction, or None.

    ``actor_id`` is required (the caller owns actor resolution).
    ``classification`` is the (action_type, match_info) pair from
    _classify when the caller already classified the sentence (the
    compile path -- one classification per sentence); otherwise the
    sentence is classified with neutral context. ``prop_id`` /
    ``target_id`` are the compiler-resolved canonical ids when
    available; ``prop_index`` / ``char_index`` (mention -> id) serve
    standalone use.
    """
    if not actor_id:
        raise ValueError(
            "resolve_semantic_action requires actor_id: the caller "
            "owns actor resolution and no actor may be invented")
    if not source_scene_id:
        raise ValueError("source_scene_id is required")
    normed = _normalize(sentence)
    if classification is None:
        action_type, _cat, _notes, match = _classify(
            normed, {"locomotion": None, "seated": False})
    else:
        action_type, match = classification
    dis = _disambiguate_semantic(action_type, normed, match)
    if dis is None:
        return None
    sem_type, rule, confidence = dis
    hand = _semantic_hand(normed)
    if sem_type == "SHIELD":
        # The shield pose is definitionally two-armed: both
        # forearms interpose even when the sentence does not say
        # "hai tay". The record states the pose, not the mention.
        hand = "BOTH"
    source = _semantic_source_location(normed)
    if sem_type in ("BEND_PICK", "PICK_FROM_GROUND") and source is None:
        # Verb sense: nhặt / cúi-lấy takes from a low place.
        source = "ground"
    if sem_type == "TAKE_FROM_POCKET":
        source = "pocket"
    if sem_type == "PICK_FROM_SURFACE" and source is None:
        source = "surface"
    dest = _semantic_destination_location(normed, sem_type)
    body = _SEMANTIC_BODY_PARTS.get(sem_type)
    if sem_type == "REACT" and _has_phrase(normed, "vai"):
        body = "shoulder"
    spatial = None
    if sem_type == "CROUCH" and _has_any(normed, ("tránh", "né")):
        spatial = "avoidance"
    elif sem_type in ("HAMMER_STRIKE", "WRITE", "SIGN",
                        "PUNCH", "KICK", "SLASH", "THRUST"):
        spatial = "contact"
    elif (sem_type == "HEAD_TILT_DOWN"
          and _has_phrase(normed, "nghiêng đầu")):
        spatial = "sideways"
    elif action_type == "WALK_MUD":
        spatial = "mud"
    elif action_type == "SIT_AT_DESK":
        spatial = "at_desk"
    intent = None
    if sem_type in ("SHIELD", "BLOCK"):
        intent = "protect"
    elif _has_any(normed, ("suy nghĩ", "suy tư", "trầm tư", "suy ngẫm")):
        intent = "thinking"
    elif _has_any(normed, ("tránh", "né tránh")):
        intent = "avoid"
    elif _has_phrase(normed, "chào"):
        intent = "greeting"
    elif action_type == "MARCH":
        intent = "march"
    before, after = _semantic_object_states(sem_type, hand, dest)
    tid = _resolve_semantic_target(normed, sem_type, prop_id,
                                   target_id, prop_index, char_index)
    return SemanticAction(
        actor_id=actor_id, action_type=sem_type, target_id=tid,
        source_location=source, destination_location=dest,
        body_part=body, interaction_hand=hand,
        object_state_before=before, object_state_after=after,
        spatial_relationship=spatial, action_intent=intent,
        source_scene_id=source_scene_id, source_shot_id=source_shot_id,
        source_directive_id=source_directive_id, source_text=sentence,
        confidence=confidence, provenance=f"phrase-rule:{rule}")


def resolve_semantic_actions(package, timeline=None):
    """Resolve every ACTION directive in a package to SemanticActions.

    Implemented through compile_actions (single actor-resolution
    path, by construction consistent with the compiled events).
    Sentences with no actor or no semantic type yield no record.
    """
    records: list = []
    compile_actions(package, timeline, semantic_sink=records)
    return records


def _inference_reason(match_info: dict, action_type) -> str:
    """Human-readable reason naming what decided the classification."""
    mechanism = match_info.get("mechanism")
    phrase = match_info.get("phrase")
    detail = match_info.get("detail") or ""
    if mechanism == "rule":
        return f"classification rule {action_type}: phrase {phrase!r}"
    if mechanism == "take_fallback":
        return f"bare-'lấy' fallback {phrase!r} -> {action_type}"
    if mechanism == "lift_fallback":
        return f"bare-'nâng' fallback {phrase!r} -> {action_type}"
    if mechanism == "discontinuous":
        return f"discontinuous verb pattern {phrase!r} -> {action_type}"
    if mechanism == "sway":
        return f"sway pattern {phrase!r} -> CARRY"
    if mechanism == "gait_note":
        return f"gait/quality note {phrase!r}: {detail}"
    if mechanism in ("display_verb", "non_character"):
        return detail or f"non-character sentence ({phrase!r})"
    return detail or f"directive sentence -> {action_type}"


def compile_actions(scene_package: dict, timeline: dict | None = None,
                    inferred_cues=None, semantic_sink=None,
                    conflict_sink=None):
    """Compile every ACTION directive into events + unsupported.

    See the module docstring for the exact output contract. Every
    event and unsupported entry carries the provenance contract
    (source_script_hash / source_scene_id / source_shot_id /
    source_directive_id / action_origin / inference_reason /
    authorization_status) plus semantic_action_type. When
    ``semantic_sink`` (a list) is supplied, the resolved
    SemanticAction records are appended to it. When ``inferred_cues``
    (detailed cue records) is supplied, the conflict mechanism runs
    before the return: unresolved mandatory conflicts raise
    UnauthorizedStoryChange, and every ConflictRecord found is
    appended to ``conflict_sink`` when one is supplied. None (the
    default) leaves existing callers unchanged.
    """
    package = scene_package or {}
    fp = _first_person_info(package)
    char_map, extras = _character_index(package)
    gait_profiles = _gait_profile_index(package)
    _props, prop_terms = _prop_index(package)
    # Round-6 grip readability: a two-hand grip flanks the prop's
    # drawn size, so the compiler resolves each prop id to its
    # drawable kind (the adapter's explicit kind; "generic" when
    # absent) and stamps the flank width on both-hand events.
    _prop_kinds = {str(pr.get("id") or pr.get("name")): str(
        pr.get("kind") or "generic").strip().lower()
        for pr in _props if isinstance(pr, dict)
        and (pr.get("id") or pr.get("name"))}
    shot_expressions = compile_shot_expressions(package)
    char_expressions = compile_shot_character_expressions(package,
                                                          char_map)
    spans, time_source = _shot_spans(package, timeline)
    script_hash = _script_hash(package)
    # Directives whose span came from the caller's explicit spans
    # dict drive at least one rendered shot; every other directive
    # falls back to a (0, 0) span with sequential estimates from
    # t=0, and its events render nowhere. The per-event span_source
    # flag lets the renderer (cross-shot prop memory, seated-state
    # carry-over) and the P9 audit tell the two apart: phantom
    # times from unrendered directives must never poison state
    # that real rendered shots depend on.
    _raw_spans = (timeline or {}).get("spans")
    supplied_ids = set(_raw_spans) if isinstance(_raw_spans, dict) \
        else set()

    # Group sentences by shot, preserving script order.
    by_shot: dict[str, list[dict]] = {}
    shot_order: list[str] = []
    shot_meta: dict[str, dict] = {}
    for number, shot_id, shot, sentence, line in _iter_action_sentences(
            package):
        key = str(shot_id) if shot_id else f"SC{int(number or 0):02d}_SH01"
        if key not in by_shot:
            by_shot[key] = []
            shot_order.append(key)
            shot_meta[key] = {"scene_number": number, "shot": shot}
        by_shot[key].append({"sentence": sentence, "line": line})

    events: list[dict] = []
    unsupported: list[dict] = []
    semantic_records: list = []

    def _emit_expression_events(shot_id, number, start, end, entries):
        # Shot-span EXPRESSION_HOLD overlays, one per character the
        # V1 EXPRESSION field names. Emitted AFTER the shot's body
        # events so a sentence-level expression window (earlier in
        # the renderer's keyframe list) wins within its span.
        # Face-only: no span time consumed, no dependencies, no
        # semantic record -- the EXPRESSION field is a shot
        # attribute, not an action sentence.
        _prim, _dflt, _state = PRIMITIVE_MAP["EXPRESSION_HOLD"]
        for actor_id, entry in entries.items():
            action_id = f"{shot_id}_EXPR_{actor_id}"
            events.append({
                "action_id": action_id,
                "actor_id": actor_id,
                "action_type": "EXPRESSION_HOLD",
                "target_id": None,
                "prop_id": None,
                "start_time": round(float(start), 3),
                "end_time": round(float(end), 3),
                "required_pose": {
                    "primitive": _prim,
                    "params": {"hand": "r",
                               "expression": entry["expression"]},
                    "completion": _completion_text("EXPRESSION_HOLD"),
                },
                "contact_points": _contact_points(
                    "EXPRESSION_HOLD", "r", None, None, None),
                "animation_dependencies": [],
                "completion_state": {
                    "state": _state,
                    "details": _completion_details({
                        "prop_id": None,
                        "action_type": "EXPRESSION_HOLD",
                        "paper_id": None}),
                },
                "shot_id": shot_id,
                "scene_number": number,
                "directive_text": entry["raw"],
                "expression": entry["expression"],
                "time_source": time_source,
                "source_script_hash": script_hash,
                "source_scene_id": _scene_id(number),
                "source_shot_id": shot_id,
                "source_directive_id": action_id,
                "action_origin":
                    ActionOrigin.EXPLICIT_SCRIPT_ACTION.value,
                "inference_reason": _inference_reason(
                    {"mechanism": "shot_expression",
                     "detail": (f"V1 EXPRESSION field "
                                f"{entry['raw']!r} names {actor_id}")},
                    "EXPRESSION_HOLD"),
                "authorization_status":
                    AuthorizationStatus.AUTHORIZED.value,
                "semantic_action_type": None,
                "destination_support": None,
                "source_support": None,
                "span_source": ("supplied" if shot_id in supplied_ids
                                else "estimated"),
                "notes": ["shot-span expression hold from the V1 "
                          "EXPRESSION field"],
                "overflow": False,
                "source_line": entry["line"],
            })
    # Cross-shot compiler state (per scene): seated actors + last
    # locomotion type, for sit/stand pairing and gait notes.
    scene_state: dict[int, dict] = {}

    for shot_id in shot_order:
        items = by_shot[shot_id]
        number = shot_meta[shot_id]["scene_number"]
        state = scene_state.setdefault(
            int(number or 0), {"seated": set(), "locomotion": None,
                               "last_actor": None})
        span = spans.get(shot_id)
        if span is None:
            # Scene-level actions with no shot span: use the scene's
            # first shot span, else a zero span (events still get
            # sequential estimates from t=0 of the scene).
            span = (0.0, 0.0)
        shot_start, shot_end = span
        shot_span = max(shot_end - shot_start, 0.0)
        expression = (shot_expressions.get(shot_id) or {}).get("expression")
        # Receiver hand for this shot's handovers: the first hand
        # mention in the shot's sentences ("tay phải" / "tay trái"),
        # else the engine default "l".
        receive_hand = _receive_hand_from_text(
            "\n".join(item["sentence"] for item in items))

        # Round 27: mutual-combat exchange expansion. A clause
        # naming two actors + an exchange phrase becomes TWO strike
        # directives (A->B, B->A) sharing the original sentence
        # text; the loop below honors the forced actor/target/verb.
        # Unresolvable exchanges fall through to the normal path
        # untouched (SLASH's "exchange blows" phrase).
        expanded_items: list[dict] = []
        for item in items:
            _norm = _normalize(item["sentence"])
            _expanded = False
            if _has_any(_norm, _EXCHANGE_PHRASES):
                _roles = resolve_sentence_roles(
                    item["sentence"], normed=_norm,
                    char_map=char_map, extras=extras,
                    action_type="SLASH",
                    match={"mechanism": "exchange", "phrase": None,
                           "detail": ""},
                    primary_character=fp["primary_character"],
                    first_person_enabled=fp["enabled"],
                    carry_actor=state["last_actor"])
                _a = _roles["actor_id"]
                _t = _roles["target_id"]
                if _a and _t and _a != _t:
                    _verb = ("SLASH"
                             if _has_any(_norm, _WEAPON_WORDS)
                             else "PUNCH")
                    for _n, (_act, _tgt) in enumerate(
                            ((_a, _t), (_t, _a)), 1):
                        expanded_items.append({
                            "sentence": item["sentence"],
                            "line": item["line"],
                            "_exchange": {
                                "actor_id": _act,
                                "target_id": _tgt,
                                "verb": _verb, "beat": _n,
                                "phrase": _matching_phrase(
                                    _norm, _EXCHANGE_PHRASES),
                            },
                        })
                    _expanded = True
            if not _expanded:
                expanded_items.append(item)
        items = expanded_items

        # First pass: classify + resolve, collecting durations.
        planned: list[dict] = []
        for ordinal, item in enumerate(items, 1):
            sentence = item["sentence"]
            normed = _normalize(sentence)
            action_id = f"{shot_id}_ACT{ordinal:02d}"
            exchange = item.get("_exchange")
            if exchange is not None:
                action_type = exchange["verb"]
                category = None
                notes = [f"exchange beat {exchange['beat']} of 2: "
                         f"mutual-combat directive, strike + return "
                         f"strike sharing one directive text"]
                match = {"mechanism": "exchange",
                         "phrase": exchange["phrase"],
                         "detail": "mutual-combat exchange expansion"}
            else:
                action_type, category, notes, match = _classify(normed, {
                    "locomotion": state["locomotion"],
                    "seated": bool(state["seated"]),
                })
            if action_type is None:
                unsupported.append({
                    "action_id": action_id,
                    "reason": _unsupported_reason(category, sentence),
                    "directive_text": sentence,
                    "category": category,
                    "shot_id": shot_id,
                    "scene_number": number,
                    "source_line": item["line"],
                    "source_script_hash": script_hash,
                    "source_scene_id": _scene_id(number),
                    "source_shot_id": shot_id,
                    "source_directive_id": action_id,
                    "action_origin":
                        ActionOrigin.UNSUPPORTED_ACTION.value,
                    "inference_reason": _inference_reason(match, None),
                    "authorization_status":
                        AuthorizationStatus.REJECTED.value,
                    "semantic_action_type": None,
                })
                continue
            # Semantic role resolution (positional: the subject
            # before the verb is the actor; a "cho + name"
            # complement is the recipient, never the actor -- see
            # resolve_sentence_roles). Exchange beats carry forced
            # roles from the expansion above.
            if exchange is not None:
                roles = {"actor_id": exchange["actor_id"],
                         "target_id": exchange["target_id"],
                         "notes": []}
            else:
                roles = resolve_sentence_roles(
                    sentence, normed=normed, char_map=char_map,
                    extras=extras, action_type=action_type, match=match,
                    primary_character=fp["primary_character"],
                    first_person_enabled=fp["enabled"],
                    carry_actor=state["last_actor"])
            actor_id = roles["actor_id"]
            notes.extend(roles["notes"])
            if actor_id is None:
                # Object-state changes (CRACK/ACTIVATE/EMIT) route
                # to the environment stage: no character performs
                # them, so NO_ACTOR would fatal the job over a
                # sentence that was never a character action.
                if action_type in _OBJECT_STATE_TYPES:
                    _no_actor_category = "ENVIRONMENT"
                    _no_actor_reason = (
                        "object-state change with no character "
                        "actor; routed to the environment stage")
                else:
                    _no_actor_category = "NO_ACTOR"
                    _no_actor_reason = (
                        "no actor resolvable from the sentence, "
                        "the shot or the scene")
                unsupported.append({
                    "action_id": action_id,
                    "reason": _no_actor_reason,
                    "directive_text": sentence,
                    "category": _no_actor_category,
                    "shot_id": shot_id,
                    "scene_number": number,
                    "source_line": item["line"],
                    "source_script_hash": script_hash,
                    "source_scene_id": _scene_id(number),
                    "source_shot_id": shot_id,
                    "source_directive_id": action_id,
                    "action_origin":
                        ActionOrigin.UNSUPPORTED_ACTION.value,
                    "inference_reason": _inference_reason(
                        match, action_type),
                    "authorization_status":
                        AuthorizationStatus.REJECTED.value,
                    "semantic_action_type": None,
                })
                continue
            state["last_actor"] = actor_id
            # Prop + target resolution.
            prop_id = _resolve_prop(normed, prop_terms, action_type)
            giver_id = None
            paired_handover_id = None
            if action_type == "RECEIVE_PROP":
                # A receive completes the transfer the shot already
                # directed: pair it with the shot's earlier
                # HAND_OVER (backward-only -- the giver sentence
                # precedes the receiver sentence in directive
                # order). The pairing records the giver for the
                # ownership transition whether or not the prop is
                # declared; the prop itself is inherited only when
                # the receive names none ("Zeus nhận bằng tay
                # phải") and the handover carries one.
                for prior in reversed(planned):
                    if prior["action_type"] == "HAND_OVER":
                        giver_id = prior["actor_id"]
                        paired_handover_id = prior["action_id"]
                        if prop_id is None and prior["prop_id"]:
                            prop_id = prior["prop_id"]
                            notes.append(
                                "receive inherits the shot's handover "
                                "prop (no prop named in this sentence)")
                        break
            # Target / recipient from the same positional
            # resolution (one role decision per sentence -- the
            # target cannot disagree with the actor about who did
            # what to whom).
            target_id = roles["target_id"]
            if action_type == "HAND_OVER":
                recipient_id = target_id
            elif action_type == "RECEIVE_PROP":
                recipient_id = actor_id
            else:
                recipient_id = None
            # Paper for WRITE/SIGN: the letter/document prop when one
            # is named or when the package has exactly one paper-like
            # prop; else None (staging supplies the paper).
            paper_id = None
            if action_type in ("WRITE", "SIGN"):
                paper_id = _paper_prop(normed, prop_terms, package)
                if prop_id is None:
                    prop_id = _pen_prop(prop_terms, package)
            if action_type in ("WALK", "RUN", "MARCH", "WALK_MUD"):
                state["locomotion"] = action_type
            if action_type == "SIT_AT_DESK":
                state["seated"].add(actor_id)
            if action_type in ("STAND_FROM_CHAIR", "STAND_UP"):
                state["seated"].discard(actor_id)
            if match["mechanism"] == "gait_note":
                origin = ActionOrigin.SAFE_SUPPORTING_ACTION.value
            else:
                origin = ActionOrigin.EXPLICIT_SCRIPT_ACTION.value
            status = AuthorizationStatus.AUTHORIZED.value
            # One semantic resolution per directive, reusing this
            # pass's classification + actor/prop/target ids (single
            # resolution path -- the record cannot disagree with the
            # event about who did what to which prop).
            # No scene id (synthetic/legacy packages) -> no
            # semantic record: the record requires provenance and
            # must never be built on an invented id.
            scene_id = _scene_id(number)
            semantic = None
            if scene_id:
                semantic = resolve_semantic_action(
                    sentence, actor_id=actor_id,
                    source_scene_id=scene_id,
                    source_shot_id=shot_id,
                    source_directive_id=action_id,
                    prop_id=prop_id, target_id=target_id,
                    classification=(action_type, match))
            if semantic is not None:
                semantic_records.append(semantic)
            support_name = destination_support_name(
                normed, semantic.action_type if semantic else None)
            home_name = source_support_name(
                normed, semantic.action_type if semantic else None)
            planned.append({
                "action_id": action_id, "actor_id": actor_id,
                "action_type": action_type, "target_id": target_id,
                "prop_id": prop_id, "paper_id": paper_id,
                "recipient_id": recipient_id,
                "giver_id": giver_id,
                "paired_handover_id": paired_handover_id,
                "sentence": sentence, "line": item["line"],
                "notes": notes,
                "destination_support": support_name,
                "source_support": home_name,
                "duration": ACTION_DURATIONS[action_type],
                "pocket": _pocket_mentioned(normed),
                "action_origin": origin,
                "authorization_status": status,
                "inference_reason": _inference_reason(
                    match, action_type),
                "semantic_action_type":
                    semantic.action_type if semantic else None,
            })

        # Second pass: layout in time + dependencies.
        total = sum(p["duration"] for p in planned)
        overflow = False
        if planned and shot_span > 0.0 and total > shot_span:
            floors = MIN_EVENT_SEC * len(planned)
            if floors > shot_span:
                overflow = True
                scale = 1.0  # keep floors; events overrun the span
            else:
                scale = shot_span / total
        else:
            scale = 1.0
        cursor = shot_start
        prev_by_actor: dict[str, str] = {}
        last_prop_event: dict[str, str] = {}
        last_by_type: dict[str, str] = {}
        for plan in planned:
            dur = max(MIN_EVENT_SEC, plan["duration"] * scale)
            start = cursor
            end = cursor + dur
            cursor = end
            primitive, _default, completion_kind = PRIMITIVE_MAP[
                plan["action_type"]]
            hand = "r"
            if plan["action_type"] in ("OPEN_WALLET", "CLOSE_WALLET",
                                       "SHIELD", "BLOCK"):
                # SHIELD guards with both arms (the semantic
                # record's interaction_hand is BOTH); the event
                # params must agree so the trackers stage HELD_BOTH.
                hand = "both"
            elif (plan["action_type"] in _BOTH_HAND_EVENT_TYPES
                    and _semantic_hand(_normalize(plan["sentence"]))
                    == "BOTH"):
                # "nâng lõi đá bằng hai tay": the event carries the
                # story's both-hands grip so the state machine
                # (HELD_BOTH, midpoint), the primitives (both hands
                # converge) and the audits (both hands checked) all
                # honor it. Before this, every such event staged at
                # one hand while the semantic record said BOTH.
                hand = "both"
            elif plan["action_type"] == "RECEIVE_PROP":
                # The receiving hand: the receive sentence's own hand
                # mention wins (it names the receiver's hand); else
                # the shot's receiver hand (which defaults to "l").
                # Without this, a left-hand receive staged the prop
                # at the right hand -- the PSM attachment and the
                # receive primitive both read this param.
                mentioned = _hand_mentioned(plan["sentence"])
                hand = mentioned if mentioned is not None \
                    else receive_hand
            params: dict = {"hand": hand}
            if hand == "both" and primitive in (
                    "pick_up", "bend_pick", "kneel_pick",
                    "present_prop") and plan.get("prop_id"):
                _fw, _fh = geometry_footprint(
                    _prop_kinds.get(str(plan["prop_id"]), "generic"))
                # Hands grip the prop's drawn edges: half the
                # footprint width plus a 6 px margin. The contact
                # audit's gap norm (limit 2.0 hand-sizes) admits
                # edge grips; the old fixed +-12 px flank hid both
                # hands inside the prop's silhouette.
                params["flank_px"] = round(_fw / 2.0 + 6.0, 1)
            if plan["action_type"] == "SIT_AT_DESK":
                params["furniture"] = "desk"
            if plan["action_type"] in ("TAKE_OUT", "PUT_AWAY"):
                params["pocket"] = bool(plan["pocket"])
            if plan["action_type"] == "WRITE":
                params["paper_id"] = plan["paper_id"]
            if plan["action_type"] == "SIGN":
                params["paper_id"] = plan["paper_id"]
            if plan["action_type"] == "REACT":
                params["kind"] = _react_kind(plan["sentence"])
            if plan["action_type"] in ("EXPRESSION_HOLD", "BROW_RAISE",
                                       "BLINK"):
                params["expression"] = expression
            if plan["action_type"] in _LOCOMOTION_STATES:
                params["locomotion_state"] = _LOCOMOTION_STATES[
                    plan["action_type"]]
                if _is_retreat(plan["sentence"]):
                    # The walk direction flips at render time: a
                    # retreat steps AWAY from the other character.
                    params["retreat"] = True
            if plan["action_type"] == "HAND_OVER":
                params["receive_hand"] = receive_hand
            # Round 27 params.
            if plan["action_type"] == "FACE_SHIFT":
                # The clause's own expression, not the shot's: the
                # face system renders face_only events from
                # params["expression"] (same shape as
                # _emit_expression_events).
                from .expression_library import interpret_detailed
                _face = interpret_detailed(plan["sentence"])
                params["expression"] = _face["expression"]
            if plan["action_type"] in ("SCRATCH", "WIPE", "BRUSH_OFF"):
                params.update(_groom_params(
                    _normalize(plan["sentence"]), plan["action_type"]))
            if plan["action_type"] == "GENTLE_TOUCH":
                params["style"] = _touch_style(
                    _normalize(plan["sentence"]))
            if plan["action_type"] == "TAP":
                params["count"] = _tap_count(
                    _normalize(plan["sentence"]))
            if plan["action_type"] in ("STEP_BACK", "RETREAT"):
                params["steps"] = (
                    1 if plan["action_type"] == "STEP_BACK" else 3)
                params["retreat"] = True
            if plan["actor_id"] in gait_profiles:
                params["gait_profile"] = gait_profiles[plan["actor_id"]]
            deps: list[str] = []
            prev = prev_by_actor.get(plan["actor_id"])
            if prev:
                deps.append(prev)
            if plan["prop_id"]:
                last = last_prop_event.get(plan["prop_id"])
                if last and last not in deps:
                    deps.append(last)
            if plan["action_type"] in ("WRITE", "SIGN"):
                for dep_type in ("HOLD_PEN", "SIT_AT_DESK"):
                    dep = last_by_type.get(dep_type)
                    if dep and dep not in deps:
                        deps.append(dep)
            if plan["action_type"] == "HAND_OVER":
                for dep_type in ("PICK_UP", "HOLD", "TAKE_OUT"):
                    dep = last_by_type.get(dep_type)
                    if dep and dep not in deps:
                        deps.append(dep)
            if plan["action_type"] in ("PUT_AWAY", "RELEASE"):
                for dep_type in ("PICK_UP", "HOLD", "HOLD_PEN",
                                 "TAKE_OUT", "WRITE", "SIGN"):
                    dep = last_by_type.get(dep_type)
                    if dep and dep not in deps:
                        deps.append(dep)
            if plan["action_type"] == "CLOSE_WALLET":
                dep = last_by_type.get("OPEN_WALLET")
                if dep and dep not in deps:
                    deps.append(dep)
            if plan["action_type"] == "STAND_FROM_CHAIR":
                dep = last_by_type.get("SIT_AT_DESK")
                if dep and dep not in deps:
                    deps.append(dep)
            completion = {
                "state": completion_kind,
                "details": _completion_details(plan),
            }
            events.append({
                "action_id": plan["action_id"],
                "actor_id": plan["actor_id"],
                "action_type": plan["action_type"],
                "target_id": plan["target_id"],
                "prop_id": plan["prop_id"],
                "start_time": round(start, 3),
                "end_time": round(end, 3),
                "required_pose": {
                    "primitive": primitive,
                    "params": params,
                    "completion": _completion_text(plan["action_type"]),
                },
                "contact_points": _contact_points(
                    plan["action_type"], hand,
                    plan["prop_id"], plan["target_id"], plan["paper_id"],
                    target_hand=(receive_hand
                                 if plan["action_type"] == "HAND_OVER"
                                 else None)),
                "animation_dependencies": deps,
                "completion_state": completion,
                "shot_id": shot_id,
                "scene_number": number,
                "directive_text": plan["sentence"],
                "expression": (params.get("expression")
                               if plan["action_type"] == "FACE_SHIFT"
                               else expression),
                "time_source": time_source,
                "source_script_hash": script_hash,
                "source_scene_id": _scene_id(number),
                "source_shot_id": shot_id,
                "source_directive_id": plan["action_id"],
                "action_origin": plan["action_origin"],
                "inference_reason": plan["inference_reason"],
                "authorization_status": plan["authorization_status"],
                "semantic_action_type": plan["semantic_action_type"],
                "destination_support": plan["destination_support"],
                "source_support": plan["source_support"],
                "span_source": ("supplied" if shot_id in supplied_ids
                                else "estimated"),
                "notes": plan["notes"],
                "overflow": overflow,
                "source_line": plan["line"],
            })
            if plan["action_type"] in ("HAND_OVER", "RECEIVE_PROP"):
                # Transfer record: giver, receiver, receiving hand
                # and the ownership transition (sprint section 5).
                # A counterpart that is not directed stays None --
                # ownership is never invented.
                record = {
                    "recipient_id": plan["recipient_id"],
                    "ownership_before": (
                        plan["actor_id"]
                        if plan["action_type"] == "HAND_OVER"
                        else plan["giver_id"]),
                    "ownership_after": plan["recipient_id"],
                    "recipient_hand": (
                        receive_hand
                        if plan["action_type"] == "HAND_OVER"
                        else hand),
                }
                if plan["action_type"] == "RECEIVE_PROP":
                    record["paired_handover_id"] = \
                        plan["paired_handover_id"]
                events[-1].update(record)
            prev_by_actor[plan["actor_id"]] = plan["action_id"]
            if plan["prop_id"]:
                last_prop_event[plan["prop_id"]] = plan["action_id"]
            last_by_type[plan["action_type"]] = plan["action_id"]

        _expr_map = char_expressions.get(shot_id)
        if _expr_map:
            _emit_expression_events(shot_id, number, shot_start,
                                    shot_end, _expr_map["entries"])

    # Shots with named expressions but no action sentences never
    # entered the loop above; their expression holds still emit
    # (expressions must not depend on action sentences existing).
    for shot_id, _expr_map in char_expressions.items():
        if shot_id in shot_order:
            continue
        _span = spans.get(shot_id) or (0.0, 0.0)
        _emit_expression_events(shot_id, _expr_map["scene_number"],
                                _span[0], _span[1],
                                _expr_map["entries"])

    if semantic_sink is not None:
        semantic_sink.extend(semantic_records)
    if inferred_cues is not None:
        found = check_cue_authorization(events, inferred_cues,
                                        unsupported)
        if conflict_sink is not None:
            conflict_sink.extend(found)

    # Combat / control pairing (Round 22 + Round 27): a contact
    # strike whose target resolved to a CHARACTER auto-pairs a
    # HIT_REACT on the target at the strike's contact instant --
    # the reaction is part of the strike the script directed, not
    # an invented action. Paired only into a gap: never cut a
    # covering event (it would freeze mid-motion locomotion), and
    # never shorter than 0.2 s. Face-only overlays (EXPRESSION_HOLD
    # / face_only) span whole shots but move no joints: they
    # neither cover the contact nor clip the reaction. Round 27
    # adds: knockback travel on strike reactions, hit-stated
    # THROW/FIRE reactions at projectile arrival, FREEZE paired
    # with IMMOBILIZE, and GRAPPLED spanning a GRAPPLE window.
    _char_ids = set(char_map.values())
    _by_actor: dict[str, list[dict]] = {}
    for _ev in events:
        _by_actor.setdefault(str(_ev.get("actor_id")), []).append(_ev)

    def _motion_events(actor_id):
        return sorted(
            (e for e in _by_actor.get(str(actor_id), [])
             if ((e.get("required_pose") or {}).get("primitive")
                 != "face_only")),
            key=lambda e: float(e.get("start_time", 0.0)))

    def _gap_window(target_events, start, want_end):
        """End of the gap starting at `start`, or None when the
        start is covered or the gap is shorter than 0.2 s."""
        if any(float(e.get("start_time", 0.0)) <= start
               < float(e.get("end_time", 0.0))
               for e in target_events):
            return None
        _next = min(
            (float(e.get("start_time", 0.0)) for e in target_events
             if float(e.get("start_time", 0.0)) > start),
            default=None)
        _end = want_end
        if _next is not None:
            _end = min(_end, _next)
        if _end - start < 0.2:
            return None
        return _end

    def _paired_event(source, actor_id, action_type, primitive,
                      start, end, params, mechanism, label, detail):
        # HIT_REACT keeps its Round 22 id suffix (fixtures and
        # downstream readers key on it); new pairings use the type.
        _suffix = ("HITREACT" if action_type == "HIT_REACT"
                   else action_type)
        _action_id = f"{source.get('action_id')}_{_suffix}"
        _event = {
            "action_id": _action_id,
            "actor_id": actor_id,
            "action_type": action_type,
            "target_id": source.get("actor_id"),
            "prop_id": None,
            "start_time": round(start, 3),
            "end_time": round(end, 3),
            "required_pose": {
                "primitive": primitive,
                "params": params,
                "completion": _completion_text(action_type),
            },
            "contact_points": _contact_points(
                action_type, "r", None, source.get("actor_id"), None),
            "animation_dependencies": [source.get("action_id")],
            "completion_state": {
                "state": PRIMITIVE_MAP[action_type][2],
                "details": _completion_details({
                    "prop_id": None, "action_type": action_type,
                    "paper_id": None}),
            },
            "shot_id": source.get("shot_id"),
            "scene_number": source.get("scene_number"),
            "directive_text": f"{label} paired with "
                              f"{source.get('action_id')}",
            "time_source": source.get("time_source"),
            "source_script_hash": source.get("source_script_hash"),
            "source_scene_id": source.get("source_scene_id"),
            "source_shot_id": source.get("source_shot_id"),
            "source_directive_id": _action_id,
            "action_origin":
                ActionOrigin.PLANNER_INFERRED_ACTION.value,
            "inference_reason": _inference_reason(
                {"mechanism": mechanism, "detail": detail},
                action_type),
            "authorization_status":
                AuthorizationStatus.INFERRED.value,
            "semantic_action_type": None,
            "destination_support": None,
            "paired_source_id": source.get("action_id"),
        }
        if action_type == "HIT_REACT":
            # Round 22 key kept for backward compatibility.
            _event["paired_strike_id"] = source.get("action_id")
        return _event

    _paired: list[dict] = []
    for _ev in list(events):
        _type = _ev.get("action_type")
        _tid = _ev.get("target_id")
        if _type in ("PUNCH", "KICK", "SLASH", "THRUST"):
            if _tid is None or str(_tid) not in _char_ids:
                continue
            _prim = (_ev.get("required_pose") or {}).get("primitive")
            _cu = COMBAT_CONTACT_U.get(str(_prim))
            if _cu is None:
                continue
            _start = float(_ev.get("start_time", 0.0))
            _contact = _start + _cu * max(
                float(_ev.get("end_time", _start)) - _start, 0.0)
            _end = _gap_window(_motion_events(_tid), _contact,
                               _contact + 0.6)
            if _end is None:
                continue
            _paired.append(_paired_event(
                _ev, _tid, "HIT_REACT", "hit_react", _contact, _end,
                {"hand": "r",
                 "knockback_px": _KNOCKBACK_PX[_type]},
                "hit_react_pair", "Hit reaction",
                (f"contact strike {_ev.get('action_id')} "
                 f"at {_contact:.3f}s targets {_tid}")))
        elif _type in ("THROW", "FIRE"):
            # Projectile reactions pair ONLY when the directive
            # states the hit; a bare throw may miss.
            if _tid is None or str(_tid) not in _char_ids:
                continue
            if not _has_any(
                    _normalize(_ev.get("directive_text") or ""),
                    _HIT_STATED_PHRASES):
                continue
            _arrival = float(_ev.get("end_time", 0.0)) + 0.1
            _end = _gap_window(_motion_events(_tid), _arrival,
                               _arrival + 0.6)
            if _end is None:
                continue
            _paired.append(_paired_event(
                _ev, _tid, "HIT_REACT", "hit_react", _arrival, _end,
                {"hand": "r"},
                "projectile_hit_pair", "Projectile hit reaction",
                (f"hit-stated projectile {_ev.get('action_id')} "
                 f"arrives at {_arrival:.3f}s on {_tid}")))
        elif _type == "IMMOBILIZE":
            if _tid is None or str(_tid) not in _char_ids:
                continue
            _start = float(_ev.get("start_time", 0.0))
            _dur = max(float(_ev.get("end_time", _start)) - _start,
                       0.0)
            _freeze_start = _start + 0.5 * _dur
            _end = _gap_window(_motion_events(_tid), _freeze_start,
                               _freeze_start + 0.8)
            if _end is None:
                continue
            _paired.append(_paired_event(
                _ev, _tid, "FREEZE", "freeze_hold", _freeze_start,
                _end, {"hand": "r"},
                "freeze_pair", "Freeze",
                (f"immobilize cast {_ev.get('action_id')} "
                 f"takes hold at {_freeze_start:.3f}s on {_tid}")))
        elif _type == "GRAPPLE":
            if _tid is None or str(_tid) not in _char_ids:
                continue
            _start = float(_ev.get("start_time", 0.0))
            _end = float(_ev.get("end_time", _start))
            # The hold spans the whole grapple window: ANY overlap
            # with a target motion event vetoes the pairing.
            _target_events = _motion_events(_tid)
            if any(float(e.get("start_time", 0.0)) < _end
                   and float(e.get("end_time", 0.0)) > _start
                   for e in _target_events):
                continue
            _paired.append(_paired_event(
                _ev, _tid, "GRAPPLED", "grappled_hold", _start,
                _end, {"hand": "r"},
                "grappled_pair", "Grappled hold",
                (f"grapple {_ev.get('action_id')} holds {_tid} "
                 f"for the full window")))
    events.extend(_paired)

    return events, unsupported


def _unsupported_reason(category: str | None, sentence: str) -> str:
    reasons = {
        "MAP": "map/geography directive: handled by the map renderer, "
               "not a character action",
        "CAMERA": "camera/framing directive: handled by the camera "
                  "stage, not a character action",
        "ENVIRONMENT": "environment/weather directive: handled by the "
                       "environment engine, not a character action",
        "AUDIO": "audio directive: handled by the audio stage, not a "
                 "character action",
        "DIALOGUE": "dialogue-delivery note: expression is carried by "
                    "the spoken line's EXPRESSION field",
        "COSTUME_STATE": "costume/state description: no animation "
                         "primitive changes costume state",
        "UNCLEAR": "no action mapping for this scripted sentence",
        "NO_ACTOR": "no actor resolvable from the sentence, the shot "
                    "or the scene",
    }
    return reasons.get(category or "UNCLEAR",
                       "no action mapping for this scripted sentence")


def _paper_prop(normed: str, prop_terms: dict, package: dict):
    """The paper-like prop for WRITE/SIGN: a named letter/document
    prop, else the package's only paper-like prop, else None."""
    for pid, words in prop_terms.items():
        prop = next((p for p in package.get("props") or []
                     if (p.get("id") or p.get("name")) == pid), None)
        kind = str((prop or {}).get("kind") or "").lower()
        if kind in ("letter", "document", "paper", "form"):
            if any(_has_phrase(normed, w) for w in words):
                return pid
    paper_like = []
    for prop in package.get("props") or []:
        kind = str(prop.get("kind") or "").lower()
        if kind in ("letter", "document", "paper", "form"):
            paper_like.append(prop.get("id") or prop.get("name"))
    if len(paper_like) == 1:
        return paper_like[0]
    return None


def _pen_prop(prop_terms: dict, package: dict):
    """The package's pen prop id, when exactly one exists."""
    pens = [prop.get("id") or prop.get("name")
            for prop in package.get("props") or []
            if str(prop.get("kind") or "").lower() == "pen"]
    return pens[0] if len(pens) == 1 else None


def _is_retreat(sentence: str) -> bool:
    """True when a locomotion sentence steps BACK / away.

    "Ông Ba lùi lại một bước" (steps back in astonishment) must not
    render as a step TOWARD the other character: the renderer's walk
    direction defaults toward the other character, and without this
    marker every retreat walks into the scene it recoils from (R6-D1
    residue: the watcher walked into the hammer's arc). Whole-word
    tokens only: bare "lùi" is a distinctive verb, and the English
    forms are matched as padded phrases.
    """
    tokens = set(_tokens(sentence))
    if tokens & {"lùi", "lui", "retreat", "recoil"}:
        return True
    normed = " " + _normalize(sentence) + " "
    return any(p in normed for p in (
        " step back ", " steps back ", " stepping back ",
        " step backward ", " steps backward ",
        " jump back ", " jumps back ", " jumped back ",
        " leap back ", " leaps back ",
        " back away ", " backing away ", " backs away ",
        " back up ", " backing up ", " moves back ",
        " moves away ", " fall back ", " falls back ",
        " steps aside ", " step aside ", " moves aside "))


def _react_kind(sentence: str) -> str:
    normed = _normalize(sentence)
    if _has_any(normed, ("cúi người", "duck", "ngồi xổm")):
        return "duck"
    if _has_any(normed, ("vai co", "che mặt", "flinch")):
        return "flinch"
    return "startle"


def _groom_params(normed: str, action_type: str) -> dict:
    """zone/motion params for the groom_self primitive.

    The zone is the body part acted ON, never the instrument hand:
    "scratches his back using his free hand" zones to the back
    ("hand" is deliberately not a zone word).
    """
    if action_type == "SCRATCH":
        if _has_any(normed, ("head", "đầu", "scalp", "tai", "ear")):
            zone = "head"
        elif _has_any(normed, ("arm", "cánh tay", "leg", "chân",
                               "knee", "đùi")):
            zone = "arm"
        else:
            zone = "back"
        return {"zone": zone, "motion": "scratch"}
    if action_type == "WIPE":
        if _has_any(normed, ("table", "bàn", "desk", "counter",
                             "surface", "mặt bàn")):
            return {"zone": "surface", "motion": "wipe"}
        return {"zone": "face", "motion": "wipe"}
    return {"zone": "clothes", "motion": "brush"}


def _touch_style(normed: str) -> str:
    """pat / stroke / touch for the gentle_touch primitive."""
    if _has_any(normed, ("pat", "pats", "patting", "patted",
                         "vỗ", "vỗ nhẹ", "vỗ vai", "vỗ về")):
        return "pat"
    if _has_any(normed, ("stroke", "strokes", "stroking",
                         "stroked", "vuốt", "vuốt ve", "xoa")):
        return "stroke"
    return "touch"


def _tap_count(normed: str) -> int:
    """Tap count for the tap_target primitive (default 1)."""
    if _has_any(normed, ("three times", "3 times", "ba lần",
                         "three taps", "ba cái")):
        return 3
    if _has_any(normed, ("twice", "two times", "2 times",
                         "hai lần", "hai cái")):
        return 2
    if _has_any(normed, ("four times", "4 times", "bốn lần",
                         "bốn cái")):
        return 4
    if _has_any(normed, ("five times", "5 times", "năm lần",
                         "năm cái")):
        return 5
    return 1


def _completion_details(plan: dict) -> dict:
    details: dict = {}
    if plan["prop_id"]:
        details["prop_id"] = plan["prop_id"]
    if plan["action_type"] == "OPEN_WALLET":
        details["open_u"] = 1.0
    if plan["action_type"] == "CLOSE_WALLET":
        details["open_u"] = 0.0
    if plan["action_type"] == "SIGN":
        details["signed"] = True
        if plan["paper_id"]:
            details["paper_id"] = plan["paper_id"]
    if plan["action_type"] == "WRITE" and plan["paper_id"]:
        details["paper_id"] = plan["paper_id"]
    if plan["action_type"] == "HAND_OVER":
        details["holder"] = plan["target_id"]
    if plan["action_type"] in ("TAKE_OUT", "PUT_AWAY"):
        details["pocket"] = bool(plan["pocket"])
    if plan["action_type"] == "RELEASE":
        details["released"] = True
        details["rest"] = "surface"
    return details


def _completion_text(action_type: str) -> str:
    primitive, _d, state = PRIMITIVE_MAP[action_type]
    return f"{primitive} completion pose; {state}"
