import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
spec=importlib.util.spec_from_file_location("staging_probe",Path(__file__).resolve().parents[1]/"deploy/staging_probe.py")
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

class StagingProbeTests(unittest.TestCase):
    def test_base_rejects_wrong_path_and_insecure_remote(self):
        self.assertEqual(probe.validate_base("http://127.0.0.1:18080/ManusAsync/"),"http://127.0.0.1:18080")
        for url in ("http://example.test/ManusAsync/","https://example.test/","https://u@example.test/ManusAsync/","https://example.test/ManusAsync/?q=1"):
            with self.subTest(url=url),self.assertRaises(ValueError):
                probe.validate_base(url)
    def test_probe_pass_and_reject_html_instead_of_asset(self):
        index=b'<html><title>ManusAsync</title><div id="root"></div><script src="/ManusAsync/assets/a.js"></script></html>'
        def fixture(origin,path):
            if path.endswith("/health/"):return 200,"application/json",b'{"status":"ok","service":"manusasync"}'
            if path.endswith("/ready/"):return 200,"application/json",b'{"status":"ready"}'
            if path.endswith("/csrf/"):return 200,"application/json",b'{"csrfToken":"fixture"}'
            if "/api/" in path:return 401,"application/json",b'{}'
            if path.endswith(".js"):return 200,"application/javascript",b"fixture"
            return 200,"text/html",index
        with patch.object(probe,"read",side_effect=fixture),redirect_stdout(StringIO()) as out:
            probe.probe("https://example.test/ManusAsync/")
            self.assertIn("PASS",out.getvalue());self.assertNotIn("fixture",out.getvalue())
        def broken(origin,path):
            return (200,"text/html",index) if path.endswith(".js") else fixture(origin,path)
        with patch.object(probe,"read",side_effect=broken),self.assertRaises(ValueError):
            probe.probe("https://example.test/ManusAsync/")
