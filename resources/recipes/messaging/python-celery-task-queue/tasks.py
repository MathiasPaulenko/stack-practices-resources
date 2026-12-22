# tasks.py — Production task definitions: retries, ignore_result, chains, and chords.
import logging
import time
from typing import Any, Dict, List

from celery import chain, chord, group
from celery_app import app

logger = logging.getLogger(__name__)


def connect_smtp_stub():
    """Mock connection for verification and testing."""
    class SmtpStub:
        def sendmail(self, to: str, subject: str, body: str):
            return True
    return SmtpStub()


@app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(ConnectionError, TimeoutError),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
)
def send_email(self, to: str, subject: str, body: str) -> Dict[str, str]:
    """Send an email with exponential backoff and randomized jitter on network errors."""
    try:
        smtp = connect_smtp_stub()
        smtp.sendmail(to, subject, body)
        logger.info("Email successfully dispatched to %s", to)
        return {'status': 'sent', 'to': to}
    except Exception as exc:
        logger.error("Non-transient delivery error for %s: %s", to, exc)
        raise


@app.task(ignore_result=True)
def process_audit_log(events: List[Dict[str, Any]]) -> None:
    """Fire-and-forget task: ignore_result prevents creating orphan keys in Redis DB 1."""
    logger.info("Processed %d audit records without caching result metadata", len(events))


@app.task
def generate_report(report_type: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """Simulate analytical computation and return report metadata."""
    time.sleep(0.1)  # Simulate I/O or PDF generation
    return {
        'report_type': report_type,
        'report_id': params.get('id', 'rep-001'),
        'url': f"https://reports.example.com/{report_type}/{params.get('id', 'rep-001')}.pdf",
    }


@app.task
def send_report_email(report: Dict[str, Any], to: str, subject: str) -> Dict[str, str]:
    """Chain target: accepts the upstream task's output as its first positional argument."""
    body = f"Your {report['report_type']} report ({report['report_id']}) is ready: {report['url']}"
    return send_email(to, subject, body)


@app.task
def summarize_reports(results: List[Dict[str, Any]], to_email: str) -> Dict[str, Any]:
    """Chord callback: MUST be a registered @app.task to provide a valid .s() signature."""
    summary = f"Generated {len(results)} reports:\n"
    for r in results:
        summary += f"  - {r['report_type']} [{r['report_id']}]: {r['url']}\n"
    send_email(to_email, 'Consolidated Report Summary', summary)
    return {'sent': True, 'count': len(results)}


def run_sequential_chain(report_id: str = 'rep-123') -> Any:
    """Dispatch a sequential chain: generate_report -> send_report_email."""
    workflow = chain(
        generate_report.s('monthly', {'id': report_id}),
        send_report_email.s('user@example.com', 'Your Monthly Statement'),
    )
    return workflow.apply_async()


def run_parallel_chord(report_requests: List[Dict[str, Any]]) -> Any:
    """Dispatch a parallel chord: group(generate_report) -> summarize_reports callback."""
    header = group(
        generate_report.s(r['type'], r['params']) for r in report_requests
    )
    callback = summarize_reports.s('admin@example.com')
    return chord(header)(callback)
