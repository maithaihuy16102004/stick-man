import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.disk_guard import cleanup_all_episodes, cleanup_system_temp

ROOT = Path(__file__).resolve().parents[1]


class DiskGuardTests(unittest.TestCase):
    def test_cleanup_preserves_flagship_mp4_and_accumulates_bytes_accurately(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp) / "episodes"
            ep_active = root / "EP_ACTIVE"
            ep_other = root / "EP_OTHER"
            for ep in (ep_active, ep_other):
                (ep / "renders" / "frames").mkdir(parents=True, exist_ok=True)
                (ep / "renders" / "cinematic_earth_frames").mkdir(parents=True, exist_ok=True)
                (ep / "renders" / "frames" / "f1.png").write_bytes(b"a" * 300_000)
                (ep / "renders" / "cinematic_earth_frames" / "e1.png").write_bytes(b"b" * 300_000)

            kept_flagship = ep_active / "renders" / "prototype_2shots_vebay_master.mp4"
            kept_custom = ep_active / "renders" / "full_cut_vebay_master.mp4"
            stale_tmp = ep_active / "renders" / "draft.tmp.mp4"
            stale_old = ep_active / "renders" / "old_draft.mp4"
            for f in (kept_flagship, kept_custom, stale_tmp, stale_old):
                f.write_bytes(b"v" * 200_000)

            summary = cleanup_all_episodes(
                root,
                active_episode="EP_ACTIVE",
                keep_active_earth_cache=True,
            )
            self.assertTrue(kept_flagship.is_file())
            self.assertTrue(kept_custom.is_file())
            self.assertTrue((ep_active / "renders" / "cinematic_earth_frames" / "e1.png").is_file())
            self.assertFalse(stale_tmp.exists())
            self.assertFalse(stale_old.exists())
            self.assertFalse((ep_active / "renders" / "frames").exists())
            self.assertFalse((ep_other / "renders" / "cinematic_earth_frames").exists())
            # Exact sum of deleted bytes across tiny files rounds cleanly without premature zeroing
            expected_bytes = (300_000 + 200_000 + 200_000) + (300_000 + 300_000)
            self.assertEqual(summary["freed_gb"], round(expected_bytes / 1e9, 3))

    def test_cleanup_does_not_report_failed_rmtree_as_removed(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp) / "episodes"
            ep = root / "EP_LOCKED"
            locked_dir = ep / "renders" / "temp_renders"
            locked_dir.mkdir(parents=True, exist_ok=True)
            (locked_dir / "locked.png").write_bytes(b"x" * 1024)

            with patch("tools.disk_guard.shutil.rmtree") as mock_rm:
                mock_rm.return_value = None  # simulates ignore_errors leaving directory intact
                summary = cleanup_all_episodes(root)
            self.assertTrue(locked_dir.exists())
            self.assertEqual(summary["cleaned_episodes"], 0)
            self.assertEqual(summary["details"], [])
            self.assertEqual(summary["freed_gb"], 0.0)

    def test_cleanup_skips_symlinks_and_junctions_safely(self):
        import os
        import subprocess

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            outside = Path(tmp) / "outside_important"
            outside.mkdir(parents=True, exist_ok=True)
            victim = outside / "keep_me.png"
            victim.write_bytes(b"z" * 4096)

            episodes = Path(tmp) / "episodes"
            ep_active = episodes / "EP_ACTIVE"
            (ep_active / "renders").mkdir(parents=True, exist_ok=True)
            (ep_active / "renders" / "temp_renders").mkdir(parents=True, exist_ok=True)
            (ep_active / "renders" / "temp_renders" / "safe_tmp.png").write_bytes(b"q" * 100)

            frames_link = ep_active / "renders" / "frames"
            ep_link = episodes / "EP_JUNCTION"
            try:
                if os.name == "nt":
                    subprocess.run(["cmd", "/c", "mklink", "/J", str(frames_link), str(outside)], check=True, stdout=subprocess.DEVNULL)
                    subprocess.run(["cmd", "/c", "mklink", "/J", str(ep_link), str(outside)], check=True, stdout=subprocess.DEVNULL)
                else:
                    frames_link.symlink_to(outside, target_is_directory=True)
                    ep_link.symlink_to(outside, target_is_directory=True)

                summary = cleanup_all_episodes(episodes)
                self.assertTrue(victim.is_file())
                self.assertTrue(frames_link.exists() or frames_link.is_symlink())
                self.assertEqual(summary["freed_gb"], round(100 / 1e9, 3))
            finally:
                for p in (frames_link, ep_link):
                    if p.exists() or p.is_symlink():
                        if os.name == "nt" and not p.is_symlink():
                            p.rmdir()
                        else:
                            p.unlink()

    def test_extended_frame_patterns_purge_drafts_and_system_temp(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            episodes = Path(tmp) / "episodes"
            ep_old = episodes / "EP_058_NEW_PROJECT_261130_201220"
            ep_keep = episodes / "EP_058_NEW_PROJECTEP_E2E_VN_FULLSTACK_261204_202817"
            for ep in (ep_old, ep_keep):
                (ep / "renders" / "benchmark_frames_vebay_master").mkdir(parents=True, exist_ok=True)
                (ep / "renders" / "qa_frames_B").mkdir(parents=True, exist_ok=True)
                (ep / "renders" / "route_motion_60fps_frames").mkdir(parents=True, exist_ok=True)
                (ep / "reports" / "benchmarks" / "vebay_master" / "frames_tmp").mkdir(parents=True, exist_ok=True)
                (ep / "renders" / "benchmark_frames_vebay_master" / "b1.png").write_bytes(b"a" * 5000)
                (ep / "renders" / "qa_frames_B" / "q1.png").write_bytes(b"b" * 5000)
                (ep / "renders" / "route_motion_60fps_frames" / "r1.png").write_bytes(b"c" * 5000)
                (ep / "reports" / "benchmarks" / "vebay_master" / "frames_tmp" / "t1.png").write_bytes(b"d" * 5000)
                (ep / "reports" / "benchmarks" / "vebay_master" / "contact_sheet.png").write_bytes(b"sheet")

            draft_old = ep_old / "renders" / "prototype_8shots.mp4"
            shipped_old = ep_old / "renders" / "animatic_540p30.mp4"
            internal_prev = ep_old / "renders" / "EP_058_internal_preview.mp4"
            kept_fullstack = ep_keep / "renders" / "prototype_2shots_vebay_master.mp4"
            for f in (draft_old, shipped_old, internal_prev, kept_fullstack):
                f.write_bytes(b"v" * 20000)

            summary = cleanup_all_episodes(episodes, purge_drafts=True)
            self.assertFalse((ep_old / "renders" / "benchmark_frames_vebay_master").exists())
            self.assertFalse((ep_old / "renders" / "qa_frames_B").exists())
            self.assertFalse((ep_old / "renders" / "route_motion_60fps_frames").exists())
            self.assertFalse((ep_old / "reports" / "benchmarks" / "vebay_master" / "frames_tmp").exists())
            self.assertTrue((ep_old / "reports" / "benchmarks" / "vebay_master" / "contact_sheet.png").is_file())
            self.assertFalse(draft_old.exists())
            self.assertFalse(internal_prev.exists())
            self.assertTrue(shipped_old.is_file())
            self.assertTrue(kept_fullstack.is_file())
            self.assertGreater(summary["cleaned_episodes"], 0)

            sys_tmp = Path(tmp) / "sys_temp"
            (sys_tmp / "playwright_chromiumdev_profile-xyz").mkdir(parents=True, exist_ok=True)
            (sys_tmp / "playwright_chromiumdev_profile-xyz" / "cache.bin").write_bytes(b"p" * 8000)
            (sys_tmp / "vebay-motion-canvas-abc").mkdir(parents=True, exist_ok=True)
            (sys_tmp / "vebay-motion-canvas-abc" / "tmp.js").write_bytes(b"m" * 4000)
            (sys_tmp / "Zalo Temp").mkdir(parents=True, exist_ok=True)
            (sys_tmp / "Zalo Temp" / "keep.dat").write_bytes(b"z" * 4000)
            unrelated_exe = sys_tmp / "MuMu-setup.exe"
            unrelated_exe.write_bytes(b"e" * 4000)

            tsum = cleanup_system_temp(sys_tmp)
            self.assertFalse((sys_tmp / "playwright_chromiumdev_profile-xyz").exists())
            self.assertFalse((sys_tmp / "vebay-motion-canvas-abc").exists())
            self.assertTrue((sys_tmp / "Zalo Temp" / "keep.dat").is_file())
            self.assertTrue(unrelated_exe.is_file())
            self.assertEqual(tsum["freed_bytes"], 12000)


if __name__ == "__main__":
    unittest.main()
