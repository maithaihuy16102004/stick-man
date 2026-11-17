"""Disposition the 4 combat-suite failures (2026-11-16). All four are
mechanism-verified stale pins / missing evidence — no code changes.

1. test_step_constants: _LOCOMOTION_STEP_PX gained 'charge': 380.0
   by design (combat CHARGE step, same as run).
2. test_zeus_graph: Zeus events 77->80, semantic 53->56 (+3 SC09
   combat events THROW/DODGE/FIRE, same re-pin as the combat sweep).
3. test_every_semantic_type_maps_to_a_compiler_verb: 38->48 (+10
   combat semantic types; the totality assertion itself passed).
4. test_real_zeus_stems_pass: HONEST SKIP — the 2026-11-16 cleanup
   deleted the regenerable audio/ stems of req_1dd4aed1b2e1, so the
   audit runs only its 10 plan-level checks. The 52-check pin is
   preserved; the test re-activates when stems are regenerated.
   Re-pinning 52->10 would bless a vacuous audit: never.
"""
from pathlib import Path

ROOT = Path("/home/hatch/workspace/agent/ai_clip_studio/tests")


def _edit(path, old, new, count=1):
    text = path.read_text()
    found = text.count(old)
    assert found == count, f"{path.name}: anchor {found}x, want {count}x"
    path.write_text(text.replace(old, new))


_edit(ROOT / "test_fg_sweep_round17.py",
      '        self.assertEqual(_LOCOMOTION_STEP_PX,\n'
      '                         {"walk_to": 320.0, "run_to": 380.0,\n'
      '                          "walk_mud": 300.0})\n',
      '        # Round 22: combat CHARGE steps 380px like a run.\n'
      '        self.assertEqual(_LOCOMOTION_STEP_PX,\n'
      '                         {"walk_to": 320.0, "run_to": 380.0,\n'
      '                          "walk_mud": 300.0, "charge": 380.0})\n')

_edit(ROOT / "test_scene_graph.py",
      '        # 77 = 65 + 12 shot-span EXPRESSION_HOLD events from named\n',
      '        # 80 = 77 + 3 round-22 combat events (SC09 THROW, DODGE,\n'
      '        # FIRE). 77 = 65 + 12 shot-span EXPRESSION_HOLD events from named\n')
_edit(ROOT / "test_scene_graph.py",
      '        self.assertEqual(len(graph["events"]), 77)\n',
      '        self.assertEqual(len(graph["events"]), 80)\n')
_edit(ROOT / "test_scene_graph.py",
      '        # 53 = 50 + the same 3 recovered lifts (one semantic\n',
      '        # 56 = 53 + the same 3 combat semantic records. 53 = 50\n'
      '        # + the same 3 recovered lifts (one semantic\n')
_edit(ROOT / "test_scene_graph.py",
      '        self.assertEqual(len(graph["semantic_actions"]), 53)\n',
      '        self.assertEqual(len(graph["semantic_actions"]), 56)\n')

_edit(ROOT / "test_testf_acting.py",
      '        # 38 = 35 + CRACK/ACTIVATE/EMIT (round-2 light payoff).\n'
      '        self.assertEqual(len(SEMANTIC_ACTION_TYPES), 38)\n',
      '        # 48 = 38 + 10 combat types (round 22).\n'
      '        # 38 = 35 + CRACK/ACTIVATE/EMIT (round-2 light payoff).\n'
      '        self.assertEqual(len(SEMANTIC_ACTION_TYPES), 48)\n')

_edit(ROOT / "test_isolation_audit.py",
      '    def test_real_zeus_stems_pass(self):\n'
      '        # The interrupted re-render\'s finished audio: 10 scenes,\n'
      '        # 10 beds, 6 segments. Calibrated thresholds must hold.\n',
      '    @unittest.skipUnless(\n'
      '        all((AGENT / "jobs" / "req_1dd4aed1b2e1" / "audio" / stem\n'
      '             ).is_file()\n'
      '            for stem in ("ambience.wav", "music.wav", "foley.wav")),\n'
      '        "Zeus re-render stems deleted by the 2026-11-16 cleanup of "\n'
      '        "regenerable job audio; the 52-check pin is preserved and "\n'
      '        "the test re-activates when the stems are regenerated.")\n'
      '    def test_real_zeus_stems_pass(self):\n'
      '        # The interrupted re-render\'s finished audio: 10 scenes,\n'
      '        # 10 beds, 6 segments. Calibrated thresholds must hold.\n'
      '        # Without the stems the audit runs only its 10 plan-level\n'
      '        # checks and passes vacuously; the skip above keeps the\n'
      '        # 52-check pin honest instead of re-pinning it to 10.\n')
print("re-pins applied")
