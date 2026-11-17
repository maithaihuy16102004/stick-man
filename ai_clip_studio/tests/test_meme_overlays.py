"""Tests: visual meme overlay contract, validation guards, and
GIF/static frame loading. The renderer probe (acceptance_loop)
pins the pixels; these pin the rules.
"""
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from ai_clip_studio.meme_overlays import (
    density_cap, load_overlay_frames, overlay_frame_at,
    validate_meme_overlays, vetoed_shot_indices)
from ai_clip_studio.reference_popups import card_rect


def _png(path, color=(255, 0, 0), size=(200, 100)):
    Image.new("RGB", size, color).save(path)
    return str(path)


def _gif(path):
    frames = [Image.new("RGB", (100, 100), (255, 0, 0)),
              Image.new("RGB", (100, 100), (0, 0, 255))]
    frames[0].save(path, save_all=True, append_images=frames[1:],
                   duration=[500, 500], loop=0)
    return str(path)


def _shots():
    return [{"duration": 4.0}, {"duration": 4.0}, {"duration": 4.0}]


class FrameLoadingTest(unittest.TestCase):
    def test_static_image_is_one_unbounded_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            frames = load_overlay_frames(_png(Path(tmp) / "m.png"))
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0][0].size, (200, 100))
        self.assertEqual(frames[0][0].mode, "RGBA")
        self.assertEqual(overlay_frame_at(frames, 99.0), frames[0][0])

    def test_gif_frames_carry_own_durations_and_loop(self):
        with tempfile.TemporaryDirectory() as tmp:
            frames = load_overlay_frames(_gif(Path(tmp) / "m.gif"))
        self.assertEqual(len(frames), 2)
        self.assertAlmostEqual(frames[0][1], 0.5)
        red, blue = frames[0][0], frames[1][0]
        self.assertEqual(overlay_frame_at(frames, 0.1), red)
        self.assertEqual(overlay_frame_at(frames, 0.6), blue)
        self.assertEqual(overlay_frame_at(frames, 1.1), red)

    def test_missing_and_corrupt_files_yield_no_frames(self):
        self.assertEqual(load_overlay_frames("/no/such/file.png"), [])
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.png"
            bad.write_bytes(b"not an image")
            self.assertEqual(load_overlay_frames(str(bad)), [])


class DensityCapTest(unittest.TestCase):
    def test_two_per_minute_over_seven_minutes(self):
        self.assertEqual(density_cap(2, 420.0), 14)

    def test_short_job_gets_at_least_zero(self):
        self.assertEqual(density_cap(2, 10.0), 0)

    def test_zero_rate_means_none(self):
        self.assertEqual(density_cap(0, 420.0), 0)

    def test_bad_value_falls_back_to_two(self):
        self.assertEqual(density_cap("bogus", 60.0), 2)


