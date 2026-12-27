# Domain-Driven Design guide — companion evidence repository

This repository is the evidence package behind the StackPractices guide
*Domain-Driven Design, measured*. Nothing here is illustrative: every
number the guide cites comes from running the scripts in this repo.

## What's inside

### 1. The canonical aggregate, in three languages

One deliberately ordinary `Order` aggregate — orders, lines, money,
confirm/cancel lifecycle — implemented byte-for-byte the same in
Python (`python/order_aggregate.py`), Java (`java/OrderAggregate.java`)
and JavaScript (`javascript/order-aggregate.js`). Each implementation
ships with a test suite that violates every documented invariant on
purpose:

| Suite | Command | Result 2026-12-27 |
|---|---|---|
| Python (pytest) | `cd python && python -m pytest test_order_aggregate.py -v` | 16/16 passed |
| Java (JUnit 5) | see below | 15/15 passed |
| JavaScript (node:test) | `cd javascript && node --test order-aggregate.test.js` | 16/16 passed |

Java needs no build tool: download `junit-platform-console-standalone.jar`
from Maven Central, then:

```bash
cd java
mkdir out && javac -d out -cp path/to/junit-platform-console-standalone.jar OrderAggregate.java OrderAggregateTest.java
java -jar path/to/junit-platform-console-standalone.jar execute -cp out --scan-classpath
```

Full transcripts with versions: `results/test-run-20261227.txt`.

### 2. Mutation testing of the invariant suite

`mutation/run_mutation.py` applies 15 hand-written mutants to the Python
aggregate — each one mapped 1:1 to a documented invariant — and runs the
suite against each. Result: **12/15 killed, 80% mutation score, 3
survivors** (`results/mutation-20261227.txt`), including a real finding:
the empty-order guard is partially redundant with the positive-total
guard, and the suite cannot tell which guard fired.

Why hand-written mutants: mutmut 3.x cannot parse Python 3.15 sources
(its parso-based generator dies reproducibly). The curated harness is
also pedagogically better — every mutant is a labeled experiment, not an
anonymous operator application.

```bash
python mutation/run_mutation.py
```

### 3. The corpus study

`corpus/repos.yml` pins six public DDD reference implementations
(dotnet/eShop, kgrzybek/modular-monolith-with-ddd, citerus/dddsample-core,
VaughnVernon/IDDD_Samples, Sairyss/domain-driven-hexagon,
cosmicpython/code) at exact commits. `corpus/analyze.py` clones nothing
itself — clone the six repos into any folder at their pinned commits
(using the `clone_dir` names) and run:

```bash
python corpus/analyze.py --repos-root <that folder> --out results/corpus-YYYYMMDD.csv
```

It produces the numbers in `results/corpus-20261227.csv`: how much of
each repo is domain code (2.9%–56.0%) and how much of its testing
exercises the domain layer (0%–47.2%). Selection criteria, coding rules
and caveats: `results/methodology.md`.

### 4. Figures

`figures/render_corpus_figures.py` renders the SVG charts published in
the guide (desktop/mobile, EN/ES) from the CSV. Requires matplotlib.

### 5. The review checklist

`checklist/domain-model-review.md` is the blank artifact the guide
offers for copy. `checklist/domain-model-review-filled.md` is the same
checklist applied to this repository's own aggregate — including the
questions it fails.

### 6. Evidence notes

`results/evidence-notes.md` maps every external source (arXiv:2607.06471,
arXiv:2606.23984, the Springer 2023 industrial report, Evans's legacy
paper) to the specific claims in the guide it backs.

## Requirements

Python 3.11+ with pytest (see `requirements.txt`; matplotlib only for
figures), a JDK 21+ for the Java suite, Node.js 20+ for the JavaScript
suite. Developed and measured on Windows 11 with Python 3.15.2,
OpenJDK 21.0.13, Node.js 26.13.1 — nothing here is platform-specific.
