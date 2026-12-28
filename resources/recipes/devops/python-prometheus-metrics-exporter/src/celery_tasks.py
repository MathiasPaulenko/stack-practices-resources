from celery import Celery
from celery.signals import worker_process_init
from prometheus_client import Counter, Histogram, start_http_server

app = Celery("tasks", broker="redis://localhost:6379")

TASK_COUNT = Counter(
    "celery_tasks_total", "Total Celery tasks", ["task_name", "status"]
)
TASK_DURATION = Histogram(
    "celery_task_duration_seconds", "Celery task duration", ["task_name"]
)


@worker_process_init.connect
def start_metrics_server(**_kwargs):
    start_http_server(8001)


@app.task(bind=True)
@TASK_DURATION.labels(task_name="process_order").time()
def process_order(self, order_id):
    try:
        # process order...
        TASK_COUNT.labels(task_name="process_order", status="success").inc()
    except Exception:
        TASK_COUNT.labels(task_name="process_order", status="failed").inc()
        raise
