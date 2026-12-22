# capture_tasks.py — Evidence-capture support module (not part of the production harness).
# Imports the full production harness and adds one deliberately failing task so the
# chord-failure experiment can be captured live. Workers for evidence capture are
# started with `-A capture_tasks`; production workers use `-A celery_app`.
import tasks  # noqa: F401  (registers every production task on the shared app)
from celery_app import app


@app.task
def exploding_report(report_type: str) -> None:
    """Always raises: stands in for a header task that fails inside a chord."""
    raise ValueError(f'boom-{report_type}')
