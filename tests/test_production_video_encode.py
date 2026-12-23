import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.production_pipeline import (
    _master_video_encode_options,
    _normalize_delivery_audio,
    _nvenc_video_encode_options,
    _probe_nvenc_ready,
)


class ProductionVideoEncodeTests(unittest.TestCase):
    def test_master_encode_is_cbr_above_satellite_quality_floor(self):
        options = _master_video_encode_options({
            "preset": "slow",
            "master_bitrate": "16M",
            "master_bufsize": "32M",
        })
        self.assertEqual(options[options.index("-b:v") + 1], "16M")
        self.assertEqual(options[options.index("-minrate") + 1], "16M")
        self.assertEqual(options[options.index("-maxrate") + 1], "16M")
        self.assertIn("nal-hrd=cbr:force-cfr=1", options[options.index("-x264-params") + 1])

    def test_nvenc_master_and_preview_options_and_cpu_override(self):
        master_opts = _nvenc_video_encode_options({}, fps=60, preview=False)
        self.assertEqual(master_opts[master_opts.index("-c:v") + 1], "h264_nvenc")
        self.assertEqual(master_opts[master_opts.index("-preset") + 1], "p6")
        self.assertEqual(master_opts[master_opts.index("-tune") + 1], "hq")
        self.assertEqual(master_opts[master_opts.index("-rc") + 1], "cbr")
        self.assertEqual(master_opts[master_opts.index("-b:v") + 1], "22M")
        self.assertIn("-spatial-aq", master_opts)

        preview_opts = _nvenc_video_encode_options({}, fps=30, preview=True)
        self.assertEqual(preview_opts[preview_opts.index("-preset") + 1], "p4")
        self.assertEqual(preview_opts[preview_opts.index("-cq") + 1], "19")

        with patch.dict(os.environ, {"VEBAY_VIDEO_ENCODER": "libx264"}):
            self.assertFalse(_probe_nvenc_ready())

    def test_normalize_delivery_audio_enforces_terminal_loudness_assertion_t235(self):
        def fake_meter_json(i_val: float, tp_val: float, lra_val: float = 5.5) -> str:
            return (
                '{"input_i":"' + str(i_val) + '","input_tp":"' + str(tp_val)
                + '","input_lra":"' + str(lra_val)
                + '","input_thresh":"-24.0","target_offset":"0.0"}'
            )

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            mp4 = td / "delivery.mp4"
            log = td / "render.log"
            mp4.write_bytes(b"mp4-initial")

            # Case 1: 3 correction passes happen, and terminal post-loop verification measures OK.
            seq_ok = [
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-20.0, -5.0)),  # analysis
                subprocess.CompletedProcess([], 0, "", ""),  # normalized write
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-16.0, -3.0)),  # pass 0
                subprocess.CompletedProcess([], 0, "", ""),  # gain0
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-15.0, -2.5)),  # pass 1
                subprocess.CompletedProcess([], 0, "", ""),  # gain1
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-14.6, -2.0)),  # pass 2
                subprocess.CompletedProcess([], 0, "", ""),  # gain2
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-13.88, -1.62, 4.15)),  # final verify
            ]
            idx_ok = {"n": 0}

            def run_ok(cmd, **_kwargs):
                res = seq_ok[idx_ok["n"]]
                idx_ok["n"] += 1
                out_arg = Path(cmd[-1])
                if out_arg.suffix == ".mp4":
                    out_arg.write_bytes(b"mp4-updated")
                return res

            with patch("engine.production_pipeline.subprocess.run", side_effect=run_ok):
                metrics = _normalize_delivery_audio(mp4, bitrate="192k", duration=10.0, log=log)
            self.assertEqual(metrics, {"integrated_lufs": -13.88, "true_peak_dbtp": -1.62, "lra_lu": 4.15})
            self.assertEqual(idx_ok["n"], len(seq_ok))

            # Case 2: All 3 correction passes + terminal verification fail loudness spec -> RuntimeError.
            seq_bad = [
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-22.0, -6.0)),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-17.0, -4.0)),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-16.5, -3.5)),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-16.1, -3.1)),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-15.8, -2.9, 7.0)),
            ]
            idx_bad = {"n": 0}

            def run_bad(cmd, **_kwargs):
                res = seq_bad[idx_bad["n"]]
                idx_bad["n"] += 1
                out_arg = Path(cmd[-1])
                if out_arg.suffix == ".mp4":
                    out_arg.write_bytes(b"mp4-bad")
                return res

            with patch("engine.production_pipeline.subprocess.run", side_effect=run_bad):
                with self.assertRaisesRegex(RuntimeError, "out of spec after 3 correction passes"):
                    _normalize_delivery_audio(mp4, bitrate="192k", duration=10.0, log=log)
            self.assertEqual(idx_bad["n"], len(seq_bad))

            # Case 3: Pass-1 non-finite "-inf" must fail immediately without calling pass-2 ffmpeg.
            with patch(
                "engine.production_pipeline.subprocess.run",
                return_value=subprocess.CompletedProcess([], 0, "", '{"input_i":"-inf","input_tp":"-inf","input_lra":"0.0","input_thresh":"-inf","target_offset":"inf"}'),
            ) as mock_inf:
                with self.assertRaisesRegex(RuntimeError, "non-finite"):
                    _normalize_delivery_audio(mp4, bitrate="192k", duration=10.0, log=log)
                self.assertEqual(mock_inf.call_count, 1)

            # Case 4: Meter returning "nan" must fail immediately and clean temp .normalized.mp4 on error.
            seq_nan = [
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-20.0, -5.0)),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "", '{"input_i":"nan","input_tp":"-2.0","input_lra":"1.0"}'),
            ]
            idx_nan = {"n": 0}

            def run_nan(cmd, **_kwargs):
                res = seq_nan[idx_nan["n"]]
                idx_nan["n"] += 1
                out_arg = Path(cmd[-1])
                if out_arg.suffix == ".mp4":
                    out_arg.write_bytes(b"mp4-tmp")
                return res

            with patch("engine.production_pipeline.subprocess.run", side_effect=run_nan):
                with self.assertRaisesRegex(RuntimeError, "non-finite"):
                    _normalize_delivery_audio(mp4, bitrate="192k", duration=10.0, log=log)
            self.assertEqual(idx_nan["n"], len(seq_nan))
            self.assertEqual(list(td.glob("*.normalized.mp4")), [])
            self.assertEqual(list(td.glob("*.gain*.mp4")), [])

    def test_normalize_delivery_audio_avoids_tp_gain_oscillation_when_i_in_range(self):
        def fake_meter_json(i_val: float, tp_val: float, lra_val: float = 4.2) -> str:
            return (
                '{"input_i":"' + str(i_val) + '","input_tp":"' + str(tp_val)
                + '","input_lra":"' + str(lra_val)
                + '","input_thresh":"-24.0","target_offset":"0.0"}'
            )

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            mp4 = td / "delivery_tp.mp4"
            log = td / "render_tp.log"
            mp4.write_bytes(b"mp4-initial")

            recorded_filters: list[str] = []
            seq = [
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-14.5, -2.5)),  # analysis
                subprocess.CompletedProcess([], 0, "", ""),  # normalized write
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-13.84, -0.98, 4.3)),  # pass 0: I ok, TP over
                subprocess.CompletedProcess([], 0, "", ""),  # gain0
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-14.30, -1.65, 4.2)),  # pass 1: I slightly low, TP ok
                subprocess.CompletedProcess([], 0, "", ""),  # gain1
                subprocess.CompletedProcess([], 0, "", fake_meter_json(-13.88, -1.78, 4.2)),  # pass 2: passed
            ]
            idx = {"n": 0}

            def run_seq(cmd, **_kwargs):
                res = seq[idx["n"]]
                idx["n"] += 1
                if "-af" in cmd:
                    recorded_filters.append(cmd[cmd.index("-af") + 1])
                out_arg = Path(cmd[-1])
                if out_arg.suffix == ".mp4":
                    out_arg.write_bytes(b"mp4-updated")
                return res

            with patch("engine.production_pipeline.subprocess.run", side_effect=run_seq):
                metrics = _normalize_delivery_audio(mp4, bitrate="192k", duration=10.0, log=log)
            self.assertEqual(metrics, {"integrated_lufs": -13.88, "true_peak_dbtp": -1.78, "lra_lu": 4.2})
            self.assertEqual(idx["n"], len(seq))
            # gain0 must not attenuate overall gain when integrated (-13.84) is already inside [-14.2, -13.8]
            self.assertIn("volume=0.000dB,alimiter=limit=0.72:attack=2:", recorded_filters[3])
            # gain1 must keep tightened monotonic ceiling (<= 0.72) rather than resetting back up to 0.76/0.82
            self.assertIn("volume=0.300dB,alimiter=limit=0.72:attack=2:", recorded_filters[5])


if __name__ == "__main__":
    unittest.main()
