import os

from flask import Flask, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    generate_latest,
    multiprocess,
)

app = Flask(__name__)

REQUESTS = Counter("app_requests_total", "Requests handled")
IN_PROGRESS = Gauge(
    "app_requests_in_progress",
    "Requests currently being handled",
    # Sum across live workers only; dead workers' gauges are ignored.
    multiprocess_mode="livesum",
)


@app.get("/work")
def work():
    IN_PROGRESS.inc()
    try:
        REQUESTS.inc()
        return {"worker_pid": os.getpid()}
    finally:
        IN_PROGRESS.dec()


@app.get("/metrics")
def metrics():
    if os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
        # Build the registry inside the request so the MultiProcessCollector
        # is its only collector — registering app metrics here duplicates them.
        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)
        payload = generate_latest(registry)
    else:
        payload = generate_latest()  # default REGISTRY — this process only
    return Response(payload, mimetype=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
