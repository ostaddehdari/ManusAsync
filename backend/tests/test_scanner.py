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

    def test_cli_exit_codes_and_configuration(self):
        import subprocess
        from apps.artifacts.scanner import scan_cli,configured_scan
        for code,expected in [(0,"clean"),(1,"infected"),(2,"unavailable"),(-9,"unavailable")]:
            with patch("apps.artifacts.scanner.subprocess.run") as run:
                run.return_value.returncode=code
                self.assertEqual(scan_cli(b"fixture","/usr/bin/clamscan","/synthetic/signatures"),expected)
                self.assertEqual(run.call_args.args[0],["/usr/bin/clamscan","--no-summary","--stdout","--database=/synthetic/signatures","-"])
                self.assertEqual(run.call_args.kwargs["input"],b"fixture")
        with patch("apps.artifacts.scanner.subprocess.run",side_effect=subprocess.TimeoutExpired("fixture",30)):
            self.assertEqual(scan_cli(b"fixture","/usr/bin/clamscan"),"unavailable")
        with patch("apps.artifacts.scanner.subprocess.run") as run:
            self.assertEqual(scan_cli(b"fixture","clamscan"),"unavailable")
            run.assert_not_called()
        with patch.dict("os.environ",{"MANUS_CLAMD_SOCKET":"/fixture/socket","MANUS_CLAMSCAN_PATH":"/usr/bin/clamscan"}):
            self.assertEqual(configured_scan(b"fixture"),"unavailable")

    def test_maintenance_never_enables_physical_purge(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from io import StringIO
        with patch("apps.core.management.commands.runartifactmaintenance.call_command") as command:
            call_command("runartifactmaintenance",once=True,stdout=StringIO())
            self.assertEqual(command.call_args_list[0].args,("scan_artifacts",))
            self.assertEqual(command.call_args_list[1].args,("purge_artifacts",))
            self.assertNotIn("apply",command.call_args_list[1].kwargs)
        with patch("apps.core.management.commands.runartifactmaintenance.call_command",side_effect=[CommandError("fixture"),None]) as command:
            with self.assertRaises(CommandError):call_command("runartifactmaintenance",once=True,stdout=StringIO(),stderr=StringIO())
            self.assertEqual(command.call_count,2)

    def test_probe_clean_and_fixture_detection_fail_closed(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from io import StringIO
        for verdicts, success in [(["clean","infected"],True),(["unavailable"],False),(["clean","clean"],False)]:
            with patch("apps.core.management.commands.probe_scanner.configured_scan",side_effect=verdicts):
                out=StringIO()
                if success:
                    call_command("probe_scanner",fixture_signature=True,stdout=out)
                    self.assertIn("fixture_detection=pass",out.getvalue())
                    self.assertIn("freshness=not_verified",out.getvalue())
                else:
                    with self.assertRaises(CommandError):
                        call_command("probe_scanner",fixture_signature=True,stdout=out)
