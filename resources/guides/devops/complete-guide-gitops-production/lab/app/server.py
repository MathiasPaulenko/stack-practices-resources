import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = os.environ.get("APP_VERSION", "dev")
HEALTHY = os.environ.get("APP_HEALTHY", "true") == "true"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        if self.path == "/health":
            if HEALTHY:
                self.send_response(200)
                body = b"ok"
            else:
                self.send_response(500)
                body = b"unhealthy"
        else:
            self.send_response(200)
            body = f"gitops-demo-app {VERSION}\n".encode()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
