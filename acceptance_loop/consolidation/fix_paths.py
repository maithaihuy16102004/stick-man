"""Consolidation path fixes (2026-11-12): video-16x9-v2 -> agent.

Run once after the directory move. Prints filenames + counts only; never
prints file contents (server.py's old docstring may contain a key-like
string, which this script removes without displaying it).
"""
import pathlib

ROOT = pathlib.Path.home() / "workspace" / "agent"
OLD = "video-16x9-v2"
NEW = "agent"

BLANKET = [
    "ai_clip_studio/tests/test_ai_clip_studio.py",
    "ai_clip_studio/tests/test_camera_accounting.py",
    "ai_clip_studio/tests/test_camera_composition.py",
    "ai_clip_studio/tests/test_camera_planner.py",
    "ai_clip_studio/tests/test_character_art.py",
    "ai_clip_studio/tests/test_character_v3.py",
    "ai_clip_studio/tests/test_engine_stage3_camera.py",
    "ai_clip_studio/tests/test_engine_stage3_dark_depth.py",
    "ai_clip_studio/tests/test_engine_stage3_locations_props.py",
    "ai_clip_studio/tests/test_engine_stage3_moustache.py",
    "ai_clip_studio/tests/test_environment_v2.py",
    "ai_clip_studio/tests/test_environment_w2.py",
    "ai_clip_studio/tests/test_frame_qa.py",
    "ai_clip_studio/tests/test_language_and_framing.py",
    "ai_clip_studio/tests/test_lighting.py",
    "ai_clip_studio/tests/test_look_targets.py",
    "ai_clip_studio/tests/test_map_renderer.py",
    "ai_clip_studio/tests/test_motioncanvas_spec.py",
    "ai_clip_studio/tests/test_qa_gates.py",
    "ai_clip_studio/tests/test_renderer25d.py",
    "ai_clip_studio/tests/test_shot_director.py",
    "ai_clip_studio/tests/test_subtitles.py",
    "ai_clip_studio/tests/test_synth_sfx.py",
    "ai_clip_studio/STATUS.md",
    "ai_clip_studio/README.md",
    "ai_clip_studio/FRONTEND_WIRING.md",
    "ai_clip_studio/BAO_CAO_RENDERER25D.md",  # placeholder, handled below
    "ai_clip_studio/affiliate/store.py",
    "ai_clip_studio/affiliate/pipeline_run.py",
    "PATCHES.md",
    "docs/STUDIO_SCRIPT_V1_SPEC.md",
]
# BAO_CAO_RENDERER25D.md is a historical record: its one hit describes a
# past run's folder. Leave it untouched; do NOT blanket-replace it.
BLANKET.remove("ai_clip_studio/BAO_CAO_RENDERER25D.md")

for rel in BLANKET:
    p = ROOT / rel
    text = p.read_text(encoding="utf-8")
    n = text.count(OLD)
    assert n >= 1, f"expected >=1 hit in {rel}"
    p.write_text(text.replace(OLD, NEW), encoding="utf-8")
    print(f"blanket {rel}: {n}")

# --- server.py docstring: replace the Run lines by line number only. ---
srv = ROOT / "ai_clip_studio" / "server.py"
lines = srv.read_text(encoding="utf-8").splitlines(keepends=True)
assert lines[2].startswith("Run:"), "server.py line 3 is not the Run line"
assert OLD in lines[3], "server.py line 4 does not name the old folder"
lines[2:4] = [
    "Run:  python3 -m ai_clip_studio.server --port 8788\n",
    "      (from ~/workspace/agent/)\n",
    "\n",
    "Gemini planning goes through the registered connector helper\n",
    "(custom.gemini); no GEMINI_API_KEY env var is used or needed.\n",
]
srv.write_text("".join(lines), encoding="utf-8")
print("server.py docstring rewritten (no key material displayed)")

# --- test_studio_script_v1.py: __file__-relative constants. ---
t1 = ROOT / "ai_clip_studio" / "tests" / "test_studio_script_v1.py"
text = t1.read_text(encoding="utf-8")
assert text.count(OLD) == 4, f"unexpected hit count in {t1.name}"
text = text.replace(
    "Run from /home/hatch/workspace/video-16x9-v2:",
    "Run from /home/hatch/workspace/agent:")
