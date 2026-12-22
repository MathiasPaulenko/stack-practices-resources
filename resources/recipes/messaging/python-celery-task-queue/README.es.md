# Cola de Tareas Robusta con Python Celery y Redis — Archivos de Acompañamiento

Archivos ejecutables de producción que acompañan a la receta
[Distribuir Tareas en Background con Python Celery y Redis](https://stackpractices.com/es/recipes/python-celery-task-queue/).

| Archivo | Propósito |
| --- | --- |
| `celery_app.py` | App Celery de producción: Redis broker DB 0, backend DB 1, `visibility_timeout=43200`, `worker_prefetch_multiplier=1`, `acks_late=True`, anotaciones de reintentos y programación Beat. |
| `tasks.py` | Tareas de producción: `send_email` con backoff exponencial y jitter, `process_audit_log` con `ignore_result=True`, `generate_report`, `send_report_email` (destino de chain) y `summarize_reports` (callback de chord). |
| `test_workflow.py` | Suite de pruebas unitarias en modo eager: valida banderas de configuración, ejecución de tareas, cadenas secuenciales y chords paralelos. |
| `simulate_prefetch_benchmark.py` | Benchmark de simulación que verifica el impacto de latencia entre `worker_prefetch_multiplier=4` y `worker_prefetch_multiplier=1`. |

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

### 3. Ejecutar el benchmark de inanición por prefetch

```bash
python simulate_prefetch_benchmark.py
```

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
