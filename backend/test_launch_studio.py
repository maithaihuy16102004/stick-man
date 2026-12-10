import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import URLError
from backend import launch_studio
from .launch_studio import probe


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self._wb_patch = patch('backend.launch_studio.webbrowser.open', return_value=True)
        self._wb_patch.start()

    def tearDown(self):
        self._wb_patch.stop()

    @patch('backend.launch_studio.build_opener')
    def test_direct_connection_without_proxy(self, factory):
        resp = factory.return_value.open.return_value.__enter__.return_value
        resp.status = 200
        resp.read.return_value = b'{"ok":true,"service":"vebay-studio"}'
        self.assertEqual(probe('http://127.0.0.1:8788/'), (True, ''))
        self.assertEqual(factory.call_args.args[0].proxies, {})

    @patch('backend.launch_studio.build_opener')
    def test_probe_rejects_non_vebay_service_on_http_200(self, factory):
        resp = factory.return_value.open.return_value.__enter__.return_value
        resp.status = 200
        resp.read.return_value = b'{"ok":true,"service":"other-app"}'
        ok, err = probe('http://127.0.0.1:8788/')
        self.assertFalse(ok)
        self.assertIn('other-app', err)

        resp.read.return_value = b'<html>not json</html>'
        ok_html, err_html = probe('http://127.0.0.1:8788/')
        self.assertFalse(ok_html)
        self.assertTrue(err_html)

    @patch('backend.launch_studio.build_opener')
    def test_reports_socket_failure(self, factory):
        factory.return_value.open.side_effect = URLError('WinError 10013')
        ok, error = probe('http://127.0.0.1:8788/')
        self.assertFalse(ok)
        self.assertIn('10013', error)

    def test_probe_timeout_stops_and_waits_spawned_process(self):
        proc = MagicMock()
        proc.poll.return_value = None
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(launch_studio, 'ROOT', root), \
                 patch('backend.launch_studio.frontend_ready', return_value=True), \
                 patch('backend.launch_studio.probe', return_value=(False, 'timeout')), \
                 patch('backend.launch_studio.time.sleep', return_value=None), \
                 patch('backend.launch_studio.subprocess.Popen', return_value=proc):
                rc = launch_studio.main()
        self.assertEqual(rc, 1)
        self.assertEqual(proc.terminate.call_count, 1)
        self.assertEqual(proc.wait.call_count, 1)
        self.assertEqual(proc.kill.call_count, 0)

    def test_probe_timeout_falls_back_to_kill_when_terminate_times_out(self):
        proc = MagicMock()
        proc.poll.return_value = None
        proc.wait.side_effect = [subprocess.TimeoutExpired(cmd='python', timeout=5), 0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(launch_studio, 'ROOT', root), \
                 patch('backend.launch_studio.frontend_ready', return_value=True), \
                 patch('backend.launch_studio.probe', return_value=(False, 'timeout')), \
                 patch('backend.launch_studio.time.sleep', return_value=None), \
                 patch('backend.launch_studio.subprocess.Popen', return_value=proc):
                rc = launch_studio.main()
        self.assertEqual(rc, 1)
        self.assertEqual(proc.terminate.call_count, 1)
        self.assertEqual(proc.kill.call_count, 1)
        self.assertEqual(proc.wait.call_count, 2)

    def test_unexpected_exception_after_spawn_stops_and_waits_process(self):
        proc = MagicMock()
        proc.poll.return_value = None
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(launch_studio, 'ROOT', root), \
                 patch('backend.launch_studio.frontend_ready', return_value=True), \
                 patch('backend.launch_studio.probe', side_effect=[(False, 'not ready'), RuntimeError('probe crashed')]), \
                 patch('backend.launch_studio.subprocess.Popen', return_value=proc):
                with self.assertRaisesRegex(RuntimeError, 'probe crashed'):
                    launch_studio.main()
        self.assertEqual(proc.terminate.call_count, 1)
        self.assertEqual(proc.wait.call_count, 1)

    def test_interrupt_during_process_wait_stops_and_waits_process(self):
        proc = MagicMock()
        proc.poll.return_value = None
        proc.wait.side_effect = [KeyboardInterrupt(), 0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(launch_studio, 'ROOT', root), \
                 patch('backend.launch_studio.frontend_ready', return_value=True), \
                 patch('backend.launch_studio.probe', side_effect=[(False, 'starting'), (True, '')]), \
                 patch('backend.launch_studio.subprocess.Popen', return_value=proc):
                with self.assertRaises(KeyboardInterrupt):
                    launch_studio.main()
        self.assertEqual(proc.terminate.call_count, 1)
        self.assertEqual(proc.wait.call_count, 2)

    def test_stop_process_enforces_require_birth_and_skips_taskkill_on_mismatch(self):
        import os

        class FakeRealPopen:
            def __init__(self, pid):
                self.pid = pid
                self.terminated = 0
                self.waits = 0

            def poll(self):
                return None

            def terminate(self):
                self.terminated += 1

            def wait(self, timeout=None):
                self.waits += 1
                return 0

        fake_proc = FakeRealPopen(os.getpid())
        with patch.object(launch_studio, '_REAL_POPEN', FakeRealPopen), \
             patch('backend.launch_studio.os.name', 'nt'), \
             patch('backend.local_studio_api.subprocess.run') as sub_run:
            launch_studio._stop_process(fake_proc, birth_token='wrong-birth-token')
        sub_run.assert_not_called()
        self.assertEqual(fake_proc.terminated, 1)
        self.assertEqual(fake_proc.waits, 1)

        with patch.object(launch_studio, '_REAL_POPEN', FakeRealPopen), \
             patch('backend.launch_studio.os.name', 'nt'), \
             patch('backend.local_studio_api._win32_terminate_tree', return_value=True) as tree_kill:
            real_proc = FakeRealPopen(43210)
            launch_studio._stop_process(real_proc, birth_token='token-123')
        tree_kill.assert_called_once_with(43210, 'token-123', require_birth=True)
        self.assertEqual(real_proc.waits, 1)

    def test_ipv6_hosts_format_bracketed_urls_for_probe_and_browser(self):
        import urllib.parse

        for host_env, expected_url, expected_bind in (
            ('::1', 'http://[::1]:8788/api/v1/system/health', '::1'),
            ('2001:db8::10', 'http://[2001:db8::10]:8788/api/v1/system/health', '2001:db8::10'),
            ('[::1]', 'http://[::1]:8788/api/v1/system/health', '::1'),
            ('::', 'http://127.0.0.1:8788/api/v1/system/health', '::'),
        ):
            with self.subTest(host=host_env), tempfile.TemporaryDirectory() as tmp:
                proc = MagicMock()
                proc.poll.return_value = None
                proc.wait.return_value = 0
                parsed = urllib.parse.urlsplit(expected_url)
                self.assertEqual(parsed.port, 8788)
                with patch.dict('os.environ', {'VEBAY_HOST': host_env, 'VEBAY_PORT': '8788', 'VEBAY_NO_BROWSER': '1'}, clear=False), \
                     patch.object(launch_studio, 'ROOT', Path(tmp)), \
                     patch('backend.launch_studio.frontend_ready', return_value=True), \
                     patch('backend.launch_studio.probe', side_effect=[(False, 'starting'), (True, '')]) as probe_mock, \
                     patch('backend.launch_studio.subprocess.Popen', return_value=proc) as popen_mock:
                    rc = launch_studio.main()
                self.assertEqual(rc, 0)
                self.assertEqual(probe_mock.call_args_list[0].args[0], expected_url)
                spawn_cmd = popen_mock.call_args.args[0]
                self.assertEqual(spawn_cmd[spawn_cmd.index('--host') + 1], expected_bind)

    def test_main_propagates_nonzero_backend_exit_code_and_uses_npm_ci(self):
        proc = MagicMock()
        proc.poll.return_value = None
        proc.wait.return_value = 7
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(launch_studio, 'ROOT', root), \
                 patch('backend.launch_studio.frontend_ready', return_value=True), \
                 patch('backend.launch_studio.probe', side_effect=[(False, 'starting'), (True, '')]), \
                 patch('backend.launch_studio.subprocess.Popen', return_value=proc):
                rc = launch_studio.main()
        self.assertEqual(rc, 7)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'frontend').mkdir(parents=True)
            done = MagicMock(returncode=0)
            with patch.object(launch_studio, 'ROOT', root), \
                 patch('backend.launch_studio.frontend_ready', return_value=False), \
                 patch('backend.launch_studio._npm_command', return_value='npm'), \
                 patch('backend.launch_studio.probe', return_value=(True, '')), \
                 patch('backend.launch_studio.subprocess.run', return_value=done) as run_mock:
                rc2 = launch_studio.main()
        self.assertEqual(rc2, 0)
        self.assertEqual(run_mock.call_args_list[0].args[0], ['npm', 'ci'])
        self.assertEqual(run_mock.call_args_list[1].args[0], ['npm', 'run', 'build'])
