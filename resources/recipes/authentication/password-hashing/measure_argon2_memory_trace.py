import json
import statistics
import subprocess
import sys
from datetime import date
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKER = ROOT / "measure_argon2_concurrency.py"
OUTPUT = ROOT / "outputs" / "argon2-memory-trace.json"
PROFILES = [
    {"name": "owasp-minimum", "memoryCostKiB": 19456, "timeCost": 2, "parallelism": 1},
    {"name": "rfc-low-memory", "memoryCostKiB": 65536, "timeCost": 3, "parallelism": 4},
]
CONCURRENCIES = (1, 2, 4, 8)
TRIALS_PER_CELL = 3
SAMPLE_INTERVAL_MS = 1
TAIL_MS = 40


def measured_at() -> str:
    if OUTPUT.exists():
        try:
            existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
            return existing["methodology"]["measuredAt"]
        except Exception:
            pass
    return date.today().isoformat()


def run_trace_worker(profile: dict, concurrency: int, sample_interval_ms: float, tail_ms: float) -> tuple[dict, list[dict]]:
    result = subprocess.run(
        [
            sys.executable,
            str(WORKER),
            "--worker",
            "--memory", str(profile["memoryCostKiB"]),
            "--time-cost", str(profile["timeCost"]),
            "--parallelism", str(profile["parallelism"]),
            "--concurrency", str(concurrency),
            "--trace",
            "--sample-interval-ms", str(sample_interval_ms),
            "--tail-ms", str(tail_ms),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    sample = json.loads(result.stdout.strip())
    trace = sample.pop("memoryTrace")
    return sample, trace


def collect_trace_cell(
    profile: dict,
    concurrency: int,
    trials: int = TRIALS_PER_CELL,
    sample_interval_ms: float = SAMPLE_INTERVAL_MS,
    tail_ms: float = TAIL_MS,
) -> dict:
    samples = []
    traces = []
    for _ in range(trials):
        sample, trace = run_trace_worker(profile, concurrency, sample_interval_ms, tail_ms)
        samples.append(sample)
        traces.append(trace)

    median_peak = statistics.median(sample["peakRssDeltaMiB"] for sample in samples)
    selected_index = min(
        range(len(samples)),
        key=lambda index: (abs(samples[index]["peakRssDeltaMiB"] - median_peak), index),
    )
    selected_trace = traces[selected_index]
    sample_intervals = [
        second["elapsedMs"] - first["elapsedMs"]
        for first, second in zip(selected_trace, selected_trace[1:])
        if second["elapsedMs"] > first["elapsedMs"]
    ]
    return {
        "profile": profile["name"],
        "memoryCostKiB": profile["memoryCostKiB"],
        "timeCost": profile["timeCost"],
        "parallelism": profile["parallelism"],
        "concurrency": concurrency,
        "trials": trials,
        "rawSamples": samples,
        "wallMsMedian": round(statistics.median(sample["wallMs"] for sample in samples), 3),
        "perVerificationMedianMs": round(statistics.median(sample["perVerificationMedianMs"] for sample in samples), 3),
        "peakRssDeltaMiBMedian": round(median_peak, 3),
        "theoreticalPayloadMiB": round(profile["memoryCostKiB"] * concurrency / 1024, 3),
        "traceSelection": "trial closest to the median peak RSS delta",
        "medianSampleIntervalMs": round(statistics.median(sample_intervals), 3),
        "memoryTrace": selected_trace,
    }


def run() -> None:
    rows = []
    for profile in PROFILES:
        for concurrency in CONCURRENCIES:
            rows.append(collect_trace_cell(profile, concurrency))
    document = {
        "methodology": {
            "measuredAt": measured_at(),
            "trialsPerCell": TRIALS_PER_CELL,
            "timing": "fresh Python process per trial; verifier threads released together after a small-memory warmup; process startup excluded from wallMs",
            "memory": f"process RSS delta sampled at a {SAMPLE_INTERVAL_MS} ms target interval with a {TAIL_MS} ms post-completion tail; observed per-cell median intervals are recorded; allocator noise included",
            "trace": "one representative trial per cell, selected as the trial closest to the median peak RSS delta; elapsed zero is the verifier release barrier",
            "runtime": f"Python {sys.version.split()[0]}, argon2-cffi {version('argon2-cffi')}",
        },
        "results": rows,
    }
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT}")


if __name__ == "__main__":
    run()
