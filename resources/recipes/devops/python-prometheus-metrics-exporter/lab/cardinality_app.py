"""Exporter that emits a configurable number of label-value series.

CARDINALITY controls how many unique user_id values the gauge carries — the
exact anti-pattern every guide warns about, made measurable.

Run: CARDINALITY=1000 PORT=8010 python lab/cardinality_app.py
"""

import os
import time

import psutil
from prometheus_client import Gauge, start_http_server


def main() -> None:
    n = int(os.environ.get("CARDINALITY", "10"))
    port = int(os.environ.get("PORT", "8010"))

    active = Gauge(
        "lab_active_users",
        "Active users keyed by user id",
        ["user_id"],
    )
    for i in range(n):
        active.labels(user_id=f"user-{i:06d}").set(i % 7)

    # Client-side cost: this process's own RSS, computed at scrape time.
    Gauge(
        "lab_exporter_rss_bytes",
        "Resident memory of this exporter process",
    ).set_function(lambda: psutil.Process().memory_info().rss)

    start_http_server(port)
    print(f"serving {n} series on :{port}", flush=True)
    while True:
        time.sleep(60)


if __name__ == "__main__":
    main()
