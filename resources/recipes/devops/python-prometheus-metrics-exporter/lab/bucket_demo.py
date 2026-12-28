"""Show what default buckets do to a sub-millisecond service.

Observes 40 sub-ms latencies into a histogram with the library defaults
(0.005s ... 10s) and into a histogram with buckets chosen for the actual
latency range. Prints the bucket series of both.

Run: python lab/bucket_demo.py > lab/out/bucket-misalignment.txt
"""

from prometheus_client import CollectorRegistry, Histogram, generate_latest

OBSERVATIONS = [0.0004, 0.0007, 0.0011, 0.0008, 0.0019] * 8  # 40 samples


def main() -> None:
    registry = CollectorRegistry()

    default = Histogram(
        "lab_default_duration_seconds",
        "Latency with library default buckets",
        registry=registry,
    )
    tuned = Histogram(
        "lab_tuned_duration_seconds",
        "Latency with SLO-matched buckets",
        buckets=[0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025],
        registry=registry,
    )

    for value in OBSERVATIONS:
        default.observe(value)
        tuned.observe(value)

    lines = generate_latest(registry).decode().splitlines()
    keep = [
        line
        for line in lines
        if line.startswith(("# HELP", "# TYPE", "lab_"))
        and ("_bucket" in line or "_count" in line or "_sum" in line)
    ]
    print("\n".join(keep))


if __name__ == "__main__":
    main()
