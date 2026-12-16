# Test-Driven Development — Companion

Runnable evidence for the [Test-Driven Development guide](https://stackpractices.com/guides/test-driven-development-guide/) on StackPractices.

The artifact is a small order-pricing calculator with percentage discounts, a discount cap, integer-cent rounding, validation, and tax calculated after discounts. The same final behavior is implemented in Python, JavaScript, and Java. The Python directory also has ten replayable TDD snapshots: each cycle pairs the next failing test with the smallest implementation that turns the suite green.

## Layout

| Path | What it contains |
|---|---|
| `python/` | Final pytest implementation and suite. |
| `node/` | Final Vitest implementation and suite, plus the Stryker mutation setup. |
| `java/` | Final JUnit 6 implementation and Maven project. |
| `cycles/python/` | Ten cumulative test snapshots and their green implementations. Cycle `n` red is replayed with the green implementation from cycle `n-1`. |
| `data/test-list.md` | The initial test list and the entries added when edge cases appeared. |
| `data/cycle-log.json` | Stable metadata for the ten replayed cycles. |
| `data/mutation-summary.json` | Stable summary of the Stryker run: 42 killed mutants, 2 survivors, 95.45 mutation score. |
| `data/feedback-times.json` | Hyperfine measurement of the three local test commands. |
| `evidence/` | Normalized pytest output captured for every red and green replay. |
| `results/` | Generated SVGs for the feedback-time and mutation charts, plus the terminal capture of the replay. |
| `scripts/` | Harnesses that replay the cycles, summarize mutation results, measure feedback time, render the charts, and regenerate the terminal capture. |

## Run the final suites

Requirements: Python 3.10+, Node.js 20+, JDK 17+, and Maven 3.9+ for the Java suite.

```bash
# Python: 11 test cases
cd python
pip install -r requirements.txt
python -m pytest -q

# JavaScript: 11 test cases
cd ../node
npm install
npm test

# Java: 10 test methods; one method covers both negative-input cases
cd ../java
mvn -q test
```

## Replay the red-green sequence

```bash
python scripts/replay_tdd_cycles.py
```

Expected result:

```text
10 cycles replayed: every red failed and every green passed
```

The script copies each snapshot into a temporary directory, runs pytest against the previous green implementation first, records the red output in `evidence/cycle-XX-red.txt`, then copies the cycle's green implementation and records `evidence/cycle-XX-green.txt`. It also verifies that the final Python implementation and test suite are byte-identical to the cycle-10 snapshots.

These snapshots are replayable evidence of the design sequence. They are not human coding-time measurements, and the guide does not treat them as such.

## Regenerate the visual evidence

```bash
python scripts/visual_replay.py --pace 0
python scripts/render_mutation_chart.py
vhs scripts/tdd-cycle-replay.tape
ffmpeg -y -sseof -0.2 -i results/captures/tdd-cycle-replay.mp4 -frames:v 1 -update 1 results/captures/tdd-cycle-replay-poster.webp
```

`visual_replay.py` is a compact terminal view over the same snapshots used by `replay_tdd_cycles.py`: it still executes pytest for every red and green state, but prints one row per cycle instead of the full test output. The red state appears first and the green result completes the same row. The VHS tape runs that script for real; it does not type a canned transcript. On Windows, run VHS from Git Bash so `Set Shell "bash"` does not resolve to the WSL launcher. The committed MP4 is the resulting capture, and the WebP poster is extracted from its final frame.

## Mutation testing

```bash
cd node
npm install
npm run mutate
cd ..
python scripts/summarize_mutation.py
```

The measured run instrumented 44 mutants in `node/orderPricing.js`: 42 were killed and 2 survived, for a 95.45 mutation score. Both survivors change `< 0` to `<= 0` in the input validation. They survived because the test list never specifies whether zero-price or zero-quantity line items are valid. That is the useful lesson: mutation testing exposes missing business decisions; it does not decide them for you.

`npm run mutate` writes the detailed volatile report to `data/stryker-report.json`. The committed evidence is the stable summary in `data/mutation-summary.json`.

## Measure feedback time

```bash
python scripts/measure_feedback.py
python scripts/render_feedback_chart.py
```

If Maven is not on `PATH`, point `MAVEN_CMD` at the executable first (`mvn.cmd` on Windows). The pytest measurement disables plugin autoload with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` so globally installed plugins do not become part of the artifact's feedback time. The committed measurement used hyperfine 2.0.0, 3 warmups and 15 measured runs per suite on Windows 11 with an AMD Ryzen 9 9950X3D:

| Suite | Mean wall-clock |
|---|---:|
| Python/pytest | 0.391 s |
| JavaScript/Vitest | 0.356 s |
| Java/JUnit via Maven | 2.340 s |

The commands include process and build-tool startup. Treat them as feedback-loop evidence for this toy artifact on one machine, not as a language benchmark.

Source guide: https://stackpractices.com/guides/test-driven-development-guide/
