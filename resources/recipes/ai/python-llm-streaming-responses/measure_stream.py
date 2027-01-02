"""Measurement harness for the SSE relay.

Spins up the fake upstream, the native relay and the manual control as local
uvicorn subprocesses, plus an nginx container for the proxy comparison, runs
four scenarios against them and writes:

- results/raw/<scenario>.jsonl  one record per client-observed SSE event
- results/upstream-log.jsonl    server-side upstream lifecycle records
- results/summary.csv           one row per measured metric
- results/methodology.json      environment, versions and oracle outcomes

Exit code is non-zero if any oracle fails. Everything runs offline; no OpenAI
key is needed because the upstream is the deterministic fake.
"""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"
RAW = RESULTS / "raw"
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
if not PYTHON.exists():
    PYTHON = Path(sys.executable)

UPSTREAM_PORT = 8787
RELAY_PORT = 8788
MANUAL_PORT = 8789
NAIVE_PORT = 8791
NGINX_PORT = 8080
NGINX_CONTAINER = "stackp-sse-nginx"

SILENCE_SECONDS = 16.5


def log_result(scenario: str, event: str, t0: float, **fields) -> dict:
    record = {"t": round(time.time() - t0, 4), "event": event, **fields}
    with open(RAW / f"{scenario}.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return record


class SSEClientParser:
    def __init__(self):
        self.buffer = ""

    def feed(self, text: str):
        self.buffer += text
        frames = []
        while "\n\n" in self.buffer.replace("\r\n", "\n"):
            normalized = self.buffer.replace("\r\n", "\n")
            head, _, rest = normalized.partition("\n\n")
            # keep the untouched remainder of the original buffer in sync
            consumed = len(head) + 2
            self.buffer = self.buffer[consumed:]
            frames.append(head)
        return [self.parse_frame(f) for f in frames]

    @staticmethod
    def parse_frame(frame: str) -> dict:
        out = {"event": "message", "data": [], "id": None, "comment": False}
        for line in frame.split("\n"):
            if line.startswith(":"):
                out["comment"] = True
                continue
            if not line:
                continue
            field, _, value = line.partition(":")
            value = value[1:] if value.startswith(" ") else value
            if field == "event":
                out["event"] = value
            elif field == "data":
                out["data"].append(value)
            elif field == "id":
                out["id"] = value
        out["data"] = "\n".join(out["data"])
        return out


async def stream_scenario(scenario: str, url: str, message: str, close_after_tokens: int | None = None,
                          max_seconds: float = 30) -> dict:
    for f in RAW.glob(f"{scenario}.jsonl"):
        f.unlink()
    t0 = time.time()
    stats = {"scenario": scenario, "tokens": 0, "pings": 0, "terminal": None,
             "first_token_s": None, "usage": None, "client_close_s": None, "error": None}
    parser = SSEClientParser()

    try:
        async with httpx.AsyncClient() as client:
            async with client.stream("POST", url, json={"message": message}, timeout=max_seconds) as resp:
                log_result(scenario, "response_headers", t0,
                           x_accel_buffering=resp.headers.get("x-accel-buffering", ""),
                           cache_control=resp.headers.get("cache-control", ""))
                async for chunk in resp.aiter_text():
                    for frame in parser.feed(chunk):
                        if frame["comment"]:
                            stats["pings"] += 1
                            log_result(scenario, "ping", t0)
                            continue
                        if not frame["data"]:
                            continue
                        name = frame["event"]
                        log_result(scenario, name, t0, data=frame["data"][:120], id=frame["id"])
                        if name == "token":
                            stats["tokens"] += 1
                            if stats["first_token_s"] is None:
                                stats["first_token_s"] = round(time.time() - t0, 4)
                            if close_after_tokens and stats["tokens"] >= close_after_tokens:
                                stats["client_close_s"] = round(time.time() - t0, 4)
                                log_result(scenario, "client_close", t0)
                                await resp.aclose()
                                return stats
                        elif name == "usage":
                            stats["usage"] = json.loads(frame["data"])
                        elif name in ("completed", "incomplete", "failed", "error"):
                            stats["terminal"] = name
                            stats["total_s"] = round(time.time() - t0, 4)
                            return stats
    except Exception as exc:  # noqa: BLE001 - harness records instead of crashing
        stats["error"] = f"{type(exc).__name__}: {exc}"
        log_result(scenario, "harness_error", t0, error=stats["error"])
    stats["total_s"] = round(time.time() - t0, 4)
    return stats


def read_upstream_log() -> list[dict]:
    path = RESULTS / "upstream-log.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def start_process(name: str, module: str, port: int, env: dict) -> subprocess.Popen:
    full_env = {**os.environ, **env}
    log_file = open(RESULTS / f"{name}-server.log", "w", encoding="utf-8")
    proc = subprocess.Popen(
        [str(PYTHON), "-m", "uvicorn", f"{module}:app", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT, env=full_env, stdout=log_file, stderr=subprocess.STDOUT,
    )
    return proc


async def wait_ready(url: str, timeout: float = 15) -> None:
    deadline = time.time() + timeout
    async with httpx.AsyncClient() as client:
        while time.time() < deadline:
            try:
                # any response, even 404/405, means the socket is up
                await client.get(url, timeout=1)
                return
            except httpx.TransportError:
                await asyncio.sleep(0.25)
    raise RuntimeError(f"server at {url} did not start")


def start_nginx() -> bool:
    if not shutil.which("docker"):
        print("docker not available; skipping proxy scenario")
        return False
    subprocess.run(["docker", "rm", "-f", NGINX_CONTAINER], capture_output=True)
    result = subprocess.run([
        "docker", "run", "-d", "--name", NGINX_CONTAINER,
        "-p", f"{NGINX_PORT}:8080",
        "-v", f"{ROOT / 'nginx' / 'nginx.conf'}:/etc/nginx/nginx.conf:ro",
        "nginx:1.27-alpine",
    ], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"nginx container failed to start: {result.stderr.strip()[:200]}")
        return False
    return True


async def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    for old in RAW.glob("*.jsonl"):
        old.unlink()
    upstream_log = RESULTS / "upstream-log.jsonl"
    if upstream_log.exists():
        upstream_log.unlink()

    env_up = {
        "UPSTREAM_LOG": str(upstream_log),
        "UPSTREAM_SILENCE_SECONDS": str(SILENCE_SECONDS),
    }
    env_relay = {
        "OPENAI_BASE_URL": f"http://127.0.0.1:{UPSTREAM_PORT}/v1",
        "OPENAI_API_KEY": "fake",
    }

    procs = [
        start_process("upstream", "fake_upstream", UPSTREAM_PORT, env_up),
        start_process("relay", "server", RELAY_PORT, env_relay),
        start_process("manual", "manual_server", MANUAL_PORT, env_relay),
        start_process("naive", "naive_server", NAIVE_PORT, env_relay),
    ]
    nginx_up = start_nginx()

    rows = []
    oracles = []

    def oracle(name: str, passed: bool, detail: str) -> None:
        oracles.append({"oracle": name, "passed": bool(passed), "detail": detail})
        print(f"{'PASS' if passed else 'FAIL'}  {name}: {detail}")

    try:
        await wait_ready(f"http://127.0.0.1:{UPSTREAM_PORT}/v1/responses")
        await wait_ready(f"http://127.0.0.1:{RELAY_PORT}/chat/stream")
        await wait_ready(f"http://127.0.0.1:{MANUAL_PORT}/chat/stream")

        relay = f"http://127.0.0.1:{RELAY_PORT}/chat/stream"

        # --- Scenario 1: normal streaming -------------------------------
        normal = await stream_scenario("normal", relay, "hello")
        rows.append(("normal.first_token_s", normal["first_token_s"]))
        rows.append(("normal.tokens", normal["tokens"]))
        rows.append(("normal.total_s", normal.get("total_s")))
        oracle("normal completes with terminal event", normal["terminal"] == "completed",
               f"terminal={normal['terminal']}")
        oracle("normal reports usage", normal.get("usage") is not None
               and normal["usage"].get("output_tokens") == 12,
               f"usage={normal.get('usage') and normal['usage'].get('output_tokens')} output tokens")
        oracle("normal first token fast", (normal["first_token_s"] or 99) < 1.0,
               f"first_token_s={normal['first_token_s']}")

        # --- Scenario 2: heartbeat during upstream silence --------------
        heartbeat = await stream_scenario("heartbeat", relay, "silent probe", max_seconds=40)
        rows.append(("heartbeat.pings_before_token", heartbeat["pings"]))
        rows.append(("heartbeat.first_token_s", heartbeat["first_token_s"]))
        oracle("heartbeat ping emitted during silence", heartbeat["pings"] >= 1,
               f"pings={heartbeat['pings']} during {SILENCE_SECONDS}s silence")
        oracle("heartbeat stream survives silence", heartbeat["terminal"] == "completed",
               f"terminal={heartbeat['terminal']}")

        # --- Scenario 3: client cancellation propagates upstream --------
        upstream_t0 = time.time()
        cancel = await stream_scenario("cancel", relay, "long generation", close_after_tokens=3)
        close_wall = None
        for line in (RAW / "cancel.jsonl").read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            if rec["event"] == "client_close":
                close_wall = rec["t"]
        # The cancellation chain (client close -> relay notices -> closes the
        # SDK stream -> upstream notices) is asynchronous, so poll the upstream
        # log instead of assuming it has already flushed.
        cancel_req = None
        cancel_evt = None
        deadline = time.time() + 5
        while time.time() < deadline:
            up = read_upstream_log()
            for rec in up:
                if rec["event"] == "upstream_request" and "long" in rec.get("markers", ""):
                    cancel_req = rec
                elif rec["event"] == "upstream_cancelled" and cancel_req and rec["ts"] > cancel_req["ts"]:
                    cancel_evt = rec
            if cancel_evt:
                break
            await asyncio.sleep(0.2)
        if cancel_req and cancel_evt and close_wall is not None:
            client_close_epoch = upstream_t0 + close_wall
            cancel_latency_ms = round((cancel_evt["ts"] - client_close_epoch) * 1000, 1)
            rows.append(("cancel.upstream_cancel_latency_ms", cancel_latency_ms))
            rows.append(("cancel.tokens_emitted", cancel_evt["tokens_emitted"]))
            rows.append(("cancel.tokens_total", cancel_evt["tokens_total"]))
            oracle("cancellation reaches upstream", cancel_evt is not None,
                   f"upstream_cancelled after {cancel_evt['tokens_emitted']}/{cancel_evt['tokens_total']} tokens")
            oracle("cancellation fast", cancel_latency_ms < 1500,
                   f"upstream cancelled {cancel_latency_ms}ms after client close")
            oracle("generation actually stopped", cancel_evt["tokens_emitted"] < cancel_evt["tokens_total"],
                   f"stopped at {cancel_evt['tokens_emitted']}/{cancel_evt['tokens_total']}")
        else:
            oracle("cancellation reaches upstream", False,
                   f"upstream log missing cancel records (req={bool(cancel_req)}, evt={bool(cancel_evt)})")

        # --- Scenario 3b: naive control --------------------------------
        # Honest control: does the naive tutorial-style relay (no close, no
        # disconnect detection) also cancel the upstream? Modern httpx closes
        # half-read connections instead of pooling them, so transport-level
        # cancellation often propagates even in naive code. We measure rather
        # than assume.
        naive_url = f"http://127.0.0.1:{NAIVE_PORT}/chat/stream"
        cancel_naive = await stream_scenario("cancel-naive", naive_url, "long generation", close_after_tokens=3)
        naive_evt = None
        deadline = time.time() + 5
        while time.time() < deadline:
            up = read_upstream_log()
            long_reqs = [r for r in up if r["event"] == "upstream_request" and "long" in r.get("markers", "")]
            if len(long_reqs) >= 2:
                naive_req = long_reqs[-1]
                cancels = [r for r in up if r["event"] in ("upstream_cancelled", "upstream_terminal")
                           and r["ts"] > naive_req["ts"]]
                if cancels:
                    naive_evt = cancels[0]
                    break
            await asyncio.sleep(0.2)
        if naive_evt:
            rows.append(("cancel_naive.upstream_event", naive_evt["event"]))
            rows.append(("cancel_naive.tokens_emitted", naive_evt.get("tokens_emitted")))
            oracle("naive control measured",
                   True,
                   f"naive relay upstream ended with {naive_evt['event']} "
                   f"after {naive_evt.get('tokens_emitted')}/40 tokens")
        else:
            oracle("naive control measured", False, "no upstream records for naive control")

        # --- Scenario 4: nginx proxy end-to-end -------------------------
        # Honest measurement: current nginx forwards small SSE chunks promptly
        # even with default proxy_buffering and gzip enabled. What the oracle
        # validates is that the native relay's stream survives the proxy chain
        # without added latency and with its protective headers intact, while
        # the manual control does not emit those headers at all.
        if nginx_up:
            await asyncio.sleep(1)
            base = f"http://127.0.0.1:{NGINX_PORT}"
            direct_native = await stream_scenario("proxy-direct-native", relay, "hello")
            proxy_native = await stream_scenario("proxy-native", f"{base}/native/chat/stream", "hello")
            proxy_manual = await stream_scenario("proxy-manual", f"{base}/manual/chat/stream", "hello")
            proxy_gzip = await stream_scenario(
                "proxy-gzip-native", f"{base}/gzip-native/chat/stream", "hello",
            )

            rows.append(("proxy.direct_native_first_token_s", direct_native["first_token_s"]))
            rows.append(("proxy.native_first_token_s", proxy_native["first_token_s"]))
            rows.append(("proxy.manual_first_token_s", proxy_manual["first_token_s"]))
            rows.append(("proxy.gzip_native_first_token_s", proxy_gzip["first_token_s"]))

            oracle("native SSE keeps pace through nginx",
                   proxy_native["first_token_s"] is not None and proxy_native["first_token_s"] < 1.0,
                   f"first token at {proxy_native['first_token_s']}s through nginx "
                   f"(direct: {direct_native['first_token_s']}s)")

            # X-Accel-Buffering is a control header consumed by nginx itself, so
            # it must be verified on the direct origin response, not through the
            # proxy (its absence in the proxied response is proof nginx saw it).
            native_headers = {}
            manual_headers = {}
            proxied_native_headers = {}
            for line in (RAW / "proxy-direct-native.jsonl").read_text(encoding="utf-8").splitlines():
                rec = json.loads(line)
                if rec["event"] == "response_headers":
                    native_headers = rec
            for line in (RAW / "proxy-native.jsonl").read_text(encoding="utf-8").splitlines():
                rec = json.loads(line)
                if rec["event"] == "response_headers":
                    proxied_native_headers = rec
            manual_direct = await stream_scenario(
                "manual-direct", f"http://127.0.0.1:{MANUAL_PORT}/chat/stream", "hello",
            )
            for line in (RAW / "manual-direct.jsonl").read_text(encoding="utf-8").splitlines():
                rec = json.loads(line)
                if rec["event"] == "response_headers":
                    manual_headers = rec
            rows.append(("proxy.manual_direct_first_token_s", manual_direct["first_token_s"]))
            oracle("native relay emits anti-buffering headers at origin",
                   native_headers.get("x_accel_buffering") == "no"
                   and "no-cache" in native_headers.get("cache_control", ""),
                   f"x-accel-buffering={native_headers.get('x_accel_buffering')}, "
                   f"cache-control={native_headers.get('cache_control')}")
            oracle("nginx consumed x-accel-buffering (proof it was honored)",
                   proxied_native_headers.get("x_accel_buffering", "") == "",
                   f"proxied response x-accel-buffering: "
                   f"{proxied_native_headers.get('x_accel_buffering') or 'stripped by nginx'}")
            oracle("manual control lacks anti-buffering headers",
                   manual_headers.get("x_accel_buffering", "") != "no",
                   f"manual x-accel-buffering header: {manual_headers.get('x_accel_buffering') or 'absent'}")
        else:
            oracle("proxy scenario", False, "docker/nginx unavailable")

    finally:
        for proc in procs:
            proc.terminate()
        for proc in procs:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        if nginx_up:
            subprocess.run(["docker", "rm", "-f", NGINX_CONTAINER], capture_output=True)

    with open(RESULTS / "summary.csv", "w", encoding="utf-8") as fh:
        fh.write("metric,value\n")
        for key, value in rows:
            fh.write(f"{key},{value}\n")

    methodology = {
        "measuredAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "machine": os.environ.get("COMPUTERNAME", "unknown"),
        "python": sys.version.split()[0],
        "scenarios": ["normal", "heartbeat", "cancel", "proxy"],
        "upstream": "deterministic fake Responses API (offline, no OpenAI key)",
        "silenceSeconds": SILENCE_SECONDS,
        "oracles": oracles,
        "passed": all(o["passed"] for o in oracles),
    }
    with open(RESULTS / "methodology.json", "w", encoding="utf-8") as fh:
        json.dump(methodology, fh, indent=2)

    print(f"\n{sum(1 for o in oracles if o['passed'])}/{len(oracles)} oracles passed")
    return 0 if methodology["passed"] else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
