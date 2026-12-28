# Exporter de métricas Prometheus en Python

Recursos companion de [Expón métricas de aplicación con Python y Prometheus](https://stackpractices.com/es/recipes/python-prometheus-metrics-exporter/).

## Ejemplos ejecutables (`src/`)

Cada bloque de código de la página vive aquí verbatim, ejercitado por `tests/`.

- `src/basic_metrics.py` — exporter en un archivo: Counter, Gauge, Histogram + `start_http_server`
- `src/flask_integration.py` — hooks de Flask + `make_wsgi_app` montado en `/metrics`
- `src/fastapi_integration.py` — middleware de FastAPI + `make_asgi_app`
- `src/django_middleware.py` — middleware de Django plano + vista (sin django-prometheus)
- `src/celery_tasks.py` — tareas instrumentadas + `/metrics` iniciado dentro del worker
- `src/multiproc_metrics.py` — `PROMETHEUS_MULTIPROC_DIR` + `MultiProcessCollector` para Gunicorn/uWSGI
- `src/pushgateway_job.py` — push de métricas para jobs que terminan
- `src/timing_helpers.py` — decorador `.time()` y context manager
- `src/custom_collector.py` — collector que lee valores frescos de una fuente externa en cada scrape
- `src/summary_metric.py` — Summary para percentiles por instancia
- `prometheus.yml`, `docker-compose.yml` — config de scrape + stack Prometheus/Grafana

## Inicio rápido

```bash
pip install -r src/requirements.txt
python src/basic_metrics.py
# abrir http://localhost:8000/metrics
```

```bash
python -m pytest tests/   # ejercita cada archivo de ejemplo
```

## Laboratorio de medición (`lab/`)

Los números de la página salen de estos experimentos reproducibles, no de memoria.

| Artefacto | Qué mide | Cómo regenerarlo |
| --- | --- | --- |
| `lab/out/metrics-exposition.txt` | exposición de texto determinista | `python lab/exposition_capture.py > lab/out/metrics-exposition.txt` |
| `lab/out/bucket-misalignment.txt` | buckets por defecto vs ajustados al SLO en latencia sub-ms | `python lab/bucket_demo.py > lab/out/bucket-misalignment.txt` |
| `lab/data/cardinality.csv` | costo en series/scrape de una etiqueta con N=10..50k | `docker compose -f lab/compose.lab.yml up -d`, luego `python lab/cardinality_experiment.py` |
| `lab/out/gauge-counter-rate.txt` | resets()/delta()/increase() sobre un gauge-como-counter vs un Counter de control | mismo compose, luego `python lab/gauge_counter_experiment.py` |
| `lab/out/multiproc-plain.txt`, `multiproc-aggregated.txt` | split-brain con 3 workers vs MultiProcessCollector | `bash lab/multiproc_experiment.sh` (construye una imagen Docker) |
| `lab/out/tsdb-status.txt` | `/api/v1/status/tsdb` tras la corrida de cardinalidad — 50k series aún residentes en el head | capturado con `curl localhost:9090/api/v1/status/tsdb` con el stack del lab arriba |
| `lab/out/pushgateway-gateway.txt` | lo que sirve el Pushgateway tras el push de `src/pushgateway_job.py` | `docker compose -f lab/compose.lab.yml up -d pushgateway`, luego `bash lab/pushgateway_capture.sh` |
| `lab/charts/*.svg` | las cuatro figuras de la página (EN/ES, desktop/móvil) | `python lab/build_charts.py` |

El Prometheus del lab es un contenedor desechable (`prom/prometheus:v3.0.1`,
retención de 1h, scrape cada 3s) definido en `lab/compose.lab.yml` — no
reemplaza al `docker-compose.yml` para lectores. El mismo compose lleva un
servicio `pushgateway` (`prom/pushgateway:v1.11.0`) para la captura del
gateway.

Nota: los tiempos de scrape y deltas de RSS de `cardinality.csv` dependen del
host; regenerarlos en otra máquina produce números distintos pero con la misma
dirección.

## Licencia

MIT
