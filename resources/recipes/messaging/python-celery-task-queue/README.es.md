# Cola de Tareas Robusta con Python Celery y Redis — Archivos de Acompañamiento

Archivos ejecutables de producción que acompañan a la receta
[Distribuir Tareas en Background con Python Celery y Redis](https://stackpractices.com/es/recipes/python-celery-task-queue/).

| Archivo | Propósito |
| --- | --- |
| `celery_app.py` | App Celery de producción: Redis broker DB 0, backend DB 1, `visibility_timeout=43200`, `worker_prefetch_multiplier=1`, `acks_late=True`, anotaciones de reintentos y programación Beat. |
| `tasks.py` | Tareas de producción: `send_email` con backoff exponencial y jitter, `process_audit_log` con `ignore_result=True`, `generate_report`, `send_report_email` (destino de chain) y `summarize_reports` (callback de chord). |
| `test_workflow.py` | Suite de pruebas unitarias en modo eager: valida banderas de configuración, ejecución de tareas, cadenas secuenciales y chords paralelos. |
| `bench_tasks.py` | App Celery mínima para el laboratorio de medición: las tareas registran sus propias ventanas de ejecución y el nodo worker dentro del cuerpo de la tarea. |
| `measure_prefetch_real.py` | Medición real del acaparamiento por prefetch: ejecuta el lote contra workers Celery en vivo con Redis y escribe `prefetch-real-results.json`. Dos experimentos — control de instancia única (sin inanición dentro de un worker) y scale-out con instancia congestionada (el peligro real). |
| `measure_result_memory.py` | Medición real de memoria del result backend: 2.000 tareas con resultados vs `ignore_result=True`, escribiendo `result-memory-results.json`. |
| `prefetch-real-results.json` | Dataset versionado de la medición de prefetch (mediana de 3 corridas por escenario, Celery 5.7.0, Redis 8.12). |
| `result-memory-results.json` | Dataset versionado de la medición de memoria (336 bytes por clave de resultado, crecimiento cero con `ignore_result`). |
| `render_prefetch_svgs.py` | Regenera los SVG de timeline del acaparamiento (desktop/móvil, EN/ES) estrictamente desde el dataset — cero literales de medición hardcodeados. |
| `capture_tasks.py` | Módulo de soporte para la captura de evidencia (no es arnés de producción): importa todas las tareas de producción y añade `exploding_report`, la tarea deliberadamente fallida del experimento de chord. |
| `capture_live_evidence.py` | Captura salida verbatim de comandos contra un despliegue en vivo (backlog, `inspect active`/`reserved`, conteo de claves de resultados, estados del chord fallido y líneas del log del worker) en `results/live-capture.json`. Corre dentro del lab Docker. |
| `render_live_gifs.py` | Regenera las reproducciones animadas de terminal (`celery-redis-inspection-live*.gif`, `celery-chord-failure-live*.gif`, EN/ES) estrictamente desde `results/live-capture.json`, con paso de optimización inter-frame lossless de ffmpeg. |
| `results/live-capture.json` | Dataset versionado de captura verbatim: stdout real de cada comando mostrado en las reproducciones. |
| `results/celery-flower-dashboard.png` / `results/celery-flower-tasks.png` | Capturas reales de Flower con este arnés corriendo en Docker y eventos habilitados — el historial muestra la fila roja de `exploding_report` del chord fallido. |

## Inicio Rápido

### 1. Instalar dependencias y arrancar Redis

```bash
pip install 'celery[redis]' flower
docker run -d --name redis-celery -p 6379:6379 redis:alpine
```

### 2. Ejecutar la suite de pruebas de verificación

```bash
python test_workflow.py
```

### 3. Reproducir la medición de acaparamiento (laboratorio Docker)

```bash
docker network create celery-bench-net
docker run -d --name bench-redis --network celery-bench-net redis:alpine
docker run -d --name bench-lab --network celery-bench-net -v "%cd%:/lab" python:3.13-alpine sleep infinity
docker exec bench-lab pip install 'celery[redis]'
docker exec -e REDIS_HOST=bench-redis bench-lab python /lab/measure_prefetch_real.py
docker exec -e REDIS_HOST=bench-redis bench-lab python /lab/measure_result_memory.py
```

Los scripts de medición escriben `prefetch-real-results.json` y
`result-memory-results.json`; `python render_prefetch_svgs.py` reconstruye
los SVG de timeline desde el dataset.

### 3b. Reproducir las capturas de terminal en vivo

Con el mismo lab corriendo, la captura de evidencia arranca un worker con `-E`
(eventos de tarea para Flower), dispara cargas reales y graba salida verbatim:

```bash
docker exec bench-lab python /lab/capture_live_evidence.py
python render_live_gifs.py   # en el host: necesita Pillow y ffmpeg
```

Flower mismo es un comando contra el mismo broker
(`celery -A celery_app flower --port=5555`); las capturas PNG en `results/`
se tomaron con un lote de chains y chords más un chord deliberadamente
fallido en vuelo.

Nota: el retirado `simulate_prefetch_benchmark.py` fue eliminado después de
que la medición real falseara su modelo — dentro de una instancia los mensajes
prefetcheados no quedan fijados a procesos hijo, así que la inanición que
simulaba no existe en Celery 5.x. El acaparamiento es entre instancias y solo
la medición en vivo lo captura.

### 4. Arrancar Worker y Beat en producción

```bash
# Arrancar worker con scheduling equitativo y concurrencia=4.
# La lista -Q es obligatoria: las tareas se enrutan a colas con nombre
# y un worker solo consume las colas que se le asignan explícitamente.
celery -A celery_app worker --loglevel=info --concurrency=4 -O fair -Q celery,notifications,reports,bulk

# Arrancar planificador Beat (ejecutar en exactamente UN solo nodo)
celery -A celery_app beat --loglevel=info

# Iniciar panel de monitoreo Flower
celery -A celery_app flower --port=5555
```
