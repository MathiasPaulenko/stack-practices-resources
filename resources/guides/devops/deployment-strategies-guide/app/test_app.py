import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

sys.path.insert(0, os.path.dirname(__file__))
import app


class DemoAppTest(unittest.TestCase):
    def test_http_app_fails_every_third_request_and_exports_metrics(self):
        app._counts.clear()
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with mock.patch.object(app, "FAIL_EVERY", 3), mock.patch.object(app, "FAIL_RATE", 0):
                statuses = []
                for _ in range(3):
                    try:
                        with urllib.request.urlopen(base + "/", timeout=2) as response:
                            statuses.append(response.status)
                    except urllib.error.HTTPError as exc:
                        statuses.append(exc.code)
                self.assertEqual(statuses, [200, 200, 500])

                with urllib.request.urlopen(base + "/metrics", timeout=2) as response:
                    metrics = response.read().decode()
                self.assertIn('demo_http_requests_total{version="v1",status="200"} 2', metrics)
                self.assertIn('demo_http_requests_total{version="v1",status="500"} 1', metrics)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
