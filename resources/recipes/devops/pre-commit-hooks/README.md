# Pre-Commit Hooks — Evidence Lab

Companion code for the StackPractices recipe:  
https://stackpractices.com/recipes/pre-commit-hooks/

This repository is not just a set of hook snippets. It contains the disposable-repo harness used to measure how the hooks behave and what they cost.

## Measured artifacts

| Path | What it contains |
|---|---|
| Root Node files (`.husky/`, `package.json`, `package-lock.json`, `.lintstagedrc.cjs`) | Canonical Node setup: husky 9, lint-staged 17, eslint 10 and prettier 3; commitlint and TypeScript are optional probes installed explicitly |
| `.pre-commit-config.yaml` | Python pre-commit config with black, flake8, mypy and gitleaks |
| `.pre-commit-local.yaml` | Local eslint/prettier hooks used to benchmark the pre-commit framework against the Node managers |
| `examples/python-precommit/` | Minimal Python file used to validate the pre-commit config |
| `examples/java-maven/` | Maven/Spotless project plus the native Git hook that runs it |
| `lefthook.yml` / `.simple-git-hooks.json` | Alternative managers used in the benchmark |
| `.gitattributes` | LF enforcement for shell hook scripts |

## Evidence generated here

| Result | Contents |
|---|---|
| `results/edge-cases.json` | Machine-readable manifest for 18 reproduced hook scenarios |
| `results/transcripts/*.txt` | Raw command output for setup, edge cases and artifact validation |
| `results/benchmark.json` / `.csv` | Fifteen hyperfine rows with raw per-run times: no hook plus four managers at 1, 5 and 50 staged files |
| `results/hook-manager-benchmark-*.svg` | English and Spanish median/distribution charts derived from `benchmark.json` |
| `results/lefthook-parallel-benchmark.json` / `.csv` / `*.svg` | Separate serial-versus-parallel lefthook benchmark using read-only checks |
| `results/example-validation.json` | Pass/fail checks for the Python and Java copy-paste artifacts |
| `visual/*.tape` | Versioned VHS screenplays for the terminal evidence; the render script also validates the resulting repository state |
| `visual/pre-commit-hooks-*.mp4` / `*-poster.webp` | Recordings of real terminal runs for eslint fail→fix→pass, partial staging with and without overlap, and the stale-install lifecycle of simple-git-hooks |

The original manager benchmark was measured on 2026-12-27; the parallel benchmark was measured on 2026-12-28; the edge-case suite was last regenerated on 2026-12-29. Windows 11, Node 26.13.1, npm 11.20.0, Git 2.56.0.windows.4, Python 3.15.2 and hyperfine 2.0.0. The exact package versions are recorded in the JSON manifests.

The newest probes cover two copy-paste traps: CommonJS `.js` config files in `type: module` repositories, and the lifecycle of simple-git-hooks in a fresh clone and after a config edit.

## Reproduce

Prerequisites: Node.js, Python 3, Docker, hyperfine, VHS and ffmpeg with ffprobe. The scripts download pinned npm/Python packages and, for the direct gitleaks probe, the pinned gitleaks v8.30.1 binary.

```bash
python scripts/run_edge_cases.py
python scripts/run_benchmark.py
python scripts/render_benchmark_chart.py
python scripts/render_benchmark_distribution.py
python scripts/run_lefthook_parallel_benchmark.py
python scripts/render_lefthook_parallel_chart.py
python scripts/run_example_validation.py
python scripts/render_visual_evidence.py
```

The benchmarks take several minutes because each manager-or-mode/file-count pair uses one cold observation, two warmups and seven measured commits. Everything disposable is written under `scratch/`; committed evidence is written under `results/` and `visual/`.

## Reading the numbers

The `no-hook` rows measure plain `git commit` with hooks disabled. The other rows measure the total commit time when the same eslint/prettier workload runs through each manager. Treat the difference as the cost of that exact workload on this machine, not as a universal constant. A different linter, repository size or operating system can move the absolute numbers.

The AWS-looking key in the gitleaks fixture is synthetic. It exists only to prove that staged secret scanning exits non-zero.

## License

MIT — use at your own risk in your own projects.
