"""Round 26: meme catalog integration.

Covers: the serious-scene word-boundary fix ("mộ" inside "một"
used to block memes in virtually every Vietnamese script), tag
matching in resolve_meme, MEME cue resolution through a catalog
in resolve_v1_cues (render / refuse / no-catalog / policy NONE /
missing file / dedupe / GAIN_DB), the memes stem in the mixer
(real mp3 placement, measured presence + silence), and the
default catalog loader. Fixtures are synthetic (a 1 s sine mp3
generated per test run); the only repo-data test skips cleanly
when the catalog is absent.
"""
import subprocess
import tempfile
import unittest
from pathlib import Path

from ai_clip_studio.audio_events import (
    is_serious_scene,
    load_meme_catalog,
    resolve_meme,
    resolve_v1_cues,
)
from ai_clip_studio.product_flow import (
    _load_default_meme_catalog,
    _mix_audio,
    _rms_db_windows,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CATALOG_PATH = REPO_ROOT / "assets" / "memes_vn" / "catalog.json"

SPEC_GAINS = {
    "narration_gain_db": 0.0, "dialogue_gain_db": 0.0,
    "ambience_gain_db": -18.0, "foley_gain_db": -12.0,
    "sfx_gain_db": -6.0, "bgm_gain_db": -18.0,
    "bgm_ducking_db": -6.0, "master_limit_db": -1.0,
}


def _sine_mp3(path: Path, seconds: float = 1.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
         "-i", f"sine=frequency=880:duration={seconds}",
         "-ac", "1", "-ar", "48000", str(path)],
        check=True, timeout=60)
    return path


def _sine_wav(path: Path, seconds: float) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
         "-i", f"sine=frequency=440:duration={seconds}",
         "-ac", "1", "-ar", "48000", str(path)],
        check=True, timeout=60)
    return path


def _fixture():
    shots = [
        {"scene": 1, "kind": "action", "duration": 2.0,
         "line_index": None, "action_text": "An gõ cửa phòng.",
         "action_cues": [], "shot_id": "SC01_SH01"},
        {"scene": 1, "kind": "dialogue", "duration": 2.35,
         "line_index": 1, "action_text": "", "action_cues": []},
    ]
    entries = [
        {"line_index": 1, "start": 2.0, "end": 4.0, "duration": 2.0},
    ]
    package = {
        "scenes": [
            {"number": 1,
             "action_text": "An gõ cửa phòng.",
             "v1_scene": {
                 "number": 1, "shots": [],
                 "spoken_lines": [
                     {"line_id": "L001", "speaker": "An",
                      "text": "Câu một.", "kind": "dialogue",
                      "scene_number": 1}],
                 "sfx_none": False, "ambience_none": False,
                 "bgm_none": False, "meme_none": False}},
        ],
        "v1_global_audio": dict(SPEC_GAINS),
    }
    return package, shots, entries


def _meme_cue(name="vine boom sound", trigger="", shot_id="SC01_SH01",
              **extra):
    cue = {"cue_type": "MEME", "name": name, "trigger": trigger,
           "priority": "OPTIONAL", "scene_number": 1,
           "shot_id": shot_id, "cue_id": "MEME_001", "line": 42,
           "source_key": "MEME"}
    cue.update(extra)
    return cue


def _fake_catalog(tmp: Path):
    mp3 = _sine_mp3(tmp / "vine_boom_sound.mp3")
    catalog = {"memes": [
        {"id": "meme_vn_001", "title": "VINE BOOM SOUND",
         "filename": "vine_boom_sound.mp3", "slug": "vine_boom_sound",
         "tags": ["impact", "shock", "reveal"], "duration_s": 1.0},
        {"id": "meme_vn_002", "title": "ối dồi ôi",
         "filename": "missing.mp3", "slug": "oi_doi_oi",
         "tags": ["surprise"], "duration_s": 0.95},
    ]}
    return catalog, tmp, mp3


