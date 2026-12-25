# Pytest xdist in CI: Production Suite Lab

Companion laboratory for [Pytest xdist in CI: Production Suite Lab](https://stackpractices.com/guides/complete-guide-pytest-production/).

This repository is not a collection of drop-in snippets. It is a controlled pytest suite used to measure what happens when a suite becomes CI infrastructure: xdist startup cost, scheduling imbalance, duplicated session fixtures, coverage overhead, marker slicing, collection cost, cache behavior, and the collisions caused by shared ports, files, and SQLite databases.

## Contents

| Path | Purpose |
| --- | --- |
| `suite_lab/generate_suite.py` | Generates the controlled unit, I/O-shaped, setup-heavy, and collision suites |
| `suite_lab/benchmark.py` | Runs repeated pytest subprocess benchmarks and writes JSON/CSV datasets |
| `suite_lab/collision_demo.py` | Captures shared-resource failures and the worker-namespaced fix |
| `suite_lab/cache_demo.py` | Demonstrates `--lf` with a repaired failing test |
| `suite_lab/render_figures.py` | Renders the localized SVG charts used by the guide |
| `suitepkg/` | Deterministic workload package exercised by the generated tests |
| `examples/xdist_safe_conftest.py` | Minimal worker-namespaced fixture pattern |
| `examples/pytest.ini` | Strict pytest configuration used as the production baseline |
| `examples/github-actions-pytest.yml` | PR/fast slice plus full-suite CI workflow |
| `data/` | Measured benchmark, coverage, marker, collection, collision, and cache artifacts |
| `figures/` | Generated SVG evidence, desktop/mobile and EN/ES |
| `tests/` | Tests for the laboratory itself |

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest tests
python run_lab.py --repetitions 1
```

Use `--repetitions 5` to reproduce the published benchmark dataset. `run_lab.py` regenerates the suite, runs the benchmark matrix, captures the collision and cache demos, and renders the figures. Use `--hyperfine` if hyperfine is installed and you want to refresh the independent validation artifact:

```bash
python run_lab.py --repetitions 5 --hyperfine --hyperfine-runs 10
```

## What is measured

- Three suite shapes: pure unit work (240 tests), I/O-shaped work with slow modules (144 tests), and tests depending on an expensive session fixture (96 tests).
- Serial pytest versus xdist with two/four workers and `load`, `loadscope`, and `loadfile` distribution.
- Coverage off, line, branch, `sysmon`, and xdist combinations.
- Fast-only versus full-suite marker slicing.
- Collection time with and without a deliberately expensive import.
- Real xdist failures from fixed ports, shared SQLite paths, and shared lock files, followed by the namespaced version.
- `--lf` rerunning only the repaired failing test.

The measured environment is recorded in `data/methodology.json`. Benchmark configuration order is deterministically shuffled within each repetition. `data/benchmark-runs.jsonl` and `data/coverage-runs.jsonl` preserve every repetition for the spread charts, and `data/hyperfine-scaling.json` validates the headline scaling rows with ten hyperfine runs. Absolute times are machine-dependent; the useful comparison is within the same harness and runner. The workflow example keeps the fast pull-request slice serial because xdist saved only about 0.2s there in the published run, while the full-suite job opts into four workers explicitly.

## Collision demo safety

`generated/collision/shared` is intentionally broken under xdist. Do not copy those fixtures into a real suite. The safe pattern is in `generated/collision/safe` and condensed in `examples/xdist_safe_conftest.py`.
