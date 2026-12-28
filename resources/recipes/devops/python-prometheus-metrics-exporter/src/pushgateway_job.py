from prometheus_client import CollectorRegistry, Counter, Gauge, push_to_gateway


def run_job() -> int:
    registry = CollectorRegistry()
    jobs = Counter(
        "jobs_processed_total", "Total jobs processed", registry=registry
    )
    last_run = Gauge(
        "job_last_success_timestamp",
        "Unix time of the last successful run",
        registry=registry,
    )

    # ... do the batch work ...
    jobs.inc()
    last_run.set_to_current_time()

    push_to_gateway("localhost:9091", job="nightly-etl", registry=registry)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_job())
