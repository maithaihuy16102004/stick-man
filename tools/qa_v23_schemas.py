"""Generate (or check) the VEBAY V23 QA JSON schemas from shared constants.

Usage:
    python tools/qa_v23_schemas.py          # write schemas/qa_v23/*.json
    python tools/qa_v23_schemas.py --check  # exit 1 if files drift from constants

Schemas are OpenAI strict-structured-output compatible: every object lists all
properties as required and sets additionalProperties=false.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_v23_common as C  # noqa: E402

NONEMPTY = r"\S"


def obj(properties: dict, title: str | None = None) -> dict:
    schema = {
        "type": "object",
        "properties": properties,
        "required": list(properties.keys()),
        "additionalProperties": False,
    }
    if title:
        schema["title"] = title
    return schema


def string(pattern: str | None = NONEMPTY) -> dict:
    out: dict = {"type": "string"}
    if pattern:
        out["pattern"] = pattern
    return out


def nullable_string(pattern: str | None = None) -> dict:
    out: dict = {"type": ["string", "null"]}
    if pattern:
        out["pattern"] = pattern
    return out


def enum(values) -> dict:
    return {"type": "string", "enum": list(values)}


def arr(items: dict, min_items: int | None = None) -> dict:
    out: dict = {"type": "array", "items": items}
    if min_items is not None:
        out["minItems"] = min_items
    return out


COMMON_DEFS = {
    "limitation": obj({"code": enum(C.LIMITATION_CODES), "detail": string()}),
    "canary": obj({"sheet": string(r"^[A-Za-z0-9_./-]+\.(jpg|png)$"), "code": string()}),
}
STATUS = enum(["approved", "rejected", "blocked", "unavailable"])
SEVERITY = enum(["P0", "P1", "P2", "P3"])


def head(gate: str) -> dict:
    return {
        "schema_version": {"type": "string", "const": C.SCHEMA_VERSION},
        "gate": {"type": "string", "const": gate},
        "run_id": string(C.RUN_ID_PATTERN),
        "iteration": {"type": "integer", "minimum": 1, "maximum": C.MAX_ITERATIONS},
        "pack_nonce": string(C.NONCE_PATTERN),
        "status": STATUS,
    }


def technical_schema() -> dict:
    defs = dict(COMMON_DEFS)
    defs["command"] = obj({"command": string(), "exit_code": {"type": "integer"}, "summary": string()})
    defs["check"] = obj({
        "check": enum(C.TECHNICAL_CHECKS),
        "status": enum(["passed", "failed", "not_run", "not_applicable"]),
        "evidence": string(),
    })
    defs["finding"] = obj({
        "id": string(r"^T[0-9]{3}$"),
        "severity": SEVERITY,
        "file": string(),
        "line_or_symbol": string(),
        "evidence": string(),
        "reproduction": string(),
        "expected": string(),
        "actual": string(),
        "suggested_fix": string(),
        "root_cause_key": string(C.ROOT_CAUSE_PATTERN),
    })
    props = head("technical")
    props.update({
        "reviewed_artifact_sha256": arr(string(C.SHA_PATTERN)),
        "commands_run": arr({"$ref": "#/$defs/command"}),
        "tests": obj({
            "passed": {"type": "integer", "minimum": 0},
            "failed": {"type": "integer", "minimum": 0},
            "skipped": {"type": "integer", "minimum": 0},
        }),
        "required_checks": arr({"$ref": "#/$defs/check"}),
        "findings": arr({"$ref": "#/$defs/finding"}),
        "reviewer_limitations": arr({"$ref": "#/$defs/limitation"}),
    })
    schema = obj(props, "VEBAY V23 technical QA verdict")
    schema["$defs"] = defs
    return schema


def artifact_visual_schema() -> dict:
    defs = dict(COMMON_DEFS)
    defs["check"] = obj({
        "check": enum(C.ARTIFACT_VISUAL_CHECKS),
        "status": enum(["passed", "failed", "not_run"]),
        "evidence": string(),
    })
    defs["finding"] = obj({
        "id": string(r"^V[0-9]{3}$"),
        "severity": SEVERITY,
        "check": enum(C.ARTIFACT_VISUAL_CHECKS),
        "timecode": string(C.TIMECODE_PATTERN),
        "frame_path": string(),
        "evidence": string(),
        "suggested_fix": string(),
        "root_cause_key": string(C.ROOT_CAUSE_PATTERN),
    })
    props = head("artifact_visual")
    props.update({
        "video_sha256": string(C.SHA_PATTERN),
        "vision_canaries": arr({"$ref": "#/$defs/canary"}),
        "images_reviewed": arr(string()),
        "checks": arr({"$ref": "#/$defs/check"}),
        "findings": arr({"$ref": "#/$defs/finding"}),
        "reviewer_limitations": arr({"$ref": "#/$defs/limitation"}),
    })
    schema = obj(props, "VEBAY V23 artifact visual review (vision reviewer output)")
    schema["$defs"] = defs
    return schema


def artifact_schema() -> dict:
    defs = dict(COMMON_DEFS)
    defs["check"] = obj({
        "check": enum(C.ARTIFACT_CHECKS),
        "status": enum(["passed", "failed", "not_run", "not_applicable"]),
        "evidence": string(),
        "source": enum(["automated", "vision_review"]),
    })
    defs["finding"] = obj({
        "id": string(r"^A[0-9]{3}$"),
        "severity": SEVERITY,
        "check": enum(C.ARTIFACT_CHECKS),
        "timecode": nullable_string(C.TIMECODE_PATTERN),
        "frame_path": nullable_string(),
        "evidence": string(),
        "expected": string(),
        "actual": string(),
        "suggested_fix": string(),
        "root_cause_key": string(C.ROOT_CAUSE_PATTERN),
    })
    props = head("artifact")
    props.update({
        "generated_by": {"type": "string", "const": "tools/artifact_qa_gate.py"},
        "video_sha256": string(C.SHA_PATTERN),
        "reviewed_artifact_sha256": arr(string(C.SHA_PATTERN), 1),
        "checks": arr({"$ref": "#/$defs/check"}),
        "findings": arr({"$ref": "#/$defs/finding"}),
        "reviewer_limitations": arr({"$ref": "#/$defs/limitation"}),
    })
    schema = obj(props, "VEBAY V23 artifact QA verdict")
    schema["$defs"] = defs
    return schema


def scores_schema() -> dict:
    props = {key: {"type": "number", "minimum": 0, "maximum": 10} for key in C.RUBRIC_WEIGHTS}
    props["weighted_total"] = {"type": "number", "minimum": 0, "maximum": 100}
    return obj(props)


def editorial_schema() -> dict:
    defs = dict(COMMON_DEFS)
    defs["scores"] = scores_schema()
    defs["observation"] = obj({
        "timecode": string(C.TIMECODE_PATTERN),
        "category": enum(list(C.RUBRIC_WEIGHTS) + ["artifact", "other"]),
        "severity": enum(["positive", "P0", "P1", "P2", "P3"]),
        "frame_path": string(),
        "observation": string(),
        "recommended_change": {"type": "string"},
        "root_cause_key": {"type": "string"},
    })
    defs["blocker"] = obj({
        "code": string(C.ROOT_CAUSE_PATTERN),
        "timecode": string(C.TIMECODE_PATTERN),
        "frame_path": string(),
        "detail": string(),
    })
    defs["guardrail_response"] = obj({
        "flag_id": string(r"^G[0-9]{3}$"),
        "verdict": enum(["confirmed_problem", "acceptable_with_reason"]),
        "rationale": string(),
    })
    props = head("editorial")
    props.update({
        "video_sha256": string(C.SHA_PATTERN),
        "vision_canaries": arr({"$ref": "#/$defs/canary"}),
        "images_reviewed": arr(string()),
        "scores": {"$ref": "#/$defs/scores"},
        "timecoded_observations": arr({"$ref": "#/$defs/observation"}),
        "guardrail_responses": arr({"$ref": "#/$defs/guardrail_response"}),
        "hard_blockers": arr({"$ref": "#/$defs/blocker"}),
        "reviewer_limitations": arr({"$ref": "#/$defs/limitation"}),
    })
    schema = obj(props, "VEBAY V23 editorial QA verdict")
    schema["$defs"] = defs
    return schema


def blind_ab_schema() -> dict:
    defs = dict(COMMON_DEFS)
    defs["scores"] = scores_schema()
    defs["observation"] = obj({
        "clip": enum(["A", "B"]),
        "timecode": string(C.TIMECODE_PATTERN),
        "category": enum(list(C.RUBRIC_WEIGHTS) + ["other"]),
        "observation": string(),
    })
    props = {
        "schema_version": {"type": "string", "const": C.SCHEMA_VERSION},
        "gate": {"type": "string", "const": "blind_ab"},
        "run_id": string(C.RUN_ID_PATTERN),
        "iteration": {"type": "integer", "minimum": 1, "maximum": C.MAX_ITERATIONS},
        "pack_nonce": string(C.NONCE_PATTERN),
        "status": enum(["completed", "unavailable"]),
        "vision_canaries": arr({"$ref": "#/$defs/canary"}),
        "scores_A": {"$ref": "#/$defs/scores"},
        "scores_B": {"$ref": "#/$defs/scores"},
        "preferred": enum(["A", "B", "tie"]),
        "observations": arr({"$ref": "#/$defs/observation"}),
        "reviewer_limitations": arr({"$ref": "#/$defs/limitation"}),
    }
    schema = obj(props, "VEBAY V23 blind A/B review (reviewer never sees identity map)")
    schema["$defs"] = defs
    return schema


def human_schema() -> dict:
    checklist = obj({key: enum(["pass", "fail", "not_checked"]) for key in C.HUMAN_CHECKLIST})
    props = {
        "schema_version": {"type": "string", "const": C.SCHEMA_VERSION},
        "gate": {"type": "string", "const": "human_review"},
        "run_id": string(C.RUN_ID_PATTERN),
        "iteration": {"type": "integer", "minimum": 1, "maximum": C.MAX_ITERATIONS},
        "status": enum(["approved", "rejected", "pending"]),
        "reviewer": {"type": "string"},
        "reviewer_kind": enum(["human", "placeholder"]),
        "video_sha256": nullable_string(C.SHA_PATTERN),
        "visual_reviewed": {"type": "boolean"},
        "audio_listened": {"type": "boolean"},
        "playback_device": enum(["headphones", "speakers", "phone_speaker", "none"]),
        "checklist": checklist,
        "notes": arr({"type": "string"}),
        "reviewed_at": nullable_string(),
        "signature_schnorr": nullable_string(C.SCHNORR_SIG_PATTERN),
    }
    return obj(props, "VEBAY V23 human review record")


def final_schema() -> dict:
    gate_status = enum(["approved", "rejected", "blocked", "unavailable", "invalid", "missing", "pending"])
    props = {
        "schema_version": {"type": "string", "const": C.SCHEMA_VERSION},
        "run_id": {"type": ["string", "null"]},
        "iteration": {"type": ["integer", "null"]},
        "development_candidate": {"type": "boolean"},
        "publication_approved": {"type": "boolean"},
        "technical": gate_status,
        "artifact": gate_status,
        "editorial": gate_status,
        "human_review": gate_status,
        "blocking_findings": arr({"type": "string"}),
        "errors": arr({"type": "string"}),
        "artifact_sha256": arr({"type": "string"}),
        "generated_at": {"type": "string"},
    }
    return obj(props, "VEBAY V23 aggregated QA status")


BUILDERS = {
    "technical": technical_schema,
    "artifact": artifact_schema,
    "artifact_visual": artifact_visual_schema,
    "editorial": editorial_schema,
    "blind_ab": blind_ab_schema,
    "human_review": human_schema,
    "final": final_schema,
}


def render(name: str) -> str:
    schema = BUILDERS[name]()
    schema = {"$schema": "https://json-schema.org/draft/2020-12/schema", **schema}
    return json.dumps(schema, ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    drift = []
    for name, filename in C.SCHEMA_FILES.items():
        target = C.SCHEMA_DIR / filename
        text = render(name)
        if args.check:
            current = target.read_text(encoding="utf-8") if target.exists() else ""
            if current != text:
                drift.append(str(target))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
    if drift:
        print("schema drift: " + ", ".join(drift), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
