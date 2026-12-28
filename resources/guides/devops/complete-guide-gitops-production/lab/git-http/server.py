"""Minimal smart-HTTP Git server using git-http-backend as CGI."""
import os
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BACKEND = "/usr/libexec/git-core/git-http-backend"


class GitHttpHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _handle(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        env = {
            "GIT_PROJECT_ROOT": "/git",
            "GIT_HTTP_EXPORT_ALL": "1",
            "PATH_INFO": self.path.split("?", 1)[0],
            "QUERY_STRING": self.path.split("?", 1)[1] if "?" in self.path else "",
            "REQUEST_METHOD": self.command,
            "CONTENT_TYPE": self.headers.get("Content-Type", ""),
            "REMOTE_USER": "",
            "REMOTE_ADDR": self.client_address[0],
            "SERVER_PROTOCOL": "HTTP/1.1",
        }
        if length:
            env["CONTENT_LENGTH"] = str(length)
        proc = subprocess.run(
            [BACKEND], input=body, capture_output=True, env=env, timeout=120
        )
        out = proc.stdout
        head, _, payload = out.partition(b"\r\n\r\n")
        if not payload and b"\n\n" in out:
            head, _, payload = out.partition(b"\n\n")
        status = 200
        headers = []
        for line in head.replace(b"\r\n", b"\n").split(b"\n"):
            if not line.strip():
                continue
            key, _, value = line.partition(b":")
            key_s = key.decode().strip()
            value_s = value.decode().strip()
            if key_s.lower() == "status":
                status = int(value_s.split()[0])
            else:
                headers.append((key_s, value_s))
        self.send_response(status)
        sent_content_length = False
        for key_s, value_s in headers:
            if key_s.lower() == "content-length":
                sent_content_length = True
            self.send_header(key_s, value_s)
        if not sent_content_length:
            self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    do_GET = _handle
    do_POST = _handle
    do_HEAD = _handle


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8765), GitHttpHandler).serve_forever()
