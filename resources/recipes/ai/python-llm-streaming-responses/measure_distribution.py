"""Distribution harness: repeated timing runs for cancellation and first token.

The main harness (measure_stream.py) proves behaviors in a single pass. This
script answers the statistical question the audit asked for: how those timings
distribute across 20+ repetitions. It reuses the same servers and measures:

- cancel latency: client close -> upstream observes disconnect, per rep
- first visible token: direct relay vs nginx-proxied vs manual control

Writes results/raw/dist-cancel.jsonl, results/raw/dist-firsttoken.jsonl and
results/distribution.csv with median/p95/min/max per experiment. Exit code is
non-zero if any oracle fails. Fully offline against the deterministic fake.

Request pairing: every rep embeds a unique marker ("long generation repNN") in
the message, which the fake upstream echoes in its upstream_request log record,
so each cancellation is paired to exactly one upstream generation.
"""

import asyncio
import json
import statistics
import subprocess
import time
from pathlib import Path

import httpx

from measure_stream import (
    MANUAL_PORT,
    NGINX_CONTAINER,
    NGINX_PORT,
    RAW,
    RELAY_PORT,
    RESULTS,
    ROOT,
    SSEClientParser,
    UPSTREAM_PORT,
    read_upstream_log,
    start_nginx,
    start_process,
    wait_ready,
)

CANCEL_REPS = 20
FIRSTTOKEN_REPS = 20
WARMUP_REPS = 2