class TestSeriousSceneBoundaries(unittest.TestCase):
    def test_mot_does_not_trigger_mo(self):
        self.assertFalse(is_serious_scene("một câu chuyện vui"))
        self.assertFalse(is_serious_scene("Tôi có một quyển sách."))

    def test_real_serious_words_still_fire(self):
        self.assertTrue(is_serious_scene("cảnh chết chóc đau thương"))
        self.assertTrue(is_serious_scene("ngôi mộ cổ trong rừng"))
        self.assertTrue(is_serious_scene("chiến tranh đã qua"))
        self.assertTrue(is_serious_scene("đám tang lễ buồn"))

    def test_empty_and_benign(self):
        self.assertFalse(is_serious_scene(""))
        self.assertFalse(is_serious_scene("Tôi nhìn Chú Sáu cười"))


class TestResolveMemeTags(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.catalog, _, _ = _fake_catalog(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def test_tag_match(self):
        r = resolve_meme("shock", script_text="chuyện vui",
                         catalog=self.catalog)
        self.assertTrue(r["inserted"])
        self.assertEqual(r["meme_id"], "meme_vn_001")

    def test_title_slug_and_dash_slug_match(self):
        for tag in ("VINE BOOM SOUND", "vine_boom_sound",
                    "vine-boom-sound", "meme_vn_001"):
            r = resolve_meme(tag, script_text="chuyện vui",
                             catalog=self.catalog)
            self.assertTrue(r["inserted"], tag)

    def test_unknown_tag_refused_without_substitute(self):
        r = resolve_meme("không có đâu", script_text="chuyện vui",
                         catalog=self.catalog)
        self.assertFalse(r["inserted"])
        self.assertIn("no substitute", r["reason"])

    def test_guards_still_apply(self):
        r = resolve_meme("shock", script_text="ngôi mộ cổ",
                         catalog=self.catalog)
        self.assertFalse(r["inserted"])
        r = resolve_meme("shock", script_text="chuyện vui",
                         dialogue_active=True, catalog=self.catalog)
        self.assertFalse(r["inserted"])
        self.assertIn("dialogue", r["reason"])


class TestMemeCueResolution(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.catalog, _, _ = _fake_catalog(self.tmp)

    def tearDown(self):
        self._tmp.cleanup()

    def _resolve(self, cues, catalog="fake", **kw):
        package, shots, entries = _fixture()
        cat = self.catalog if catalog == "fake" else catalog
        return resolve_v1_cues(
            cues, package=package, shots=shots,
            timeline_entries=entries, script_text="chuyện vui",
            meme_catalog=cat,
            meme_dir=self.tmp if cat is not None else None, **kw)

    def test_no_catalog_keeps_historical_refusal(self):
        rep = self._resolve([_meme_cue()], catalog=None)
        self.assertEqual(rep["meme_segments"], [])
        self.assertEqual(rep["cues"][0]["render"], "unrendered")
        self.assertIn("never auto-rendered",
                      rep["cues"][0]["reasons"][0])

    def test_explicit_cue_renders_with_catalog(self):
        rep = self._resolve([_meme_cue()])
        self.assertEqual(rep["cues"][0]["render"], "rendered")
        self.assertEqual(len(rep["meme_segments"]), 1)
        seg = rep["meme_segments"][0]
        self.assertEqual(seg["meme_id"], "meme_vn_001")
        self.assertEqual(seg["at_seconds"], 0.0)
        self.assertEqual(seg["gain_db"], -12.0)
        self.assertTrue(Path(seg["path"]).is_file())

    def test_dialogue_overlap_refused(self):
        # TRIGGER L001 resolves to the line start (2.0s), inside
        # the spoken line's span.
        rep = self._resolve([_meme_cue(trigger="L001")])
        self.assertEqual(rep["cues"][0]["render"], "unrendered")
        self.assertIn("dialogue", rep["cues"][0]["reasons"][0])
        self.assertEqual(rep["meme_segments"], [])

    def test_unknown_tag_refused(self):
        rep = self._resolve([_meme_cue(name="không có đâu")])
        self.assertEqual(rep["cues"][0]["render"], "unrendered")
        self.assertIn("no substitute", rep["cues"][0]["reasons"][0])

    def test_missing_file_refused(self):
        rep = self._resolve([_meme_cue(name="ối dồi ôi")])
        self.assertEqual(rep["cues"][0]["render"], "unrendered")
        self.assertIn("not found", rep["cues"][0]["reasons"][0])

    def test_policy_none_suppresses(self):
        package, shots, entries = _fixture()
        package["v1_meta"] = {"meme_policy": "NONE"}
        rep = resolve_v1_cues(
            [_meme_cue()], package=package,
            shots=shots, timeline_entries=entries,
            script_text="chuyện vui", meme_catalog=self.catalog,
            meme_dir=self.tmp)
        self.assertEqual(rep["cues"][0]["render"], "unrendered")
        self.assertIn("MEME_POLICY NONE", rep["cues"][0]["reasons"][0])

    def test_duplicate_cue_not_doubled(self):
        rep = self._resolve([_meme_cue(), _meme_cue(cue_id="MEME_002")])
        self.assertEqual(len(rep["meme_segments"]), 1)
        self.assertEqual(
            [c["render"] for c in rep["cues"]],
            ["rendered", "rendered"])

    def test_gain_db_override(self):
        rep = self._resolve([_meme_cue(gain_db=-6.0)])
        self.assertEqual(rep["meme_segments"][0]["gain_db"], -6.0)


class TestMixerMemesStem(unittest.TestCase):
    def test_mp3_placement_measured_on_stem(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            voice = _sine_wav(tmp / "voice.wav", 2.0)
            mp3 = _sine_mp3(tmp / "vine_boom_sound.mp3")
            entries = [{"line_index": 1, "start": 0.0, "end": 2.0,
                        "duration": 2.0, "wav": str(voice),
                        "kind": "dialogue"}]
            mix, info = _mix_audio(
                tmp, entries, 6.0, [],
                segments=[], beds=[], mix_gains=None,
                none_spans={}, meme_placements=[{
                    "meme_id": "meme_vn_001", "path": str(mp3),
                    "at_seconds": 3.0, "gain_db": -12.0,
                    "duration": 1.0, "cue_id": "MEME_001"}])
            stems = info["stems"]
            self.assertIn("memes.wav", stems)
            memes = Path(stems["memes.wav"])
            present = _rms_db_windows(memes, [(3.0, 4.0)])
            silent = _rms_db_windows(memes, [(4.5, 5.5)])
            self.assertIsNotNone(present)
            self.assertGreater(present, -45.0)
            self.assertIsNotNone(silent)
            self.assertLess(silent, -50.0)
            self.assertAlmostEqual(info["mix_duration_sec"], 6.0,
                                   places=2)
            self.assertEqual(len(info["audibility"]["meme_events"]), 1)
            self.assertFalse(
                info["audibility"]["meme_events"][0][
                    "likely_inaudible"])

    def test_missing_meme_file_skipped_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            voice = _sine_wav(tmp / "voice.wav", 2.0)
            entries = [{"line_index": 1, "start": 0.0, "end": 2.0,
                        "duration": 2.0, "wav": str(voice),
                        "kind": "dialogue"}]
            mix, info = _mix_audio(
                tmp, entries, 6.0, [],
                segments=[], beds=[], mix_gains=None,
                none_spans={}, meme_placements=[{
                    "meme_id": "meme_x", "path": str(tmp / "nope.mp3"),
                    "at_seconds": 3.0, "gain_db": -12.0}])
            self.assertNotIn("memes.wav", info["stems"])
            self.assertEqual(info["skipped_jobs"], 1)


@unittest.skipUnless(CATALOG_PATH.is_file(),
                     "memes_vn catalog not present in this checkout")
class TestDefaultCatalog(unittest.TestCase):
    def test_catalog_loads_200_with_files(self):
        catalog, meme_dir, status = _load_default_meme_catalog()
        self.assertEqual(status, "loaded(200)")
        self.assertEqual(len(catalog["memes"]), 200)
        missing = [m["filename"] for m in catalog["memes"]
                   if not (meme_dir / m["filename"]).is_file()]
        self.assertEqual(missing, [])

    def test_real_catalog_resolves(self):
        catalog = load_meme_catalog(CATALOG_PATH)
        r = resolve_meme("ối dồi ôi", script_text="chuyện vui",
                         catalog=catalog)
        self.assertTrue(r["inserted"])
        self.assertEqual(r["meme_id"], "meme_vn_002")


if __name__ == "__main__":
    unittest.main()
