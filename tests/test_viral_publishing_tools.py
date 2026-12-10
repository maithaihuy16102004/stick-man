"""Unit tests for automated viral thumbnail, pack builder, and YouTube Data API v3 publisher."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from PIL import Image

from tools.publish_all import (
    compute_sha256,
    is_already_published,
    load_history,
    record_publication,
    run_episode_pipeline,
    stage_tiktok_bundle,
)
from tools.thumbnail_generator import YOUTUBE_MAX_THUMBNAIL_BYTES, generate_thumbnail
from tools.viral_pack_builder import (
    derive_viral_pack_from_episode,
    normalize_youtube_tags,
    pick_clean_bg_time,
    sanitize_youtube_description,
    sanitize_youtube_title,
)
from tools.youtube_publisher import publish_video, update_existing_video


class ViralPackAndThumbnailTests(unittest.TestCase):
    def test_sanitize_description_strips_angles_emdash_and_caps_hashtags(self) -> None:
        raw = (
            "\ufeffĐộ cao > 4.500m và < 3.000m — bay thẳng rất nguy hiểm.\n\n"
            "#Shorts #dialy #hangkhong #vietnam #taytang #extra1 #extra2"
        )
        cleaned = sanitize_youtube_description(raw)
        self.assertFalse(cleaned.startswith("\ufeff"))
        self.assertNotIn("<", cleaned)
        self.assertNotIn(">", cleaned)
        self.assertNotIn("—", cleaned)
        tags_in_text = [tok for tok in cleaned.split() if tok.startswith("#")]
        self.assertEqual(tags_in_text, ["#Shorts", "#dialy", "#hangkhong", "#vietnam", "#taytang"])

    def test_normalize_tags_enforces_500_char_limit_at_whole_tags(self) -> None:
        tags = [f"từ khóa địa lý số {i:02d}" for i in range(40)]
        normalized = normalize_youtube_tags(tags)
        self.assertTrue(normalized)
        # Recompute YouTube combined char cost
        total = sum(len(t) + (2 if " " in t else 0) for t in normalized) + max(0, len(normalized) - 1)
        self.assertLessEqual(total, 500)
        self.assertEqual(len(normalized), len({t.casefold() for t in normalized}))

    def test_sanitize_title_respects_100_char_limit(self) -> None:
        long_title = "TẠI SAO MÁY BAY NÉ TÂY TẠNG " * 8
        clipped = sanitize_youtube_title(long_title)
        self.assertLessEqual(len(clipped), 100)

        with_tags = sanitize_youtube_title(
            "TẠI SAO MÁY BAY NÉ TÂY TẠNG, DỒN QUA VIỆT NAM?! ✈️",
            title_hashtags=["#shorts", "dialy", "khampha"],
        )
        self.assertEqual(
            with_tags,
            "TẠI SAO MÁY BAY NÉ TÂY TẠNG, DỒN QUA VIỆT NAM?! ✈️ #shorts #dialy #khampha",
        )
        self.assertLessEqual(len(with_tags), 100)

        # When 3 tags are reserved in the title, description keeps at most 2 more (total 5)
        desc = sanitize_youtube_description(
            "Nội dung hay.\n\n#vietnam #taytang #extra1 #extra2",
            reserved_hashtags=3,
        )
        self.assertEqual([t for t in desc.split() if t.startswith("#")], ["#vietnam", "#taytang"])

    def test_generate_thumbnail_9x16_and_16x9_under_2mib(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bg = root / "bg.png"
            Image.new("RGB", (1080, 1920), (15, 65, 130)).save(bg)

            out_916 = root / "cover_9x16.png"
            saved_916 = generate_thumbnail(
                bg,
                out_916,
                aspect="9:16",
                eyebrow="VÙNG CẤM BAY 4.500 MÉT",
                headline_top="TẠI SAO MÁY BAY",
                headline_accent="NÉ TÂY TẠNG?!",
                bottom_badge="DỒN QUA BẦU TRỜI VIỆT NAM",
                subline="20 PHÚT DƯỠNG KHÍ · FIR HÀ NỘI & TP.HCM",
                markers=[
                    {"kind": "prohibition_plane", "nx": 0.12, "ny": 0.31, "label": "TÂY TẠNG >4.500M"},
                    {"kind": "jet", "nx": 0.23, "ny": 0.57, "angle_deg": 15.0, "scale": 1.3},
                ],
            )
            self.assertTrue(saved_916.exists())
            self.assertLessEqual(saved_916.stat().st_size, YOUTUBE_MAX_THUMBNAIL_BYTES)
            with Image.open(saved_916) as im:
                self.assertEqual(im.size, (1080, 1920))

            out_169 = root / "cover_16x9.png"
            saved_169 = generate_thumbnail(
                bg,
                out_169,
                aspect="16:9",
                eyebrow="VÙNG CẤM BAY 4.500M",
                headline_top="TẠI SAO MÁY BAY NÉ TÂY TẠNG?!",
                bottom_badge="DỒN QUA BẦU TRỜI VIỆT NAM",
            )
            self.assertTrue(saved_169.exists())
            self.assertLessEqual(saved_169.stat().st_size, YOUTUBE_MAX_THUMBNAIL_BYTES)
            with Image.open(saved_169) as im:
                self.assertEqual(im.size, (1280, 720))


class MockYouTubePublisherTests(unittest.TestCase):
    def _build_mock_youtube(self, call_log: list[str]) -> MagicMock:
        yt = MagicMock()

        def insert_video(part, body, media_body):
            call_log.append("videos.insert")
            req = MagicMock()
            req.next_chunk.side_effect = [(None, {"id": "VID_12345"})]
            return req

        def list_videos(part, id):
            call_log.append(f"videos.list:{part}")
            cmd = MagicMock()
            if "processingDetails" in part and call_log.count(f"videos.list:{part}") == 1:
                cmd.execute.return_value = {
                    "items": [{
                        "id": id,
                        "snippet": {"title": "Old", "description": "", "tags": [], "categoryId": "27"},
                        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False},
                        "processingDetails": {"processingStatus": "processing"},
                    }]
                }
            else:
                cmd.execute.return_value = {
                    "items": [{
                        "id": id,
                        "snippet": {"title": "Old", "description": "", "tags": [], "categoryId": "27"},
                        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False},
                        "processingDetails": {"processingStatus": "succeeded"},
                    }]
                }
            return cmd

        def update_video(part, body):
            call_log.append("videos.update")
            cmd = MagicMock()
            cmd.execute.return_value = {"id": body["id"]}
            return cmd

        def set_thumb(videoId, media_body):
            call_log.append("thumbnails.set")
            cmd = MagicMock()
            cmd.execute.return_value = {"items": [{}]}
            return cmd

        def list_playlists(**kwargs):
            call_log.append("playlists.list")
            cmd = MagicMock()
            cmd.execute.return_value = {"items": [{"id": "PL_99", "snippet": {"title": "Vẽ Bậy 3D"}}]}
            return cmd

        def list_pl_items(**kwargs):
            call_log.append("playlistItems.list")
            cmd = MagicMock()
            cmd.execute.return_value = {"items": []}
            return cmd

        def insert_pl_item(**kwargs):
            call_log.append("playlistItems.insert")
            cmd = MagicMock()
            cmd.execute.return_value = {"id": "PLI_1"}
            return cmd

        def insert_comment(**kwargs):
            call_log.append("commentThreads.insert")
            cmd = MagicMock()
            cmd.execute.return_value = {"id": "CMT_1"}
            return cmd

        yt.videos.return_value.insert.side_effect = insert_video
        yt.videos.return_value.list.side_effect = list_videos
        yt.videos.return_value.update.side_effect = update_video
        yt.thumbnails.return_value.set.side_effect = set_thumb
        yt.playlists.return_value.list.side_effect = list_playlists
        yt.playlistItems.return_value.list.side_effect = list_pl_items
        yt.playlistItems.return_value.insert.side_effect = insert_pl_item
        yt.commentThreads.return_value.insert.side_effect = insert_comment
        return yt

    def test_publish_waits_for_processing_before_thumbnail_and_comment(self) -> None:
        calls: list[str] = []
        yt = self._build_mock_youtube(calls)
        media_cls = MagicMock(return_value="MEDIA")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mp4 = root / "test.mp4"
            mp4.write_bytes(b"0" * 1024)
            thumb = root / "thumb.png"
            Image.new("RGB", (1080, 1920), (10, 20, 30)).save(thumb)

            res = publish_video(
                yt,
                media_cls,
                video_path=mp4,
                title="Test Title",
                description="Test desc #Shorts",
                tags=["dialy", "vietnam"],
                thumbnail_path=thumb,
                playlist="Vẽ Bậy 3D",
                comment_text="Hỏi đáp?",
                privacy_status="public",
                poll_interval_s=0.0,
                sleep_fn=lambda _: None,
            )

        self.assertEqual(res["video_id"], "VID_12345")
        self.assertTrue(res["thumbnail_applied"])
        self.assertEqual(res["playlist_id"], "PL_99")
        self.assertEqual(res["comment_id"], "CMT_1")
        self.assertLess(calls.index("videos.insert"), calls.index("thumbnails.set"))
        self.assertEqual(calls.count("videos.list:processingDetails,status"), 2)
        self.assertLess(calls.index("thumbnails.set"), calls.index("commentThreads.insert"))

    def test_update_existing_draft_applies_thumbnail_and_publishes(self) -> None:
        calls: list[str] = []
        yt = self._build_mock_youtube(calls)
        media_cls = MagicMock(return_value="MEDIA")

        with tempfile.TemporaryDirectory() as td:
            thumb = Path(td) / "thumb.png"
            Image.new("RGB", (1080, 1920), (10, 20, 30)).save(thumb)
            res = update_existing_video(
                yt,
                media_cls,
                video_id="Lhm737IdZRk",
                title="TẠI SAO MÁY BAY NÉ TÂY TẠNG?!",
                description="Mô tả hay #Shorts #dialy",
                tags=["tay tang", "viet nam"],
                thumbnail_path=thumb,
                playlist="Vẽ Bậy 3D",
                comment_text="Bình luận ghim",
                privacy_status="public",
                poll_interval_s=0.0,
                sleep_fn=lambda _: None,
            )

        self.assertEqual(res["video_id"], "Lhm737IdZRk")
        self.assertEqual(res["privacy_status"], "public")
        self.assertTrue(res["thumbnail_applied"])
        self.assertIn("videos.update", calls)
        self.assertIn("thumbnails.set", calls)


class AutoDeriveAndOrchestratorTests(unittest.TestCase):
    def test_pick_clean_bg_time_and_derive_pack_from_episode_dir(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as td:
            ep = Path(td) / "EP_TEST_DEMO"
            (ep / "renders").mkdir(parents=True)
            mp4 = ep / "renders" / "EP_TEST_Master_1080p60.mp4"
            mp4.write_bytes(b"FAKE_MP4" * 256)
            bg = ep / "renders" / "bg_stub.png"
            Image.new("RGB", (1080, 1920), (20, 80, 140)).save(bg)

            timeline = {
                "fps": 60,
                "shots": [
                    {"id": "SHOT_01", "start_frame": 0, "end_frame": 360, "voice": "Tại sao eo biển này hẹp hai phẩy tám kilômét?", "popup": "VAN TIM HÀNG HẢI"},
                    {"id": "SHOT_02", "start_frame": 360, "end_frame": 720, "voice": "Mỗi ngày hàng trăm tàu dầu đi qua.", "popup": "23 TRIỆU THÙNG/NGÀY"},
                    {"id": "SHOT_03", "start_frame": 720, "end_frame": 1200, "voice": "Cửa ngõ nối Ấn Độ Dương và Biển Đông.", "popup": "NÚT THẮT MALACCA"},
                ],
            }
            (ep / "episode_timeline.json").write_text(json.dumps(timeline, ensure_ascii=False), encoding="utf-8")
            (ep / "map_data.json").write_text(
                json.dumps({"layers": {"countries": [{"display_name": "Việt Nam"}, {"display_name": "Singapore"}]}}, ensure_ascii=False),
                encoding="utf-8",
            )

            self.assertAlmostEqual(pick_clean_bg_time(ep), 13.6, places=1)

            with patch("tools.viral_pack_builder.probe_media", return_value={"width": 1080, "height": 1920, "duration_s": 20.0, "size_bytes": 2048, "r_frame_rate": "60/1", "audio_bps": 192000}), \
                 patch("tools.viral_pack_builder.extract_video_frame", return_value=bg):
                pack = derive_viral_pack_from_episode(ep, prepare_tiktok_mp4=False)

            self.assertTrue((ep / "publish_pack.json").exists())
            self.assertIn("#shorts", pack["youtube"]["title"])
            self.assertLessEqual(len(pack["youtube"]["title"]), 100)
            total_hashtags = (
                sum(1 for t in pack["youtube"]["title"].split() if t.startswith("#"))
                + sum(1 for t in pack["youtube"]["description"].split() if t.startswith("#"))
            )
            self.assertLessEqual(total_hashtags, 5)
            self.assertEqual(len(pack["tiktok"]["hashtags"]), 5)

    def test_deduplication_ledger_and_dry_run_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ep = root / "EP_001"
            (ep / "renders").mkdir(parents=True)
            mp4 = ep / "renders" / "video.mp4"
            mp4.write_bytes(b"ABC123" * 200)
            thumb = ep / "renders" / "cover.png"
            Image.new("RGB", (1080, 1920), (10, 30, 50)).save(thumb)
            pack = {
                "episode_dir": str(ep),
                "aspect": "9:16",
                "master_mp4": str(mp4),
                "tiktok_mp4": str(mp4),
                "thumbnail": str(thumb),
                "youtube": {
                    "title": "Test #shorts",
                    "description": "Mô tả #dialy",
                    "tags": ["dialy"],
                },
                "tiktok": {"caption_body": "Hook", "hashtags": ["LearnOnTikTok", "dialy"]},
            }
            (ep / "publish_pack.json").write_text(json.dumps(pack, ensure_ascii=False), encoding="utf-8")

            hist_path = root / "published_history.json"
            stage_dir = root / "uploads"
            rep1 = run_episode_pipeline(
                ep, history_path=hist_path, tiktok_stage_dir=stage_dir, dry_run=True
            )
            self.assertEqual(rep1["youtube"]["status"], "dry_run_ready")
            self.assertTrue((stage_dir / "video.mp4").exists())
            self.assertTrue((stage_dir / "cover.png").exists())

            sha = compute_sha256(mp4)
            record_publication(
                hist_path,
                episode_id="EP_001",
                mp4_sha256=sha,
                youtube={"shorts_url": "https://youtube.com/shorts/XYZ"},
            )
            loaded = load_history(hist_path)
            self.assertIsNotNone(is_already_published(loaded, "EP_OTHER", sha, "youtube"))
            rep2 = run_episode_pipeline(ep, history_path=hist_path, dry_run=True)
            self.assertEqual(rep2["youtube"]["status"], "skipped_duplicate")

            # Reject oversized TikTok MP4 > 50 MiB
            big_mp4 = ep / "renders" / "big.mp4"
            with big_mp4.open("wb") as fh:
                fh.seek(51 * 1024 * 1024)
                fh.write(b"\0")
            pack["tiktok_mp4"] = str(big_mp4)
            with self.assertRaises(ValueError):
                stage_tiktok_bundle(pack, stage_dir)


if __name__ == "__main__":
    unittest.main()
