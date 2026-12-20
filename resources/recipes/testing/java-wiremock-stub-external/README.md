# WireMock 3.x external API harness

Companion project for the StackPractices recipe on stubbing external HTTP APIs with WireMock in Java.

The project has two layers:

1. `QuickstartWireMockTest`: the complete JUnit 5 test copied verbatim into the recipe.
2. `WireMockBehaviorTest`: an eleven-scenario behavior harness that verifies overlapping stubs, explicit priority, path/query matching, HTTP 500 and 429 handling, client timeouts, connection resets, stateful retry, response templating, extension reset, and the unmatched-request near-miss report.

## Requirements

- Java 11 or newer. The project compiles with `maven.compiler.release=11`; the recorded run used Java 21.0.13.1.
- Python 3.10 or newer for `run_evidence.py`.
- No separate Maven install is required; use the included Maven Wrapper.

## Run the tests

```bash
./mvnw test
```

On Windows, run `mvnw.cmd test` if the shell does not execute `./mvnw` directly.

Regenerate the distilled evidence with:

```bash
python run_evidence.py
```

Recorded summary:

```text
Tests run: 12, Failures: 0, Errors: 0, Skipped: 0
example.QuickstartWireMockTest: tests=1, failures=0, errors=0, skipped=0
example.WireMockBehaviorTest: tests=11, failures=0, errors=0, skipped=0
```

## Evidence outputs

- `results/failure-matrix.json`: machine-readable matrix with the stimulus, observed behavior, and assertion for the eleven WireMock scenarios.
- `results/evidence/mvn-test.txt`: distilled test-run summary.
- `results/evidence/near-miss.txt`: exact unmatched-request report returned by WireMock when the `Authorization` header does not match.
- `results/evidence/stateful-sequence.txt`: verified 503 → 201 retry sequence.
- `results/evidence/templating-proof.txt`: two real templated responses for different payment IDs.

The evidence files contain no generated-at timestamp. `failure-matrix.json` records the Java runtime used by the harness; the elapsed time in the timeout row is a measurement and can vary slightly between runs.

## Layout

- `pom.xml`: WireMock 3.13.2, JUnit Jupiter 5.12.2, Surefire 3.5.3, Java release 11.
- `src/main/java/example/PaymentClient.java`: small HTTP client used to exercise status, timeout, retry, and network-fault behavior.
- `src/test/java/example/QuickstartWireMockTest.java`: copyable quickstart shown in the recipe.
- `src/test/java/example/WireMockBehaviorTest.java`: behavior harness and evidence writer.
- `run_evidence.py`: test runner plus evidence validation/distillation.

`target/` is build output. Reader-facing evidence lives in `results/`.