text = text.replace(
    'import json\nimport re\nimport unittest',
    'import json\nimport re\nimport unittest\nfrom pathlib import Path')
text = text.replace(
    'EXAMPLE = "/home/hatch/workspace/video-16x9-v2/examples/hitler_ep01.studio.md"',
    'REPO_ROOT = Path(__file__).resolve().parent.parent.parent\n'
    'EXAMPLE = str(REPO_ROOT / "examples" / "hitler_ep01.studio.md")')
text = text.replace(
    'TEMPLATE = "/home/hatch/workspace/video-16x9-v2/docs/STUDIO_SCRIPT_V1_TEMPLATE.md"',
    'TEMPLATE = str(REPO_ROOT / "docs" / "STUDIO_SCRIPT_V1_TEMPLATE.md")')
text = text.replace(
    'SCHEMA_PATH = "/home/hatch/workspace/video-16x9-v2/docs/studio_script_v1.schema.json"',
    'SCHEMA_PATH = str(REPO_ROOT / "docs" / "studio_script_v1.schema.json")')
assert OLD not in text, "leftover old path in test_studio_script_v1.py"
assert "video-upstream" in text and "acceptance_loop" in text
t1.write_text(text, encoding="utf-8")
print("test_studio_script_v1.py: 3 constants now REPO_ROOT-relative")

# --- test_planner_fallback.py: __file__-relative sibling path. ---
t2 = ROOT / "ai_clip_studio" / "tests" / "test_planner_fallback.py"
text = t2.read_text(encoding="utf-8")
assert text.count(OLD) == 2, f"unexpected hit count in {t2.name}"
text = text.replace(
    '"""Tests for the deterministic fallback planner (shared engine)."""\nimport unittest',
    '"""Tests for the deterministic fallback planner (shared engine)."""\nimport unittest\nfrom pathlib import Path')
text = text.replace(
    'REAL_SCRIPT = "/home/hatch/workspace/acceptance_loop/test_chiec_vi_trong_mua/script.txt"',
    'REAL_SCRIPT = "/home/hatch/workspace/acceptance_loop/test_chiec_vi_trong_mua/script.txt"\n'
    '_PARSER_TEST = str(Path(__file__).resolve().parent / "test_vi_script_parser.py")')
text = text.replace(
    'open("/home/hatch/workspace/video-16x9-v2/ai_clip_studio/tests/test_vi_script_parser.py",',
    'open(_PARSER_TEST,')
text = text.replace(
    '"t", "/home/hatch/workspace/video-16x9-v2/ai_clip_studio/tests/test_vi_script_parser.py")',
    '"t", _PARSER_TEST)')
assert OLD not in text, "leftover old path in test_planner_fallback.py"
t2.write_text(text, encoding="utf-8")
print("test_planner_fallback.py: sibling path now __file__-relative")

# --- test_animation_v5.py: D1 pruning (environment_art usages only). ---
t3 = ROOT / "ai_clip_studio" / "tests" / "test_animation_v5.py"
lines = t3.read_text(encoding="utf-8").splitlines(keepends=True)
start = next(i for i, ln in enumerate(lines)
             if ln.startswith("class TestLocationSignatures"))
end = next(i for i, ln in enumerate(lines)
           if ln.startswith('if __name__ == "__main__":'))
assert start < end
# The import block: the two lines starting with the environment_art import.
imp = next(i for i, ln in enumerate(lines)
           if ln.startswith("from ai_clip_studio.animation.environment_art import"))
assert lines[imp + 1].strip().startswith("LOCATION_SIGNATURES")
del lines[imp:imp + 2]
# Recompute class bounds after the import deletion.
start = next(i for i, ln in enumerate(lines)
             if ln.startswith("class TestLocationSignatures"))
end = next(i for i, ln in enumerate(lines)
           if ln.startswith('if __name__ == "__main__":'))
del lines[start:end]
# Collapse >2 blank lines before the __main__ guard to exactly 2.
text = "".join(lines)
assert "environment_art" not in text, "leftover environment_art in test file"
t3.write_text(text, encoding="utf-8")
print("test_animation_v5.py: import + TestLocationSignatures pruned (3 tests)")

print("ALL PATH FIXES DONE")
