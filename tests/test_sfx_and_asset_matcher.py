import json
import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

from PIL import Image

from engine import hybrid_map_assets, script_country_flags, sfx_engine, visual_asset_matcher

ROOT = Path(__file__).resolve().parents[1]


class SfxAndAssetMatcherTests(unittest.TestCase):
    def test_plan_event_sfx_enforces_anti_spam_spacing_and_priority(self):
        shots = []
        for idx in range(7):
            s_start = idx * 7.5
            events = [
                {"type": "progress_change", "at_seconds": s_start + 0.10, "source": "hud"},
                {"type": "marker_reveal", "at_seconds": s_start + 0.35, "source": "pin"},
                {"type": "data_reveal", "at_seconds": s_start + 1.25, "source": "gauge"},
                {"type": "caption_emphasis", "at_seconds": s_start + 1.65, "source": "headline"},
                {"type": "evidence_reveal", "at_seconds": s_start + 2.10, "source": "photo"},
                {"type": "meme_reveal", "at_seconds": s_start + 3.45, "source": "meme"},
                {"type": "route_reveal", "at_seconds": s_start + 5.60, "source": "route"},
                {"type": "data_reveal", "at_seconds": s_start + 5.80, "source": "banner:exit"},
            ]
            shots.append({
                "id": f"SHOT_{idx + 1:02d}",
                "start_seconds": s_start,
                "end_seconds": s_start + 7.5,
                "voice": "Cú sốc Point Nemo 400 km ngoài vũ trụ",
                "popup": "400 KM",
                "events": events,
            })

        planned = sfx_engine.plan_event_sfx(
            {"shots": shots},
            {
                "sfx": {
                    "min_sfx_gap_seconds": 1.85,
                    "max_foreground_sfx_per_shot": 2,
                    "silent_event_types": ["progress_change", "marker_reveal"],
                    "enable_meme_sfx": True,
                    "max_meme_sfx_per_episode": 2,
                    "pre_climax_riser": True,
                    "event_map": {
                        "hook_open": "bass_drop",
                        "transition": "whoosh",
                        "data_reveal": "pop",
                        "route_reveal": "route_trace",
                        "evidence_reveal": "hit",
                        "meme_reveal": "comic_pop",
                    },
                }
            },
        )
        self.assertLessEqual(len(planned), 20)
        event_types = [item["event_type"] for item in planned]
        self.assertIn("hook_open", event_types)
        self.assertIn("pre_climax_riser", event_types)
        self.assertNotIn("progress_change", event_types)
        self.assertNotIn("marker_reveal", event_types)

        # Foreground accents must stay spaced by at least 1.85s.
        fg_times = [
            float(item["at_seconds"])
            for item in planned
            if item["event_type"] not in {"hook_open", "transition", "pre_climax_riser"}
        ]
        for a, b in zip(fg_times, fg_times[1:]):
            self.assertGreaterEqual(b - a, 1.84)

        wh_items = [item for item in planned if str(item.get("cue", "")).startswith("wh_")]
        self.assertLessEqual(len(wh_items), 2)
        self.assertGreaterEqual(len(wh_items), 1)

    def test_materialize_episode_sfx_stages_synthetic_and_warehouse_wav(self):
        catalog = visual_asset_matcher.load_warehouse_catalog(ROOT)
        wav_item = next(
            it for it in catalog
            if it.get("media_type") == "sfx" and str(it.get("relative_path", "")).endswith(".wav")
        )
        wh_cue = f"wh_{wav_item['id']}"
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            copied = sfx_engine.materialize_episode_sfx(ep, {"whoosh", wh_cue}, root=ROOT)
            self.assertIn("whoosh", copied)
            self.assertIn(wh_cue, copied)
            self.assertTrue((ep / "audio" / "sfx" / "whoosh.wav").is_file())
            self.assertTrue((ep / "audio" / "sfx" / f"{wh_cue}.wav").is_file())

    def test_select_meme_visual_stages_cleared_asset_and_skips_unsafe_or_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            used: set[str] = set()
            shot1 = {
                "id": "SHOT_01",
                "voice": "Thật bất ngờ khi Point Nemo xa đất liền nhất hành tinh!",
                "popup": "CÁCH VŨ TRỤ 400 KM",
                "visual": "Địa cầu xoay xuống Thái Bình Dương",
            }
            pick1 = visual_asset_matcher.select_meme_visual(ep, shot1, used_ids=used, shot_index=0, root=ROOT)
            self.assertIsNotNone(pick1)
            assert pick1 is not None
            self.assertTrue(pick1["path"].startswith("assets/memes/"))
            self.assertTrue((ep / pick1["path"]).is_file())
            self.assertIn(pick1["rights_status"], {"ORIGINAL", "CC0"})
            self.assertNotIn("asserted", pick1["license"].casefold())
            self.assertNotIn("mẫu trống", pick1["title"].casefold())
            self.assertIn(pick1["id"], used)
            self.assertTrue((ep / "assets" / "memes" / "manifest.json").is_file())

            pick2 = visual_asset_matcher.select_meme_visual(ep, shot1, used_ids=used, shot_index=1, root=ROOT)
            self.assertIsNotNone(pick2)
            assert pick2 is not None
            self.assertNotEqual(pick1["id"], pick2["id"])
            # Near-duplicate title dedup prevents picking two almost identical memes in one episode.
            t1 = visual_asset_matcher._tokens(pick1["title"])
            t2 = visual_asset_matcher._tokens(pick2["title"])
            jaccard = len(t1 & t2) / max(1, len(t1 | t2))
            self.assertLess(jaccard, 0.60, f"expected distinct meme titles, got {pick1['title']!r} vs {pick2['title']!r}")

    def test_select_meme_visual_blocks_item_id_traversal_and_sanitizes_title(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wh = root / "library" / "media_warehouse"
            meme_file = wh / "files" / "meme" / "safe.png"
            meme_file.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (200, 200), (20, 60, 120)).save(meme_file, format="PNG")
            ep = root / "ep"
            ep.mkdir(parents=True, exist_ok=True)

            bad_catalog = [{
                "id": "../../escape_evil",
                "title": "Evil",
                "media_type": "meme",
                "category": "reaction",
                "tags": ["reaction"],
                "relative_path": "files/meme/safe.png",
                "rights_status": "CLEARED",
                "abs_path": meme_file,
                "_folded_title": "evil",
                "_folded_tags": "reaction",
            }]
            with mock.patch("engine.visual_asset_matcher.load_warehouse_catalog", return_value=bad_catalog):
                self.assertIsNone(
                    visual_asset_matcher.select_meme_visual(ep, {"id": "SHOT_01", "voice": "test"}, root=root)
                )
            self.assertFalse((root / "ep" / "escape_evil.png").exists())
            self.assertFalse((root / "escape_evil.png").exists())

            dirty_catalog = [{
                "id": "meme_clean_01",
                "title": "<a data-x='" + ("a" * 170) + "'><b>Bất\x00 ngờ\n\t</b></a> <unclosed " + ("X" * 100),
                "media_type": "meme",
                "category": "reaction",
                "tags": ["reaction"],
                "relative_path": "files/meme/safe.png",
                "rights_status": "ORIGINAL",
                "license_name": "VEBAY Original",
                "abs_path": meme_file,
                "_folded_title": "bat ngo",
                "_folded_tags": "reaction",
            }]
            with mock.patch("engine.visual_asset_matcher.load_warehouse_catalog", return_value=dirty_catalog):
                picked = visual_asset_matcher.select_meme_visual(ep, {"id": "SHOT_01", "voice": "bất ngờ"}, root=root)
            self.assertIsNotNone(picked)
            assert picked is not None
            self.assertNotIn("<", picked["title"])
            self.assertNotIn(">", picked["title"])
            self.assertNotIn("\x00", picked["title"])
            self.assertNotIn("\n", picked["title"])
            self.assertLessEqual(len(picked["title"]), 80)
            self.assertEqual(
                visual_asset_matcher._sanitize_display_text("<div data-long='" + ("y" * 190) + "'>Clean</div>"),
                "Clean",
            )

            # Malicious ID traversal checks on warehouse SFX resolvers as well.
            self.assertIsNone(
                visual_asset_matcher.resolve_warehouse_sfx_to_episode("wh_../../evil", ep, root=root)
            )
            self.assertIsNone(
                visual_asset_matcher.resolve_warehouse_sfx_to_episode("meme_sub/evil", ep, root=root)
            )
            with mock.patch(
                "engine.visual_asset_matcher.pick_warehouse_sfx_item",
                return_value={
                    "id": "../../sfx_evil",
                    "abs_path": meme_file,
                    "rights_status": "ORIGINAL",
                },
            ):
                self.assertIsNone(
                    visual_asset_matcher.select_meme_sfx(ep, {"id": "SHOT_01", "voice": "test"}, root=root)
                )

    def test_extract_photo_query_builds_english_queries_without_vi_noise(self):
        map_layer = {
            "countries": [
                {"name": "Egypt", "display_name": "Ai Cập", "reveal_shot": "SHOT_08"},
                {"name": "Yemen", "display_name": "Yemen", "reveal_shot": "SHOT_02"},
                {"name": "United States of America", "display_name": "Hoa Kỳ", "reveal_shot": "SHOT_06"},
            ]
        }
        q1, trig1, vars1 = visual_asset_matcher._extract_photo_query(
            {
                "id": "SHOT_08",
                "visual": "Nhìn cận cảnh đập Aswan chắn ngang sông Nile tại Ai Cập.",
                "voice": "Chỉ một con đập đã kiểm soát dòng sông Nile huyền thoại.",
            },
            map_layer,
        )
        self.assertIn("Aswan", q1)
        self.assertIn("Egypt", q1)
        self.assertNotIn("Nhìn", q1)
        self.assertNotIn("Chỉ", q1)
        self.assertNotIn("Camera", q1)
        self.assertTrue(any("dam" in x.lower() for x in [q1, *vars1]))
        self.assertIn("Egypt", trig1)

        q2, _, vars2 = visual_asset_matcher._extract_photo_query(
            {
                "id": "SHOT_06",
                "visual": "Khung hình nối sang Bắc Mỹ; hiển thị trạm vũ trụ quốc tế ISS rơi xuống đại dương.",
                "voice": "Năm hai nghìn ba mươi trạm vũ trụ quốc tế ISS nặng 420 tấn.",
            },
            map_layer,
        )
        self.assertIn("ISS", q2)
        self.assertNotIn("Khung", q2)
        self.assertTrue(any("International Space Station" in v for v in [q2, *vars2]))

        q3, _, vars3 = visual_asset_matcher._extract_photo_query(
            {
                "id": "SHOT_02",
                "visual": "Camera zoom vào eo biển Bab el-Mandeb nối Biển Đỏ.",
                "voice": "Eo biển Bab el-Mandeb kẹp giữa Yemen và châu Phi.",
            },
            map_layer,
        )
        self.assertIn("Bab el-Mandeb", q3)
        self.assertNotIn("Camera", q3)
        self.assertTrue(any("strait" in x.lower() or "Red Sea" in x for x in [q3, *vars3]))

    def test_select_reference_photo_reads_local_and_handles_offline_gracefully(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            # Empty folder with allow_network=False returns None cleanly without raising.
            self.assertIsNone(
                visual_asset_matcher.select_reference_photo(
                    ep, {"id": "SHOT_01", "voice": "Point Nemo"}, allow_network=False
                )
            )
            ref_dir = ep / "assets" / "reference_photos"
            ref_dir.mkdir(parents=True, exist_ok=True)
            img_path = ref_dir / "iss_deorbit.jpg"
            Image.new("RGB", (960, 640), (30, 80, 140)).save(img_path, format="JPEG")
            (ref_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "items": [
                            {
                                "shot_id": "SHOT_06",
                                "file": "iss_deorbit.jpg",
                                "caption": "Trạm ISS năm 2030",
                                "credit": "NASA Public Domain",
                                "license": "Public Domain",
                                "source_url": "https://commons.wikimedia.org/wiki/File:ISS_example.jpg",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            photo = visual_asset_matcher.select_reference_photo(
                ep,
                {"id": "SHOT_06", "voice": "Trạm vũ trụ quốc tế ISS", "popup": "ISS 420 TẤN"},
                allow_network=False,
            )
            self.assertIsNotNone(photo)
            assert photo is not None
            self.assertEqual(photo["path"], "assets/reference_photos/iss_deorbit.jpg")
            self.assertIn("Public Domain", photo["license"])
            self.assertTrue(photo["sha256"])

    def test_commercial_license_rejects_noncommercial_and_noderiv(self):
        for bad in (
            "",
            "CC-BY-NC",
            "CC BY-NC-SA 4.0",
            "CC-BY-ND",
            "Non-Commercial Use Only",
            "GFDL",
            "Copyrighted",
            "Fair Use",
            "Limited rights",
            "Not public domain",
        ):
            self.assertFalse(visual_asset_matcher._commercial_license_ok(bad), f"must reject {bad!r}")
        for good in ("CC0", "Public Domain", "CC BY 4.0", "CC BY-SA 3.0"):
            self.assertTrue(visual_asset_matcher._commercial_license_ok(good), f"must accept {good!r}")

        # Exercise exact-token fallback allowlist when meme_crawl_policy fails to import.
        with mock.patch.dict("sys.modules", {"ai_clip_studio.meme_crawl_policy": None}):
            self.assertFalse(visual_asset_matcher._commercial_license_ok("Limited rights"))
            self.assertFalse(visual_asset_matcher._commercial_license_ok("Not public domain"))
            self.assertFalse(visual_asset_matcher._commercial_license_ok("CC-BY-NC"))
            self.assertTrue(visual_asset_matcher._commercial_license_ok("MIT"))
            self.assertTrue(visual_asset_matcher._commercial_license_ok("CC BY-SA 4.0"))

        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            ref_dir = ep / "assets" / "reference_photos"
            ref_dir.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (960, 640), (30, 80, 140)).save(ref_dir / "nc_pic.jpg", format="JPEG")
            (ref_dir / "manifest.json").write_text(
                json.dumps({
                    "items": [{
                        "shot_id": "SHOT_01",
                        "file": "nc_pic.jpg",
                        "license": "CC BY-NC-SA 4.0",
                        "source_url": "https://example.test/nc.jpg",
                    }]
                }),
                encoding="utf-8",
            )
            self.assertIsNone(
                visual_asset_matcher.select_reference_photo(
                    ep, {"id": "SHOT_01", "voice": "Point Nemo"}, allow_network=False
                )
            )

    def test_select_reference_photo_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            outside = ep / "secret_outside.jpg"
            Image.new("RGB", (960, 640), (90, 40, 20)).save(outside, format="JPEG")
            memes_dir = ep / "assets" / "memes"
            memes_dir.mkdir(parents=True, exist_ok=True)
            sneaky_in_ep = memes_dir / "sneaky.png"
            Image.new("RGB", (960, 640), (40, 90, 120)).save(sneaky_in_ep, format="PNG")
            other_dir = ep / "other"
            other_dir.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (960, 640), (120, 90, 40)).save(other_dir / "sneaky.jpg", format="JPEG")
            ref_dir = ep / "assets" / "reference_photos"
            ref_dir.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (960, 640), (50, 70, 90)).save(ref_dir / "inside.jpg", format="JPEG")

            for bad_ref in (
                "../../secret_outside.jpg",
                "assets/memes/sneaky.png",
                "other/sneaky.jpg",
                "sub/inside.jpg",
                "sub\\inside.jpg",
                str(outside),
            ):
                (ref_dir / "manifest.json").write_text(
                    json.dumps({
                        "items": [{
                            "shot_id": "SHOT_01",
                            "file": bad_ref,
                            "license": "Public Domain",
                        }]
                    }),
                    encoding="utf-8",
                )
                self.assertIsNone(
                    visual_asset_matcher.select_reference_photo(
                        ep, {"id": "SHOT_01", "voice": "Point Nemo"}, allow_network=False
                    ),
                    f"manifest must reject non-confined ref {bad_ref!r}",
                )

            # Allowed prefixed form ("assets/reference_photos/<basename>") still resolves cleanly.
            (ref_dir / "manifest.json").write_text(
                json.dumps({
                    "items": [{
                        "shot_id": "SHOT_01",
                        "path": "assets/reference_photos/inside.jpg",
                        "license": "Public Domain",
                    }]
                }),
                encoding="utf-8",
            )
            valid = visual_asset_matcher.select_reference_photo(
                ep, {"id": "SHOT_01", "voice": "Point Nemo"}, allow_network=False
            )
            self.assertIsNotNone(valid)
            assert valid is not None
            self.assertEqual(valid["path"], "assets/reference_photos/inside.jpg")

            (ref_dir / "manifest.json").unlink()
            for bad_net in ("../../secret_outside.jpg", "sub/nested.jpg", "sub\\nested.jpg", str(sneaky_in_ep)):
                with mock.patch(
                    "ai_clip_studio.reference_crawl.fetch_reference",
                    return_value={
                        "file": bad_net,
                        "license": "CC BY-SA 4.0",
                        "image_url": "https://example.test/outside.jpg",
                    },
                ):
                    self.assertIsNone(
                        visual_asset_matcher.select_reference_photo(
                            ep,
                            {"id": "SHOT_01", "visual": "Point Nemo", "voice": "Point Nemo"},
                            allow_network=True,
                        ),
                        f"network crawl must reject non-basename {bad_net!r}",
                    )

    def test_select_meme_sfx_excludes_vocal_clips_and_writes_48k_stereo_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            with mock.patch("engine.visual_asset_matcher._resolve_ffmpeg_executable", return_value=None):
                picked = visual_asset_matcher.select_meme_sfx(
                    ep,
                    {"id": "SHOT_02", "voice": "Khoảng cách gây sốc tới hai nghìn km", "popup": "2.688 KM"},
                    root=ROOT,
                )
            self.assertIsNotNone(picked)
            assert picked is not None
            wav_path = ep / picked["path"]
            self.assertTrue(wav_path.is_file())
            with wave.open(str(wav_path), "rb") as handle:
                self.assertEqual(handle.getnchannels(), 2)
                self.assertEqual(handle.getsampwidth(), 2)
                self.assertEqual(handle.getframerate(), sfx_engine.SAMPLE_RATE)
                self.assertGreater(handle.getnframes(), 0)

    def test_node_resolver_country_matching_and_pacific_framing(self):
        # 1) _resolve_node_executable finds WinGet node.exe cleanly when PATH lacks node,
        # and both node & ffmpeg resolvers degrade gracefully on WinGet PermissionError.
        with tempfile.TemporaryDirectory() as tmp_home:
            fake_node = (
                Path(tmp_home)
                / "AppData"
                / "Local"
                / "Microsoft"
                / "WinGet"
                / "Packages"
                / "OpenJS.NodeJS.LTS_fake"
                / "node-v24-win-x64"
                / "node.exe"
            )
            fake_node.parent.mkdir(parents=True, exist_ok=True)
            fake_node.write_bytes(b"")
            with (
                mock.patch.dict(os.environ, {"PATH": ""}),
                mock.patch("shutil.which", return_value=None),
                mock.patch("engine.script_country_flags.Path.home", return_value=Path(tmp_home)),
            ):
                node_bin = script_country_flags._resolve_node_executable()
            self.assertEqual(Path(node_bin), fake_node)

        real_is_dir = Path.is_dir

        def _deny_winget_dir(path_obj: Path) -> bool:
            if "WinGet" in str(path_obj):
                raise PermissionError("access denied")
            return real_is_dir(path_obj)

        with (
            mock.patch.dict(os.environ, {"PATH": ""}),
            mock.patch("shutil.which", return_value=None),
            mock.patch.object(Path, "is_dir", _deny_winget_dir),
        ):
            self.assertIsInstance(script_country_flags._resolve_node_executable(), str)
            self.assertIsNone(visual_asset_matcher._resolve_ffmpeg_executable())
            wav_pick = visual_asset_matcher.pick_warehouse_sfx_item(
                "data_reveal", voice="400 km", root=ROOT
            )
            self.assertIsNotNone(wav_pick)

        # 2) Explicit visual directives ("khoanh quốc gia Russia") resolve without border_trace,
        # while negated visuals ("không khoanh quốc gia Việt Nam") never trigger.
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            staged = hybrid_map_assets.provision_episode_map_assets(ep)
            layer = {"boundary_dataset": staged["boundary_dataset"], "countries": [], "routes": []}
            shots = [
                {
                    "id": "SHOT_01",
                    "voice": "Điểm khởi đầu tại New Zealand.",
                    "visual": "Khoanh quốc gia New Zealand.",
                    "motion_rule": "earth_reveal, border_trace, hold",
                },
                {
                    "id": "SHOT_02",
                    "voice": "Hướng sang Chile bên bờ Nam Mỹ.",
                    "visual": "Khoanh quốc gia Chile.",
                    "motion_rule": "count_up, border_trace, hold",
                },
                {
                    "id": "SHOT_04",
                    "voice": "Nga đánh chìm hơn hai trăm tàu vũ trụ.",
                    "visual": "Không khoanh quốc gia Việt Nam; khoanh quốc gia Russia.",
                    "motion_rule": "count_up, data_callout, hold",
                },
                {
                    "id": "SHOT_07",
                    "voice": "Nơi cô độc nhất Trái Đất.",
                    "visual": "Thu toàn cảnh Nam Thái Bình Dương nối New Zealand và Chile.",
                    "motion_rule": "kinetic_headline, hold",
                },
            ]
            def _hermetic_flag_png(svg_path: Path) -> Path:
                png_path = svg_path.with_suffix(".png")
                Image.new("RGB", (64, 48), (40, 90, 160)).save(png_path, format="PNG")
                return png_path

            with mock.patch("engine.script_country_flags._rasterize", side_effect=_hermetic_flag_png):
                updated = script_country_flags.apply_script_country_flags(ep, layer, shots)
            resolved = {c["iso_a3"]: c["reveal_shot"] for c in updated["countries"]}
            self.assertEqual(resolved.get("RUS"), "SHOT_04")
            self.assertNotIn("VNM", resolved)

            # 3) Pacific framing for SHOT_07 ("New Zealand và Chile") stays in Pacific (~170..300),
            # never averaging across zero meridian into Africa (0..60E).
            framing = hybrid_map_assets._country_framing(ep, updated, "SHOT_07", shot=shots[3])
            self.assertIsNotNone(framing)
            assert framing is not None
            cx = (framing["lon_min"] + framing["lon_max"]) / 2.0
            self.assertTrue(cx >= 165.0 or cx <= -95.0, f"expected Pacific center, got lon={cx}")
            self.assertLess(framing["lat_max"], 0.0)

    def test_load_warehouse_catalog_blocks_relative_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wh = root / "library" / "media_warehouse"
            wh.mkdir(parents=True, exist_ok=True)
            secret = root / "secret_escape.png"
            Image.new("RGB", (128, 128), (120, 40, 40)).save(secret, format="PNG")
            safe_img = wh / "files" / "meme" / "ok.png"
            safe_img.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (128, 128), (40, 120, 40)).save(safe_img, format="PNG")
            (wh / "catalog.json").write_text(
                json.dumps({
                    "items": [
                        {
                            "id": "meme_escape_01",
                            "title": "Escape",
                            "media_type": "meme",
                            "category": "reaction",
                            "tags": ["reaction"],
                            "relative_path": "../../secret_escape.png",
                            "rights_status": "ORIGINAL",
                            "license_name": "VEBAY Original",
                        },
                        {
                            "id": "meme_abs_02",
                            "title": "Abs",
                            "media_type": "meme",
                            "category": "reaction",
                            "tags": ["reaction"],
                            "relative_path": str(secret),
                            "rights_status": "ORIGINAL",
                            "license_name": "VEBAY Original",
                        },
                        {
                            "id": "meme_safe_03",
                            "title": "Surprise Burst Safe",
                            "media_type": "meme",
                            "category": "reaction",
                            "tags": ["reaction"],
                            "relative_path": "files/meme/ok.png",
                            "rights_status": "ORIGINAL",
                            "license_name": "VEBAY Original",
                        },
                    ]
                }),
                encoding="utf-8",
            )
            loaded = visual_asset_matcher.load_warehouse_catalog(root)
            loaded_ids = {item["id"] for item in loaded}
            self.assertEqual(loaded_ids, {"meme_safe_03"})

    def test_load_warehouse_catalog_rejects_self_asserted_meme_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wh = root / "library" / "media_warehouse"
            safe_img = wh / "files" / "meme" / "ok.png"
            safe_img.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (128, 128), (40, 80, 160)).save(safe_img, format="PNG")
            (wh / "catalog.json").write_text(
                json.dumps({
                    "items": [
                        {
                            "id": "meme_asserted_01",
                            "title": "Self Asserted",
                            "media_type": "meme",
                            "category": "reaction",
                            "relative_path": "files/meme/ok.png",
                            "rights_status": "CLEARED",
                            "license_name": "User-authorized source crawl/use (asserted 2026-12-01)",
                        },
                        {
                            "id": "meme_cleared_blank_02",
                            "title": "Cleared Blank",
                            "media_type": "meme",
                            "category": "reaction",
                            "relative_path": "files/meme/ok.png",
                            "rights_status": "CLEARED",
                            "license_name": "",
                        },
                        {
                            "id": "meme_orig_blank_05",
                            "title": "Original Blank",
                            "media_type": "meme",
                            "category": "reaction",
                            "relative_path": "files/meme/ok.png",
                            "rights_status": "ORIGINAL",
                            "license_name": "",
                        },
                        {
                            "id": "meme_user_owned_blank_06",
                            "title": "User Owned Blank",
                            "media_type": "meme",
                            "category": "reaction",
                            "relative_path": "files/meme/ok.png",
                            "rights_status": "USER_OWNED",
                            "license_name": "",
                        },
                        {
                            "id": "meme_user_owned_lit_07",
                            "title": "User Owned Literal",
                            "media_type": "meme",
                            "category": "reaction",
                            "relative_path": "files/meme/ok.png",
                            "rights_status": "USER_OWNED",
                            "license_name": "User Owned",
                        },
                        {
                            "id": "meme_orig_03",
                            "title": "Original Graphic",
                            "media_type": "meme",
                            "category": "reaction",
                            "relative_path": "files/meme/ok.png",
                            "rights_status": "ORIGINAL",
                            "license_name": "VEBAY Original",
                        },
                        {
                            "id": "meme_cc0_04",
                            "title": "CC0 Reaction",
                            "media_type": "meme",
                            "category": "reaction",
                            "relative_path": "files/meme/ok.png",
                            "rights_status": "CLEARED",
                            "license_name": "CC0 1.0",
                        },
                    ]
                }),
                encoding="utf-8",
            )
            loaded = visual_asset_matcher.load_warehouse_catalog(root)
            self.assertEqual({item["id"] for item in loaded}, {"meme_orig_03", "meme_cc0_04"})

    def test_materialize_episode_sfx_rejects_cue_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            for bad_cue in ("../../evil", "../escape", "sub/nested", "sub\\nested", "/abs"):
                with self.assertRaises(ValueError, msg=f"must reject cue {bad_cue!r}"):
                    sfx_engine.materialize_episode_sfx(ep, [bad_cue], root=ROOT)

    def test_extract_photo_query_avoids_spanish_sea_and_filters_political_events(self):
        map_layer = {
            "countries": [{"name": "Chile", "display_name": "Chile", "reveal_shot": "SHOT_02"}]
        }
        q, _, variants = visual_asset_matcher._extract_photo_query(
            {
                "id": "SHOT_02",
                "visual": "Khoanh vùng đường bờ biển Chile và đo khoảng cách ra đại dương.",
                "voice": "Cách bờ biển Chile 2.688 km giữa Thái Bình Dương.",
            },
            map_layer,
        )
        all_q = [q, *variants]
        self.assertFalse(any(item.lower().strip() == "chile sea" for item in all_q))
        self.assertTrue(any("coastline" in item.lower() or "ocean" in item.lower() for item in all_q))

        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            ref_dir = ep / "assets" / "reference_photos"
            ref_dir.mkdir(parents=True, exist_ok=True)
            bad_img = ref_dir / "ref_event.jpg"
            Image.new("RGB", (1024, 680), (60, 80, 90)).save(bad_img, format="JPEG")
            (ref_dir / "manifest.json").write_text(
                json.dumps({
                    "items": [{
                        "shot_id": "SHOT_02",
                        "file": "ref_event.jpg",
                        "title": "Jefa de Estado en lanzamiento de Chile Cuida 2016",
                        "query": "Chile sea",
                        "license": "by",
                        "source_url": "https://example.test/chile_cuida.jpg",
                    }]
                }),
                encoding="utf-8",
            )
            self.assertIsNone(
                visual_asset_matcher.select_reference_photo(
                    ep,
                    {"id": "SHOT_02", "voice": "Cách bờ biển Chile 2.688 km"},
                    map_layer=map_layer,
                    allow_network=False,
                )
            )
            # An asset explicitly staged for SHOT_06 ("NĂM 2030") must never be stolen by SHOT_02 ("Nam Mỹ").
            iss_img = ref_dir / "iss_shot6.jpg"
            Image.new("RGB", (1024, 680), (20, 40, 80)).save(iss_img, format="JPEG")
            (ref_dir / "manifest.json").write_text(
                json.dumps({
                    "items": [{
                        "shot_id": "SHOT_06",
                        "file": "iss_shot6.jpg",
                        "caption": "ISS 420 TẤN NĂM 2030",
                        "license": "Public domain",
                        "source_url": "https://example.test/iss.jpg",
                    }]
                }),
                encoding="utf-8",
            )
            self.assertIsNone(
                visual_asset_matcher.select_reference_photo(
                    ep,
                    {"id": "SHOT_02", "visual": "Bờ tây Nam Mỹ Chile", "voice": "Cách bờ 2.688 km"},
                    map_layer=map_layer,
                    allow_network=False,
                )
            )
            (ref_dir / "manifest.json").unlink()
            bad_net = ref_dir / "net_event.jpg"
            Image.new("RGB", (1024, 680), (60, 80, 90)).save(bad_net, format="JPEG")
            with mock.patch(
                "ai_clip_studio.reference_crawl.fetch_reference",
                return_value={
                    "file": "net_event.jpg",
                    "title": "Jefa de Estado en lanzamiento de Chile Cuida 2016",
                    "query": "Chile sea",
                    "license": "by",
                    "image_url": "https://example.test/chile_cuida.jpg",
                },
            ):
                self.assertIsNone(
                    visual_asset_matcher.select_reference_photo(
                        ep,
                        {"id": "SHOT_02", "voice": "Cách bờ biển Chile 2.688 km"},
                        map_layer=map_layer,
                        allow_network=True,
                    )
                )

    def test_extract_photo_query_commercial_shipping_rejects_fighter_jets(self) -> None:
        map_layer = {"countries": [{"name": "Oman", "reveal_shot": "SHOT_04"}]}
        q, _, variants = visual_asset_matcher._extract_photo_query(
            {
                "id": "SHOT_04",
                "visual": "Khoanh quốc gia Oman. Tàu hàng vận tải biển hướng vào Biển Đỏ.",
                "voice": "Mỗi năm có 20.000 tàu hàng chở dầu và container lao thẳng vào nút thắt này.",
            },
            map_layer,
        )
        all_q = [q, *variants]
        self.assertTrue(
            any("oil tanker" in item.lower() or "container ship" in item.lower() for item in all_q),
            msg=f"Expected oil tanker/container ship query, got {all_q}",
        )
        self.assertTrue(
            visual_asset_matcher._photo_title_is_off_topic(
                "F-A-18 Super Hornets swarm over the Red Sea",
                visual_asset_matcher._fold("Mỗi năm có 20.000 tàu hàng chở dầu và container"),
            )
        )
        self.assertTrue(
            visual_asset_matcher._photo_title_is_off_topic(
                "Mike Pompeo talks about Gulf of Oman tanker attacks",
                visual_asset_matcher._fold("Mỗi năm có 20.000 tàu hàng chở dầu và container từ vùng Vịnh Oman"),
            )
        )
        self.assertFalse(
            visual_asset_matcher._photo_title_is_off_topic(
                "F-A-18 Super Hornets swarm over the Red Sea",
                visual_asset_matcher._fold("Không quân triển khai tiêm kích bảo vệ căn cứ quân sự"),
            )
        )
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            ref_dir = ep / "assets" / "reference_photos"
            ref_dir.mkdir(parents=True, exist_ok=True)
            bad_p = ref_dir / "pompeo.jpg"
            good_p = ref_dir / "container.jpg"
            Image.new("RGB", (1024, 680), (40, 40, 40)).save(bad_p, format="JPEG")
            Image.new("RGB", (1024, 680), (20, 60, 120)).save(good_p, format="JPEG")

            def _fake_fetch(cand_q, cache_dir, *_args, **_kwargs):
                manifest_p = Path(cache_dir) / "manifest.json"
                if "oman" in cand_q.lower():
                    manifest_p.write_text(
                        json.dumps({"badkey": {"file": "pompeo.jpg", "title": "Pompeo"}}),
                        encoding="utf-8",
                    )
                    return {
                        "file": "pompeo.jpg",
                        "title": "File:Mike Pompeo talks about Gulf of Oman tanker attacks.jpg",
                        "query": cand_q,
                        "license": "Public domain",
                        "author": "Cindy Saine",
                        "image_url": "https://example.test/pompeo.jpg",
                    }
                return {
                    "file": "container.jpg",
                    "title": "File:Container ship traversing Red Sea.jpg",
                    "query": cand_q,
                    "license": "CC BY-SA 4.0",
                    "author": "Maritime Contributor",
                    "image_url": "https://example.test/container.jpg",
                }

            with mock.patch("ai_clip_studio.reference_crawl.fetch_reference", side_effect=_fake_fetch):
                picked = visual_asset_matcher.select_reference_photo(
                    ep,
                    {
                        "id": "SHOT_04",
                        "visual": "Khoanh quốc gia Oman. Tàu hàng vận tải biển hướng vào Biển Đỏ.",
                        "voice": "Mỗi năm có 20.000 tàu hàng chở dầu và container lao thẳng vào nút thắt này.",
                        "popup": "20.000 TÀU MỖI NĂM",
                    },
                    map_layer=map_layer,
                    allow_network=True,
                )
            self.assertIsNotNone(picked)
            self.assertEqual(picked["path"], "assets/reference_photos/container.jpg")
            self.assertFalse(bad_p.exists())
            manifest_data = json.loads((ref_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertNotIn("badkey", manifest_data)

    def test_select_reference_photo_cleans_undersized_duplicate_and_classifies_role(self) -> None:
        map_layer = {"countries": [{"name": "Yemen", "reveal_shot": "SHOT_02"}, {"name": "Oman", "reveal_shot": "SHOT_04"}]}
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            ref_dir = ep / "assets" / "reference_photos"
            ref_dir.mkdir(parents=True, exist_ok=True)
            # 1) Undersized image must be unlinked and pruned from manifest.json.
            tiny_p = ref_dir / "tiny.jpg"
            Image.new("RGB", (640, 480), (40, 60, 80)).save(tiny_p, format="JPEG")
            manifest_p = ref_dir / "manifest.json"
            manifest_p.write_text(
                json.dumps({"tinykey": {"file": "tiny.jpg", "title": "Port of Aden, Yemen"}}),
                encoding="utf-8",
            )
            with mock.patch(
                "ai_clip_studio.reference_crawl.fetch_reference",
                return_value={
                    "file": "tiny.jpg",
                    "title": "File:Port of Aden, Yemen.jpg",
                    "query": "Aden port Yemen",
                    "license": "Public domain",
                    "image_url": "https://example.test/tiny.jpg",
                },
            ):
                res_tiny = visual_asset_matcher.select_reference_photo(
                    ep,
                    {"id": "SHOT_02", "visual": "Port of Aden", "voice": "Cảng biển Aden tại Yemen."},
                    map_layer=map_layer,
                    allow_network=True,
                )
            self.assertIsNone(res_tiny)
            self.assertFalse(tiny_p.exists())
            self.assertNotIn("tinykey", json.loads(manifest_p.read_text(encoding="utf-8")))

            # 2) Pre-claimed photo from SHOT_02 stays safe on used_urls collision,
            # while newly downloaded duplicate file is unlinked and pruned.
            kept_p = ref_dir / "kept_aden.jpg"
            dup_p = ref_dir / "dup_new.jpg"
            Image.new("RGB", (1024, 680), (15, 70, 110)).save(kept_p, format="JPEG")
            Image.new("RGB", (1024, 680), (25, 70, 110)).save(dup_p, format="JPEG")
            manifest_p.write_text(
                json.dumps({
                    "schema": "vebay.episode-assets.v1",
                    "items": {
                        "kept_aden.jpg": {
                            "file": "kept_aden.jpg",
                            "shot_id": "SHOT_02",
                            "title": "File:ISS-47 Port of Aden, Yemen.jpg",
                            "license": "Public domain",
                            "source_url": "https://example.test/used.jpg",
                        }
                    },
                    "dupkey": {"file": "dup_new.jpg", "title": "File:Another Aden view.jpg"},
                }),
                encoding="utf-8",
            )
            with mock.patch(
                "ai_clip_studio.reference_crawl.fetch_reference",
                return_value={
                    "file": "dup_new.jpg",
                    "title": "File:Another Aden view.jpg",
                    "query": "Aden coast",
                    "license": "CC BY 4.0",
                    "image_url": "https://example.test/used.jpg",
                },
            ):
                res_dup = visual_asset_matcher.select_reference_photo(
                    ep,
                    {"id": "SHOT_04", "visual": "Bờ biển Oman", "voice": "Tàu chở dầu đi qua vùng vịnh Oman."},
                    map_layer=map_layer,
                    used_urls={"https://example.test/used.jpg"},
                    allow_network=True,
                )
            self.assertIsNone(res_dup)
            self.assertFalse(dup_p.exists())
            self.assertTrue(kept_p.exists())
            mdata = json.loads(manifest_p.read_text(encoding="utf-8"))
            self.assertNotIn("dupkey", mdata)
            self.assertIn("kept_aden.jpg", mdata["items"])

            # 3) Exact local evidence vs illustrative image classification.
            res_exact = visual_asset_matcher.select_reference_photo(
                ep,
                {"id": "SHOT_02", "visual": "Khoanh quốc gia Yemen, vịnh Aden.", "voice": "Cảng biển Aden."},
                map_layer=map_layer,
                allow_network=False,
            )
            self.assertIsNotNone(res_exact)
            self.assertEqual(res_exact["asset_role"], "exact_location_evidence")
            self.assertFalse(res_exact["needs_illustrative_label"])

            tanker_p = ref_dir / "cochin_tanker.jpg"
            Image.new("RGB", (1024, 680), (40, 90, 130)).save(tanker_p, format="JPEG")
            manifest_p.write_text(
                json.dumps({
                    "schema": "vebay.episode-assets.v1",
                    "items": {
                        "cochin_tanker.jpg": {
                            "file": "cochin_tanker.jpg",
                            "shot_id": "SHOT_04",
                            "caption": "20.000 TÀU MỖI NĂM",
                            "title": "File:An oil tanker, Cochin Oil Terminal.jpg",
                            "license": "CC BY-SA 4.0",
                            "source_url": "https://example.test/cochin.jpg",
                        }
                    },
                }),
                encoding="utf-8",
            )
            res_illu = visual_asset_matcher.select_reference_photo(
                ep,
                {"id": "SHOT_04", "visual": "Khoanh quốc gia Oman.", "voice": "Mỗi năm 20.000 tàu hàng qua Bab el-Mandeb."},
                map_layer=map_layer,
                allow_network=False,
            )
            self.assertIsNotNone(res_illu)
            self.assertEqual(res_illu["asset_role"], "illustrative_image")
            self.assertTrue(res_illu["needs_illustrative_label"])


if __name__ == "__main__":
    unittest.main()
