import struct
from unittest.mock import patch
from django.test import SimpleTestCase
from apps.artifacts.scanner import scan_bytes

class ScannerProtocolTests(SimpleTestCase):
    def test_socket_protocol_and_fail_closed(self):
        for reply,expected in [(b"stream: OK\0","clean"),(b"stream: Test FOUND\0","infected"),(b"stream: ERROR\0","unavailable"),(b"stream: OK","unavailable")]:
            with self.subTest(expected=expected), patch("apps.artifacts.scanner.socket.socket") as factory:
                conn=factory.return_value.__enter__.return_value
                conn.recv.side_effect=[reply,b""]
                self.assertEqual(scan_bytes(b"synthetic","/synthetic/clamd.sock"),expected)
                conn.connect.assert_called_once_with("/synthetic/clamd.sock")
                self.assertEqual([call.args[0] for call in conn.sendall.call_args_list],
                                 [b"zINSTREAM\0",struct.pack("!I",9)+b"synthetic",b"\0"*4])
        with patch("apps.artifacts.scanner.socket.socket",side_effect=OSError):
            self.assertEqual(scan_bytes(b"synthetic","/synthetic/clamd.sock"),"unavailable")
        self.assertEqual(scan_bytes(b"synthetic",""),"unavailable")
