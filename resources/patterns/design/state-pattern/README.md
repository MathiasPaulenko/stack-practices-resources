# State Pattern — Companion

Companion code for the [State Pattern](https://stackpractices.com/patterns/state-pattern/) page.

## Overview

This companion turns the order lifecycle into a verifiable artifact instead of a diagram-only example:

- GoF state-class implementations in Python, JavaScript, and Java
- table-driven implementations of the same lifecycle in the three languages
- a strict `InvalidTransition` policy for illegal events
- matrix harnesses covering all 12 state/event pairs
- small stdlib-only test suites for terminal states and invalid transitions
- versioned evidence outputs under `evidence/`

The lifecycle is `pending -> paid -> shipped`, with `cancelled` reachable from `pending` and `paid`. Both `shipped` and `cancelled` are terminal in this model.

## Structure

```text
verify.py                         # runs demos, tests, matrix harnesses, and evidence checks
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
matrix: 12/12 rows identical across Python, JavaScript, Java
tests: Python unittest, node:test, and Java assertions passed
evidence: generated outputs match evidence/*.txt
```

The verifier compiles the Java sources into a temporary directory, runs all demos and harnesses, compares the three language outputs, and checks them against the versioned files in `evidence/`.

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
cd java && javac StatePatternDemo.java TransitionMatrix.java && java TransitionMatrix
```

Each command prints the same 12 rows plus a header. The generated reports are stored as `evidence/transition-matrix-python.txt`, `evidence/transition-matrix-javascript.txt`, and `evidence/transition-matrix-java.txt`.

## Related

- [State Pattern on StackPractices](https://stackpractices.com/patterns/state-pattern/) — full explanation, transition policy, ownership trade-offs, and testing notes
