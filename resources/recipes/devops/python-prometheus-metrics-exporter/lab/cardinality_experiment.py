"""Measure what label cardinality costs a real Prometheus server.

For each label-value count N, the driver restarts cardinality_app.py with
CARDINALITY=N, waits until Prometheus has scraped it, then reads back from
the lab Prometheus (compose.lab.yml, http://localhost:9090):

- scrape_samples_scraped{job="cardinality"}   — series per scrape
- scrape_duration_seconds{job="cardinality"}  — scrape latency
- prometheus_tsdb_head_series                 — total head series in TSDB
- process_resident_memory_bytes{job="prometheus"} — Prometheus RSS
- lab_exporter_rss_bytes                      — the exporter's own RSS
- exposition payload size, measured directly with a GET on /metrics

Output: lab/data/cardinality.csv

Requires: compose.lab.yml prometheus running, requests + psutil installed.
Run: python lab/cardinality_experiment.py
"""

import csv
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).parent
OUT = HERE / "data" / "cardinality.csv"
PROM = "http://localhost:9090"
APP_PORT = 8010
LEVELS = [10, 100, 1000, 10000, 50000]
SETTLE_SECONDS = 12  # ~4 scrapes at 3s interval


def prom_query(expr: str) -> float:
    r = requests.get(f"{PROM}/api/v1/query", params={"query": expr}, timeout=10)
    r.raise_for_status()
    result = r.json()["data"]["result"]
    return float(result[0]["value"][1]) if result else 0.0


def wait_for_app(timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if requests.get(f"http://localhost:{APP_PORT}/metrics", timeout=2).ok:
                return
        except requests.RequestException:
            pass
        time.sleep(0.4)
    raise RuntimeError(f"exporter on :{APP_PORT} never came up")


def wait_for_scrape(timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if prom_query('sum(scrape_samples_scraped{job="cardinality"})') > 0:
            return
        time.sleep(1.0)
    raise RuntimeError("Prometheus never scraped job=cardinality")


def main() -> None:
    app_script = HERE / "cardinality_app.py"
    rows = []

    for n in LEVELS:
        env = dict(os.environ, CARDINALITY=str(n), PORT=str(APP_PORT))
        proc = subprocess.Popen(
            [sys.executable, str(app_script)],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            wait_for_app()
            wait_for_scrape()
            time.sleep(SETTLE_SECONDS)

            payload = requests.get(
                f"http://localhost:{APP_PORT}/metrics", timeout=30
            ).content
            row = {
                "label_values": n,
                "samples_scraped": prom_query(
                    'sum(scrape_samples_scraped{job="cardinality"})'
                ),
                "payload_bytes": float(len(payload)),
                "scrape_seconds": prom_query(
                    'sum(scrape_duration_seconds{job="cardinality"})'
                ),
                "head_series_total": prom_query("prometheus_tsdb_head_series"),
                "prometheus_rss_bytes": prom_query(
                    'sum(process_resident_memory_bytes{job="prometheus"})'
                ),
                "exporter_rss_bytes": prom_query("lab_exporter_rss_bytes"),
            }
            rows.append(row)
            print(
                f"N={n:>6}  series={row['samples_scraped']:>7.0f}  "
                f"payload={row['payload_bytes']/1e6:.2f}MB  "
                f"scrape={row['scrape_seconds']*1000:.0f}ms  "
                f"prom_rss={row['prometheus_rss_bytes']/1e6:.1f}MB  "
                f"app_rss={row['exporter_rss_bytes']/1e6:.1f}MB",
                flush=True,
            )
        finally:
            proc.kill()
            proc.wait()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
