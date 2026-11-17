"""BLOCK_DRAFT gate E2E proof (CYCLE_19): the same minimal script
runs twice through run_product_job (upload=False, the documented
test-run path). The mandated variant must FAIL fast with
BLOCK_DRAFT_UNSUPPORTED_ACTION and no draft MP4; the control
variant (no QA mandate) must complete. The ACTION sentence
"Anh Minh leans forward." is UNCLEAR (LEAN is a Cycle-20 gap)
with a resolvable actor, so the actor check passes and only
the gate can refuse the job."""

import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.product_flow import run_product_job  # noqa: E402

BASE = """# STUDIO SCRIPT V1
## PROJECT
PROJECT_ID: TEST_GATE_E2E
EXTERNAL_NARRATOR: NONE
LANGUAGE: vi-VN
## CHARACTER: CHAR_001
NAME: Anh Minh
ROLE: PROTAGONIST
## LOCATION: LOC_001
NAME: Núi
## SCENE 1: Núi
LOCATION: LOC_001
### SHOT: SC01_SH01
CAMERA: MEDIUM
SUBJECT: CHAR_001
NARRATION:
LINE_ID: L001
SPEAKER: CHAR_001
TEXT: "Ta đứng đây."
ACTION:
- Anh Minh leans forward.
"""

MANDATED = BASE + """## QA
MANDATORY_UNSUPPORTED_ACTION: BLOCK_DRAFT
"""

JOBS = Path("/home/hatch/workspace/agent/jobs")


def _run(script, job_id):
    job_dir = JOBS / job_id
    job = run_product_job(
        script, job_dir,
        config={"language": "vi-VN", "aspect_ratio": "16:9",
                "burn_subtitles": False, "enrich_v1": False},
        upload=False, job_id=job_id)
    frames = sorted(job_dir.glob("frames/shot_*/f*.png"))
    print("JOB:", job_id, flush=True)
    print("  STATUS:", job.status, flush=True)
    print("  ERRORS:", job.errors, flush=True)
    print("  MP4:", job.mp4_path, job.mp4_size, flush=True)
    print("  FRAMES:", len(frames), flush=True)
    return job, frames


mandated, m_frames = _run(MANDATED, "block_draft_gate_proof_01")
control, c_frames = _run(BASE, "block_draft_gate_control_01")

gate_fired = (
    mandated.status in ("FAILED", "QA_FAILED")
    and any("BLOCK_DRAFT_UNSUPPORTED_ACTION" in str(e)
            for e in mandated.errors)
    and mandated.mp4_path in (None, "")
    and len(m_frames) == 0)
control_ok = (
    control.status == "CREATIVE_REVIEW_REQUIRED"
    and control.mp4_path and control.mp4_size
    and len(c_frames) > 0)
print("GATE_FIRED:", gate_fired, flush=True)
print("CONTROL_OK:", control_ok, flush=True)
print("PROBE:", "PASS" if gate_fired and control_ok else "FAIL",
      flush=True)
