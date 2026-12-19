# Interpreter Pattern — Companion Code

Runnable implementations and failure-mode experiments accompanying [Interpreter Pattern](https://stackpractices.com/patterns/interpreter-pattern/) on StackPractices.

## Files

| File | Language | What it shows |
|------|----------|---------------|
| `interpreter_pattern.py` | Python | Arithmetic expression AST (`Number`, `Variable`, `Add`, `Subtract`) evaluated against a context dict |
| `interpreter-pattern.js` | JavaScript | Same arithmetic language with classes and `??` defaults |
| `InterpreterPattern.java` | Java | Same arithmetic language as a single compilable class |
| `config-dsl.ts` | TypeScript | A small command DSL (`SET`/`GET`/`DEL`) with a hand-rolled parser producing a `SequenceExpression` |
| `failure_matrix.py` | Python | Missing variables, precedence inversion, type mismatch, context lookup and recursion failure probes |
| `failure-matrix.js` | JavaScript | The same failure matrix, including prototype-chain leakage through `constructor` |
| `FailureMatrix.java` | Java | The same failure matrix with typed `Map<String, Double>` context |
| `TypeMismatchBroken.java` | Java | Intentionally invalid file used to capture javac's compile-time type rejection |
| `verify.py` | Python | Runs every example, verifies the stable outputs and regenerates `outputs/failure-matrix.txt` |
| `generate_pipeline_map.py` | Python | Generates the localized desktop/mobile pipeline SVGs used by the article |
| `outputs/failure-matrix.txt` | Evidence | Recorded outputs for the failure matrix in the documented environment |

## Run everything

```bash
python verify.py
```

The verifier checks the arithmetic examples (`8`, `8`, `8.0`), runs the config DSL through `tsx`, executes the failure matrix in all three languages, compiles `TypeMismatchBroken.java` expecting a type error, and rewrites `outputs/failure-matrix.txt` with the current run.

## Run individual examples

```bash
python interpreter_pattern.py        # 8
node interpreter-pattern.js          # 8
javac InterpreterPattern.java && java InterpreterPattern   # 8.0
npx tsx config-dsl.ts                # OK/OK/Alice/OK lines
```

To regenerate the article diagram, pass the web asset directory explicitly:

```bash
python generate_pipeline_map.py /path/to/stack-practices-web/public/assets/images
```

The recursion rows report the first failing probe in a fixed depth ladder (100, 500, 1000, ... 32000 nested `Add` nodes), not a portable stack-limit constant. They demonstrate failure behavior in the recorded runtime environment; exact thresholds vary with runtime version, stack settings and process state.

Requires Python 3.10+, Node 20+, a JDK, and network access the first time `npx` resolves `tsx`.
