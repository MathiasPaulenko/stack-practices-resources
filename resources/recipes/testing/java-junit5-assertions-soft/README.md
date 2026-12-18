# AssertJ Soft Assertions in JUnit5 — behavior harness

Companion project for the StackPractices recipe on AssertJ soft assertions in JUnit5. It has two layers:

1. Green, copyable examples that show the recommended usage.
2. An intentional behavior harness that verifies how AssertJ collectors behave in edge cases: missing `assertAll()`, hard/soft mixing, custom proxies, exceptions, Hamcrest, parameterized tests, recursive comparison, and generated assertions.

The behavior harness is the evidence behind the matrices and outputs linked from the recipe.

## Requirements

- Java 17 or newer. The recorded matrix was produced with Java 21.
- Python 3.10 or newer for the matrix runner and SVG generator.
- No separate Maven install is required; use the included Maven Wrapper.

## Green examples

```bash
./mvnw test
```

On Windows, run `mvnw.cmd test` if the shell does not execute `./mvnw` directly.

Expected result: 10 tests pass. The normal Surefire run includes only classes ending in `Test`:

- `AssertSoftlyUserTest`: the short `assertSoftly` example copied into the recipe.
- `UserSoftAssertionsTest`: broader examples for manual collectors, collections, `.as()` descriptions, recursive comparison, the extension, and JUnit `assertAll`.
- `GeneratedSoftAssertionsTest`: passing examples that use the assertions generated from `domain.User`.

The classes under `src/test/java/behavior/` end in `Scenario`, so Surefire does not pick them up in the normal build.

## Behavior matrix

Run the intentional scenarios with:

```bash
python run_behavior_matrix.py
```

Expected output:

```text
behavior matrix: 19/19 scenarios matched expected behavior; maven exit 1
```

Exit code 1 from Maven is expected here because most scenarios fail on purpose. The Python runner checks each Surefire XML report against `behavior-scenarios.json`; the runner itself exits 0 only when the observed behavior matches the specification.

Useful outputs:

- `results/behavior-matrix.json`: stable machine-readable matrix with versions, outcome, failure type, and evidence path for every scenario.
- `results/evidence/*.txt`: distilled failure/error text extracted from Surefire XML.
- `results/generated-files.txt`: the assertion-generator output tree.
- `results/soft-assertions-behavior-matrix*.svg`: desktop/mobile visual matrices in English and Spanish.

Regenerate the SVGs after changing the matrix with:

```bash
python generate_behavior_visuals.py
```

## AssertJ version matrix

Run the same intentional scenarios against five AssertJ versions with:

```bash
python run_version_matrix.py
```

Expected summary:

```text
version matrix: 5 AssertJ versions x 19 scenarios
```

The matrix uses AssertJ 3.23.1, 3.24.0, 3.25.3, 3.26.3, and 3.27.7 while keeping JUnit, Surefire, Java, and the test code fixed. AssertJ 3.23.1 is expected to differ in exactly one row: `multiple-exception-assertions` stops as a hard `AssertionError` instead of aggregating both missing-exception failures. From 3.24.0 onward all 19 rows match the canonical 3.27.7 behavior.

Useful outputs:

- `results/version-matrix.json`: the full 95-cell machine-readable matrix.
- `results/version-evidence/assertj-*/multiple-exception-assertions.txt`: distilled evidence for the historical behavior change.
- `results/soft-assertions-version-matrix*.svg`: compact desktop/mobile visuals in English and Spanish.

Regenerate those SVGs with:

```bash
python generate_version_visuals.py
```

## Layout

- `pom.xml`: pinned JUnit 5.12.2, AssertJ 3.27.7, Surefire 3.5.3, Hamcrest 2.2, and `assertj-assertions-generator-maven-plugin` 2.2.0.
- `src/main/java/domain/User.java`: POJO read by the assertions generator.
- `src/test/java/behavior/BehaviorFixtures.java`: shared user fixture, custom assertion, static factory, and proxied soft entry point.
- `src/test/java/behavior/*Scenario.java`: one controlled collector behavior per class.
- `run_behavior_matrix.py`: Maven execution, Surefire XML parser, expectation checker, and evidence writer.
- `run_version_matrix.py`: cross-version Maven execution and historical regression checker.
- `generate_behavior_visuals.py`: SVG matrix generator.
- `generate_version_visuals.py`: compact SVG generator for the version matrix.

## Notes

- The assertions-generator plugin still emits `javax.annotation.Generated`; `javax.annotation-api` is present in test scope for Java 17+.
- `target/` is build output. The reproducible evidence intended for readers lives in `results/`.
