"""Run the mitmproxy byte-mutation lab against the local HMAC verifier."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from hmac_core import headers_for

ROOT = Path(__file__).parent
OUTPUT = ROOT / "results" / "proxy-lab.json"
SERVER_PORT = 18181
PROXY_PORT = 18180
SECRET = "correct-horse-test-key"
TIMESTAMP = "2025-01-02T03:04:06Z"
QUERY = "b=two%20words&a=1&a=2"
BODY = b'{"item":"book","qty":1}'


def wait_port(port: int, timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"port {port} did not open")


def mitmdump_command() -> list[str]:
    executable = shutil.which("mitmdump")
    if executable:
        return [executable]
    return [sys.executable, "-c", "from mitmproxy.tools.main import mitmdump; mitmdump()"]


def send(case: str) -> tuple[int, dict]:
    headers = headers_for(SECRET, "POST", "/api/orders", QUERY, BODY, TIMESTAMP)
    headers["X-Lab-Case"] = case
    request = urllib.request.Request(
        f"http://127.0.0.1:{SERVER_PORT}/api/orders?{QUERY}",
        data=BODY,
        headers=headers,
        method="POST",
    )
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{PROXY_PORT}"})
    )
    try:
        with opener.open(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def main() -> None:
    OUTPUT.unlink(missing_ok=True)
    env = os.environ.copy()
    env["HMAC_PROXY_LAB_OUTPUT"] = str(OUTPUT)
    server = subprocess.Popen(
        [sys.executable, "proxy_lab_server.py", "--port", str(SERVER_PORT)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    proxy = subprocess.Popen(
        [*mitmdump_command(), "--listen-host", "127.0.0.1", "-p", str(PROXY_PORT), "-s", "proxy_lab_addon.py", "--quiet"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    client_results = []
    try:
        wait_port(SERVER_PORT)
        wait_port(PROXY_PORT)
        for case in ["valid-control", "whitespace-mutation", "plus-mutation"]:
            status, payload = send(case)
            client_results.append({"case": case, "status": status, "upstream": payload})
    finally:
        proxy.terminate()
        server.terminate()
        try:
            proxy.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proxy.kill()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
    if not OUTPUT.exists():
        proxy_stderr = proxy.stderr.read() if proxy.stderr else ""
        raise RuntimeError(f"proxy lab did not write {OUTPUT}: {proxy_stderr}")
    result = json.loads(OUTPUT.read_text(encoding="utf-8"))
    statuses = [row["status"] for row in result["flows"]]
    print(f"proxy lab statuses: {statuses}; client observations: {[row['status'] for row in client_results]}")
    if statuses != [200, 401, 401] or not result["summary"]["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
