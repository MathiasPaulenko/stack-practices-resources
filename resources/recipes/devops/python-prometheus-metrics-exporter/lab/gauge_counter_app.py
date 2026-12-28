"""A Gauge misused as a request counter — and the two ways it lies.

lab_requests is a Gauge: traffic raises it (+2/s) and every ~10s a "correction"
subtracts 15 — the reason people reach for Gauge ("sometimes we subtract").
lab_requests_true is a Counter fed the same traffic, as the control.

Two measured failures against the lab Prometheus (compose.lab.yml):

  1. Restart: the gauge drops from ~90 to 0 and rate()/increase() stay positive
     and plausible — Prometheus silently absorbs the drop as a counter reset.
     Only resets()/delta() reveal what happened.
  2. Every legitimate decrement is also swallowed as a "reset": increase()
     re-counts the recovery as new requests, so reported traffic overshoots
     what the control Counter measured on identical load.

Run: PORT=8011 python lab/gauge_counter_app.py
"""

import os
import threading
import time

from prometheus_client import Counter, Gauge, start_http_server

REQUESTS = Gauge(
    "lab_requests",
    "Requests served — WRONG: this should be a Counter",
)
REQUESTS_TRUE = Counter(
    "lab_requests_true",
    "Requests served — control Counter on the same traffic",
)


def auto_traffic() -> None:
    """2 requests/s, with a -15 correction on the gauge every 10th second."""
    tick = 0
    while True:
        REQUESTS.inc(2)
        REQUESTS_TRUE.inc(2)
        tick += 1
        if tick % 10 == 0:
            REQUESTS.dec(15)
        time.sleep(1.0)


def main() -> None:
    port = int(os.environ.get("PORT", "8011"))
    start_http_server(port)
    threading.Thread(target=auto_traffic, daemon=True).start()
    print(f"gauge-as-counter on :{port}", flush=True)
    while True:
        time.sleep(60)


if __name__ == "__main__":
    main()