def write_jsonl(name: str, records: list[dict]) -> None:
    path = RAW / name
    with open(path, "w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec) + "\n")


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    rank = (len(ordered) - 1) * pct / 100
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    frac = rank - low
    return round(ordered[low] + (ordered[high] - ordered[low]) * frac, 2)


async def measure_cancel_rep(client: httpx.AsyncClient, url: str, rep: int) -> dict | None:
    """Close after 3 tokens; return cancel latency in ms paired by rep marker."""
    marker = f"long generation rep{rep:02d}"
    parser = SSEClientParser()
    tokens = 0
    close_epoch = None
    async with client.stream("POST", url, json={"message": marker}, timeout=15) as resp:
        async for chunk in resp.aiter_text():
            for frame in parser.feed(chunk):
                if frame["comment"] or not frame["data"]:
                    continue
                if frame["event"] == "token":
                    tokens += 1
                    if tokens >= 3:
                        close_epoch = time.time()
                        await resp.aclose()
                        break
            if close_epoch:
                break
        if close_epoch is None:
            return None

    # poll the upstream log for the cancellation of THIS rep's generation
    deadline = time.time() + 5
    while time.time() < deadline:
        up = read_upstream_log()
        reqs = [r for r in up if r["event"] == "upstream_request" and f"rep{rep:02d}" in r.get("markers", "")]
        if reqs:
            req = reqs[-1]
            cancels = [r for r in up if r["event"] == "upstream_cancelled" and r["ts"] >= req["ts"]]
            if cancels:
                evt = cancels[0]
                return {
                    "rep": rep,
                    "latency_ms": round((evt["ts"] - close_epoch) * 1000, 2),
                    "tokens_emitted": evt["tokens_emitted"],
                    "tokens_total": evt["tokens_total"],
                }
        await asyncio.sleep(0.15)
    return {"rep": rep, "latency_ms": None, "error": "upstream cancel not observed"}


async def measure_first_token(client: httpx.AsyncClient, url: str) -> float:
    parser = SSEClientParser()
    t0 = time.time()
    async with client.stream("POST", url, json={"message": "hello"}, timeout=15) as resp:
        async for chunk in resp.aiter_text():
            for frame in parser.feed(chunk):
                if frame["comment"] or not frame["data"]:
                    continue
                if frame["event"] == "token":
                    first = round(time.time() - t0, 4)
                    await resp.aclose()
                    return first
    return -1.0


async def main() -> int:
    upstream_log = RESULTS / "upstream-log.jsonl"
    if upstream_log.exists():
        upstream_log.unlink()

    env_up = {"UPSTREAM_LOG": str(upstream_log)}
    env_relay = {
        "OPENAI_BASE_URL": f"http://127.0.0.1:{UPSTREAM_PORT}/v1",
        "OPENAI_API_KEY": "fake",
    }
    procs = [
        start_process("dist-upstream", "fake_upstream", UPSTREAM_PORT, env_up),
        start_process("dist-relay", "server", RELAY_PORT, env_relay),
        start_process("dist-manual", "manual_server", MANUAL_PORT, env_relay),
    ]
    nginx_up = start_nginx()

    oracles = []

    def oracle(name: str, passed: bool, detail: str) -> None:
        oracles.append({"oracle": name, "passed": bool(passed), "detail": detail})
        print(f"{'PASS' if passed else 'FAIL'}  {name}: {detail}")

    rows = []
    try:
        await wait_ready(f"http://127.0.0.1:{UPSTREAM_PORT}/v1/responses")
        await wait_ready(f"http://127.0.0.1:{RELAY_PORT}/chat/stream")
        relay = f"http://127.0.0.1:{RELAY_PORT}/chat/stream"
        nginx_native = f"http://127.0.0.1:{NGINX_PORT}/native/chat/stream"
        manual = f"http://127.0.0.1:{MANUAL_PORT}/chat/stream"

        async with httpx.AsyncClient() as client:
            # warmup: server/connection cold-start noise stays out of the sample.
            # every measured path gets warmed, otherwise the first rep of a cold
            # path shows up as a fake tail-latency outlier.
            warm_paths = [relay, manual]
            if nginx_up:
                warm_paths.append(nginx_native)
            for url in warm_paths:
                for _ in range(WARMUP_REPS):
                    await measure_first_token(client, url)

            # --- Experiment 1: cancellation latency distribution ---------
            cancel_records = []
            for rep in range(CANCEL_REPS):
                rec = await measure_cancel_rep(client, relay, rep)
                if rec:
                    cancel_records.append(rec)
                await asyncio.sleep(0.3)  # let the cancel chain settle between reps
            write_jsonl("dist-cancel.jsonl", cancel_records)

            latencies = [r["latency_ms"] for r in cancel_records if r.get("latency_ms") is not None]
            emitted = [r["tokens_emitted"] for r in cancel_records if "tokens_emitted" in r]
            oracle("cancel distribution sample complete",
                   len(latencies) == CANCEL_REPS,
                   f"{len(latencies)}/{CANCEL_REPS} reps measured")
            if latencies:
                med = percentile(latencies, 50)
                p95 = percentile(latencies, 95)
                rows += [
                    ("cancel.latency_median_ms", med),
                    ("cancel.latency_p95_ms", p95),
                    ("cancel.latency_min_ms", min(latencies)),
                    ("cancel.latency_max_ms", max(latencies)),
                    ("cancel.reps", len(latencies)),
                    ("cancel.tokens_emitted_median", statistics.median(emitted)),
                ]
                oracle("cancel latency p95 bounded", p95 < 100,
                       f"median {med}ms, p95 {p95}ms over {len(latencies)} reps")
                oracle("cancel stops generation every rep",
                       all(e < 40 for e in emitted) and len(emitted) == CANCEL_REPS,
                       f"tokens emitted per rep: median {statistics.median(emitted)}/40, "
                       f"max {max(emitted)}/40")

            # --- Experiment 2: first visible token distribution ----------
            paths = {"direct": relay, "manual_direct": manual}
            if nginx_up:
                paths["nginx"] = nginx_native
            firsttoken_records = []
            for rep in range(FIRSTTOKEN_REPS):
                rec = {"rep": rep}
                for label, url in paths.items():
                    rec[label] = await measure_first_token(client, url)
                firsttoken_records.append(rec)
            write_jsonl("dist-firsttoken.jsonl", firsttoken_records)

            for label in paths:
                values = [r[label] * 1000 for r in firsttoken_records if r[label] > 0]
                if not values:
                    oracle(f"first token {label} measured", False, "no valid samples")
                    continue
                med = percentile(values, 50)
                p95 = percentile(values, 95)
                rows += [
                    (f"firsttoken.{label}_median_ms", med),
                    (f"firsttoken.{label}_p95_ms", p95),
                    (f"firsttoken.{label}_min_ms", round(min(values), 1)),
                    (f"firsttoken.{label}_max_ms", round(max(values), 1)),
                ]
                print(f"INFO  first token {label}: median {med}ms, p95 {p95}ms "
                      f"(min {round(min(values), 1)}, max {round(max(values), 1)})")

            direct_vals = [r["direct"] * 1000 for r in firsttoken_records if r["direct"] > 0]
            if "nginx" in paths:
                nginx_vals = [r["nginx"] * 1000 for r in firsttoken_records if r["nginx"] > 0]
                oracle("nginx adds no meaningful first-token penalty",
                       bool(nginx_vals) and percentile(nginx_vals, 95) < percentile(direct_vals, 95) + 150,
                       f"nginx p95 {percentile(nginx_vals, 95)}ms vs direct p95 "
                       f"{percentile(direct_vals, 95)}ms over {len(nginx_vals)} reps")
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

    with open(RESULTS / "distribution.csv", "w", encoding="utf-8") as fh:
        fh.write("metric,value\n")
        for key, value in rows:
            fh.write(f"{key},{value}\n")

    methodology_path = RESULTS / "methodology.json"
    if methodology_path.exists():
        methodology = json.loads(methodology_path.read_text(encoding="utf-8"))
    else:
        methodology = {"oracles": []}
    methodology["distribution"] = {
        "cancelReps": CANCEL_REPS,
        "firstTokenReps": FIRSTTOKEN_REPS,
        "warmupReps": WARMUP_REPS,
        "oracles": oracles,
        "passed": all(o["passed"] for o in oracles),
    }
    methodology_path.write_text(json.dumps(methodology, indent=2), encoding="utf-8")

    passed = sum(1 for o in oracles if o["passed"])
    print(f"\n{passed}/{len(oracles)} distribution oracles passed")
    return 0 if all(o["passed"] for o in oracles) else 1


if __name__ == "__main__":
    import sys
    sys.exit(asyncio.run(main()))
