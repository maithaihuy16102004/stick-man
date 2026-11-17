"""Merge-integration fixes for commit 4d08869 (2026-11-16).

1. Schema enum: the parser now accepts SLOW_PULL_BACK, SLOW_DOLLY_IN,
   SUBJECT_TRACKING, STATIC_ANCHORED, and the template declares
   "Slow dolly-in" (docs/STUDIO_SCRIPT_V1_TEMPLATE.md:255), so
   to_dict() emits SLOW_DOLLY_IN. The JSON schema enum was stale
   (11 tokens) -> both template schema tests errored. The schema is
   validation-only: adding the 4 tokens changes no behaviour.
   (trait_derivation / camera_planner / motioncanvas_spec keep their
   own vocabularies and degrade gracefully; real render behaviour
   for the 4 movements is a flagged follow-up, not this fix.)
2. Duration test: TARGET_DURATION now accepts unit suffixes by
   design (4d08869 + Mai's own stage3 test). The old rejection test
   contradicted it. DURATION keeps the no-suffix rule: the scene/
   shot cases stay rejected; the target cases move to an acceptance
   test.
"""
from pathlib import Path

ROOT = Path("/home/hatch/workspace/agent")


def _edit(path, old, new, count=1):
    text = path.read_text()
    found = text.count(old)
    assert found == count, f"{path.name}: anchor {found}x, want {count}x"
    path.write_text(text.replace(old, new))


_edit(ROOT / "docs/studio_script_v1.schema.json",
      '        "CRANE_DOWN",\n        "HANDHELD"\n      ],\n      "type": "string"',
      '        "CRANE_DOWN",\n        "HANDHELD",\n        "SLOW_PULL_BACK",\n'
      '        "SLOW_DOLLY_IN",\n        "SUBJECT_TRACKING",\n'
      '        "STATIC_ANCHORED"\n      ],\n      "type": "string"')

_edit(ROOT / "ai_clip_studio/tests/test_studio_script_v1.py",
      '    def test_duration_suffix_rejected(self):\n'
      '        cases = [\n'
      '            ("target", ["TARGET_DURATION: 30s"], 1),\n'
      '            ("target-sec", ["TARGET_DURATION: 30sec"], 1),\n'
      '            ("scene", ["SCENE 1: Mở đầu", "DURATION: 12s",\n'
      '                       "DIALOGUE: Khoa: Chào."], 4),\n'
      '            ("shot", ["SCENE 1: Mở đầu", "SHOT SH01:", "TYPE: medium",\n'
      '                      "DURATION: 12s", "DIALOGUE: Khoa: Chào."], 6),\n'
      '        ]\n'
      '        for label, lines, err_line in cases:\n'
      '            with self.subTest(case=label):\n'
      '                text = "\\n".join(["PROJECT: Test", "CHARACTER: Khoa"] + lines)\n'
      '                # TARGET_DURATION cases need the header before CHARACTER.\n'
      '                if label.startswith("target"):\n'
      '                    text = "\\n".join([\n'
      '                        "PROJECT: Test", lines[0], "CHARACTER: Khoa",\n'
      '                        "SCENE 1: Mở đầu", "DIALOGUE: Khoa: Chào."])\n'
      '                    err_line = 2\n'
      '                doc = parse_studio_script_v1(text)\n',
      '    def test_duration_suffix_rejected(self):\n'
      '        # DURATION only: TARGET_DURATION accepts suffixes since\n'
      '        # commit 4d08869 (see test_target_duration_suffix_accepted).\n'
      '        cases = [\n'
      '            ("scene", ["SCENE 1: Mở đầu", "DURATION: 12s",\n'
      '                       "DIALOGUE: Khoa: Chào."], 4),\n'
      '            ("shot", ["SCENE 1: Mở đầu", "SHOT SH01:", "TYPE: medium",\n'
      '                      "DURATION: 12s", "DIALOGUE: Khoa: Chào."], 6),\n'
      '        ]\n'
      '        for label, lines, err_line in cases:\n'
      '            with self.subTest(case=label):\n'
      '                text = "\\n".join(["PROJECT: Test", "CHARACTER: Khoa"] + lines)\n'
      '                doc = parse_studio_script_v1(text)\n')

_edit(ROOT / "ai_clip_studio/tests/test_studio_script_v1.py",
      '    def test_plain_and_auto_durations_accepted(self):\n',
      '    def test_target_duration_suffix_accepted(self):\n'
      '        # Commit 4d08869: TARGET_DURATION accepts seconds with a\n'
      '        # unit suffix; only DURATION keeps the no-suffix rule.\n'
      '        for value in ("30s", "30sec", "30 seconds"):\n'
      '            with self.subTest(value=value):\n'
      '                text = "\\n".join([\n'
      '                    "PROJECT: Test", f"TARGET_DURATION: {value}",\n'
      '                    "CHARACTER: Khoa",\n'
      '                    "SCENE 1: Mở đầu", "DIALOGUE: Khoa: Chào."])\n'
      '                doc = parse_studio_script_v1(text)\n'
      '                self.assertTrue(doc.is_valid, _codes(doc))\n'
      '                self.assertEqual(doc.target_duration_min, 30.0)\n'
      '                self.assertEqual(doc.target_duration_max, 30.0)\n'
      '\n'
      '    def test_plain_and_auto_durations_accepted(self):\n')
print("merge fixes applied")
