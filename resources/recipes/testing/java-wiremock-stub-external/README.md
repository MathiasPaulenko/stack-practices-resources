# WireMock 3.x external API harness

Companion project for the StackPractices recipe on stubbing external HTTP APIs with WireMock in Java.

The project has three layers:

1. `QuickstartWireMockTest`: the complete programmatic-extension JUnit 5 test copied verbatim into the recipe.
2. `DeclarativeWireMockTest`: a minimal `@WireMockTest(httpPort = 0)` test that verifies injection of `WireMockRuntimeInfo`.
3. `WireMockBehaviorTest`: a thirteen-scenario behavior harness that verifies overlapping stubs, explicit priority, path/query matching, HTTP 500 and 429 handling, client timeouts, connection resets, malformed success JSON, stateful retry, response templating, body-file fixtures, extension reset, and the unmatched-request near-miss report.

## Requirements

- Java 11 or newer. The project compiles with `maven.compiler.release=11`; the recorded run used Java 21.0.13.1.
- Python 3.10 or newer for `run_evidence.py`.
- No separate Maven install is required; use the included Maven Wrapper.

## Run the tests

```bash
./mvnw test
```

On Windows, run `.\mvnw.cmd test` if the shell does not execute `./mvnw` directly.

Regenerate the distilled evidence with:

```bash
python run_evidence.py
```

Recorded summary:

```text
Tests run: 15, Failures: 0, Errors: 0, Skipped: 0
example.DeclarativeWireMockTest: tests=1, failures=0, errors=0, skipped=0
example.QuickstartWireMockTest: tests=1, failures=0, errors=0, skipped=0
example.WireMockBehaviorTest: tests=13, failures=0, errors=0, skipped=0
```

## Evidence outputs

- `results/failure-matrix.json`: machine-readable matrix with the stimulus, observed behavior, and assertion for the thirteen WireMock scenarios.
- `results/evidence/mvn-test.txt`: distilled test-run summary.
- `results/evidence/near-miss.txt`: exact unmatched-request report returned by WireMock when the `Authorization` header does not match.
- `results/evidence/stateful-sequence.txt`: verified 503 → 201 retry sequence.
- `results/evidence/templating-proof.txt`: two real templated responses for different payment IDs.
- `results/timeout-margin.csv` and `results/timeout-margin-summary.json`: measured elapsed times of 25 client timeouts against a 1200 ms delayed stub, recorded by `TimeoutMarginProbe`.
- `results/wiremock-timeout-margin*.svg`: localized desktop/mobile visualization of the timeout margin dataset, rendered by `scripts/render_timeout_margin_svg.py`.

`failure-matrix.json` records the Java runtime used by the harness; the timeout test row records the stable ordering rather than a noisy millisecond measurement. The milliseconds are measured separately by the probe, which is a measurement harness, not a test assertion.

## Layout

- `pom.xml`: WireMock 3.13.3, Jackson Databind 2.23.1, JUnit Jupiter 5.12.2, Surefire 3.5.3, Java release 11.
- `src/main/java/example/PaymentClient.java`: small HTTP client used to exercise status, JSON parsing, timeout, retry, and network-fault behavior.
- `src/test/java/example/QuickstartWireMockTest.java`: copyable quickstart shown in the recipe.
- `src/test/java/example/DeclarativeWireMockTest.java`: declarative `@WireMockTest` variant with `WireMockRuntimeInfo` injection.
- `src/test/java/example/WireMockBehaviorTest.java`: behavior harness and evidence writer.
- `src/test/java/example/TimeoutMarginProbe.java`: standalone measurement probe (not a test; does not affect the green count) executed by `run_evidence.py` after the suite.
- `src/test/resources/__files/payment-created.json`: response fixture served through `withBodyFile`.
- `run_evidence.py`: test runner plus evidence validation/distillation.

`target/` is build output. Reader-facing evidence lives in `results/`.
