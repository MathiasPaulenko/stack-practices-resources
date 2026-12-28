"""Reproduce what a gauge-as-counter does to PromQL, with a control Counter.

Timeline against the lab Prometheus (compose.lab.yml), scrape_interval=3s:

  1. Start gauge_counter_app.py — gauge and control counter climb ~50s.
     The gauge also takes a -15 "correction" every 10s (legitimate decrements,
     the thing a Counter cannot express).
  2. Kill it. Restart a fresh process — both metrics return to 0.
  3. Let the new process climb ~55s.
  4. Query:
     - raw query_range of lab_requests around the restart (the drop is visible)
     - delta(lab_requests[20s]) straddling the restart -> negative
     - resets() on both metrics -> restart + every legit decrement vs restart only
     - increase() on both metrics -> the gauge overshoots the control because
       each decrement is re-counted as reset + new increments
     - rate() -> stays positive and plausible: the restart is invisible

Output: lab/out/gauge-counter-rate.txt

Requires: compose.lab.yml prometheus running, requests installed.
Run: python lab/gauge_counter_experiment.py
"""

import json
import subprocess
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).parent
OUT = HERE / "out" / "gauge-counter-rate.txt"
PROM = "http://localhost:9090"
APP_PORT = "8011"
UP_SECONDS = 50
DOWN_GAP = 8
SECOND_LEG = 55


def query(expr: str, at: float | None = None) -> list:
    params = {"query": expr}
    if at is not None:
        params["time"] = at
    r = requests.get(f"{PROM}/api/v1/query", params=params, timeout=10)
    r.raise_for_status()
    return r.json()["data"]["result"]


def scalar(result: list) -> str:
    return result[0]["value"][1] if result else "no data"


def query_range(expr: str, start: float, end: float, step: int = 3) -> list:
    r = requests.get(
        f"{PROM}/api/v1/query_range",
        params={"query": expr, "start": start, "end": end, "step": step},
        timeout=10,
    )
    r.raise_for_status()
    return r.json()["data"]["result"]


def start_app() -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, str(HERE / "gauge_counter_app.py")],
        env={**__import__("os").environ, "PORT": APP_PORT},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> None:
    proc = start_app()
    print(f"phase 1: gauge + control climbing for {UP_SECONDS}s", flush=True)
    time.sleep(UP_SECONDS)

    t_reset = time.time()
    proc.kill()
    proc.wait()
    print("phase 2: process killed — restarting (both metrics return to 0)", flush=True)
    time.sleep(DOWN_GAP)

    proc = start_app()
    time.sleep(SECOND_LEG)

    series = query_range(
        "lab_requests", t_reset - 50, t_reset + 60, step=3
    )
    delta = query("delta(lab_requests[20s])", at=t_reset + 14)
    # prometheus_client exports a Counter with the _total suffix.
    resets_gauge = query("resets(lab_requests[110s])")
    resets_true = query("resets(lab_requests_true_total[110s])")
    increase_gauge = query("increase(lab_requests[110s])")
    increase_true = query("increase(lab_requests_true_total[110s])")
    rate = query("rate(lab_requests[45s])")

    proc.kill()
    proc.wait()

    lines = [
        "Raw series around the restart (Prometheus query_range, step=3s):",
    ]
    if series:
        for ts, val in series[0]["values"]:
            lines.append(f"  {time.strftime('%H:%M:%S', time.localtime(ts))}  {val}")
    lines += [
        "",
        "delta(lab_requests[20s]) evaluated ~14s after the restart — no reset",
        "correction, so the raw drop surfaces as a negative delta:",
        f"  {scalar(delta)}",
        "",
        "resets() over the whole run — the restart plus every legitimate",
        "-15 decrement, each counted as a counter reset:",
        f"  lab_requests (gauge):        {scalar(resets_gauge)}",
        f"  lab_requests_true (counter): {scalar(resets_true)}",
        "",
        "increase() over the whole run — identical traffic, two metric types.",
        "The gauge overshoots because each -15 drop + recovery is re-counted",
        "as new increments:",
        f"  lab_requests (gauge):        {scalar(increase_gauge)}",
        f"  lab_requests_true (counter): {scalar(increase_true)}",
        "",
        "rate(lab_requests[45s]) right after the second leg — positive and",
        "plausible. The restart is invisible to rate()/increase():",
        json.dumps(rate, indent=2),
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
