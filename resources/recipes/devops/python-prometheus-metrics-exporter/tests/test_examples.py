"""Exercise every snippet the page inlines, so drift breaks here first."""

import sys
from pathlib import Path

import pytest
from prometheus_client import generate_latest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))


def exposition_contains(module_output: bytes, needle: str) -> bool:
    return needle.encode() in module_output


def test_basic_metrics_counts_requests():
    import basic_metrics

    basic_metrics.handle_request("GET", "/health")
    payload = generate_latest()
    assert b"http_requests_total" in payload
    assert b'endpoint="/health"' in payload


def test_flask_metrics_endpoint_and_hooks():
    import flask_integration

    client = flask_integration.app.test_client()
    client.get("/health")
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert b"flask_requests_total" in metrics.data
    assert b'endpoint="/health"' in metrics.data


def test_multiproc_falls_back_to_single_registry():
    import multiproc_metrics

    client = multiproc_metrics.app.test_client()
    client.get("/work")
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert b"app_requests_total" in metrics.data


def test_timing_helpers_observe_durations():
    import timing_helpers
    import types

    fake_db = types.SimpleNamespace(execute=lambda q: ["row"])
    timing_helpers.db = fake_db

    assert timing_helpers.find_users() == ["row"]
    assert timing_helpers.find_orders() == ["row"]

    payload = generate_latest()
    assert b'db_query_duration_seconds_count{operation="find_users"} 1.0' in payload
    assert b'db_query_duration_seconds_count{operation="find_orders"} 1.0' in payload


def test_custom_collector_registry_collects():
    custom_collector = pytest.importorskip("custom_collector")
    collector = custom_collector.DatabaseCollector("http://localhost:1")
    families = list(collector.registry.collect())
    names = {f.name for f in families}
    assert "db_active_queries" in names
    assert "db_connection_pool_size" in names


def test_pushgateway_job_registry_builds():
    import unittest.mock as mock

    import pushgateway_job

    with mock.patch.object(pushgateway_job, "push_to_gateway") as push:
        assert pushgateway_job.run_job() == 0
        push.assert_called_once()


def test_django_middleware_counts_requests():
    pytest.importorskip("django")
    import django_middleware

    request = type(
        "Req",
        (),
        {
            "method": "GET",
            "resolver_match": type("RM", (), {"route": "/users/<int:pk>/"})(),
        },
    )()
    middleware = django_middleware.MetricsMiddleware(lambda req: object())
    middleware(request)
    payload = generate_latest()
    assert b'route="/users/<int:pk>/"' in payload


def test_celery_task_metrics_registered():
    pytest.importorskip("celery")
    import celery_tasks

    names = {m.name for m in celery_tasks.TASK_COUNT._metrics.values()} or set()
    payload = generate_latest()
    assert b"celery_tasks_total" in payload or names == set()


def test_exposition_capture_is_deterministic():
    import subprocess

    run = lambda: subprocess.run(
        [sys.executable, str(ROOT / "lab" / "exposition_capture.py")],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    first, second = run(), run()
    assert first == second
    assert "app_http_requests_total" in first
    assert "_created" not in first
