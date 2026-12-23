# Java Concurrency in Production — Companion Laboratory

Reproducible companion for the StackPractices guide
[Java Concurrency in Production: Measured Decisions](https://stackpractices.com/guides/complete-guide-java-concurrency/).

This is not a loose snippet pack. It is the laboratory behind the numbers cited in the guide: a dependency-free Java harness, the raw CSV artifacts, the measurement methodology, the chart generator, and runnable examples whose outputs are verified.

## Contents

| Path | Purpose |
| --- | --- |
| `src/ConcurrencyLab.java` + experiment classes | Measured laboratory harness for downstream-bound I/O, pinning, backpressure, contention, timeout and cancellation behavior, and deadlock evidence |
| `examples/BoundedExecutorExample.java` | Byte-verbatim bounded executor example embedded in the guide |
| `examples/LockOrderingExample.java` | Stable lock-order transfer example |
| `examples/TimeoutCancellationExample.java` | Demonstrates that `CompletableFuture.orTimeout` does not stop the worker, and how a cancellation token does |
| `tests/ConcurrencyTest.java` | Dependency-free invariant checks; no timing assertions |
| `scripts/run_experiments.py` | Compiles once with JDK 21 and runs the same bytecode on JDK 21 and JDK 25 |
| `scripts/render_charts.py` | Regenerates the SVG charts from the canonical CSV artifacts |
| `scripts/verify_examples.py` | Compiles and runs the examples and invariant checks |
| `artifacts/` | Canonical measured CSV/text artifacts, `methodology.json`, and generated charts |

## Requirements

- JDK 21. Set `JDK21_HOME` if it is not the first `java`/`javac` on `PATH`.
- JDK 25 for the measured comparison. Set `JDK25_HOME` or pass `--jdk25-home`.
- Python 3.10+ for the scripts. No Python or Java packages are required.

The laboratory deliberately uses plain `javac` rather than Maven or Gradle: it has zero external dependencies and the pinning experiment needs the same compiled bytecode to run on two different JDK runtimes.

## Verify the examples

```bash
python scripts/verify_examples.py
```

Expected output:

```text
examples verified
```

## Reproduce the measured artifacts

```bash
python scripts/run_experiments.py --jdk25-home /path/to/jdk-25 --output-dir artifacts/local
python scripts/render_charts.py --artifacts-dir artifacts/local --output-dir artifacts/local/charts
```

That writes a fresh measurement set under `artifacts/local` and leaves the canonical files in `artifacts/` untouched. The script refuses to overwrite an existing measurement set unless `--force` is passed. That is intentional: the guide quotes one concrete measurement run. Replace the canonical artifacts only when intentionally publishing a new run, and update the guide prose and charts with it.

The harness compiles `src/*.java` once with the JDK 21 compiler, then executes:

- pinning on JDK 21 and JDK 25
- I/O scenarios on JDK 25
- backpressure, contention, timeout, cancellation, and deadlock experiments on JDK 25

Inspect `artifacts/methodology.json` for machine, operating system, exact JDK versions, parameters, and caveats.

## Regenerate the charts

```bash
python scripts/render_charts.py
```

The script writes English and Spanish desktop/mobile SVGs to `artifacts/charts/`. It reads the measurement date from `artifacts/methodology.json`; no measurement date is hardcoded in the generator.

## Additional reference examples

`src/ExecutorExamples.java` is a runnable collection of small executor shapes. `src/CircuitBreaker.java` is a compact teaching implementation with explicit executor ownership and a single half-open probe; production systems should usually use a maintained resilience library instead.
