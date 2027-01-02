"""Terminal demo: streaming tokens, client close, upstream cancellation proof.

Drives the real relay against the deterministic fake upstream with slowed-down
token timing so a viewer can follow the stream live. Prints tokens as they
arrive, closes the client stream after 3 tokens, then prints the upstream
server-side records proving the generation stopped, with the measured latency.

This is the exact scene captured by captures/llm-streaming-cancel-demo.tape.
Everything runs offline; no OpenAI key needed.
"""

import asyncio
import json
import subprocess
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"

UPSTREAM_PORT = 8787
RELAY_PORT = 8788
DEMO_TOKEN_DELAY = "0.55"  # slowed so the stream is watchable; same code path


def start(name: str, module: str, port: int, env: dict) -> subprocess.Popen:
    import os
    log_file = open(RESULTS / f"{name}-demo.log", "w", encoding="utf-8")
    return subprocess.Popen(
        [str(PYTHON), "-m", "uvicorn", f"{module}:app", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT, env={**os.environ, **env}, stdout=log_file, stderr=subprocess.STDOUT,
    )


async def wait_ready(url: str, timeout: float = 15) -> None:
    deadline = time.time() + timeout
    async with httpx.AsyncClient() as client:
        while time.time() < deadline:
            try:
                await client.get(url, timeout=1)
                return
            except httpx.TransportError:
                await asyncio.sleep(0.25)
    raise RuntimeError(f"{url} did not start")


async def main() -> None:
    upstream_log = RESULTS / "demo-upstream-log.jsonl"
    if upstream_log.exists():
        upstream_log.unlink()

    procs = [
        start("upstream", "fake_upstream", UPSTREAM_PORT,
              {"UPSTREAM_LOG": str(upstream_log), "UPSTREAM_LONG_TOKEN_DELAY": DEMO_TOKEN_DELAY}),
        start("relay", "server", RELAY_PORT,
              {"OPENAI_BASE_URL": f"http://127.0.0.1:{UPSTREAM_PORT}/v1", "OPENAI_API_KEY": "fake"}),
    ]
    try:
        await wait_ready(f"http://127.0.0.1:{UPSTREAM_PORT}/v1/responses")
        await wait_ready(f"http://127.0.0.1:{RELAY_PORT}/chat/stream")

        print("$ POST /chat/stream  (message: 'long generation — demo')")
        print()
        tokens = 0
        close_epoch = None
        buffer = ""
        async with httpx.AsyncClient() as client:
            async with client.stream(
                "POST", f"http://127.0.0.1:{RELAY_PORT}/chat/stream",
                json={"message": "long generation — demo"}, timeout=20,
            ) as resp:
                async for chunk in resp.aiter_text():
                    buffer += chunk
                    while "\n\n" in buffer:
                        frame, _, buffer = buffer.partition("\n\n")
                        event_name = "message"
                        data_lines = []
                        for line in frame.split("\n"):
                            if line.startswith("event:"):
                                event_name = line[6:].strip()
                            elif line.startswith("data:"):
                                data_lines.append(line[5:].lstrip())
                        if not data_lines:
                            continue
                        payload = json.loads("\n".join(data_lines))
                        if event_name == "token":
                            tokens += 1
                            print(payload["text"], end="", flush=True)
                            if tokens >= 3:
                                close_epoch = time.time()
                                await resp.aclose()
                                break
                    if close_epoch:
                        break

        print()
        print()
        print(f"--- client closed the connection after {tokens} tokens ---")
        await asyncio.sleep(0.8)  # let the cancellation chain reach the upstream log

        records = [json.loads(l) for l in upstream_log.read_text(encoding="utf-8").splitlines() if l.strip()]
        cancelled = next((r for r in records if r["event"] == "upstream_cancelled"), None)
        if cancelled and close_epoch:
            latency_ms = round((cancelled["ts"] - close_epoch) * 1000, 1)
            print()
            print("upstream server log:")
            print(f'  upstream_cancelled  tokens_emitted={cancelled["tokens_emitted"]} '
                  f'tokens_total={cancelled["tokens_total"]}')
            print()
            print(f"upstream noticed {latency_ms} ms after the client close — "
                  f"generation stopped at {cancelled['tokens_emitted']}/{cancelled['tokens_total']} tokens")
        else:
            print("ERROR: upstream cancellation not observed")
    finally:
        for proc in procs:
            proc.terminate()
        for proc in procs:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    asyncio.run(main())
