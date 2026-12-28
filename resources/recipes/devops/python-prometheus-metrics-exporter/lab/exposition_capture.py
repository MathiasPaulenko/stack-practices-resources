"""Emit a deterministic Prometheus text-exposition payload for capture.

Feeds fixed observations into a fresh registry and prints generate_latest()
to stdout. Deterministic by construction: no clocks, no randomness, so the
output in lab/out/metrics-exposition.txt is byte-stable across runs.

Run: python lab/exposition_capture.py > lab/out/metrics-exposition.txt
"""

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)


def build_registry() -> CollectorRegistry:
    registry = CollectorRegistry()

    requests = Counter(
        "app_http_requests_total",
        "Total HTTP requests",
        ["method", "endpoint", "status"],
        registry=registry,
    )
    latency = Histogram(
        "app_request_duration_seconds",
        "HTTP request latency in seconds",
        ["endpoint"],
        buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
        registry=registry,
    )
    queue = Gauge(
        "app_queue_depth",
        "Items in the processing queue",
        ["queue_name"],
        registry=registry,
    )

    requests.labels(method="GET", endpoint="/api/users", status="200").inc(9)
    requests.labels(method="POST", endpoint="/api/orders", status="201").inc(3)
    requests.labels(method="POST", endpoint="/api/orders", status="500").inc(1)

    for value in (0.045, 0.12, 0.032, 0.61, 0.089):
        latency.labels(endpoint="/api/users").observe(value)

    queue.labels(queue_name="email").set(37)

    return registry


if __name__ == "__main__":
    import sys

    # *_created series embed a volatile generation timestamp; drop them so the
    # capture is byte-stable between runs.
    payload = generate_latest(build_registry()).decode()
    lines = [line for line in payload.splitlines() if "_created" not in line]
    sys.stdout.write("\n".join(lines) + "\n")
