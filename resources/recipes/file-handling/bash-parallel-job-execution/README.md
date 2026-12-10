# Parallel job control lab — Bash, xargs and GNU parallel

Companion code for the [StackPractices recipe](https://stackpractices.com/recipes/bash-parallel-job-execution/).

This is not a set of illustrative snippets. It is a deterministic harness that measures how parallel Bash batches actually behave once they are running: what lands in the GNU parallel joblog when a job fails, hangs or is killed; what xargs really returns for each failure mode; what the three resume modes do to the same interrupted batch; what happens to `--resume` when you edit the input file; and what fixed requeue timing costs against a rate-limited endpoint compared to exponential backoff.

Everything under `evidence/` is the raw output of measured runs inside the Docker image, captured on 2026-12-10. Nothing in it is hand-edited.

## Requirements

- Docker (any reasonably recent version), or
- a Linux box / WSL / macOS with `parallel`, `bash`, GNU `xargs`, `timeout` and `awk`

The versions used for the committed evidence are in `evidence/versions.txt`: GNU parallel 20221122, bash 5.2.15, findutils 4.9.0, coreutils 9.1, gawk 5.2.1 on Debian 12.

## Run the whole suite

```bash
docker build -t sp-parallel-lab .
docker run --rm -v "$PWD:/work" sp-parallel-lab bash -c \
  'cp -r /work /tmp/lab && cd /tmp/lab && rm -rf evidence && bash run-all.sh && mkdir -p /work/evidence && cp -r /tmp/lab/evidence/. /work/evidence/'
```

The copy into `/tmp/lab` is deliberate: the experiment workers append to shared logs concurrently, and concurrent appends are unreliable on some bind-mounted filesystems (Docker Desktop on Windows/macOS). On native Linux you can simply run `bash run-all.sh` directly. The suite takes about two minutes; most of that is intentional timeouts and backoff sleeps.

On Windows (Git Bash) prepend `MSYS_NO_PATHCONV=1` to the `docker run` command so the volume path is not rewritten.

## The harness

`flaky-worker.sh` is a worker whose behavior depends only on the task name, so every run reproduces the same evidence:

| Task | Behavior |
|---|---|
| `ok-NN` | sleeps 1s, exits 0 |
| `slow-NN` | sleeps 2s, exits 0 |
| `fail-NN` | sleeps 1s, exits 1 every time |
| `heal-NN` | fails the first attempt, succeeds from the second on |
| `flaky-NN` | fails attempts 1–2, succeeds on attempt 3 |
| `rl-NN` | fails the first two contacts (transient outage), then only accepts calls spaced at least `RL_WINDOW` (4s) apart — otherwise exits 42, the stand-in for HTTP 429 |
| `hang-NN` | sleeps forever; killed by `--timeout` |
| `bang-NN` | exits 255 |
| `sig-NN` | kills itself with SIGKILL |

Every successful task writes `results/<task>.done`, which turns "did this job actually run?" into a filesystem question — the key to the resume-corruption experiment.

## What gets measured

| Experiment | Script | Question |
|---|---|---|
| Joblog anatomy | `exp1-mixed-batch.sh` | What exactly lands in the joblog for success, failure, timeout and slow jobs? |
| xargs semantics | `exp2-xargs-semantics.sh` | What exit status does `xargs -P` return for clean exits, exit 1, exit 255 and signal kills — and how many jobs complete in each case? |
| Resume modes | `exp3-resume-modes.sh` | What do `--resume`, `--resume-failed` and `--retry-failed` each do to the same interrupted batch — and what happens when the input file is edited before resuming? |
| Backoff vs fixed retries | `exp4-backoff-vs-retries.sh` | Against a rate-limited endpoint, how do `--retries` requeue timing and exponential backoff compare for final success rate and wall time? |
| Ctrl+C recovery | `exp5-interrupt-resume.sh` | What state does a SIGINT-interrupted batch leave behind, and what does the `--resume-failed` recovery actually re-run? |
| Timeout sizing | `exp6-timeout-sizing.sh` | What does the runtime distribution of a realistic 60-job batch look like, and where do p50/p95/p99 fall when you need to size `--timeout`? |

`run-batch.sh`, `retry-backoff.sh` and `xargs-result-files.sh` are the reusable job-control scripts the experiments exercise — they are the same code shown in the recipe.

`make_charts.py` regenerates the recipe's SVG evidence charts from the raw data in `evidence/`; `make_gif.py` renders the joblog replay GIF frame by frame from the real timing columns of the exp1 joblog. Both write into the web repo's assets folder when run on the maintainer's machine — they are documentation of how the visuals were produced, not part of the evidence suite.

## Headline measurements (committed run)

- Timeout-killed jobs land in the joblog with **Exitval -1, Signal 15**; joblog rows are ordered by completion time, not sequence.
- `xargs -P`: exit 1 in one child → **123** and the batch continues (5/6 done); exit 255 → **124** and the batch silently truncates (2/6 done); SIGKILL → **125**, also truncated.
- `--resume` on an interrupted batch re-ran only the never-started jobs and **skipped the recorded failures**; `--retry-failed` did the opposite; `--resume-failed` did both. Measured as three disjoint end states of the same frozen batch.
- Inserting one urgent job at the top of the input before `--resume-failed`: the urgent job **never executed** (no joblog row, no output file) while parallel still exited 0, and one already-finished job ran twice.
- Fixed requeue against the rate-limited endpoint: measured requeue gaps of ~1s, every retry inside the cooldown window, **0/6 tasks succeeded in 6s**. Backoff 2/4/8s: measured gaps of 3s/5s, **6/6 succeeded in 18s**.
- SIGINT mid-batch: jobs killed in flight leave no joblog row at all; parallel exits 255; the recovery pass ran exactly the 8 jobs that had not completed.
- Runtime distribution of the 60-job sizing batch: **p50 1.3s, p95 4.0s, p99 6.5s**, max 6.5s — a fast bulk, a mid band and a three-job tail, which is what a timeout cap has to clear.

## Interpretation caveats

These are small controlled batches on one Debian container, designed so the scheduling is reproducible. They measure semantics — which row appears, which exit code comes back, which job gets skipped — not throughput. Wall times move a second or two between runs; the semantic outcomes do not. GNU parallel behavior is versioned software: check `parallel --version` before assuming the numbers transfer to a different release.
