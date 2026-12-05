# Visitor Pattern — Companion Code

Runnable examples and research artifacts for the
[Visitor Pattern](https://stackpractices.com/patterns/visitor-pattern/)
resource on StackPractices.

The repository is not just a demo of `accept()`. It contains the compiler experiment and the JDK interface measurements used by the article.

## Files

| File | Description |
|------|-------------|
| `visitor_pattern.py` | Expression AST (`Number`/`Add`/`Mul`) with classic `accept()` double dispatch and eval/print/count visitors |
| `visitor-pattern.ts` | The same classic Visitor implementation in TypeScript with a generic `ExprVisitor<R>` |
| `visitor-like.ts` | Small visitor-object traversal where the walker owns recursion, similar in shape to ESLint/Babel handlers |
| `run_experiment.py` | Compiles baseline, broken, and patched versions of the same AST as classic Visitor and discriminated union |
| `jdk_treevisitor_methods.py` | Downloads Oracle `TreeVisitor` documentation and counts unique `visitX` methods by JDK version |
| `experiment/` | TypeScript fixtures used by the compiler experiment |
| `outputs/jdk-treevisitor-methods.json` | Measured JDK method counts, methodology, source URLs, and extraction date |
| `outputs/experiment-summary.json` | Machine-readable compiler experiment summary |
| `outputs/*-tsc.txt` | Raw `tsc` output for each experiment case |

## Requirements

- Python 3.10+ for the Python example and experiment runner
- Node.js and npm for the TypeScript fixtures
- Internet access only if you want to regenerate the JDK documentation counts

## Run it

```bash
npm install
npm test
```

`npm test` typechecks the valid TypeScript files, compiles and runs the two TypeScript examples, runs the Python example, and re-runs the compiler experiment.

To run individual pieces:

```bash
python visitor_pattern.py
npm run run:ts
python run_experiment.py
python jdk_treevisitor_methods.py
```

## What the experiment shows

The `add-node-unpatched` fixtures add a `Sub` node type without updating the three existing operations. TypeScript 5.9.3 produced:

| Case | classic Visitor errors | discriminated union errors |
|---|---:|---:|
| baseline | 0 | 0 |
| add-node-unpatched | 12 | 3 |
| add-node-patched | 0 | 0 |

Both implementation styles catch the missing cases at compile time. The useful difference is where the diagnostics land: classic Visitor reports missing `visitSub` implementations and then cascades through recursive `accept(this)` calls; the union reports the unhandled `SubExpr` directly at each exhaustive `assertNever` call.

The JDK dataset counts unique `visitX` methods in Oracle's `TreeVisitor` documentation. On 2026-12-05 the counts were 53 for JDK 8, 60 for JDK 11, 66 for JDK 17, 69 for JDK 21, and 68 for JDK 26. The count is an interface-size proxy, not a count of Java language node kinds.
