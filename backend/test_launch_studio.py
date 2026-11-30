import unittest
from unittest.mock import MagicMock, patch
from urllib.error import URLError
from .launch_studio import probe


class LauncherTests(unittest.TestCase):
    @patch('backend.launch_studio.build_opener')
    def test_direct_connection_without_proxy(self, factory):
        factory.return_value.open.return_value.__enter__.return_value.status = 200
        self.assertEqual(probe('http://127.0.0.1:8788/'), (True, ''))
        self.assertEqual(factory.call_args.args[0].proxies, {})

    @patch('backend.launch_studio.build_opener')
    def test_reports_socket_failure(self, factory):
        factory.return_value.open.side_effect = URLError('WinError 10013')
        ok, error = probe('http://127.0.0.1:8788/')
        self.assertFalse(ok)
        self.assertIn('10013', error)
