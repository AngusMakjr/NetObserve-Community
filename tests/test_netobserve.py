import json
import socket
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from netobserve import check, load_targets, dashboard, main


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/" else 503)
        self.end_headers()

    def log_message(self, *args):
        pass


class MonitoringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_tcp_up(self):
        self.assertEqual(check({"name":"local","type":"tcp","host":"127.0.0.1","port":self.port})["status"], "up")

    def test_tcp_down(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            result = check({"name":"closed","type":"tcp","host":"127.0.0.1","port":sock.getsockname()[1]})
        self.assertEqual(result["status"], "down")

    def test_http_up_and_down(self):
        target = {"name":"local", "type":"http", "url":f"http://127.0.0.1:{self.port}/"}
        self.assertEqual(check(target)["status"], "up")
        target["url"] += "unavailable"
        self.assertEqual(check(target)["detail"], "HTTP 503")
        self.assertEqual(check(target)["status"], "down")

    def test_invalid_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"targets":[{"name":"bad","type":"tcp","host":"10.0.0.0/24","port":80}]}))
            with self.assertRaises(ValueError):
                load_targets(path)

    def test_html_escapes_name(self):
        report = {"timestamp":"now","results":[{"name":"<script>","type":"tcp","status":"up","duration_ms":1,"detail":"ok"}]}
        self.assertIn("&lt;script&gt;", dashboard(report))
        self.assertNotIn("<script>", dashboard(report))

    def test_end_to_end_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "targets.json"
            config.write_text(json.dumps({"targets":[{"name":"local","type":"tcp","host":"127.0.0.1","port":self.port}]}))
            output = root / "reports"
            self.assertEqual(main(["--config",str(config),"--output",str(output)]),0)
            self.assertEqual(json.loads((output / "report.json").read_text())["results"][0]["status"],"up")
            self.assertTrue((output / "dashboard.html").exists())


if __name__ == "__main__":
    unittest.main()
