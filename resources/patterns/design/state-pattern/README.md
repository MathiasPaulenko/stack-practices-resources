# State Pattern — Companion

Companion code for the [State Pattern](https://stackpractices.com/patterns/state-pattern/) page.

## Overview

This companion turns the order lifecycle into a verifiable artifact instead of a diagram-only example:

- GoF state-class implementations in Python, JavaScript, and Java
- table-driven implementations of the same lifecycle in the three languages
- a strict `InvalidTransition` policy for illegal events
- matrix harnesses covering all 12 state/event pairs in both implementation styles and measuring `state_after` plus captured side effects
- localized desktop/mobile SVG charts generated from the matrix evidence
- small stdlib-only test suites for terminal states and invalid transitions
- versioned evidence outputs under `evidence/`

The lifecycle is `pending -> paid -> shipped`, with `cancelled` reachable from `pending` and `paid`. Both `shipped` and `cancelled` are terminal in this model.

## Structure

```text
verify.py                         # runs demos, tests, matrix harnesses, evidence checks, and chart generation
make_matrix_chart.py              # renders localized desktop/mobile SVGs from the matrix evidence
python/
├── state_pattern.py              # GoF implementation with state-owned transitions
├── table_driven.py               # table-driven implementation of the same lifecycle
├── transition_matrix.py          # prints every state/event result
└── test_state_pattern.py         # unittest suite
javascript/
├── state_pattern.js              # GoF implementation with state-owned transitions
├── table_driven.js               # table-driven implementation of the same lifecycle
├── transition_matrix.js          # prints every state/event result
└── test_state_pattern.js         # node:test suite
java/
├── StatePatternDemo.java         # GoF implementation, self-contained demo
├── TableDrivenDemo.java          # table-driven implementation of the same lifecycle
├── TransitionMatrix.java         # prints every state/event result
└── StatePatternTest.java         # assertion harness
evidence/
├── demo-*.txt                    # demo output for both implementation styles
├── transition-matrix-*.txt       # generated 12-row matrix reports
├── charts/                       # localized desktop/mobile SVGs generated from the matrix
└── verify.txt                    # verification summary
```

## Requirements

- Python 3.9+ (no dependencies)
- Node.js 18+ (no dependencies)
- JDK 17+

## Verify everything

```bash
python verify.py
```

Expected output:

```text
demos: same text across Python, JavaScript, Java
table-driven demos: same behavior as class implementations
matrix: 12/12 rows identical across Python, JavaScript, Java (4 accepted, 8 rejected unchanged)
table matrix: 12/12 rows identical to class implementations in Python, JavaScript, Java
tests: Python unittest, node:test, and Java assertions passed
evidence: generated outputs match evidence/*.txt
charts: localized desktop/mobile SVGs regenerated from matrix evidence
```

The verifier compiles the Java sources into a temporary directory, runs all demos and harnesses, compares the three language outputs, checks the full class matrix against the full table-driven matrix in each language, and checks the class reports against the versioned files in `evidence/`.

## Run individual demos

```bash
python python/state_pattern.py
node javascript/state_pattern.js
cd java && javac StatePatternDemo.java && java StatePatternDemo
```

Expected output:

```text
Processing payment...
Shipping order...
Rejected: cancel not allowed in shipped
```

Table-driven variants:

```bash
python python/table_driven.py
node javascript/table_driven.js
cd java && javac StatePatternDemo.java TableDrivenDemo.java && java TableDrivenDemo
```

## Run the tests

```bash
python -m unittest discover -s python -p "test_*.py"
node --test javascript/test_state_pattern.js
cd java && javac StatePatternDemo.java StatePatternTest.java && java StatePatternTest
```

Each suite verifies the happy path, ship-before-pay rejection, non-cancellable shipped orders, and cancelled as a terminal state.

## Generate the transition matrix

```bash
python python/transition_matrix.py
node javascript/transition_matrix.js
cd java && javac StatePatternDemo.java TableDrivenDemo.java TransitionMatrix.java && java TransitionMatrix
```

Pass `table` as the final argument to probe the table-driven implementation instead:

```bash
python python/transition_matrix.py table
node javascript/transition_matrix.js table
cd java && javac StatePatternDemo.java TableDrivenDemo.java TransitionMatrix.java && java TransitionMatrix table
```

Each command prints the same 12 rows plus a header. Every row records the event result, the measured `state_after`, and any captured side effect. The generated class-implementation reports are stored as `evidence/transition-matrix-python.txt`, `evidence/transition-matrix-javascript.txt`, and `evidence/transition-matrix-java.txt`; the table-driven report must match them exactly.

`python make_matrix_chart.py` turns that verified matrix into localized desktop and mobile SVGs under `evidence/charts/`. The SVGs are deterministic visual evidence, not hand-edited diagrams.

## Related

- [State Pattern on StackPractices](https://stackpractices.com/patterns/state-pattern/) — full explanation, transition policy, ownership trade-offs, and testing notes
