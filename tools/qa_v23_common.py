"""Shared helpers for the VEBAY V23 QA protocol.

Dependency-free (stdlib only) so validators can run anywhere the repo runs.
The JSON-schema subset implemented here matches what the V23 schemas use and
what OpenAI strict structured outputs accept (type, enum, const, properties,
required, additionalProperties, items, minItems, maxItems, minimum, maximum,
pattern, anyOf, $ref to local $defs).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "schemas" / "qa_v23"
SCHEMA_VERSION = "v23.1"
MAX_ITERATIONS = 4

GATES = ("technical", "artifact", "artifact_visual", "editorial", "human_review")
SCHEMA_FILES = {
    "technical": "technical_verdict.schema.json",
    "artifact": "artifact_verdict.schema.json",
    "artifact_visual": "artifact_visual_review.schema.json",
    "editorial": "editorial_verdict.schema.json",
    "blind_ab": "blind_ab_verdict.schema.json",
    "human_review": "human_review.schema.json",
    "final": "final_qa_status.schema.json",
}

# Editorial rubric: category -> weight (sum 100). Scores are 0..10 per category.
RUBRIC_WEIGHTS = {
    "hook": 18,
    "story_clarity": 14,
    "pacing": 14,
    "visual_hierarchy": 10,
    "motion_acting": 14,
    "visual_variety": 10,
    "av_sync": 10,
    "payoff": 10,
}
RUBRIC_CORE = ("hook", "story_clarity", "pacing", "motion_acting")
EDITORIAL_MIN_TOTAL = 85.0
EDITORIAL_MIN_CORE = 7.5
EDITORIAL_MIN_OBSERVATIONS = 5
AB_MIN_CATEGORY_WINS = 5
AB_NO_REGRESSION = ("hook", "story_clarity")
WEIGHTED_TOTAL_TOLERANCE = 0.6

# Reviewer limitation codes. Blocking codes make any approval invalid.
LIMITATION_CODES = (
    "cannot_view_images",
    "cannot_play_video",
    "cannot_listen_audio",
    "pack_incomplete",
    "tool_failure",
    "test_command_failed_to_run",
    "sandbox_restriction",
    "quota_or_network",
    "insufficient_context",
    "timeline_unavailable",
    "stems_unavailable",
    "other",
)
NON_BLOCKING_LIMITATIONS = {
    # Frame-pack review is the method; human gate covers real playback/listening.
    "cannot_play_video",
    "cannot_listen_audio",
    "timeline_unavailable",
    "stems_unavailable",
}

TECHNICAL_CHECKS = (
    "unit_tests",
    "negative_tests",
    "syntax_build",
    "frontend_build",
    "backend_api",
    "safe_zone_multires",
    "reproducibility",
    "provenance_license",
    "cesium_camera",
    "layout_collision",
    "audio_stems",
    "no_worktree_mutation",
)
# These may never be "not_applicable" for an approval.
TECHNICAL_MANDATORY_RUN = ("unit_tests", "negative_tests", "syntax_build", "no_worktree_mutation")

ARTIFACT_AUTOMATED_CHECKS = (
    "blank_frames",
    "audio_clipping",
    "audio_channels",
    "vo_presence",
    "duration_sync",
    "provenance",
    "reproducibility_manifest",
)
ARTIFACT_VISUAL_CHECKS = (
    "safe_zone_text",
    "text_clipping",
    "missing_tiles_assets",
    "focal_overlap",
    "blank_or_corrupt_frames",
)
ARTIFACT_CHECKS = ARTIFACT_AUTOMATED_CHECKS + ARTIFACT_VISUAL_CHECKS

HUMAN_CHECKLIST = (
    "voice_natural",
    "sfx_not_masking_vo",
    "hook_readable_on_phone",
    "text_readable_without_pause",
    "humor_appropriate",
    "payoff_satisfying",
    "no_uncanny_motion",
)
AGENT_REVIEWER_NAMES = {
    "agent", "ai", "assistant", "bot", "claude", "codex", "gpt", "gemini",
    "antigravity", "machine", "automation", "auto", "llm", "copilot",
}

ROOT_CAUSE_PATTERN = r"^[a-z0-9][a-z0-9_.:/-]{2,79}$"
RUN_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{1,78}[A-Za-z0-9]$"
SHA_PATTERN = r"^[0-9a-f]{64}$"
SCHNORR_SIG_PATTERN = r"^[0-9a-f]{1,64}:[0-9a-f]{1,512}$"
TIMECODE_PATTERN = r"^[0-9]{2}:[0-5][0-9]\.[0-9]{3}$"

WINDOWS_RESERVED_NAMES = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}

# RFC 3526 Group 14 (2048-bit safe prime P = 2Q + 1; G = 4 generates prime subgroup of order Q)
MODP_2048_P = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD1"
    "29024E088A67CC74020BBEA63B139B22514A08798E3404DD"
    "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245"
    "E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3D"
    "C2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F"
    "83655D23DCA3AD961C62F356208552BB9ED529077096966D"
    "670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
    "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9"
    "DE2BCBF6955817183995497CEA956AE515D2261898FA0510"
    "15728E5A8AACAA68FFFFFFFFFFFFFFFF",
    16,
)
MODP_2048_Q = (MODP_2048_P - 1) // 2
MODP_2048_G = 4

CANARY_ALPHABET = "ACDEFGHJKMNPQRTUVWXY3479"
CANARY_LENGTH = 8
NONCE_PATTERN = r"^[0-9a-f]{16,64}$"


def is_test_mode() -> bool:
    return os.environ.get("VEBAY_QA_TEST_MODE") == "1"


def hmac_sha256(secret: str, message: str) -> str:
    return hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def validate_run_id(run_id: str | None) -> str:
    if not run_id or not re.fullmatch(RUN_ID_PATTERN, run_id) or ".." in run_id:
        raise ValueError(f"invalid run_id {run_id!r}")
    stem = run_id.split(".", 1)[0].casefold()
    if run_id.endswith((".", " ")) or run_id.casefold() in WINDOWS_RESERVED_NAMES or stem in WINDOWS_RESERVED_NAMES:
        raise ValueError(f"reserved or unsafe Windows run_id {run_id!r}")
    return run_id


def has_reparse_ancestor(path: str | os.PathLike, stop_at: str | os.PathLike) -> bool:
    """True if path or any parent up to stop_at is a symlink or Windows junction."""
    cur = Path(os.path.abspath(path))
    stop = Path(os.path.abspath(stop_at))
    is_junc = getattr(os.path, "isjunction", lambda _p: False)
    while True:
        if cur.is_symlink() or is_junc(cur):
            return True
        if os.path.normcase(str(cur)) == os.path.normcase(str(stop)) or cur.parent == cur:
            break
        cur = cur.parent
    return False


def ledger_dir(allow_test_override: bool = False) -> Path:
    override = os.environ.get("VEBAY_QA_LEDGER_DIR")
    if override and is_test_mode() and allow_test_override:
        return Path(override)
    return Path.home() / ".vebay_qa_ledger"


def ledger_path_for(run_id: str, iteration: int, allow_test_override: bool = False) -> Path:
    safe_id = validate_run_id(run_id).casefold()
    return ledger_dir(allow_test_override) / f"{safe_id}_iter_{int(iteration):02d}.json"


def human_pubkey_path(allow_test_override: bool = False) -> Path:
    override = os.environ.get("VEBAY_HUMAN_PUBKEY_PATH")
    if override and is_test_mode() and allow_test_override:
        return Path(override)
    return Path.home() / ".vebay_human_reviewer_pubkey.json"


def derive_schnorr_keypair(passphrase: str, salt_hex: str) -> tuple[int, str]:
    """Derive (private_x, public_y_hex) from a human passphrase; private_x is never stored."""
    if len(passphrase) < 8:
        raise ValueError("passphrase must be at least 8 characters")
    dk = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), bytes.fromhex(salt_hex), 200_000, 64)
    x = 1 + (int.from_bytes(dk, "big") % (MODP_2048_Q - 1))
    y = pow(MODP_2048_G, x, MODP_2048_P)
    return x, f"{y:x}"


def schnorr_sign(private_x: int, public_y_hex: str, message: str) -> str:
    seed_bytes = hmac.new(private_x.to_bytes(256, "big"), message.encode("utf-8"), hashlib.sha256).digest()
    expanded = hashlib.pbkdf2_hmac("sha256", seed_bytes, b"vebay-schnorr-nonce", 1, 64)
    k = 1 + (int.from_bytes(expanded, "big") % (MODP_2048_Q - 1))
    r = pow(MODP_2048_G, k, MODP_2048_P)
    e_bytes = hashlib.sha256(f"{r:x}|{public_y_hex.lower()}|{message}".encode("utf-8")).digest()
    e = int.from_bytes(e_bytes, "big") % MODP_2048_Q
    s = (k - private_x * e) % MODP_2048_Q
    return f"{e:x}:{s:x}"


def schnorr_verify(public_y_hex: str, message: str, signature: str) -> bool:
    if not signature or not re.fullmatch(SCHNORR_SIG_PATTERN, signature):
        return False
    try:
        y = int(public_y_hex, 16)
        e_hex, s_hex = signature.split(":", 1)
        e, s = int(e_hex, 16), int(s_hex, 16)
    except ValueError:
        return False
    if not (1 < y < MODP_2048_P - 1 and 0 < e < MODP_2048_Q and 0 <= s < MODP_2048_Q):
        return False
    if pow(y, MODP_2048_Q, MODP_2048_P) != 1:
        return False
    rv = (pow(MODP_2048_G, s, MODP_2048_P) * pow(y, e, MODP_2048_P)) % MODP_2048_P
    e_bytes = hashlib.sha256(f"{rv:x}|{y:x}|{message}".encode("utf-8")).digest()
    e_expected = int.from_bytes(e_bytes, "big") % MODP_2048_Q
    return hmac.compare_digest(f"{e:064x}", f"{e_expected:064x}")


def human_attestation_payload(data: dict) -> str:
    checklist = data.get("checklist") or {}
    items = ",".join(f"{k}={checklist.get(k)}" for k in HUMAN_CHECKLIST)
    return "|".join([
        str(data.get("run_id") or ""),
        str(data.get("iteration") or ""),
        str(data.get("status") or ""),
        str(data.get("reviewer") or "").strip(),
        str(data.get("video_sha256") or ""),
        str(data.get("playback_device") or ""),
        str(data.get("reviewed_at") or ""),
        items,
    ])


# ---------------------------------------------------------------- io helpers
def load_json(path: str | os.PathLike) -> Any:
    with open(path, "r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def write_json(path: str | os.PathLike, data: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(tmp, path)


def sha256_file(path: str | os.PathLike, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_schema(name: str) -> dict:
    return load_json(SCHEMA_DIR / SCHEMA_FILES[name])


def is_within(path: str | os.PathLike, root: str | os.PathLike) -> bool:
    """True when the *resolved* path is inside the resolved root (case-normalized on Windows)."""
    try:
        real_path = Path(os.path.normcase(os.path.realpath(path)))
        real_root = Path(os.path.normcase(os.path.realpath(root)))
    except (OSError, ValueError):
        return False
    try:
        real_path.relative_to(real_root)
    except ValueError:
        return False
    return True


# ------------------------------------------------------------------ timecode
def format_timecode(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    millis = int(round(seconds * 1000.0))
    minutes, rem = divmod(millis, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{minutes:02d}:{secs:02d}.{ms:03d}"


def parse_timecode(text: str) -> float:
    match = re.fullmatch(r"(\d{2}):(\d{2})\.(\d{3})", str(text or ""))
    if not match:
        raise ValueError(f"invalid timecode {text!r}; expected MM:SS.mmm")
    minutes, secs, ms = (int(part) for part in match.groups())
    if secs >= 60:
        raise ValueError(f"invalid timecode {text!r}; seconds >= 60")
    return minutes * 60 + secs + ms / 1000.0


# -------------------------------------------------------------------- canary
def derive_canary(seed: str, sheet_name: str) -> str:
    """Deterministic per-sheet visual canary derived from a secret seed (no adjacent repeats)."""
    mac = hmac.new(seed.encode("utf-8"), sheet_name.encode("utf-8"), hashlib.sha256).digest()
    chars: list[str] = []
    for b in mac:
        ch = CANARY_ALPHABET[b % len(CANARY_ALPHABET)]
        if chars and chars[-1] == ch:
            ch = CANARY_ALPHABET[(b + 1) % len(CANARY_ALPHABET)]
        chars.append(ch)
        if len(chars) == CANARY_LENGTH:
            break
    return "".join(chars)


def normalize_canary(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]", "", str(text or "")).upper()
    return cleaned[-CANARY_LENGTH:] if len(cleaned) >= CANARY_LENGTH else cleaned


def canary_hash(code: str, salt: str = "") -> str:
    return sha256_text(f"vebay-v23-canary:{salt}:{normalize_canary(code)}")


# --------------------------------------------------------- schema validation
_TYPE_CHECKS = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    and math.isfinite(float(v)),
    "boolean": lambda v: isinstance(v, bool),
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "null": lambda v: v is None,
}


def _resolve_ref(ref: str, root: dict) -> dict:
    if not ref.startswith("#/"):
        raise ValueError(f"unsupported $ref {ref}")
    node: Any = root
    for part in ref[2:].split("/"):
        node = node[part]
    return node


def validate_schema(instance: Any, schema: dict, root: dict | None = None, path: str = "$") -> list[str]:
    root = root if root is not None else schema
    errors: list[str] = []
    if "$ref" in schema:
        return validate_schema(instance, _resolve_ref(schema["$ref"], root), root, path)
    if "anyOf" in schema:
        branch_errors = [validate_schema(instance, sub, root, path) for sub in schema["anyOf"]]
        if all(branch_errors):
            best = min(branch_errors, key=len)
            errors.append(f"{path}: does not match any allowed shape ({'; '.join(best[:3])})")
        return errors
    expected = schema.get("type")
    if expected is not None:
        types = expected if isinstance(expected, list) else [expected]
        if not any(_TYPE_CHECKS[t](instance) for t in types):
            return [f"{path}: expected type {expected}, got {type(instance).__name__}"]
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} not in {schema['enum']}")
    if isinstance(instance, str):
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: {instance[:60]!r} does not match pattern {schema['pattern']}")
    if _TYPE_CHECKS["number"](instance):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} > maximum {schema['maximum']}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: needs at least {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: allows at most {schema['maxItems']} items")
        if "items" in schema:
            for index, item in enumerate(instance):
                errors.extend(validate_schema(item, schema["items"], root, f"{path}[{index}]"))
    if isinstance(instance, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing required property {key!r}")
        additional = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in props:
                errors.extend(validate_schema(value, props[key], root, f"{path}.{key}"))
            elif additional is False:
                errors.append(f"{path}: unexpected property {key!r}")
            elif isinstance(additional, dict):
                errors.extend(validate_schema(value, additional, root, f"{path}.{key}"))
    return errors


def blocking_limitations(limitations: Iterable[dict]) -> list[str]:
    out = []
    for item in limitations or []:
        code = item.get("code") if isinstance(item, dict) else None
        if code not in NON_BLOCKING_LIMITATIONS:
            out.append(str(code))
    return out


def weighted_total(scores: dict) -> float:
    total = 0.0
    for key, weight in RUBRIC_WEIGHTS.items():
        total += float(scores.get(key, 0.0)) / 10.0 * weight
    return round(total, 2)
