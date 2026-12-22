# celery_app.py — Hardened Celery application configured for Redis broker and backend.
from celery import Celery
from celery.schedules import crontab

app = Celery(
    'myapp',
    broker='redis://localhost:6379/0',
    backend='redis://localhost:6379/1',
)

app.conf.update(
    # Serialization security
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],

    # Timezone consistency
    timezone='UTC',
    enable_utc=True,

    # Reliability flags
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,

    # Visibility timeout: must exceed task_time_limit to prevent phantom retries.
    # 43200 seconds = 12 hours (default in Redis is 3600s / 1 hour).
    broker_transport_options={'visibility_timeout': 43200},

    # Result backend lifecycle: purge results after 1 hour
    result_expires=3600,
    task_track_started=True,

    # Execution time boundaries: soft raises SoftTimeLimitExceeded, hard kills process
    task_soft_time_limit=240,
    task_time_limit=300,
)

# Global task retry defaults belong in task_annotations.
# Celery 5.x does NOT support task_default_retry_delay in app.conf.
app.conf.task_annotations = {
    '*': {'max_retries': 3, 'default_retry_delay': 60},
}

# Dedicated queue routing for priority simulation
app.conf.task_routes = {
    'tasks.send_email': {'queue': 'notifications'},
    'tasks.process_audit_log': {'queue': 'bulk'},
    'tasks.generate_report': {'queue': 'reports'},
    'tasks.send_report_email': {'queue': 'notifications'},
    'tasks.summarize_reports': {'queue': 'reports'},
}

# Periodic task schedules for Celery Beat (run exactly ONE beat instance)
app.conf.beat_schedule = {
    'daily-report': {
        'task': 'tasks.generate_report',
        'schedule': crontab(hour=6, minute=0),
        'args': ('daily', {'id': 'sched-001', 'date': 'today'}),
    },
    'hourly-health-check': {
        'task': 'tasks.process_audit_log',
        'schedule': 3600.0,
        'args': ([{'event': 'heartbeat', 'source': 'beat'}],),
    },
}

# Eager task registration: lazy autodiscovery cannot resolve flat modules
# when the worker boots through the celery console script outside a package.
import tasks  # noqa: F401  (circular-safe: `app` is already defined here)