class ValidationTest(unittest.TestCase):
    def _decision(self, tmp, shot=0, window=(0.5, 1.5)):
        return {"shot_index": shot,
                "image_path": _png(Path(tmp) / f"m{shot}.png"),
                "window": list(window), "meme_id": f"m{shot}",
                "label": "laugh"}

    def test_valid_decision_passes_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            valid, dropped = validate_meme_overlays(
                [self._decision(tmp)], _shots(),
                meme_policy="CONTEXTUAL", max_per_minute=2,
                total_duration_sec=120.0)
        self.assertEqual(len(valid), 1)
        self.assertEqual(valid[0]["meme_id"], "m0")
        self.assertEqual(dropped, [])

    def test_policy_none_drops_everything(self):
        with tempfile.TemporaryDirectory() as tmp:
            valid, dropped = validate_meme_overlays(
                [self._decision(tmp)], _shots(),
                meme_policy="NONE", max_per_minute=2,
                total_duration_sec=120.0)
        self.assertEqual(valid, [])
        self.assertEqual(dropped[0]["reason"], "meme_policy_none")

    def test_bad_shot_drops(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, dropped = validate_meme_overlays(
                [self._decision(tmp, shot=9)], _shots(),
                meme_policy="CONTEXTUAL", max_per_minute=2,
                total_duration_sec=120.0)
        self.assertEqual(dropped[0]["reason"], "bad_shot")

    def test_vetoed_shot_drops_before_image_load(self):
        # shot_meme_veto fires before image_unreadable: a vetoed
        # shot drops even with a missing image file.
        decision = {"shot_index": 0, "image_path": "/no/such.png",
                    "window": [0.5, 1.5], "meme_id": "m0"}
        _, dropped = validate_meme_overlays(
            [decision], _shots(), meme_policy="CONTEXTUAL",
            max_per_minute=2, total_duration_sec=120.0,
            vetoed_shots={0})
        self.assertEqual(dropped[0]["reason"], "shot_meme_veto")

    def test_vetoed_shot_drops_valid_decision(self):
        with tempfile.TemporaryDirectory() as tmp:
            valid, dropped = validate_meme_overlays(
                [self._decision(tmp)], _shots(),
                meme_policy="CONTEXTUAL", max_per_minute=2,
                total_duration_sec=120.0, vetoed_shots={0})
        self.assertEqual(valid, [])
        self.assertEqual(dropped[0]["reason"], "shot_meme_veto")



    def test_unreadable_image_drops(self):
        decision = {"shot_index": 0, "image_path": "/no/such.png",
                    "window": [0.5, 1.5]}
        _, dropped = validate_meme_overlays(
            [decision], _shots(), meme_policy="CONTEXTUAL",
            max_per_minute=2, total_duration_sec=120.0)
        self.assertEqual(dropped[0]["reason"], "image_unreadable")

    def test_window_outside_shot_drops(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, dropped = validate_meme_overlays(
                [self._decision(tmp, window=(3.0, 5.0))], _shots(),
                meme_policy="CONTEXTUAL", max_per_minute=2,
                total_duration_sec=120.0)
        self.assertEqual(dropped[0]["reason"], "bad_window")

    def test_second_overlay_on_same_shot_drops(self):
        with tempfile.TemporaryDirectory() as tmp:
            valid, dropped = validate_meme_overlays(
                [self._decision(tmp), self._decision(tmp)], _shots(),
                meme_policy="CONTEXTUAL", max_per_minute=2,
                total_duration_sec=120.0)
        self.assertEqual(len(valid), 1)
        self.assertEqual(dropped[0]["reason"],
                         "shot_already_has_overlay")

    def test_density_cap_keeps_earliest(self):
        with tempfile.TemporaryDirectory() as tmp:
            decisions = [self._decision(tmp, shot=i)
                         for i in range(3)]
            valid, dropped = validate_meme_overlays(
                decisions, _shots(), meme_policy="CONTEXTUAL",
                max_per_minute=1, total_duration_sec=120.0)
        self.assertEqual([v["shot_index"] for v in valid], [0, 1])
        self.assertEqual(dropped[0]["reason"], "density_cap")


class VetoedShotIndicesTest(unittest.TestCase):
    def _shots(self):
        return [
            {"directive_shot_id": "SC01_SH01", "speaker": "A",
             "visible": ["A"]},
            {"directive_shot_id": "SC01_SH02", "speaker": "B",
             "visible": ["A", "B"]},
            {"directive_shot_id": "SC01_SH03", "speaker": "A",
             "visible": ["A"]},
        ]

    def test_shot_level_veto(self):
        directives = [{"shot_id": "SC01_SH02", "meme_veto": True}]
        self.assertEqual(
            vetoed_shot_indices(self._shots(), directives, []), {1})

    def test_character_veto_via_speaker_and_visible(self):
        characters = [{"name": "B", "meme_veto": True}]
        self.assertEqual(
            vetoed_shot_indices(self._shots(), [], characters), {1})

    def test_no_vetoes_no_indices(self):
        directives = [{"shot_id": "SC01_SH01", "meme_veto": False}]
        characters = [{"name": "A", "meme_veto": False}]
        self.assertEqual(
            vetoed_shot_indices(self._shots(), directives, characters),
            set())


class PolicyValidationTest(unittest.TestCase):
    """Standing policy guards in validate_meme_overlays."""

    _counter = 0

    def _decision(self, tmp, shot=0, window=(0.5, 1.5), **extra):
        type(self)._counter += 1
        decision = {"shot_index": shot,
                    "image_path": _png(
                        Path(tmp) / f"p{type(self)._counter}.png"),
                    "window": list(window), "meme_id": f"p{shot}",
                    "label": "laugh"}
        decision.update(extra)
        return decision

    def _validate(self, decisions, shots):
        return validate_meme_overlays(
            decisions, shots, meme_policy="CONTEXTUAL",
            max_per_minute=2, total_duration_sec=120.0)

    def test_window_longer_than_policy_drops(self):
        shots = [{"duration": 6.0}]
        with tempfile.TemporaryDirectory() as tmp:
            _, dropped = self._validate(
                [self._decision(tmp, window=(0.5, 3.5))], shots)
        self.assertEqual(dropped[0]["reason"],
                         "meme_window_out_of_range")

    def test_window_shorter_than_policy_drops(self):
        shots = [{"duration": 6.0}]
        with tempfile.TemporaryDirectory() as tmp:
            _, dropped = self._validate(
                [self._decision(tmp, window=(0.5, 0.8))], shots)
        self.assertEqual(dropped[0]["reason"],
                         "meme_window_out_of_range")

    def test_window_at_policy_bounds_passes(self):
        shots = [{"duration": 6.0}]
        with tempfile.TemporaryDirectory() as tmp:
            valid, dropped = self._validate(
                [self._decision(tmp, window=(0.0, 1.5))], shots)
        self.assertEqual(len(valid), 1)
        self.assertEqual(dropped, [])

    def test_repeat_template_drops(self):
        shots = [{"duration": 4.0}, {"duration": 4.0}]
        with tempfile.TemporaryDirectory() as tmp:
            first = self._decision(tmp, shot=0, meme_id="same")
            second = self._decision(tmp, shot=1, meme_id="same")
            valid, dropped = self._validate([first, second], shots)
        self.assertEqual(len(valid), 1)
        self.assertEqual(dropped[0]["reason"], "repeat_template")

    def test_forbidden_context_vetoes(self):
        shots = [{"duration": 4.0, "mood": "cao trào",
                  "text": "Ta sẽ không bao giờ quên."}]
        with tempfile.TemporaryDirectory() as tmp:
            valid, dropped = self._validate(
                [self._decision(tmp)], shots)
        self.assertEqual(valid, [])
        self.assertEqual(dropped[0]["reason"], "forbidden_context")
        self.assertEqual(dropped[0]["contexts"], ["emotional_climax"])

    def test_reveal_shot_vetoes(self):
        shots = [{"duration": 4.0, "is_reveal_shot": True,
                  "text": "Hóa ra đó là ta."}]
        with tempfile.TemporaryDirectory() as tmp:
            valid, dropped = self._validate(
                [self._decision(tmp)], shots)
        self.assertEqual(valid, [])
        self.assertEqual(dropped[0]["contexts"], ["major_plot_twist"])

    def test_unrelated_meme_drops(self):
        shots = [{"duration": 4.0,
                  "text": "Ta leo lên cây hái đào."}]
        with tempfile.TemporaryDirectory() as tmp:
            decision = self._decision(
                tmp, label="Drake Hotline Bling",
                tags=["drake", "bling"])
            valid, dropped = self._validate([decision], shots)
        self.assertEqual(valid, [])
        self.assertEqual(dropped[0]["reason"], "meme_irrelevant")

    def test_related_meme_passes(self):
        shots = [{"duration": 4.0,
                  "text": "Cả bầy khỉ cười vang."}]
        with tempfile.TemporaryDirectory() as tmp:
            decision = self._decision(
                tmp, label="con khỉ cười", tags=["khi", "cuoi"])
            valid, dropped = self._validate([decision], shots)
        self.assertEqual(len(valid), 1)
        self.assertEqual(dropped, [])

    def test_attested_beat_kind_passes_without_text_overlap(self):
        # Situational relevance the text gate cannot see: the
        # producer's allowed beat classification is the evidence.
        shots = [{"duration": 4.0,
                  "text": "Ta leo lên cây hái đào."}]
        with tempfile.TemporaryDirectory() as tmp:
            decision = self._decision(
                tmp, label="Drake Hotline Bling",
                tags=["drake", "bling"],
                beat_kind="visual_comparison")
            valid, dropped = self._validate([decision], shots)
        self.assertEqual(len(valid), 1)
        self.assertEqual(dropped, [])

    def test_unlabeled_decision_skips_relevance_gate(self):
        shots = [{"duration": 4.0, "text": "Ta leo lên cây."}]
        with tempfile.TemporaryDirectory() as tmp:
            decision = {"shot_index": 0,
                        "image_path": _png(Path(tmp) / "u.png"),
                        "window": [0.5, 1.5], "meme_id": "u1"}
            valid, dropped = self._validate([decision], shots)
        self.assertEqual(len(valid), 1)
        self.assertEqual(dropped, [])


class HugeImageCapTest(unittest.TestCase):
    def test_oversize_frame_downscales_to_cap(self):
        from ai_clip_studio.meme_overlays import MAX_OVERLAY_PIXELS
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "big.png"
            Image.new("RGB", (5000, 3000), (10, 20, 30)).save(path)
            frames = load_overlay_frames(str(path))
        self.assertEqual(len(frames), 1)
        width, height = frames[0][0].size
        self.assertLessEqual(width * height, MAX_OVERLAY_PIXELS)
        self.assertAlmostEqual(width / height, 5000 / 3000, places=2)

    def test_small_frame_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            frames = load_overlay_frames(_png(Path(tmp) / "s.png"))
        self.assertEqual(frames[0][0].size, (200, 100))


class CardRectCapTest(unittest.TestCase):
    def test_smaller_cap_respected(self):
        rect = card_rect(1920, 1080, 400.0, 1.6,
                         max_w=480.0, max_h=300.0)
        self.assertEqual(rect[2] - rect[0], 480)
        self.assertEqual(rect[3] - rect[1], 300)

    def test_default_cap_unchanged(self):
        # Aspect 1.6 at the 620x380 cap: height binds first.
        rect = card_rect(1920, 1080, 400.0, 1.6)
        self.assertEqual(rect[2] - rect[0], 608)
        self.assertEqual(rect[3] - rect[1], 380)


if __name__ == "__main__":
    unittest.main()
