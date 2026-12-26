# Measure Test Coverage — Runnable Coverage Gate Lab

Companion lab for the [StackPractices recipe](https://stackpractices.com/recipes/measure-test-coverage/). It uses the same shipping-cost fixture in Python, JavaScript, and Java, splits the tests into `standard` and `express` shards, merges the raw coverage data, and only then evaluates the gate.

The measured manifest lives in `evidence/coverage-merge-manifest.json`. The current run was recorded on 2026-12-26 with Python 3.15.2, pytest 8.3.5, pytest-cov 7.1.0, coverage.py 7.17.3, Node 26.13.1, c8 12.0.0, Java 21.0.13.1, Maven 3.9.11, and JaCoCo 0.8.13.

## Layout

| Path | What it proves |
|---|---|
| `coverage-gate.yml` | GitHub Actions shape: shards upload raw `.coverage.*` data, the gate job combines it, reports XML, and enforces the threshold |
| `python/` | pytest-cov fixture with branch coverage, relative paths, an 80% combined gate, and a subprocess patch comparison |
| `javascript/` | c8 fixture; merging raw V8 JSON works, while `--all` exposes `untested.js` and correctly fails the aggregate line gate |
| `java/` | Maven + JaCoCo fixture with separate LINE and BRANCH rules |
| `scripts/verify_lab.py` | Re-runs the three stacks and regenerates the evidence excerpts |
| `evidence/` | Stable excerpts and the machine-readable manifest from the measured run |

## Run it

Requirements: Python 3.11+, Node 20+, Java 21+, and Maven 3.9+ on `PATH`.

```bash
python scripts/verify_lab.py
```

The script creates `python/.venv`, installs the pinned pytest/coverage versions there, runs `npm ci` if `node_modules` is missing, executes two test shards per stack, merges their raw data, and rewrites `evidence/`. If Maven is not on `PATH`, point the script at it:

```bash
MAVEN=/opt/apache-maven/bin/mvn python scripts/verify_lab.py
```

On Windows, use the same variable with the Maven installation path, for example `MAVEN=C:\tools\apache-maven\bin\mvn`.

## What to inspect first

- `evidence/python-combined-report.txt` — two 55.56% shards combine into an 88.89% branch-aware report; the gate passes only after `coverage combine`.
- `evidence/github-actions-python-gate-log.txt` — GitHub Actions run 51874910796 uploads the hidden `.coverage.*` artifacts, combines two files, reports 89%, and writes the XML report.
- `evidence/python-xml-merge-failure.txt` — `coverage combine` exits 1 with `No data to combine` when the directory contains only `coverage.xml`.
- `evidence/python-subprocess-off-report.txt` and `evidence/python-subprocess-on-report.txt` — the child process moves from 0% to 70% file coverage when `patch = ["subprocess"]` is enabled and the two raw files are combined.
- `evidence/python-wrong-source-report.txt` — pointing `--cov` at `tests` passes two tests but measures test files instead of production code.
- `evidence/python-absolute-paths-report.txt` — combining two absolute checkout roots technically succeeds, duplicates `shipping.py`, and keeps the total at 56% instead of merging the logical file.
- `evidence/javascript-gate-failure.txt` — c8 merges four raw V8 files, then fails at 72.22% lines because `--all` makes `untested.js` visible.
- `evidence/java-jacoco-merge-log.txt` and `evidence/java-maven-verify.txt` — two `.exec` files merge before XML generation; the bundle passes LINE ≥ 80% and BRANCH ≥ 60%.

The XML, HTML, and lcov reports are build outputs. Merge raw data first; treat those reports as publication formats, not as the input to the merge.
