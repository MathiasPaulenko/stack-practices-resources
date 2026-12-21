# GitHub Actions Matrix with Service Containers

Companion files for the StackPractices recipe
[github-actions-matrix-strategy](https://stackpractices.com/recipes/github-actions-matrix-strategy/).

The workflow files under `.github/workflows/` are the copy-paste examples. GitHub only executes workflows stored at a repository root, so the verification copies live in [`../../../../.github/workflows/`](../../../../.github/workflows/) with the `verify-matrix-*` names. They run the same matrix and service definitions against the test harness in this folder.

## Files

| File | What it demonstrates |
|---|---|
| `.github/workflows/matrix-services.yml` | Documented baseline: PostgreSQL and MySQL in one matrix, using a union `env` mapping and per-engine health commands |
| `.github/workflows/matrix-services-object.yml` | Cleaner variant: each matrix entry carries the whole service definition as an object |
| `.github/workflows/matrix-postgres-versions-dynamic.yml` | PostgreSQL versions loaded from JSON, with a `count` output guarding the empty-matrix case |
| `.github/supported-postgres-versions.json` | Version axis consumed by the dynamic workflow |
| `test-services.js` | Minimal connection test for PostgreSQL and MySQL |
| `package.json` / `package-lock.json` | Reproducible Node harness used by the workflows |
| `evidence/matrix-service-runs.json` | Run IDs, conclusions and log excerpts for the verification runs |
| `evidence/render-run-map.py` | Dependency-free generator for the EN/ES SVG run maps |
| `evidence/matrix-service-step-timing.json` | Per-step durations of the verified test jobs, fetched from the GitHub Actions API |
| `evidence/fetch-step-timing.py` | Reproducible fetcher that rebuilds the step-timing JSON from the API |
| `evidence/render-step-timing.py` | Dependency-free generator for the EN/ES step-timing SVG charts |

## Verified runs

Runs 50734975695 through 50735005867 were measured on 2026-12-21 from commit `df5836f1aa0c62ce062cd7e9c87126563113b337`. The random-port verification ran the same day from commit `5a38336a28639926ffcbe9675053202f95c36db2`.

| Scenario | Run | Result | What it proved |
|---|---|---|---|
| Union `env` matrix | [50734975695](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50734975695) | success | PostgreSQL 16 and MySQL 8 both became healthy and accepted connections. The Docker command also shows the cost of the documented pattern: both containers receive the union of PostgreSQL and MySQL variables. |
| Object service matrix | [50734983218](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50734983218) | success | `services.db: ${{ matrix.service }}` was accepted in this run and each container received only its own `env` mapping. Complex matrix values are still poorly represented in the schema/editor, so treat this as verified behavior rather than a documented guarantee. |
| Dynamic PostgreSQL versions | [50734991003](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50734991003) | success | PostgreSQL 15, 16 and 17 expanded from JSON and all three connection tests passed. |
| Legacy string `env` | [50734998414](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50734998414) | failure | `env: ${{ matrix.db-env }}` with a multiline string fails template validation: GitHub reports the string as an unexpected value. |
| Empty dynamic matrix | [50735005867](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50735005867) | failure | An unguarded empty axis fails evaluation with `Matrix vector 'postgres-version' does not contain any values`; the guarded job was skipped. |
| Random host ports | [50741003454](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50741003454) | success | `job.services.db.ports[matrix.db-port]` resolved the assigned host port for PostgreSQL and MySQL, and both connection tests passed. |

## Usage

Copy `.github/`, `package.json`, `package-lock.json` and `test-services.js` into a Node.js repository, then push. If your test suite is not Node-based, keep the service definitions and replace the `npm ci`/`npm test` steps with your own client or integration-test command.

The examples use fixed host ports because each matrix job gets its own GitHub-hosted runner. On shared self-hosted runners, random host ports are safer. Publish only the container port (`- ${{ matrix.db-port }}`) and read the assigned host port with `job.services.db.ports[matrix.db-port]`; the random-port run above verifies that heterogeneous lookup.
