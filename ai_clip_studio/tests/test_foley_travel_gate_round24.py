"""R24 (R23-D3): footstep foley travel gate.

The >=3-strike gate cannot tell a walk from a long idle hold: the
idle sway lifts and replants each foot, so a 5.9 s standing hold
records 3-4 strikes per character and the ECU/hold shots gained
phantom footsteps (Loop 02 #21 0->6, #26 10). A footstep sounds
only when the foot travels: the largest same-foot replant
displacement must reach FOLEY_FOOTSTEP_MIN_TRAVEL_PX. Measured on
R23 Loop 02 renders: sway replants move <=1.3 px; real strides
move >=32.6 px.
"""

import unittest

from ai_clip_studio.product_flow import (
    FOLEY_FOOTSTEP_MIN_TRAVEL_PX,
    footstep_placements,
)


def _falls(spec, char="A"):
    """spec: list of (t, foot, x)."""
    return [{"t": t, "foot": foot, "x": x, "character": char}
            for t, foot, x in spec]


class TestFoleyTravelGate(unittest.TestCase):
    SHOTS = [{"scene": 1, "duration": 6.0}]

    def _place(self, reports):
        placements, per_shot, _unresolved = footstep_placements(
            reports, self.SHOTS)
        return placements, per_shot

    def test_sway_hold_stays_silent(self):
        # R23 #26 shape: 3 strikes, same-foot replants ~1 px apart.
        reports = [{"index": 0, "footfalls": _falls([
            (0.1, "l", 601.0), (0.3, "r", 776.0),
            (1.1, "l", 602.1), (1.3, "r", 777.1),
            (2.1, "l", 601.0)])}]
        placements, per_shot = self._place(reports)
        self.assertEqual(placements, [])
        self.assertEqual(per_shot[0]["placed"], 0)
        self.assertEqual(per_shot[0]["suppressed_sway"], 5)

    def test_walk_places_all_strikes(self):
        reports = [{"index": 0, "footfalls": _falls([
            (0.1, "l", 832.0), (0.3, "r", 950.0),
            (0.7, "l", 872.0), (0.9, "r", 1032.0),
            (1.3, "l", 912.0)])}]
        placements, per_shot = self._place(reports)
        self.assertEqual(len(placements), 5)
        self.assertEqual(per_shot[0]["suppressed_sway"], 0)

    def test_mixed_cast_only_traveller_sounds(self):
        # R23 #21 shape: the subject works a prop (2 strikes) while
        # bystanders sway (3 strikes, no travel); a walker passes.
        reports = [{"index": 0, "footfalls": (
            _falls([(0.1, "l", 875.0), (0.1, "r", 1045.0)],
                   char="An")
            + _falls([(0.1, "l", 1265.0), (0.3, "r", 1417.0),
                      (1.1, "l", 1266.0)], char="Bà Tư")
            + _falls([(0.1, "l", 100.0), (0.3, "r", 220.0),
                      (0.7, "l", 340.0)], char="Walker"))}]
        placements, per_shot = self._place(reports)
        self.assertEqual(
            sorted({p[1] for p in placements}), ["Walker"])
        self.assertEqual(len(placements), 3)
        self.assertEqual(per_shot[0]["suppressed_sway"], 3)

    def test_two_strike_standstill_still_silent(self):
        reports = [{"index": 0, "footfalls": _falls([
            (0.1, "l", 100.0), (0.1, "r", 270.0)])}]
        placements, per_shot = self._place(reports)
        self.assertEqual(placements, [])
        self.assertEqual(per_shot[0]["suppressed_sway"], 0)

    def test_stride_at_threshold_travels(self):
        reports = [{"index": 0, "footfalls": _falls([
            (0.1, "l", 100.0), (0.3, "r", 200.0),
            (0.7, "l", 100.0 + FOLEY_FOOTSTEP_MIN_TRAVEL_PX)])}]
        placements, _per_shot = self._place(reports)
        self.assertEqual(len(placements), 3)

    def test_missing_x_keeps_legacy_behaviour(self):
        reports = [{"index": 0, "footfalls": [
            {"t": 0.1, "foot": "l", "character": "A"},
            {"t": 0.3, "foot": "r", "character": "A"},
            {"t": 0.7, "foot": "l", "character": "A"}]}]
        placements, _per_shot = self._place(reports)
        self.assertEqual(len(placements), 3)


if __name__ == "__main__":
    unittest.main()
