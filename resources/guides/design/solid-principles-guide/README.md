# SOLID Principles Guide — Companion Resources

Two reproducible laboratories behind the guide
[SOLID Principles, Measured](https://stackpractices.com/guides/solid-principles-guide/)
([versión en español](README.es.md)).

Both labs test the same honest question: do the SOLID principles actually reduce
the cost of change, and can a CI pipeline actually enforce them? The answer the
data gives is "sometimes yes, sometimes no" — and the labs exist so you can
check the numbers yourself instead of taking anyone's word for it.

## What is inside

| Directory | What it measures | Result artifact |
| --- | --- | --- |
| `change-lab/` | Cost of three realistic change requests in a coupled vs a SOLID-guided checkout service — files touched, lines modified/added — in Python, Java and TypeScript | `change-lab/results/change-cost-matrix.json` |
| `ci-lab/` | Which principle violations real CI tooling catches (import-linter, ArchUnit, dependency-cruiser, compilers, contract tests) and which it misses | `ci-lab/results/ci-detection-matrix.json` |
| `viz/` | Script that renders the guide's figures from the result data | `viz/out/*.svg` |

Every tool run is captured verbatim in `change-lab/outputs/` and
`ci-lab/outputs/` — those transcripts are the evidence behind the guide.
The unified diff of every file a scenario modifies is published per cell in
`change-lab/results/diffs/`, so the line counts can be audited line by line.

## Requirements

- Python 3.11+ with `pip install import-linter pytest`
- A JDK 17+ (`javac` and `java` on PATH)
- Node.js 20+

The Java dependencies (ArchUnit, JUnit) are committed under `ci-lab/java/lib/`
so no Maven or Gradle install is needed. The TypeScript tooling installs with
`npm ci` inside `ci-lab/typescript/`.

## Running the labs

One command runs everything and exits non-zero if any cell fails:

```bash
python verify.py
```

Or run each harness separately:

```bash
python change-lab/harness/run_change_lab.py
python ci-lab/harness/run_ci_lab.py
```

The harnesses copy each baseline into a temporary directory, apply the scenario
overlay (or the violating sample), run the verification, and measure the diff
against the pristine baseline. Nothing is measured in-place, so the committed
sources are always the "before" state.

## The short version of what the data shows

- Baseline cost is real: the SOLID-guided variant starts at roughly 2–3× the
  non-empty lines of the coupled one in all three languages.
- Some changes are dramatically cheaper in the SOLID variant — previewing
  totals without side effects costs 0 lines versus 9–14 because pricing was
  already pure.
- Some changes are cheaper but not free — adding a discount type or a
  notification channel means editing the composition root plus adding files,
  versus editing one god-class.
- CI can enforce dependency direction (DIP) reliably in all three ecosystems.
  It cannot detect SRP or OCP violations with the mainstream tools tested.
  LSP is invisible to compilers but caught cheaply by contract tests. ISP is
  partially visible to static typecheckers in Java/TypeScript, invisible in
  Python.

Read the guide for the full analysis, including what the external empirical
evidence says and when the principles are not worth their cost.
