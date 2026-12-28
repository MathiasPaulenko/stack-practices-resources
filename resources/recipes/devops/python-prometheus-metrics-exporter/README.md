# Python Prometheus Metrics Exporter

Companion resources for [Expose Custom Application Metrics with Python and Prometheus](https://stackpractices.com/recipes/python-prometheus-metrics-exporter/).

## Runnable examples (`src/`)

Every code block on the page lives here verbatim, exercised by `tests/`.

- `src/basic_metrics.py` — one-file exporter: Counter, Gauge, Histogram + `start_http_server`
- `src/flask_integration.py` — Flask hooks + `make_wsgi_app` mounted at `/metrics`
- `src/fastapi_integration.py` — FastAPI middleware + `make_asgi_app`
- `src/django_middleware.py` — plain Django middleware + view (no django-prometheus)
- `src/celery_tasks.py` — instrumented tasks + `/metrics` started inside the worker
- `src/multiproc_metrics.py` — `PROMETHEUS_MULTIPROC_DIR` + `MultiProcessCollector` for Gunicorn/uWSGI
- `src/pushgateway_job.py` — push metrics for jobs that exit
- `src/timing_helpers.py` — `.time()` decorator and context manager
- `src/custom_collector.py` — collector pulling fresh values from an external source at scrape time
- `src/summary_metric.py` — Summary for per-instance percentiles
- `prometheus.yml`, `docker-compose.yml` — scrape config + Prometheus/Grafana stack

## Quick start

```bash
pip install -r src/requirements.txt
python src/basic_metrics.py
# open http://localhost:8000/metrics
```

```bash
python -m pytest tests/   # exercises every example file
```

## Measurement lab (`lab/`)

The page's numbers come from these reproducible experiments — not from memory.

| Artifact | What it measures | How to regenerate |
| --- | --- | --- |
| `lab/out/metrics-exposition.txt` | deterministic text exposition | `python lab/exposition_capture.py > lab/out/metrics-exposition.txt` |
| `lab/out/bucket-misalignment.txt` | default vs SLO-matched buckets on sub-ms latency | `python lab/bucket_demo.py > lab/out/bucket-misalignment.txt` |
| `lab/data/cardinality.csv` | series/scrape cost of one label at N=10..50k | `docker compose -f lab/compose.lab.yml up -d`, then `python lab/cardinality_experiment.py` |
| `lab/out/gauge-counter-rate.txt` | resets()/delta()/increase() on a gauge-as-counter vs control Counter | same compose, then `python lab/gauge_counter_experiment.py` |
| `lab/out/multiproc-plain.txt`, `multiproc-aggregated.txt` | 3-worker split-brain vs MultiProcessCollector | `bash lab/multiproc_experiment.sh` (builds a Docker image) |
| `lab/out/tsdb-status.txt` | `/api/v1/status/tsdb` after the cardinality run — 50k series still resident in head | captured via `curl localhost:9090/api/v1/status/tsdb` while the lab stack is up |
| `lab/out/pushgateway-gateway.txt` | what the Pushgateway serves after `src/pushgateway_job.py` pushes | `docker compose -f lab/compose.lab.yml up -d pushgateway`, then `bash lab/pushgateway_capture.sh` |
| `lab/charts/*.svg` | the four figures on the page (EN/ES, desktop/mobile) | `python lab/build_charts.py` |

The lab Prometheus is a throwaway container (`prom/prometheus:v3.0.1`, 1h
retention, 3s scrape interval) defined in `lab/compose.lab.yml` — it never
replaces the reader-facing `docker-compose.yml`. The same compose file also
carries a `pushgateway` service (`prom/pushgateway:v1.11.0`) for the
pushgateway capture.

Note: scrape timings and RSS deltas in `cardinality.csv` depend on the host;
regenerating on another machine will produce different but directionally
identical numbers.

## License

MIT
