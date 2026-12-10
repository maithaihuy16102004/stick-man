"""Burned-in subtitle flag: default OFF, opt-in ON (redirect #1a).

Mai adds subtitles herself on YouTube, so frames must carry no
subtitle text unless the job explicitly opts in (``burn_subtitles``).
The SRT sidecar is produced by the subtitle stage regardless; these
tests cover only the renderer's burn behaviour: default renders
paint nothing in the caption band, opt-in renders paint the phrase,
and nothing else on the frame changes.
"""
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from ai_clip_studio.product_renderer import (
    _render_shot, plan_shots, render_product_video,
    render_storyboard_stills,
)
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"

# Caption block: bottom pinned to 0.84 * 1080 = 907, one 64 px line
# is 78 px tall, so text occupies roughly y 829..907. The band
# below covers it with margin; rows above 800 must be identical
# between burn-on and burn-off renders.
BAND_TOP = 800


def _ep1_package_and_shots():
    text = (EXAMPLES / "hitler_ep01_munich_1914.studio.md").read_text(
        encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0}
                  for i in range(9)])
    for i, s in enumerate(shots):
        s["index"] = i
    return package, shots


def _render_still(package, shot, burn):
    with tempfile.TemporaryDirectory() as tmp:
        args = {"shot": dict(shot), "package": package,
                "out_dir": tmp, "still_only": True}
        if burn is not None:
            args["burn_subtitles"] = burn
        rep = _render_shot(args)
        return rep, np.asarray(
            Image.open(rep["still"]).convert("RGB")).astype(np.int16)


class TestBurnSubtitles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.package, cls.shots = _ep1_package_and_shots()
        # First shot carrying spoken text (the still renders the
        # mid-shot phrase, which must be inside a phrase window).
        cls.shot = next(s for s in cls.shots if (s.get("text") or "")
                        .strip())

    def test_default_off_paints_no_subtitle_text(self):
        rep, off = _render_still(self.package, self.shot, None)
        self.assertFalse(rep["burn_subtitles"])
        _rep_on, on = _render_still(self.package, self.shot, True)
        # The burn-on render paints white subtitle text in the
        # caption band that the default render lacks.
        white_on = ((on[BAND_TOP:, :, :] > 240).all(axis=2)).sum()
        white_off = ((off[BAND_TOP:, :, :] > 240).all(axis=2)).sum()
        self.assertGreater(white_on, white_off + 500)
        # Everything above the caption band is pixel-identical:
        # the flag changes subtitles only.
        self.assertTrue((on[:BAND_TOP, :, :] == off[:BAND_TOP, :, :]
                         ).all())

    def test_explicit_off_matches_default(self):
        _rep_d, default = _render_still(self.package, self.shot, None)
        rep, explicit = _render_still(self.package, self.shot, False)
        self.assertFalse(rep["burn_subtitles"])
        self.assertTrue((default == explicit).all())

    def test_report_carries_the_flag(self):
        rep, _img = _render_still(self.package, self.shot, True)
        self.assertTrue(rep["burn_subtitles"])
        self.assertGreater(len(rep["captions"]), 0)
        rep_off, _img2 = _render_still(self.package, self.shot, False)
        self.assertEqual(rep_off["captions"], [])

    def test_entry_points_plumb_the_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = render_product_video(
                self.package,
                [{"line_index": i + 1, "duration": 3.0}
                 for i in range(9)],
                Path(tmp) / "frames", workers=1,
                shots=[dict(self.shot)], burn_subtitles=True)
            self.assertTrue(out["shots"][0]["burn_subtitles"])
            stills = render_storyboard_stills(
                self.package,
                [{"line_index": i + 1, "duration": 3.0}
                 for i in range(9)],
                Path(tmp) / "stills", shots=[dict(self.shot)])
            self.assertFalse(stills[0]["burn_subtitles"])


if __name__ == "__main__":
    unittest.main()
